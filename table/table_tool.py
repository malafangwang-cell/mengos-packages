#!/usr/bin/env python3
"""table · process 执行器入口（17 章 TL-8）

协议与 document、cad、calc 相同：stdin 读一行 JSON，stdout 写一行 JSON。
  输入信封：{"tool": "table.build", "payload": {...}, "budget": {"timeout_ms": 60000}, "workdir": "/abs/dir"}
           也接受裸载荷 + 命令行参数：table_tool.py table.build [--workdir DIR]
  输出：{"ok": true, "output": {...}}
       {"ok": false, "error": {"code": "BAD_INPUT|RESOURCE_LIMIT|TIMEOUT|INTERNAL", "message": "...", "where"?: "...", "line"?: n, "hint"?: "...", "errors"?: [{"message", "where"?, "hint"?}…]}}
       （2.3.5：同一张表的列 type 声明、逐行行宽、逐格内容彼此独立的输入错误一次报全；首个照旧填 message/where/hint，不止一处时 errors 列出全部）

文件产出（TL-9a）：
  · 引擎每次调用给一个新建的空目录 workdir；执行体只往这里写。
  · 结果对象顶层的 files 列出每个文件：{path(相对 workdir), format, role, media_type, bytes, sha256}。
  · 同一输入两次运行，output 相同，文件逐字节相同（TL-12 ②）。
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import signal
import sys

DEFAULT_TIMEOUT_MS = 60_000
MAX_TIMEOUT_S = 3600
MAX_NAME_BYTES = 100
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 160 * 1024 * 1024
MAX_PICTURE_BYTES = 5 * 1024 * 1024
PICTURE_ROLE = "table.picture"
NAME_RE = re.compile(r"[^/\\.:*?\"<>|\s\x00-\x1f]{1,64}")

FORMATS = {
    # format: (扩展名, media_type, role)
    "json": (".table.json", "application/json", "table.model"),
    "view": (".view.json", "application/json", "table.view"),
    "md": (".md", "text/markdown; charset=utf-8", "table.text"),
    "xlsx": (".xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "table.excel"),
    "csv": (".csv", "text/csv; charset=utf-8", "table.csv"),
}
# 2.6.5（mengosv2 17 TL-4c 回执即模型所见）：诊断与解释不进 output，写进产出文件，供人查
DIAG_EXT, DIAG_ROLE = ".diagnostics.json", "table.diagnostics"      # build、export：原 output.warnings 全文
FILL_REPORT_NAME, FILL_REPORT_ROLE = "fill-report.json", "table.fill.report"       # fill：每一格的出处与空着的来源全表
CHECK_REPORT_NAME, CHECK_REPORT_ROLE = "check-report.json", "table.check.report"   # check：带全字段的逐条结果
BUILD_ALWAYS = ["json", "view", "md"]
BUILD_EXTRA = ["xlsx", "csv"]
EXPORT_FORMATS = ["xlsx", "csv", "md", "json"]


class _Timeout(Exception):
    pass


class ResourceLimit(Exception):
    pass


def _on_alarm(signum, frame):
    raise _Timeout


def _emit(obj) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _fail(code, message, where=None, line=None, hint=None, errors=None) -> dict:
    e = {"code": code, "message": message}
    if where is not None:
        e["where"] = where
    if line is not None:
        e["line"] = line
    if hint:
        e["hint"] = hint
    if errors:
        e["errors"] = errors          # 2.3.5：同一张表彼此独立的几处输入错误（首个照旧在上面），每条 {message, where?, hint?}
    return {"ok": False, "error": e}


# ---------------------------------------------------------------- 入参
def _allowed(payload, keys):
    from model import BadInput
    extra = set(payload) - set(keys)
    if extra:
        raise BadInput(f"不认识的字段：{', '.join(sorted(extra))}（可用：{', '.join(keys)}）", sorted(extra)[0])


def _table(payload, build=False):
    from model import BadInput, normalize
    if "table" not in payload:
        raise BadInput("缺少 table（表的内容）", "table")
    if isinstance(payload["table"], dict) and "filled" in payload["table"]:      # 2.11.15：引来的整本填表结果
        from filled import normalized
        return normalized(payload["table"], build)
    return normalize(payload["table"], build)


def slug(title: str) -> str:
    s = re.sub(r"[^\w\-]+", "-", title, flags=re.UNICODE).strip("-")[:40].strip("-")
    return s or "table"


def _name(payload, t):
    from model import BadInput
    n = payload.get("name")
    if n is None:
        return slug(t.title)
    if not isinstance(n, str) or not NAME_RE.fullmatch(n) or len(n.encode("utf-8")) > MAX_NAME_BYTES:
        raise BadInput(f"name 是文件名（不含扩展名）：1–64 个字符、不超过 {MAX_NAME_BYTES} 字节，不能有空白、点、斜杠和 :*?\"<>|", "name")
    return n


def _formats(payload, allowed, default):
    from model import BadInput
    fs = payload.get("formats", default)
    if isinstance(fs, str):
        fs = [fs]
    if not isinstance(fs, list) or any(not isinstance(f, str) for f in fs):
        raise BadInput("formats 必须是字符串数组", "formats")
    bad = [f for f in fs if f not in allowed]
    if bad:
        raise BadInput(f"不支持的格式 {bad[0]}（可用：{', '.join(allowed)}）", "formats")
    out = []
    for f in fs:
        if f not in out:
            out.append(f)
    return out


def _render(t, fmt, name):
    """→ [(文件名, 字节, media_type, format, role)]"""
    import render
    ext, media, role = FORMATS[fmt]
    if fmt == "json":
        return [(name + ext, render.dumps(t.to_json()), media, fmt, role)]
    if fmt == "view":
        return [(name + ext, render.dumps(render.to_view(t)), media, fmt, role)]
    if fmt == "md":
        return [(name + ext, render.to_markdown(t).encode("utf-8"), media, fmt, role)]
    if fmt == "xlsx":
        from xlsx_writer import to_xlsx
        return [(name + ext, to_xlsx(t), media, fmt, role)]
    if fmt == "csv":
        if len(t.sheets) == 1:
            return [(name + ext, render.to_csv(t.sheets[0], t.lang), media, fmt, role)]
        return [(f"{name}-{i + 1}{ext}", render.to_csv(sh, t.lang), media, fmt, role) for i, sh in enumerate(t.sheets)]
    raise AssertionError(fmt)


def _check_workdir(workdir):
    from model import BadInput
    if not workdir:
        raise BadInput("要产出文件时必须提供 workdir（引擎为每次调用新建的空目录）", "workdir")
    if not isinstance(workdir, str) or not os.path.isabs(workdir) or not os.path.isdir(workdir):
        raise BadInput("workdir 必须是已存在目录的绝对路径", "workdir")


def _write(t, formats, name, workdir, extra=()):
    """先全部生成、核对大小，再一次写出；中途出错不留半截文件。2.11.8：extra 也可以是函数，等表的各格式都生成了再叫它（写 Excel 时才知道的提醒要进诊断文件）。
    2.6.5：extra 是另外要写的文件 [(文件名, 字节, media_type, format, role)]（诊断文件、核对报告），排在表的各格式之后。"""
    _check_workdir(workdir)
    out, total, seen = [], 0, set()
    for fn, data, media, f, role in [x for fmt in formats for x in _render(t, fmt, name)] + list(extra() if callable(extra) else extra):
        if fn in seen:
            continue
        seen.add(fn)
        if len(data) > MAX_FILE_BYTES:
            raise ResourceLimit(f"{fn} 超过 {MAX_FILE_BYTES // 1024 // 1024} MB")
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise ResourceLimit(f"文件合计超过 {MAX_TOTAL_BYTES // 1024 // 1024} MB")
        out.append((fn, data, media, f, role))
    files = []
    for fn, data, media, f, role in out:
        with open(os.path.join(workdir, fn), "wb") as fh:
            fh.write(data)
        files.append({"path": fn, "format": f, "role": role, "media_type": media,
                      "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return files


def _warnings(t):
    keep = ("where", "code", "message", "line", "hint")
    return [{k: w[k] for k in keep if k in w} for w in t.warnings]


def _json_file(fn, obj, role):
    import render
    return (fn, render.dumps(obj), "application/json", "json", role)


def _diagnostics(name, warnings):
    """2.6.5：原 output.warnings 全文 → <名>.diagnostics.json（role table.diagnostics）；没有告警时不写。"""
    return [_json_file(name + DIAG_EXT, {"warnings": warnings}, DIAG_ROLE)] if warnings else []


def _stats(t):
    """2.6.5：output 的 stats 不再带告警条数（告警只在诊断文件里）。"""
    s = t.stats()
    s.pop("warnings", None)
    return s


def _sheets(t):
    from model import dec_str
    out = []
    for sh in t.sheets:
        s = {"name": sh.name, "rows": len(sh.rows), "columns": [c.title for c in sh.columns]}
        if sh.totals:
            s["totals"] = [{"column": next(c.title for c in sh.columns if c.key == k), "fn": fn,
                            "value": None if v is None else dec_str(v)} for k, fn, v in sh.totals]
        out.append(s)
    return out


def _not_in_csv(t, formats):
    """2.11.8：表带着 notice（2.11.9：或 banner）又要出 CSV 时，说明 CSV 里没有它。"""
    from model import BANNER_NOT_IN_CSV, NOTICE_NOT_IN_CSV
    if "csv" not in formats:
        return []
    return ([NOTICE_NOT_IN_CSV] if t.notice else []) + ([BANNER_NOT_IN_CSV] if any(sh.banner for sh in t.sheets) else [])


# ---------------------------------------------------------------- 三件工具
def _pictures(t, name, workdir):
    """把引擎放进 workdir/input 的图读进来，记下各自交出时的文件名；→ 要另写的文件。没带 file 的（从表模型读回的）只显示“图 N”。"""
    from model import BadInput
    out, total = [], 0
    for i, p in enumerate(t.pictures):
        f = p["file"]
        if f is None:
            continue
        where = f"table.pictures[{i}].file"
        path, sha, inline = f.get("path"), f.get("sha256"), f.get("inline")
        if isinstance(inline, bytes):        # JSON 入参里不会有字节串：只有 _object_pictures 给得出
            data = inline
        elif not isinstance(path, str) or not isinstance(sha, str):
            raise BadInput("这张图的文件没有交到工具手里：写成引用，由系统换成文件", where)
        else:
            _check_workdir(workdir)
            root = os.path.realpath(os.path.join(workdir, "input"))
            real = os.path.realpath(os.path.join(workdir, path))
            if not real.startswith(root + os.sep) or not os.path.isfile(real):
                raise BadInput("读不到这张图的文件", where)
            if os.path.getsize(real) > MAX_PICTURE_BYTES:
                raise ResourceLimit(f"一张图超过 {MAX_PICTURE_BYTES // 1024 // 1024} MB")
            with open(real, "rb") as fh:
                data = fh.read()
        if len(data) > MAX_PICTURE_BYTES:
            raise ResourceLimit(f"一张图超过 {MAX_PICTURE_BYTES // 1024 // 1024} MB")
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 24:
            raise BadInput("图只收 PNG", where)
        if inline is None and hashlib.sha256(data).hexdigest() != sha:
            raise BadInput("图的内容和登记的哈希不符", where)
        p["data"], p["path"], p["sha256"] = data, f"{name}.{p['id']}.png", hashlib.sha256(data).hexdigest()
        total += len(data)
        if total > MAX_TOTAL_BYTES // 2:
            raise ResourceLimit(f"图合计超过 {MAX_TOTAL_BYTES // 2 // 1024 // 1024} MB")
        out.append((p["path"], data, "image/png", "png", PICTURE_ROLE))
    return out


def table_build(payload, workdir=None):
    """数据 → 表：规范各列的类型与单位，算公式列和合计；交付表模型、产出台数据、Markdown，以及 Excel（缺省）。"""
    _allowed(payload, ["table", "name", "formats"])
    t = _table(payload, build=True)
    name = _name(payload, t)
    extra = _formats(payload, BUILD_EXTRA, ["xlsx"])
    pictures = _pictures(t, name, workdir)
    from model import unfilled, unfilled_warnings
    # 2.6.4（残差契约口径）：未填项里没有收、没有算出值的原因不进 unfilled，接在告警末尾（供人查）
    # 2.6.5（17 TL-4c）：告警不进 output，全文写进 <名>.diagnostics.json（files 里登记）
    diag = lambda: _diagnostics(name, _warnings(t) + unfilled_warnings(t)) + pictures      # noqa: E731
    out = {"title": t.title, "table_sha256": t.sha, "name": name, "sheets": _sheets(t), "stats": _stats(t),
           "files": _write(t, BUILD_ALWAYS + extra, name, workdir, diag),
           "unfilled": unfilled(t)}          # 2.4.0：未填项清单（output_schema 标 x-mengos-unfilled，17 TL-30e）
    # r18r（立法者 2026-11-23）：没有出处的格不进回执——这个记号只在页面和 Excel 里给人看，与循环无关
    if t.assumptions:
        out["assumptions"] = list(t.assumptions)
    # 2.12.0：图只记内容号（字节不进记录）。交付页另外导出时，引擎把记录里这种两键引用换成字节再交给 table.export
    kept = [{"id": p["id"], "data": {"object_ref": hashlib.sha256(p["data"]).hexdigest(), "media_type": "image/png"}} for p in t.pictures if p.get("data")]
    if kept:
        out["pictures"] = kept
    from model import blanks, input_whole, notices
    back = input_whole(payload)          # 17 TL-30n：照声明并进来的那种写法才交回整份入参，只给引擎用
    if back is not None:
        out["input_whole"], out["input_whole_from"] = back
    nt = notices(t) + _not_in_csv(t, extra)
    if nt:
        out["notices"] = nt               # 2.9.2：工具报的事实，不是未填项（只在有时写出）
    bl = blanks(t)
    if bl:
        out["blanks"] = bl                # 2.5.2：按规范留空的格（只在有时写出，其余回执逐字节不变）
    return out


def _from_object(obj):
    """导出工具与核对工具的通用入参 object（17 TL-9b）：交付物的规范对象，即 table.build 的产出记录；表的内容取自其 args.table。"""
    from model import SCHEMA, BadInput
    if not isinstance(obj, dict):
        raise BadInput("object 应当是要导出的表（JSON 对象）", "object")
    if obj.get("schema") == SCHEMA:
        return obj, None
    if obj.get("tool") not in (None, "table.build"):
        raise BadInput("object 不是表，导不出表格文件", "object")
    args = obj.get("args")
    if not isinstance(args, dict) or not isinstance(args.get("table"), dict):
        raise BadInput("object 里没有表的内容：只能导出由 table.build 做出的表", "object")
    return args["table"], args.get("name")


def _object_pictures(table, obj):
    """2.12.0：object 这一种写法里，入参记的图的位置在这一次调用里读不到，一律去掉；
    产出记录的 output.pictures 由引擎换成 {media_type, base64} 交来，按图号配回去。没交来的，格里照写“图 N”。"""
    got = {}
    for x in ((obj.get("output") or {}).get("pictures") or []) if isinstance(obj.get("output"), dict) else []:
        data = x.get("data") if isinstance(x, dict) else None
        if isinstance(data, dict) and isinstance(data.get("base64"), str):
            try:
                got[x.get("id")] = base64.b64decode(data["base64"], validate=True)
            except ValueError:
                from model import BadInput
                raise BadInput("图的内容读不出来", "object") from None

    def bare(pictures):
        return [{**{k: v for k, v in p.items() if k != "file"}, **({"file": {"inline": got[p.get("id")]}} if p.get("id") in got else {})}
                if isinstance(p, dict) else p for p in pictures]
    if isinstance(table.get("pictures"), list):
        table = {**table, "pictures": bare(table["pictures"])}
    filled = table.get("filled")
    if isinstance(filled, dict) and isinstance(filled.get("pictures"), list):
        table = {**table, "filled": {**filled, "pictures": bare(filled["pictures"])}}
    return table


def _resolve_object(payload):
    from model import BadInput
    if ("table" in payload) == ("object" in payload):
        raise BadInput("table 与 object 二选一：给表的内容，或给要处理的表", "table")
    if "object" in payload:
        table, name0 = _from_object(payload["object"])
        table = _object_pictures(table, payload["object"])
        payload = {k: v for k, v in payload.items() if k != "object"}
        payload["table"] = table
        if "name" not in payload and isinstance(name0, str):
            payload["name"] = name0
    return payload


def table_check(payload, workdir=None):
    """表 + 期望清单 → 每条 pass / fail / unknown 与总判定。
    2.6.5（17 TL-4c、TL-21a）：output 的 checks 条目只留要求、位置、结论与适用性；带全字段的逐条结果写进 workdir 的
    check-report.json（role table.check.report），在 files 里登记。没有 workdir（直调）时不写文件，files 为空数组。"""
    from checker import ExpectError, overall, run_checks, summary
    from model import BadInput
    _allowed(payload, ["table", "object", "expect"])
    payload = _resolve_object(payload)
    expect = payload.get("expect")
    if expect is not None and (not isinstance(expect, str) or len(expect) > 20000):
        raise BadInput("expect 是期望清单字符串（一行一条，最多 20000 个字符）", "expect")
    t = _table(payload)
    try:
        checks, assumptions = run_checks(t, expect)
    except ExpectError as e:
        raise BadInput("期望清单：" + e.message, "expect", e.hint, line=e.line) from None
    from model import write_places
    write_places(t, payload["table"], checks)
    v = overall(checks)
    from checker import contract_checks, failed_items, public_checks
    full = {"verdict": v, "covered": v != "unknown", "checks": public_checks(checks), "table_sha256": t.sha, "summary": summary(checks), "failed": failed_items(checks)}
    if assumptions:
        full["assumptions"] = assumptions
    # 2.11.1：空着而写明了原因的格，给引擎用（原因是谁写的由引擎看那一行的来处），不给模型看
    from checker import reasoned_cells
    from model import blank_reasoned
    blanks = blank_reasoned(t, reasoned_cells(checks))
    if blanks:
        full["blank_reasoned"] = blanks
    files = []
    if workdir:
        _check_workdir(workdir)
        fn, data, media, f, role = _json_file(CHECK_REPORT_NAME, full, CHECK_REPORT_ROLE)
        with open(os.path.join(workdir, fn), "wb") as fh:
            fh.write(data)
        files = [{"path": fn, "format": f, "role": role, "media_type": media, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}]
    return {**full, "checks": contract_checks(full["checks"]), "files": files}


def table_export(payload, workdir=None):
    """表的内容（或要导出的表）→ 指定格式的文件。"""
    from model import BadInput
    _allowed(payload, ["table", "object", "name", "formats", "format"])
    payload = _resolve_object(payload)
    if "format" in payload:
        if "formats" in payload:
            raise BadInput("format 与 formats 二选一", "format")
        f = payload["format"]
        payload = {k: v for k, v in payload.items() if k != "format"}
        payload["formats"] = [f] if isinstance(f, str) else f
    t = _table(payload)
    name = _name(payload, t)
    formats = _formats(payload, EXPORT_FORMATS, [])
    if not formats:
        raise BadInput("formats 不能为空", "formats")
    # 2.6.5（17 TL-4c）：告警不进 output，全文写进 <名>.diagnostics.json
    nt = _not_in_csv(t, formats)
    pictures = _pictures(t, name, workdir)
    return {"table_sha256": t.sha, "name": name, "files": _write(t, formats, name, workdir, lambda: _diagnostics(name, _warnings(t)) + pictures),
            **({"notices": nt} if nt else {})}


def _pairs(payload, key, value):
    """[{name, <value>}…] → {名字: [值…]}（同名的几项照次序都留着）。"""
    from model import BadInput
    raw, out = payload.get(key, []), {}
    if not isinstance(raw, list):
        raise BadInput(f"{key} 是数组，每项写 {{name, {value}}}", key)
    for i, x in enumerate(raw):
        if not isinstance(x, dict) or set(x) != {"name", value} or not isinstance(x["name"], str) or not x["name"]:
            raise BadInput(f"{key} 的每一项写 {{name, {value}}}", f"{key}[{i}]")
        out.setdefault(x["name"], []).append(x[value])
    return out


def table_fill(payload, workdir=None):
    """一份清单 + 几块材料 → 填好的各表行（2.10.0）。只出行，不出成品；每一格的出处全表写进 fill-report.json。"""
    from fill import GIVEN, fill, places_of, sources_of
    from model import BadInput
    _allowed(payload, ["plan", "package", "version", "sources", "without", "given"])
    for k in ("package", "version"):
        if not isinstance(payload.get(k), str) or not payload[k]:
            raise BadInput(f"缺少 {k}（清单出自哪个包、哪一版）", k)
    given = _pairs(payload, "given", "value")
    twice = [k for k, v in given.items() if len(v) > 1]
    if twice:
        raise BadInput(f"given 里“{twice[0]}”写了两次", "given")
    sources, without = sources_of(_pairs(payload, "sources", "block")), payload.get("without", [])
    if not isinstance(without, list) or not all(isinstance(x, str) and x for x in without):
        raise BadInput("without 是名字的数组", "without")
    both = [x for x in without if x in sources]
    if both:
        raise BadInput(f"“{both[0]}”既在 sources 里给了，又写在 without 里", "without")
    out, report = fill(payload.get("plan"), payload["package"], payload["version"], {**sources, **{x: [] for x in without}},
                       {k: v[0] for k, v in given.items()},
                       {**places_of(payload["sources"], "sources", "block"), **{GIVEN + n: at for n, at in places_of(payload.get("given"), "given", "value").items()}})
    from filled import book_of
    out["book"] = book_of(out, {**sources, **{x: [] for x in without}}, payload["plan"].get("closed", False))      # 2.11.15：整本，交 table.build 只引这一处
    out.pop("pictures", None)                                   # 图的清单只在整本里
    files = []
    if workdir:
        _check_workdir(workdir)
        fn, data, media, f, role = _json_file(FILL_REPORT_NAME, {"plan": out["plan"], **report}, FILL_REPORT_ROLE)
        with open(os.path.join(workdir, fn), "wb") as fh:
            fh.write(data)
        files = [{"path": fn, "format": f, "role": role, "media_type": media, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}]
    return {**out, "files": files}


TOOLS = {"table.fill": table_fill, "table.build": table_build, "table.check": table_check, "table.export": table_export}


def run(envelope, tool_from_argv=None, workdir_from_argv=None) -> dict:
    from model import BadInput
    if not isinstance(envelope, dict):
        return _fail("BAD_INPUT", "输入必须是 JSON 对象")
    if "tool" in envelope and "payload" in envelope:
        tool, payload = envelope["tool"], envelope["payload"]
        budget, workdir = envelope.get("budget") or {}, envelope.get("workdir")
    else:
        tool, payload, budget, workdir = tool_from_argv, envelope, {}, workdir_from_argv
    fn = TOOLS.get(tool) if isinstance(tool, str) else None
    if fn is None:
        return _fail("BAD_INPUT", f"未知工具 {tool!r}（可用：{', '.join(sorted(TOOLS))}）")
    if not isinstance(payload, dict):
        return _fail("BAD_INPUT", "payload 必须是 JSON 对象")
    if not isinstance(budget, dict):
        return _fail("BAD_INPUT", "budget 必须是 JSON 对象", "budget")
    timeout_ms = budget.get("timeout_ms", DEFAULT_TIMEOUT_MS)
    if isinstance(timeout_ms, bool) or not isinstance(timeout_ms, (int, float)):
        return _fail("BAD_INPUT", "budget.timeout_ms 必须是正数（毫秒）", "budget.timeout_ms")
    try:
        t = float(timeout_ms)
    except OverflowError:
        t = float("inf")
    if not math.isfinite(t) or t <= 0:
        return _fail("BAD_INPUT", "budget.timeout_ms 必须是有限的正数（毫秒）", "budget.timeout_ms")
    timeout_s = min(MAX_TIMEOUT_S, max(0.05, t / 1000 * 0.9))
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, timeout_s)
    try:
        return {"ok": True, "output": fn(payload, workdir)}
    except _Timeout:
        return _fail("TIMEOUT", f"超过 {timeout_ms} ms")
    except BadInput as e:
        return _fail("BAD_INPUT", str(e), e.where, getattr(e, "line", None), e.hint, getattr(e, "errors", None))
    except ResourceLimit as e:
        return _fail("RESOURCE_LIMIT", str(e))
    except RecursionError:
        return _fail("RESOURCE_LIMIT", "嵌套过深")
    except Exception as exc:  # noqa: BLE001 —— 基础设施层异常如实上报
        return _fail("INTERNAL", f"{type(exc).__name__}: {exc}")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def main() -> int:
    args = sys.argv[1:]
    workdir = None
    if "--workdir" in args:
        i = args.index("--workdir")
        workdir = os.path.abspath(args[i + 1]) if i + 1 < len(args) else None
        args = args[:i] + args[i + 2:]
    line = sys.stdin.readline()
    try:
        envelope = json.loads(line)
    except json.JSONDecodeError as exc:
        _emit(_fail("BAD_INPUT", f"输入不是合法 JSON：{exc.msg}（第 {exc.pos} 个字符）"))
        return 0
    _emit(run(envelope, args[0] if args else None, workdir))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
