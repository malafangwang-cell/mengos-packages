"""核对：内置核对 + 期望清单。每条 pass / fail / unknown，总判定取最差。

期望清单一行一条（# 开头为注释）。列名用列标题或 key，含空格时加引号（"…" 或 “…”）。
每条都可以加 sheet=表名（或表的 id），写在行首或行尾都行；也可以单独一行写 sheet=表名，管到下一个这样的行；都不写时核对第一张表。
  columns 列A 列B …                 这些列都在
  order 列A 列B …                   这些列按此顺序出现
  rows [min=N] [max=N]              行数（不含表头与合计）
  unique 列A [列B …]                这些列合起来每行不同（主键不重复）
  nonempty 列A [列B …] | *          这些列（* 为全部列）没有空格子
  range 列 [min=X] [max=Y]          数值都在范围内（百分比列写百分数）
  total 列 sum|avg|min|max|count=V [tol=T]   按数据算出的合计等于 V（误差不超过 T）
  sorted 列 [asc|desc]              按这一列排好序（空格子不计）

2.2.0（执行令 table 包 2.2.0 G11）：
  · unique 报出全部重复的行（每组重复的每一行、每个键格），不只报后一行；
  · 内置核对：有整行为空的行时判 pass，附一句提示（空行不算错）；
  · sheet=* 管整本工作簿：nonempty、range 逐表核；unique 把各表合起来查重（如图纸号不重号）；
  · 跨表两类，只读不写，表按 id 指定：
      match 列 sheet=目标表 key=键列[,键列] against=表[,表] [where=列:值]
          against 里符合 where 的每一行，在目标表里找同键的行比这一列；找不到或不等都报；
      sum_equal 列 sheet=目标表 from=表[,表] [by=键列[,键列]] [where=列:值]
          目标表这一列按键相加，等于来源表里符合 where 的行按键相加；不写 by 时比整列合计；
  · 每条问题写明 表、行、规则、现值、应值（problems）。核对不改表。
  · optional 列… [sheet=表|*]：这些列按规定可以整列为空（如分解单的“颜色1”），内置的“没有整列为空”不再报它们。
    （2.7.5 起整列为空只提醒、不算没过；optional 照旧，点名的列不提醒。）

2.7.6（工-13 引-8）：
  · sheets 列 sheet=名单表：名单表这一列里写的每个表名，工作簿里都有这张表（按表名或 id，NFKC 去首尾空白后逐字相同）；
      没过时 failed 写“缺表 A、B”。名单表没有数据行时这条不适用（na）。表名不写在核对项里，由名单表给。
  · sheet=* 可加 except=表[,表]：整本类核对项不核这几张表。

2.8.0（工-13，负责人 12-10 10:39：留空的格写明原因）：
  · result 列A [列B …] reason=理由列 [because=样子一,样子二] [sheet=表|*] [except=表,表]：
      每一格要么有值，要么这一行的理由列里有一句“<名>空：<理由>”。只核一列时名不限（2.8.2）；核几列时名要是列名或这一行的名（几列可合写“列A、列B空：……”）；
      写了 because= 时理由要合其中一种样子（“…”代表任意字）。只核有没有、合不合样子，不核说得对不对。
      没过时每格一句，见 RESULT_MISSING。
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from xlsxwriter.utility import xl_rowcol_to_cell

import formula as F
from model import NUMERIC, LocateFail, Table, aggregate, cell_label, dec_str, locate, quantize, row_name, squash
from render import display

MAX_LINES = 300
KINDS = ("columns", "order", "rows", "unique", "nonempty", "range", "total", "sorted", "match", "sum_equal", "optional", "sheets", "result")
PARAMS = ("min", "max", "sheet", "tol", "sum", "avg", "count", "key", "against", "from", "by", "where", "except", "reason", "because", "each")
MAX_PROBLEMS = 200
PLACEHOLDER = re.compile(r"待补|待定|待填|TODO|TBD|XXX|？？|\?\?|…{2,}|\.{6,}", re.IGNORECASE)
MAX_WHERE = 20
MAX_RESULT_CELLS = 400      # 2.8.4：result 没过时报给引擎的格数上限（没过的格与它的理由格）
# 工-09 进模型的话（负责人 2026-12-09 17:28 逐字批）
# 2.7.5：整列为空、占位字只提醒，不算没过（判-13 十一之二）。src 与 reason 的用字待负责人签
EMPTY_COL_SRC = "(内置) {name}：有没有整列为空的列"
EMPTY_COL_REASON = "有 {n} 列一个值都没有；只提醒，不算没过"
PLACEHOLDER_SRC = "(内置) {name}：有没有“待补”“TODO”之类占位"
PLACEHOLDER_REASON = "有 {n} 格写着“待补”之类；只提醒，不算没过"
NO_ROWS_SHEET_KEY = "_no_rows_sheet"   # 2.7.5：rows 写了下限、表一行都没有的那条（只给 failed_items 用；回执里不带）
NO_ROWS_FAILED = "{name} 没有行，只有列名"
NO_ROWS_USERS = "；{users} 从它取数，先把这张表的行写出来"
CAUSED_BY = "（由{names}没有行引起）"
ORDER_KEY = "_order"           # 工-09：failed 的次序（只给 failed_items 用；回执里的 checks 不带它，见 public_checks）


class ExpectError(Exception):
    def __init__(self, message, line, hint=None):
        super().__init__(message)
        self.message, self.line, self.hint = message, line, hint


def _tokens(s: str, line: int):
    """→ [(文字, 是否加了引号)]：加了引号的永远是列名，不当参数解析。"""
    out, i, n = [], 0, len(s)
    pairs = {'"': '"', "“": "”", "「": "」", "'": "'"}
    while i < n:
        if s[i].isspace():
            i += 1
            continue
        if s[i] in pairs:
            close = pairs[s[i]]
            j = s.find(close, i + 1)
            if j < 0:
                raise ExpectError(f"引号没有闭合：{s[i:i + 20]}", line)
            out.append((s[i + 1:j], True))
            i = j + 1
            continue
        j = i
        while j < n and not s[j].isspace():
            j += 1
        out.append((s[i:j], False))
        i = j
    return out


def _cell(sh, ri, j):
    return f"{sh.name}!{xl_rowcol_to_cell(ri + 1, j)}"


def _dec(s, line, what):
    try:
        d = Decimal(s.replace(",", ""))
    except InvalidOperation:
        raise ExpectError(f"{what} 应当是数：{s}", line) from None
    if not d.is_finite():
        raise ExpectError(f"{what} 应当是有限的数：{s}", line)
    return d


# 工-09（判-13 第二节第 3 条）：读数表里如实标成“没读出”的行不算占位。
#   读数表的列照 K-3 取数回执约定 4.1 恰为 name、how、state、where、value；state 是这一行的来历，三值 read、designated、todo（没读出）。
#   state 为 todo、where 与 value 都空的行，是读图回执说这一量没读出（K-3 S6；落点只收回执引用，K-3 4.2、6A.3），照实写着，不是留着待补。
#   别的表、别的列里写“待补”“TODO”的，没有回执作来由，照旧报占位。
READINGS_KEYS = ("name", "how", "state", "where", "value")
UNREAD_STATE = "todo"


def _honest_unread(sh, r, j, v):
    if sorted(c.key for c in sh.columns) != sorted(READINGS_KEYS) or sh.columns[j].key != "state" or v != UNREAD_STATE:
        return False
    k = {c.key: i for i, c in enumerate(sh.columns)}
    return r[k["value"]] is None      # 2.8.0（工-13）：drawq 1.9.0 起 todo 行的 where 写一句没读出的原因，照样算如实标的


def builtin(t: Table, optional=None):
    # 2.7.5（判-13 第十一节、十一之二）：工具不对表的内容提要求。表该不该有行、哪列必须有值、许不许写“待定”，
    #   由域包或这一单的核对项写。内置的只剩公式除以零（工具自己算不出）算没过；整列为空、占位字只提醒：条目照旧每表各一条、
    #   次序不变（金样按下标核），verdict 一律 pass，有的时候带 where 与一句 reason。没有行的表不再出内置项（建表回执的 no_rows 警告照旧告知）。
    optional = optional or {}
    out = []
    for sh in t.sheets:
        skip = optional.get("*", set()) | optional.get(sh.name, set()) | (optional.get(sh.id, set()) if sh.id else set())
        if sh.formula_errors:
            where = [_cell(sh, e["row"], [c.key for c in sh.columns].index(e["column"])) for e in sh.formula_errors]
            out.append({"line": 0, "src": f"(内置) {sh.name}：公式没有除以零", "kind": "formula", "verdict": "fail",
                        "where": where[:MAX_WHERE], "actual": len(where), "reason": f"{len(where)} 格除以零，留空"})
        empty = [c for j, c in enumerate(sh.columns) if sh.rows and all(r[j] is None for r in sh.rows)
                 and c.key not in skip and c.title not in skip and c.numbering is None]   # 编号列由工具编，可以整列为空
        out.append({"line": 0, "src": EMPTY_COL_SRC.format(name=sh.name), "kind": "empty_column", "verdict": "pass",
                    **({"where": [c.title for c in empty], "actual": len(empty), "reason": EMPTY_COL_REASON.format(n=len(empty))} if empty else {}),
                    **({"na": True} if not sh.rows else {})})
        hits = []
        for ri, r in enumerate(sh.rows):
            for j, (c, v) in enumerate(zip(sh.columns, r)):
                if isinstance(v, str) and PLACEHOLDER.search(v) and not _honest_unread(sh, r, j, v):
                    hits.append(_cell(sh, ri, j))
        out.append({"line": 0, "src": PLACEHOLDER_SRC.format(name=sh.name), "kind": "placeholder", "verdict": "pass",
                    **({"where": hits[:MAX_WHERE], "actual": len(hits), "reason": PLACEHOLDER_REASON.format(n=len(hits))} if hits else {}),
                    **({"na": True} if not sh.rows else {})})
        blank = [ri for ri, r in enumerate(sh.rows) if all(v is None for c, v in zip(sh.columns, r) if c.formula is None and c.numbering is None)]
        if blank:      # 2.2.0：空行不算错，只提示（T2-03）；只在有空行时出这一条，原有各条的次序不变
            out.append({"line": 0, "src": f"(内置) {sh.name}：有没有整行为空的行", "kind": "empty_row", "verdict": "pass",
                        "where": [f"{sh.name} 第 {ri + 1} 行" for ri in blank[:MAX_WHERE]], "actual": len(blank),
                        "reason": f"有 {len(blank)} 行整行为空（还没填）；空行不计入合计，不算错"})
    return out


def _parse(src: str, line: int):
    toks = _tokens(src, line)
    if not toks:
        return None
    # sheet= 写在行首也认（模型常这样写）：挪到核对项后面再解析
    lead = []
    while toks and not toks[0][1] and toks[0][0].startswith("sheet="):
        lead.append(toks.pop(0))
    if not toks:
        raise ExpectError("这一行只有 sheet=，缺核对项", line, "可用：" + "、".join(KINDS))  # 由 run_checks 先处理，这里兜底
    toks = toks[:1] + lead + toks[1:]
    kind, quoted = toks[0]
    if quoted or kind not in KINDS:
        raise ExpectError(f"不认识的核对项：{kind}", line, "可用：" + "、".join(KINDS))
    names, params, flags = [], {}, []
    for text, q in toks[1:]:
        if not q and "=" in text and text.split("=", 1)[0] in PARAMS:
            k, v = text.split("=", 1)
            if k in params:
                raise ExpectError(f"参数 {k} 写了两次", line)
            params[k] = v
        elif not q and kind == "sorted" and text in ("asc", "desc"):
            flags.append(text)
        elif not q and kind == "total" and "=" in text and text.split("=", 1)[0] in ("min", "max"):
            params[text.split("=", 1)[0]] = text.split("=", 1)[1]
        else:
            names.append(text)
    return kind, names, params, flags


def _sheet_of(t, params, line):
    if "sheet" not in params:
        return t.sheets[0], None
    want = params["sheet"]
    return _find_sheet(t, want)


def _find_sheet(t, want):
    for sh in t.sheets:
        if sh.name == want or sh.id == want:
            return sh, None
    return None, f"没有名为“{want}”的表"


def _norm_text(v):
    import unicodedata
    return unicodedata.normalize("NFKC", str(v)).strip()


def _where_filter(sh, spec, line):
    """where=列:值（文字按 NFKC 去首尾空白比）。"""
    if spec is None:
        return lambda r: True
    if ":" not in spec:
        raise ExpectError("where 写成 列:值，例如 where=产品角色:五金", line)
    name, want = spec.split(":", 1)
    c = sh.find(name)
    if c is None:
        return None
    j = sh.columns.index(c)
    return lambda r: r[j] is not None and _norm_text(display(c, r[j])) == _norm_text(want)


def _key_of(sh, cols, r):
    return tuple(None if r[sh.columns.index(c)] is None else _norm_text(display(c, r[sh.columns.index(c)])) for c in cols)


def _prob(sh, ri, rule, actual, expected, col=None):
    o = {"sheet": sh.name, "row": ri + 1, "rule": rule}
    if col is not None:
        o["cell"] = _cell(sh, ri, sh.columns.index(col))
    o["actual"] = actual
    if expected is not None:
        o["expected"] = expected
    return o


def _cols(sh, names):
    found, missing = [], []
    for n in names:
        c = sh.find(n)
        (found if c else missing).append(c or n)
    return found, missing


def _optional(t, expect):
    """先扫一遍期望清单里的 optional 行：哪些列可以整列为空。"""
    out = {}
    current = None
    for no, raw in enumerate((expect or "").splitlines(), start=1):
        src = raw.strip()
        if not src or src.startswith("#") or src.startswith("cell ") or src.startswith("text "):
            continue
        toks = _tokens(src, no)
        if toks and all(not q and x.startswith("sheet=") for x, q in toks):
            current = toks[0][0].split("=", 1)[1] if len(toks) == 1 else current
            continue
        p = _parse(src, no)
        if p is None or p[0] != "optional":
            continue
        kind, names, params, _ = p
        if not names:
            raise ExpectError("optional 后面要写列名", no)
        sheet = params.get("sheet", current)
        if sheet is None:
            sheet = t.sheets[0].id or t.sheets[0].name
        out.setdefault(sheet, set()).update(names)
        for sh in t.sheets:
            for n in names:
                c = sh.find(n)
                if c is not None and (sheet == "*" or sheet in (sh.name, sh.id)):
                    out.setdefault(sh.name, set()).add(c.key)
    return out


def run_checks(t: Table, expect):
    small = expect and len(expect.splitlines()) <= MAX_LINES
    checks = builtin(t, _optional(t, expect) if small else None)
    sheets_of = {}
    assumptions = []
    if expect:
        lines = expect.splitlines()
        if len(lines) > MAX_LINES:
            raise ExpectError(f"期望清单最多 {MAX_LINES} 行", len(lines))
        current = None          # 单独一行 sheet=表名：之后各行默认核对这张表，直到下一个这样的行
        for no, raw in enumerate(lines, start=1):
            src = raw.strip()
            if not src or src.startswith("#"):
                continue
            src, hint = split_hint(src)     # r20（补一 D3）：行尾“# 提示：……”是作者写的提示，不是核对项的一部分
            if src.startswith("cell ") or src.startswith("text "):
                c = _cell_check(t, no, src, hint)
                sheets_of[id(c)] = _cell_sheets(t, c, src)
                checks.append(c)
                continue
            toks = _tokens(src, no)
            if toks and all(not q and x.startswith("sheet=") for x, q in toks):
                if len(toks) > 1:
                    raise ExpectError("一行只能写一个 sheet=", no)
                current = toks[0][0].split("=", 1)[1]
                continue
            p = _parse(src, no)
            if p is None:
                continue
            if current is not None and "sheet" not in p[2]:
                p[2]["sheet"] = current
            if "each" in p[2] and (p[0] != "result" or p[2]["each"] not in ("row", "col")):
                raise ExpectError("each= 只和 result 一起用，写成 each=row 或 each=col", no, RESULT_USAGE)
            c = _one(t, no, src, *p)
            if _not_applicable(t, *p):
                c["na"] = True
            # 2.8.5（实验版）：result … each=row ⟹ 一行一条（各有各的过与不过），引擎照旧按条数进展；
            #   each=col ⟹ 每张表一列一条（一列里仍按几列一起核的口径：原因句要写格名）；表不在、列不在、没有数据行时照旧只出一条
            rows = c.pop(RESULT_EACH_KEY, None)
            for c in (rows if rows and not c.get("na") else [c]):
                if hint is not None:
                    c["hint"] = hint
                sheets_of[id(c)] = c.pop(RESULT_EACH_SHEET_KEY, None) or _param_sheets(t, p[2])
                checks.append(c)
    return arrange(t, checks, sheets_of), assumptions


# 2.6.2（结果分级 步 5，17 TL-21a 条目契约加可选 na）：被核的对象没有数据行 ⟹ 这条核对项这次不适用，条目标 na: true；
#   verdict 照常给（老引擎读到新回执行为不变），总判定不变。哪些写法标：按表核内容的五类（nonempty、unique、range、total、sorted）
#   指明的表没有数据行；跨表两类（match、sum_equal）目标表没有数据行，或来源表全都没有数据行；sheet=* 的：全部表都没有数据行，或核对范围里的表全都没有数据行（2.6.8 起按表判，见下）；
#   内置“没有整列为空”“没有占位”：那张表没有数据行。不标：columns、order、optional、rows（核表头、列序、可空列、行数），
#   按格的 cell / text，以及表不存在（那是不过）。
# 2.6.8（09 LP-16a、17 TL-21a 补句，立法者 2026-12-02「同意」）：整本类核对项（sheet=*）以每张表为对象逐张判适用——没有数据行的表，
#   这条对它不适用，不计入该条的结论（见 _whole_book）；核对范围里的表（有这几列的表）全都没有数据行时，整条标 na。
#   不因一张按要求只留表头的空表，使整条成为 unknown。
_NA_CONTENT = ("nonempty", "unique", "range", "total", "sorted", "sheets", "result")   # 2.7.6：sheets 的名单表没有数据行 ⟹ 不适用


def _not_applicable(t, kind, names, params, flags):
    if kind in ("match", "sum_equal"):
        tgt, _ = _find_sheet(t, params["sheet"]) if "sheet" in params else (None, None)
        if tgt is None:
            return False
        src_key = "against" if kind == "match" else "from"
        others = [_find_sheet(t, x.strip())[0] for x in params.get(src_key, "").split(",") if x.strip()]
        if not others or any(o is None for o in others):
            return False
        return not tgt.rows or all(not o.rows for o in others)
    if kind not in _NA_CONTENT:
        return False
    if not t.sheets:
        return False
    if params.get("sheet") == "*":
        if all(not sh.rows for sh in t.sheets):
            return True
        scope = _whole_book_scope(t, names, params)
        return bool(scope) and all(not sh.rows for sh, _ in scope)
    sh, _ = _sheet_of(t, params, 0)
    return sh is not None and not sh.rows


def _one(t, line, src, kind, names, params, flags):
    base = {"line": line, "src": src, "kind": kind}
    if kind == "optional":
        return {**base, "verdict": "pass", "reason": "这些列按规定可以整列为空：" + "、".join(names)}
    if "except" in params and params.get("sheet") != "*":
        raise ExpectError("except= 只和 sheet=* 一起用", line)
    if kind == "result":
        return _result(t, line, names, params, base)
    if params.get("sheet") == "*":
        return _whole_book(t, line, src, kind, names, params, flags, base)
    if kind in ("match", "sum_equal"):
        return _cross(t, line, src, kind, names, params, base)
    sh, err = _sheet_of(t, params, line)
    if sh is None:
        return {**base, "verdict": "fail", "reason": err, MISSING_SHEET_KEY: params["sheet"]}
    lang = t.lang
    if kind == "sheets":
        return _listed_sheets(t, line, sh, names, base)
    if kind == "rows":
        if names:
            raise ExpectError("rows 只写 min= / max=", line)
        if "min" not in params and "max" not in params:
            raise ExpectError("rows 至少写 min= 或 max=", line)
        n = len(sh.rows)
        lo = int(_dec(params["min"], line, "min")) if "min" in params else None
        hi = int(_dec(params["max"], line, "max")) if "max" in params else None
        ok = (lo is None or n >= lo) and (hi is None or n <= hi)
        return {**base, "verdict": "pass" if ok else "fail", "actual": n,
                "expected": {k: v for k, v in (("min", lo), ("max", hi)) if v is not None}}
    if kind == "nonempty" and names == ["*"]:
        cols, missing = list(sh.columns), []
    else:
        if not names:
            raise ExpectError(f"{kind} 后面要写列名", line)
        cols, missing = _cols(sh, names)
    if kind == "columns":
        return {**base, "verdict": "fail" if missing else "pass",
                **({"where": missing, "reason": "表里没有这些列"} if missing else {})}
    if missing:
        return {**base, "verdict": "fail", "where": missing, "reason": "表里没有这些列"}
    idx = [sh.columns.index(c) for c in cols]
    if kind == "order":
        ok = idx == sorted(idx)
        return {**base, "verdict": "pass" if ok else "fail",
                **({} if ok else {"actual": [sh.columns[j].title for j in sorted(idx)]})}
    if kind == "unique":
        return _unique(base, [(sh, ri, r) for ri, r in enumerate(sh.rows)], [(sh, idx)], lang)
    if kind == "nonempty":
        empty = [(ri, j) for ri, r in enumerate(sh.rows) for j in idx if r[j] is None]
        return {**base, "verdict": "fail" if empty else "pass",
                **({"where": [_cell(sh, ri, j) for ri, j in empty][:MAX_WHERE], "actual": len(empty),
                    "problems": [_prob(sh, ri, f"nonempty {sh.columns[j].title}", None, "不为空", sh.columns[j])
                                 for ri, j in empty][:MAX_PROBLEMS]} if empty else {})}
    if len(cols) != 1:
        raise ExpectError(f"{kind} 只核对一列", line)
    c, j = cols[0], idx[0]
    vals = [r[j] for r in sh.rows]
    if kind == "range":
        if c.type not in NUMERIC:
            return {**base, "verdict": "fail", "reason": f"“{c.title}”不是数值列"}
        if "min" not in params and "max" not in params:
            raise ExpectError("range 至少写 min= 或 max=", line)
        scale = Decimal(100) if c.type == "percent" else Decimal(1)
        lo = _dec(params["min"], line, "min") / scale if "min" in params else None
        hi = _dec(params["max"], line, "max") / scale if "max" in params else None
        bad = [_cell(sh, ri, j) for ri, v in enumerate(vals)
               if v is not None and ((lo is not None and v < lo) or (hi is not None and v > hi))]
        if not any(v is not None for v in vals):
            return {**base, "verdict": "unknown", "reason": "这一列没有数值"}
        return {**base, "verdict": "fail" if bad else "pass",
                **({"where": bad[:MAX_WHERE], "actual": len(bad), "reason": "这些格子超出范围"} if bad else {})}
    if kind == "total":
        fns = [k for k in ("sum", "avg", "min", "max", "count") if k in params]
        if len(fns) != 1:
            raise ExpectError("total 写一个 sum= / avg= / min= / max= / count=", line, "例如：total 金额 sum=5000")
        fn = fns[0]
        if fn != "count" and c.type not in NUMERIC:
            return {**base, "verdict": "fail", "reason": f"“{c.title}”不是数值列"}
        scale = Decimal(100) if c.type == "percent" and fn != "count" else Decimal(1)
        want = _dec(params[fn], line, fn) / scale
        tol = _dec(params.get("tol", "0"), line, "tol") / scale
        got = aggregate(vals, fn, c) if fn == "count" else _exact(vals, fn)
        if got is None:
            return {**base, "verdict": "unknown", "reason": "这一列没有数值"}
        ok = abs(got - want) <= tol
        show = (lambda d: dec_str(d * scale))
        return {**base, "verdict": "pass" if ok else "fail", "expected": show(want), "actual": show(got)}
    if kind == "sorted":
        desc = "desc" in flags
        seq = [(ri, v) for ri, v in enumerate(vals) if v is not None]
        bad = []
        for (ra, a), (rb, b) in zip(seq, seq[1:]):
            if (a > b and not desc) or (a < b and desc):
                bad.append(_cell(sh, rb, j))
        return {**base, "verdict": "fail" if bad else "pass",
                **({"where": bad[:MAX_WHERE], "reason": "这些格子破坏了顺序"} if bad else {})}
    raise AssertionError(kind)


# 2.8.0（工-13，负责人 12-10 10:39、10:40）：每一格要么有值，要么这一行的理由列里有一句“<列名>空：<理由>”。
#   理由的样子由核对项的 because= 给（几种用“,”隔开，“…”代表任意字），工具不内置哪种理由算数；只核有没有、合不合给的样子，不核说得对不对。
#   一句里可以几列合写：“图纸号、规格、材质空：……”。句与句用“；”“;”“。”或换行隔开。
# 没过时给模型的话（每格一句）。新句待架构组审、负责人逐字签
# 2.8.4（PK 赛工具问题，丙组取证 run-mxhro5bq-1）：原句只列理由的样子、不说要以“<列名>空：”开头，模型写了“任务没有给…”就以为够了，
#   原样重交 8 轮以上。新句说出整句的格式。新句待架构组审、负责人逐字签
RESULT_MISSING = "{row} 的 {col} 还没有结果：没有值，{reason}里也没有一句“{col}空：<理由>”{because}"
RESULT_BECAUSE = "，理由要写成{shown}的样子"
RESULT_ROWS_KEY = "_result_rows"   # 没过的格的句子（只给 failed_items 用；回执里不带）
RESULT_USAGE = "写成：result 列A 列B … reason=理由列 [because=理由一,理由二]"
RESULT_EACH_KEY = "_result_each"            # each=row：按行展开的各条（run_checks 取走）
RESULT_EACH_SHEET_KEY = "_result_each_sheet"
RESULT_EACH_SRC = "{src} {what}={name}"     # 展开后每条的要求：原要求 + 这一行（或这一列）
_SENT_SPLIT = re.compile(r"[；;。\n]+")


def _blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _because_res(spec):
    if spec is None:
        return None
    pats = [x.strip() for x in spec.split(",") if x.strip()]
    # 理由句按 NFKC 比（全角逗号等与半角同），样子的各段同样 NFKC 后再比；“…”在 NFKC 前先拆开
    return [(p, re.compile(".*".join(re.escape(_norm_text(x)) if x.strip() else "" for x in p.replace("……", "…").split("…"))))
            for p in pats]


def _reasoned(text, heads, because):
    """理由列 text 里有没有一句“<名>空：<理由>”、理由合 because。heads 为 None ⟹ 名不限；否则名要在 heads 里（几列合写时其中之一）。
    2.8.2（工-13，架构组 12-10 15:10）：只核一列时名不限——域包里“格名”可以是列名、行的项名，或照上游那一格写的上游的名。"""
    if _blank(text):
        return False
    want = None if heads is None else {_norm_text(h) for h in heads if h}
    for sent in _SENT_SPLIT.split(str(text)):
        sent = _norm_text(sent)
        if "空:" not in sent and "空：" not in sent:
            continue
        head, _, why = sent.replace("空:", "空：").partition("空：")
        if not head.strip():
            continue
        if want is not None and not want & {_norm_text(x) for x in re.split(r"[、,，]", head)}:
            continue
        why = why.strip()
        if not why:
            continue
        if because is None or any(r.fullmatch(why) for _, r in because):
            return True
    return False


def _result(t, line, names, params, base):
    """2.8.0：列A、列B…每一格要么有值，要么 reason= 列里有一句“<列名>空：<理由>”。"""
    if not names or "reason" not in params:
        raise ExpectError("result 的写法不对", line, RESULT_USAGE)
    rname = params["reason"]
    if any(squash(n) == squash(rname) for n in names):
        raise ExpectError("理由列不能也写在要核的列里", line, RESULT_USAGE)
    because = _because_res(params.get("because"))
    if params.get("because") is not None and not because:
        raise ExpectError("because= 后面要写理由的样子", line, RESULT_USAGE)
    allnames = [rname] + names
    if params.get("sheet") == "*":
        targets = _whole_book_scope(t, allnames, params)
        if not targets:
            return {**base, "verdict": "fail", "where": allnames, "reason": "没有哪张表有这些列"}
        if any(sh.rows for sh, _ in targets):
            targets = [(sh, cs) for sh, cs in targets if sh.rows]
    else:
        sh, err = _sheet_of(t, params, line)
        if sh is None:
            return {**base, "verdict": "fail", "reason": err, MISSING_SHEET_KEY: params["sheet"]}
        cs, missing = _cols(sh, allnames)
        if missing:
            return {**base, "verdict": "fail", "where": missing, "reason": "表里没有这些列"}
        targets = [(sh, cs)]
    shown = "或".join(f"“{p}”" for p, _ in because) if because else ""
    where, probs, texts, at = [], [], [], []
    each = params.get("each")
    groups = {}       # each=row / each=col：组 -> 这一组没过的格（次序同整条）
    for sh, cs in targets:
        rc, cols = cs[0], cs[1:]
        rj = sh.columns.index(rc)
        if each == "col":
            for c in cols:
                groups.setdefault((sh._index, "c", sh.columns.index(c)), (sh, f"{sh.name}/{c.title}", []))
        for ri, r in enumerate(sh.rows):
            if each == "row":
                groups.setdefault((sh._index, "r", ri), (sh, f"{sh.name}/{row_name(t, sh, ri)}", []))
            for c in cols:
                j = sh.columns.index(c)
                heads = None if len(cols) == 1 else (c.title, row_name(t, sh, ri))
                if not _blank(r[j]) or _reasoned(r[rj], heads, because):
                    continue
                where.append(_cell(sh, ri, j))
                for k in ((sh._index, ri, j), (sh._index, ri, rj)):
                    if k not in at:
                        at.append(k)
                probs.append(_prob(sh, ri, base["src"], None, "有值或有理由", c))
                texts.append(RESULT_MISSING.format(row=f"{sh.name}/{row_name(t, sh, ri)}", col=c.title, reason=rc.title,
                                                   because=RESULT_BECAUSE.format(shown=shown) if shown else ""))
                g = groups.get((sh._index, "r", ri) if each == "row" else (sh._index, "c", j))
                if g is not None:
                    g[2].append((where[-1], probs[-1], texts[-1], [(sh._index, ri, j), (sh._index, ri, rj)]))
    out_each = None
    if groups:
        out_each = []
        for sh, label, items in groups.values():
            b1 = {**base, "src": RESULT_EACH_SRC.format(src=base["src"], what="行" if each == "row" else "列", name=label), RESULT_EACH_SHEET_KEY: [sh]}
            if not items:
                out_each.append({**b1, "verdict": "pass"})
                continue
            ks = []
            for it in items:
                for k in it[3]:
                    if k not in ks:
                        ks.append(k)
            out_each.append({**b1, "verdict": "fail", "where": [it[0] for it in items][:MAX_WHERE], "actual": len(items),
                             "reason": f"{len(items)} 格既没有值也没有理由", "problems": [it[1] for it in items][:MAX_PROBLEMS],
                             RESULT_ROWS_KEY: [it[2] for it in items],
                             "cells": {"reads": [_pos(t, t.book[k[0]], k[1], k[2]) for k in ks[:MAX_RESULT_CELLS]]}})
    extra = {RESULT_EACH_KEY: out_each} if out_each else {}
    if not texts:
        return {**base, **extra, "verdict": "pass"}
    return {**base, **extra, "verdict": "fail", "where": where[:MAX_WHERE], "actual": len(texts),
            "reason": f"{len(texts)} 格既没有值也没有理由", "problems": probs[:MAX_PROBLEMS], RESULT_ROWS_KEY: texts,
            # 2.8.4（PK 赛工具问题二）：没过的格与它那一行的理由格的位置，给引擎判“牵涉到的写入”用（同 cell、text 核对的 cells；不进模型的话）。
            #   原先 result 不带 cells，引擎找不到是哪一处写入碍了它，只能整版不收
            "cells": {"reads": [_pos(t, t.book[k[0]], k[1], k[2]) for k in at[:MAX_RESULT_CELLS]]}}


def _listed_sheets(t, line, sh, names, base):
    """2.7.6（工-13 引-8）：sheets 列 sheet=名单表——名单表这一列里写的每个表名，工作簿里都有这张表。"""
    if len(names) != 1:
        raise ExpectError("sheets 写名单表里写表名的那一列：sheets 列 sheet=名单表", line)
    c = sh.find(names[0])
    if c is None:
        return {**base, "verdict": "fail", "where": names, "reason": "表里没有这些列"}
    j = sh.columns.index(c)
    have = {_norm_text(x.name) for x in t.sheets} | {_norm_text(x.id) for x in t.sheets if x.id}
    listed = []
    for r in sh.rows:
        if r[j] is None:
            continue
        n = _norm_text(display(c, r[j], t.lang))
        if n and n not in listed:
            listed.append(n)
    missing = [n for n in listed if n not in have]
    if not missing:
        return {**base, "verdict": "pass", "actual": len(listed)}
    return {**base, "verdict": "fail", "where": missing, "actual": len(missing), "reason": "缺这些表",
            LISTED_MISSING_KEY: missing}


def _unique(base, rows, idx_of, lang, skip_empty=False):
    """rows：[(表, 行号, 行)]；idx_of：[(表, 键列序号)]。报出每组重复的每一行、每个键格（2.2.0 G11）。"""
    idx = {id(sh): ix for sh, ix in idx_of}
    groups, order = {}, []
    for sh, ri, r in rows:
        k = tuple(_norm_text(display(sh.columns[j], r[j], lang)) for j in idx[id(sh)])
        if skip_empty and all(x == "" for x in k):
            continue                 # 整本查重时，键全空的行不算重复（如还没编图纸号的标准件）
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append((sh, ri))
    dups = [groups[k] for k in order if len(groups[k]) > 1]
    if not dups:
        return {**base, "verdict": "pass"}
    where, probs = [], []
    for g in dups:
        names = "、".join(f"{s.name} 第 {ri + 1} 行" for s, ri in g)
        for s, ri in g:
            where += [_cell(s, ri, j) for j in idx[id(s)]]
            probs.append(_prob(s, ri, base["src"], f"与{names}重复", "不重复"))
    return {**base, "verdict": "fail", "where": where[:MAX_WHERE], "actual": sum(len(g) for g in dups),
            "reason": f"{len(dups)} 组重复，共 {sum(len(g) for g in dups)} 行", "problems": probs[:MAX_PROBLEMS]}


def _excepted(t, params):
    """2.7.6（工-13 引-8）：except=表[,表] 点名的表（按表名或 id）。"""
    want = {_norm_text(x) for x in (params or {}).get("except", "").split(",") if x.strip()}
    return {id(sh) for sh in t.sheets if _norm_text(sh.name) in want or (sh.id and _norm_text(sh.id) in want)}


def _whole_book_scope(t, names, params=None):
    """sheet=* 的核对范围：有这几列的表（[(表, 列)]）；except= 点名的表不在范围里。"""
    skip = _excepted(t, params)
    targets = [(sh, [sh.find(n) for n in names]) for sh in t.sheets if id(sh) not in skip]
    return [(sh, cs) for sh, cs in targets if all(c is not None for c in cs)]


def _whole_book(t, line, src, kind, names, params, flags, base):
    """sheet=* ：nonempty、range 逐表核（有这几列的表）；unique 把各表合起来查重。"""
    if kind not in ("nonempty", "range", "unique"):
        raise ExpectError(f"sheet=* 只用于 nonempty、range、unique", line)
    if not names:
        raise ExpectError(f"{kind} 后面要写列名", line)
    targets = _whole_book_scope(t, names, params)
    if not targets:
        return {**base, "verdict": "fail", "where": names, "reason": "没有哪张表有这些列"}
    # 2.6.8（LP-16a 按表判）：没有数据行的表对这条不适用，不计入结论；全都没有数据行时照旧逐表核，由 _not_applicable 标 na
    if any(sh.rows for sh, _ in targets):
        targets = [(sh, cs) for sh, cs in targets if sh.rows]
    if kind == "unique":
        rows = [(sh, ri, r) for sh, _ in targets for ri, r in enumerate(sh.rows)]
        return _unique(base, rows, [(sh, [sh.columns.index(c) for c in cs]) for sh, cs in targets], t.lang, skip_empty=True)
    results = []
    for sh, cs in targets:
        p = {k: v for k, v in params.items() if k != "except"}
        p["sheet"] = sh.id or sh.name
        results.append(_one(t, line, src, kind, [c.key for c in cs], p, flags))
    verdict = "fail" if any(r["verdict"] == "fail" for r in results) else "unknown" if any(r["verdict"] == "unknown" for r in results) else "pass"
    out = {**base, "verdict": verdict, "actual": {r_sh.name: r["verdict"] for (r_sh, _), r in zip(targets, results)}}
    where = [w for r in results for w in r.get("where", [])]
    probs = [p for r in results for p in r.get("problems", [])]
    if where:
        out["where"] = where[:MAX_WHERE]
    if probs:
        out["problems"] = probs[:MAX_PROBLEMS]
    return out


def _cross(t, line, src, kind, names, params, base):
    """跨表两类（G11）：match 按键比一列；sum_equal 比按键之和。表按 id（或表名）指定。"""
    if len(names) != 1:
        raise ExpectError(f"{kind} 核对一列：{kind} 列 sheet=目标表 …", line)
    if "sheet" not in params:
        raise ExpectError(f"{kind} 要写 sheet=目标表", line)
    tgt, err = _find_sheet(t, params["sheet"])
    if tgt is None:
        return {**base, "verdict": "fail", "reason": err, MISSING_SHEET_KEY: params["sheet"]}
    src_key = "against" if kind == "match" else "from"
    if src_key not in params:
        raise ExpectError(f"{kind} 要写 {src_key}=表[,表]", line)
    others = []
    for x in params[src_key].split(","):
        o, err = _find_sheet(t, x.strip())
        if o is None:
            return {**base, "verdict": "fail", "reason": err, MISSING_SHEET_KEY: x.strip()}
        others.append(o)
    col_name = names[0]
    tc = tgt.find(col_name)
    if tc is None:
        return {**base, "verdict": "fail", "where": [col_name], "reason": f"“{tgt.name}”里没有这一列"}
    keys = [x.strip() for x in params.get("key" if kind == "match" else "by", "").split(",") if x.strip()]
    if kind == "match" and not keys:
        raise ExpectError("match 要写 key=键列", line)
    probs = []
    tkeys = [tgt.find(k) for k in keys]
    if any(c is None for c in tkeys):
        return {**base, "verdict": "fail", "where": keys, "reason": f"“{tgt.name}”里没有这些键列"}
    tj = tgt.columns.index(tc)
    show = lambda c, v: None if v is None else display(c, v)
    if kind == "match":
        index = {}
        for ri, r in enumerate(tgt.rows):
            index.setdefault(_key_of(tgt, tkeys, r), []).append(ri)
        for o in others:
            oc, okeys = o.find(col_name), [o.find(k) for k in keys]
            flt = _where_filter(o, params.get("where"), line)
            if oc is None or any(c is None for c in okeys) or flt is None:
                return {**base, "verdict": "fail", "reason": f"“{o.name}”里没有“{col_name}”、键列或 where 的列"}
            oj = o.columns.index(oc)
            for ri, r in enumerate(o.rows):
                if not flt(r):
                    continue
                k = _key_of(o, okeys, r)
                hits = index.get(k, [])
                label = "、".join(x or "" for x in k)
                if not hits:
                    probs.append(_prob(tgt, -1, base["src"], f"“{tgt.name}”里没有“{label}”", f"{show(oc, r[oj])}（{o.name} 第 {ri + 1} 行）"))
                    probs[-1].pop("row")
                    continue
                for h in hits:
                    if tgt.rows[h][tj] != r[oj]:
                        probs.append(_prob(tgt, h, base["src"], show(tc, tgt.rows[h][tj]), f"{show(oc, r[oj])}（{o.name} 第 {ri + 1} 行）", tc))
    else:
        bkeys = tkeys

        def sums(sh, col, ks, flt):
            out = {}
            j = sh.columns.index(col)
            for ri, r in enumerate(sh.rows):
                if flt is not None and not flt(r):
                    continue
                k = _key_of(sh, ks, r)
                v = r[j]
                acc = out.setdefault(k, [Decimal(0), []])
                if isinstance(v, Decimal):
                    acc[0] += v
                acc[1].append(ri)
            return out
        if tc.type not in NUMERIC:
            return {**base, "verdict": "fail", "reason": f"“{tc.title}”不是数值列"}
        got = sums(tgt, tc, bkeys, None)
        want = {}
        for o in others:
            oc, oks = o.find(col_name), [o.find(k) for k in keys]
            flt = _where_filter(o, params.get("where"), line)
            if oc is None or any(c is None for c in oks) or flt is None:
                return {**base, "verdict": "fail", "reason": f"“{o.name}”里没有“{col_name}”、键列或 where 的列"}
            for k, (v, _) in sums(o, oc, oks, flt).items():
                want[k] = want.get(k, Decimal(0)) + v
        for k in list(dict.fromkeys(list(got) + list(want))):
            a = got.get(k, [Decimal(0), []])
            w = want.get(k, Decimal(0))
            if a[0] != w:
                label = "、".join(x or "" for x in k) or "整列合计"
                p = _prob(tgt, a[1][0] if a[1] else -1, base["src"], f"{label}：{dec_str(a[0])}", f"{dec_str(w)}（{'、'.join(o.name for o in others)}之和）",
                          tc if a[1] else None)
                if not a[1]:
                    p.pop("row")
                probs.append(p)
    return {**base, "verdict": "fail" if probs else "pass",
            **({"actual": len(probs), "where": [p.get("cell", p["sheet"]) for p in probs][:MAX_WHERE],
                "problems": probs[:MAX_PROBLEMS], "reason": f"{len(probs)} 处对不上"} if probs else {})}


# 2.6.5 S1（mengosv2 工程设计-table265与na闸 2026-12-01 §1.4、§3.3；立法者 2026-12-01「确认开工」；改句只改这几个常量）：summary 只计数。
#   各段只在有数时写，用 SUMMARY_SEP 连；n、k 都为 0 时第一段写 SUMMARY_ALL_MET。
SUMMARY_UNMET = "{n} 条核对项未满足，共 {m} 处"
SUMMARY_UNKNOWN = "{k} 条核对项核不了"
SUMMARY_NA = "{j} 条这次不适用"
SUMMARY_ALL_MET = "适用的核对项都已满足"
SUMMARY_SEP = "；"


def _unmet(c):
    """这条核对项算不算“未满足”——与 failed_items 同一口径：结论为不过，整类的不带 na。"""
    if c["verdict"] != "fail":
        return False
    return not c.get("na")      # 2.7.8（引-20）：cell、text 也可能带 na（缺数核不了），不算未满足


def _unmet_count(c):
    """这条未满足的处数，与 failed 的 F2 同一口径：带 where 的取 max(where 项数, 整数 actual)，其余 1 处。"""
    where = c.get("where")
    if c.get("kind") in ("cell", "text") or c.get(MISSING_SHEET_KEY) is not None or c.get("kind") == "rows" \
            or not isinstance(where, list) or not where:
        return 1
    act = c.get("actual")
    return max(len(where), act if isinstance(act, int) and not isinstance(act, bool) else 0)


def summary(checks):
    """回执的一句话（2.6.5 S1）：未满足几条、共几处；核不了几条；这次不适用几条——各段只在有数时写；
    没有未满足、也没有核不了的，第一段写“适用的核对项都已满足”。不说原因。"""
    bad = [c for c in checks if _unmet(c)]
    k = sum(1 for c in checks if c["verdict"] == "unknown" and not c.get("na"))
    j = sum(1 for c in checks if c.get("na"))
    parts = []
    if bad:
        parts.append(SUMMARY_UNMET.format(n=len(bad), m=sum(_unmet_count(c) for c in bad)))
    if k:
        parts.append(SUMMARY_UNKNOWN.format(k=k))
    if not bad and not k:
        parts.append(SUMMARY_ALL_MET)
    if j:
        parts.append(SUMMARY_NA.format(j=j))
    return SUMMARY_SEP.join(parts)


def _exact(vals, fn):
    nums = [v for v in vals if isinstance(v, Decimal)]
    if not nums:
        return None
    if fn == "sum":
        return sum(nums, Decimal(0))
    if fn == "avg":
        return sum(nums, Decimal(0)) / len(nums)
    return min(nums) if fn == "min" else max(nums)


def overall(checks):
    vs = [c["verdict"] for c in checks]
    return "fail" if "fail" in vs else "unknown" if "unknown" in vs else "pass"


# ═══ r17n（架构线 2026-11-23，；稿 docs/arch-package-checks 7319614c 的“甲”）：两类按格核对的核对项 ═══
#   cell <表/行/列> = <算式> [tol=<误差>]      一格的值等于由别的格算出的值
#   text <表/行/列> = "<模板>"                  一格的文字里含有模板；模板里的 {表/行/列} 代入那一格的值
# 格写成 表/行/列：表写表的 id 或表名（表名写前几个字也认）；行写行的 $id，或这一行前三列里某一格的文字（只有一行含这段文字时也认）；
#   列写列的 key 或标题。与稿不同的两处（按 r17 读数定）：行不只认 $id（各次真跑里行 id 各不相同，项名是规范定死的）；
#   text 判“含有”而不是逐字相等（规格串前半段的截面、厚度各有写法，要核的是其中那个数）。
_CELL_ADDR = re.compile(r"[^\s=+\-*/(),{}\"]+/[^\s=+\-*/(),{}\"]+/[^\s=+\-*(),{}\"]+")


def _squash_text(v):
    return squash(v)


def _locate_msg(lf, parts):
    """locate 找不到时的说明（进模型的话，沿用 r17n–r18f 的写法；r19 加逐字同名一句）。"""
    if lf.kind == "form":
        return f"“{lf.addr}”不是 表/行/列 的写法"
    if lf.kind == "sheet":
        return f"没有“{parts[0]}”这张表"
    if lf.kind == "col":
        return f"表 {parts[0]} 没有“{parts[2]}”这一列"
    if lf.kind == "dup":
        return f"表 {parts[0]} 里{'名为' if lf.exact else '含'}“{parts[1]}”的行有 {lf.n} 行"
    return f"表 {parts[0]} 里没有名为“{parts[1]}”的行：新增一行、名字写“{parts[1]}”，已有这一项而名字不同的把名字改成它（行的名字写在这一行的前三列里）"


def _locate(t, addr):
    """表/行/列 → (值, None, 位置) 或 (None, 说明, 位置或 None)。r19：认法是 model.locate（与格公式同一段代码，A1）；
    说到表里的格一律用 cell_label 的“表名/行名/列名”（A6）。"""
    parts = addr.split("/")
    try:
        sh, ri, j = locate(t, addr)
    except LocateFail as lf:
        return None, _locate_msg(lf, parts), None
    v = sh.rows[ri][j] if j < len(sh.rows[ri]) else None
    if v is None or (isinstance(v, str) and v.strip() == ""):
        return None, f"{cell_label(t, sh, ri, j)} 还是空的", (sh, ri, j)
    return v, None, (sh, ri, j)


def _num_text_c(v):
    d = v if isinstance(v, Decimal) else Decimal(str(v))
    s = format(d.normalize(), "f")
    return s


def _pos(t, sh, ri, j):
    """一格的位置（给引擎做 C3 的写入归属用，不进模型的话）：入参里的表序号、行序号、行 $id、列 key，以及说法。"""
    src = sh.src[ri] if sh.src is not None and ri < len(sh.src) else ri
    rid = sh.row_ids[ri] if ri < len(sh.row_ids) else None
    c = sh.columns[j]
    return {"sheet": sh._index, "sheet_id": sh.id, "row": src, "rid": rid, "col": c.key, "title": c.title, "label": cell_label(t, sh, ri, j)}


def _expr_closure(t, sh, ri, j, acc, seen=None):
    """一格若是格公式：它一路读到的格（不含它自己）；读到的格又是格公式的，接着往下追。"""
    seen = set() if seen is None else seen
    if (sh._index, ri, j) in seen:
        return
    seen.add((sh._index, ri, j))
    node = sh.expr_nodes.get((ri, j))
    if node is None:
        return
    for l in F.cell_refs(node):
        acc.add((l[1], l[2], l[3]))
        _expr_closure(t, t.book[l[1]], l[2], l[3], acc, seen)
    for key in F.row_refs(node):
        jj = next(i for i, c in enumerate(sh.columns) if c.key == key)
        acc.add((sh._index, ri, jj))
        _expr_closure(t, sh, ri, jj, acc, seen)


def _eval_expr(t, expr, reads=None, nodes=None, empty=None):
    """算式里的格换成值，再按四则与函数求值。返回 (Decimal, None) 或 (None, 说明)。
    r19（功能清单 A1）：与格公式同一个解析器与求值器（formula.py），格按 model.locate 找；函数表同格公式（含 sqrt）。
    reads 给一个集合时收进算式读到的格 {(表序号, 行序号, 列序号)}。"""
    def resolve(name):
        raise F.FormulaError(f"“{name}”不是 表/行/列 的写法")

    def resolve_path(addr):
        try:
            sh, ri, j = locate(t, addr)
        except LocateFail as lf:
            raise F.RefError(lf.kind, addr, lf) from None
        return ("cell", sh._index, ri, j)

    class Ext:
        def cell(self, loc):
            return t.book[loc[1]].rows[loc[2]][loc[3]]

        def pcell(self, loc, addr):
            v = t.book[loc[1]].rows[loc[2]][loc[3]]
            if v is None or (isinstance(v, str) and not v.strip()):
                raise F.RefError("empty", addr, None, loc)
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v).replace(",", "").strip())
            except InvalidOperation:
                raise F.RefError("notnum", addr, v, loc) from None
    try:
        node = F.parse(expr, resolve, None, None, resolve_path)
        F.kind_of(node, {})
    except F.RefError as err:
        return None, _locate_msg(err.detail, err.addr.split("/"))
    except (F.FormulaError, KeyError):
        return None, "算式写法认不出"
    if reads is not None:
        for l in F.cell_refs(node):
            reads.add((l[1], l[2], l[3]))
    if nodes is not None:
        nodes.append(node)
    try:
        v = F.evaluate(node, {}, None, 0, Ext())
    except F.DivZero:
        return None, "算式里除数为零"
    except F.RefError as err:
        if err.kind == "empty":
            if empty is not None:
                empty.append(err.loc)      # 2.7.8（引-20）：缺数，调用方按“这次不适用”处理
            o = t.book[err.loc[1]]
            return None, f"{cell_label(t, o, err.loc[2], err.loc[3])} 还是空的"
        return None, f"“{err.addr}”这一格不是数（现为“{err.detail}”）"
    except (F.FormulaError, ArithmeticError, TypeError):
        return None, "算式写法认不出"
    if not isinstance(v, Decimal):
        return None, "算式写法认不出"
    return quantize(v, None), None


# r20（功能清单补一 D3）：核对项行尾可带一句作者写的提示，写成“# 提示：……”（# 前至少一个空格；“10#角钢”这类文字里的 # 不算）。
# 提示是规范包的内容，表格工具不解释：核对项未过时原样接在那句话的末尾，通过时不出现。
HINT_RE = re.compile(r"\s+#\s*提示[:：]\s*(.+?)\s*$")
HINT_JOIN = "。提示："
# 2.6.4：下面三句（及按格两类的“现为…应等于…改成它”）只留在 checks 条目的 message 里（审核记录），不再进 failed。
SELF_CHECK_FAIL = "{me} 现为 {val}，核对项‘{src}’不过；这一格是算出来的，不要直接改它，重新读它用到的读出量：{inputs}"          # 进模型的话：<原话>。提示：<作者的提示>
# r21（立法者 2026-11-24 批，逐字）：自检类核对项（算式里含被核的那一格）未过、被核的格是读出的（不是格公式）——不叫它改这一格，
#   叫它把这一格和算式里一起被核的格重新读一遍；话尾照旧接“。提示：<作者的提示>”。一起被核的格按算式里出现的次序，不含它自己。
SELF_CHECK_READ_FAIL = "{me} 现为 {val}，核对项‘{src}’不过；重新读这一格和它一起被核的格：{peers}"
SELF_CHECK_READ_FAIL_ALONE = "{me} 现为 {val}，核对项‘{src}’不过；重新读这一格"     # 算式里没有别的格时（如 floor(这一格)）


def split_hint(src):
    """核对项一行 → (去掉提示的核对项原文, 提示或 None)。"""
    m = HINT_RE.search(src)
    if m is None:
        return src, None
    return src[:m.start()].rstrip(), m.group(1)


def _canon(node):
    """格公式的语法树去掉“怎么指的格”（表名/行名/列名、@行id.列 都换成格的位置），用来判断两个算式是不是同一个式子。"""
    if isinstance(node, tuple):
        if node and node[0] in ("pref", "cref") and isinstance(node[1], tuple):
            return ("loc",) + tuple(node[1][1:])
        return tuple(_canon(x) for x in node)
    if isinstance(node, list):
        return tuple(_canon(x) for x in node)
    return node


def _inputs(t, at):
    """被核的格若是格公式：沿格公式一路追到底，读出量（不是格公式的格）{(表序号, 行序号, 列序号)}，按位置排好。"""
    acc = set()
    _expr_closure(t, at[0], at[1], at[2], acc)
    return [k for k in sorted(acc) if (k[1], k[2]) not in t.book[k[0]].expr_nodes]


def _with_hint(c, hint):
    if hint is None:
        return c
    c = {**c, "hint": hint}
    if c.get("verdict") == "fail" and c.get("message"):
        c["message"] = c["message"] + HINT_JOIN + hint
    return c


def _mentions(expr, addr):
    """算式（或文字模板）里是不是写着 addr 这个 表/行/列（比较时去掉空白、NFKC）。只在被核的格找不到、没法按位置比时用。"""
    a = _squash_text(addr)
    return bool(a) and any(_squash_text(m) == a for m in re.findall(r"[^\s()+\-*,{}=<>]+/[^\s()+\-*,{}=<>]+/[^\s()+\-*,{}=<>]+", expr))


def _self_read_text(t, me, val, src, peers):
    if not peers:
        return SELF_CHECK_READ_FAIL_ALONE.format(me=me, val=val, src=src)
    names = "、".join(cell_label(t, t.book[k[0]], k[1], k[2]) for k in peers)
    return SELF_CHECK_READ_FAIL.format(me=me, val=val, src=src, peers=names)


def _self_read_msg(t, at, me, val, src, node):
    """r21：自检类核对项、读出格未过时的话。一起被核的格 = 核对项算式里直接写到的格，按出现次序、去重、不含被核的格自己。"""
    me_loc = (at[0]._index, at[1], at[2])
    peers = []
    for l in F.cell_refs(node):
        k = (l[1], l[2], l[3])
        if k != me_loc and k not in peers:
            peers.append(k)
    return _self_read_text(t, me, val, src, peers)


def _cell_check(t, line, src, hint=None):
    return _with_hint(_cell_check0(t, line, src), hint)


def _cell_check0(t, line, src):
    kind = src[:4]
    base = {"line": line, "src": src, "kind": kind}
    body = src[5:].strip()
    if "=" not in body:
        raise ExpectError(f"{kind} 核对项写成 {kind} 表/行/列 = …", line)
    left, right = (x.strip() for x in body.split("=", 1))
    cur, why, at = _locate(t, left)
    reads = set()
    # r19：被核的那一格与读到的格（位置），给引擎判 C3“牵涉到的写入”与导出时“核到”用；不进模型的话（failed 只取 message）
    def cells():
        out = {}
        if at is not None:
            out["target"] = _pos(t, *at)
            _expr_closure(t, at[0], at[1], at[2], reads)
        out["reads"] = [_pos(t, t.book[k[0]], k[1], k[2]) for k in sorted(reads) if at is None or k != (at[0]._index, at[1], at[2])]
        return out
    me = cell_label(t, *at) if at is not None else left
    if kind == "cell":
        tol = Decimal(0)
        m = re.search(r"\s+tol=([0-9.]+)\s*$", right)
        if m:
            tol = Decimal(m.group(1))
            right = right[:m.start()].strip()
        nodes = []
        empty = []
        want, why2 = _eval_expr(t, right, reads, nodes, empty)
        # r20（补一 D3、D4）：两种特别的核对项，判法照旧，只在回执里记一笔、改未过时的话——
        #   restates：被核的格是格公式，且核对项的算式就是这个格公式（对它恒真，只防把算出来的格改成直接写的数）；
        #   self：核对项的算式读到被核的那一格自己（如 floor(这一格)），是在查这一格像不像话，不是给它一个新值。
        node0 = at[0].expr_nodes.get((at[1], at[2])) if at is not None else None
        # 2.7.8（引-20）：被核的格写了格公式但上游空而算不出时，它的语法树在 failed_nodes；判“写的是不是这个式子”两处都看
        fnode = node0 if node0 is not None else (getattr(at[0], "failed_nodes", {}).get((at[1], at[2])) if at is not None else None)
        if fnode is not None and nodes and _canon(fnode) == _canon(nodes[0]):
            base["restates"] = True
        if at is not None and nodes and any((l[1], l[2], l[3]) == (at[0]._index, at[1], at[2]) for l in F.cell_refs(nodes[0])):
            base["self"] = True
        elif at is None and _mentions(right, left):
            base["self"] = True          # r21：被核的格找不到时按写法判（算式里写着同一个 表/行/列）
        if node0 is not None:
            base["inputs"] = [_pos(t, t.book[k[0]], k[1], k[2]) for k in _inputs(t, at)]
        # 2.7.8（引-20，判-16：核写法不核结果）甲：被核的格就是这个算式（同式），写对了，不看值
        if base.get("restates"):
            return {**base, "verdict": "pass", "cells": cells()}
        # 乙（架构组审第 1 稿 12-10）：被核的格什么都没写（没有格公式也没有值），又不是自检类 ⟹ 语句没写，照旧判不过（话不变）
        blank = why is not None and at is not None
        if blank and fnode is None and not base.get("self"):
            return {**base, "verdict": "fail", "message": f"{why}；按规范它应等于 {right}，把这一格改成它", "cells": cells()}
        # 其余缺数：算式里有格是空的、被核的格是格公式但上游空而算不出、自检类被核的格为空 ⟹ 这次不适用（na，不进残差、不算已过）
        if empty or blank:
            return {**base, "verdict": "pass", "na": True, "cells": cells()}
        if why2 is not None:
            return {**base, "verdict": "fail", "message": f"{me} 核不了：{why2}", "cells": cells()}
        # r21：自检类核对项未过时一律不说“把这一格改成它”（它给的不是这一格的新值）
        fix = "" if base.get("self") else "，把这一格改成它"
        if why is not None:
            return {**base, "verdict": "fail", "message": f"{why}；按规范它应等于 {right}{fix}", "cells": cells()}
        try:
            got = cur if isinstance(cur, Decimal) else Decimal(str(cur).replace(",", ""))
        except Exception:
            return {**base, "verdict": "fail", "message": f"{me} 现为“{cur}”，不是数；按规范它应等于 {right}{fix}", "cells": cells()}
        if abs(quantize(got, None) - want) <= tol:
            return {**base, "verdict": "pass", "cells": cells()}
        if base.get("self") and base.get("inputs"):
            # r20（补一 D3，进模型的话，草案）：自检类核对项未过、被核的格是算出来的——不叫它改这一格，点出它用到的读出量
            names = "、".join(x["label"] for x in base["inputs"])
            return {**base, "verdict": "fail", "message": SELF_CHECK_FAIL.format(me=me, val=_num_text_c(got), src=src, inputs=names), "cells": cells()}
        if base.get("self"):
            # r21：被核的格是读出的（或算式里读不到读出量）——点出算式里和它一起被核的格
            return {**base, "verdict": "fail", "message": _self_read_msg(t, at, me, _num_text_c(got), src, nodes[0]), "cells": cells()}
        return {**base, "verdict": "fail", "message": f"{me} 现为 {_num_text_c(got)}；按规范它应等于 {right}，把这一格改成它", "cells": cells()}
    tpl = right.strip()
    if len(tpl) >= 2 and tpl[0] == tpl[-1] == '"':
        tpl = tpl[1:-1]
    problems = []
    empties = []

    def fill(m):
        if m.group(1).startswith("="):          # {=算式}：代入算式的值（r17q）
            v, w = _eval_expr(t, m.group(1)[1:], reads, None, empties)
            if w is not None:
                problems.append(w)
                return ""
            return _num_text_c(v)
        v, w, at2 = _locate(t, m.group(1))
        if at2 is not None:
            reads.add((at2[0]._index, at2[1], at2[2]))
        if w is not None and at2 is not None:
            empties.append((at2[0]._index, at2[1], at2[2]))
        if w is not None:
            problems.append(w)
            return ""
        try:
            return _num_text_c(v if isinstance(v, Decimal) else Decimal(str(v)))
        except Exception:
            return str(v)
    want = re.sub(r"\{([^{}]+)\}", fill, tpl)
    if (at is not None and (at[0]._index, at[1], at[2]) in reads) or (at is None and _mentions(tpl, left)):
        base["self"] = True              # r21：模板里读到被核的那一格自己，也是自检类
    # 2.7.8（引-20）：被核的格什么都没写又不是自检类 ⟹ 语句没写，判不过；其余缺数（模板引用的格空、格公式算不出、自检类）⟹ 这次不适用（na）
    tblank = why is not None and at is not None
    if tblank and at[0].expr_nodes.get((at[1], at[2])) is None and getattr(at[0], "failed_nodes", {}).get((at[1], at[2])) is None \
            and not base.get("self"):
        return {**base, "verdict": "fail", "message": f"{why}；按规范这一格里应有“{tpl}”，把这一格改成含它的写法", "cells": cells()}
    if empties or tblank:
        return {**base, "verdict": "pass", "na": True, "cells": cells()}
    if problems:
        return {**base, "verdict": "fail", "message": f"{me} 核不了：{problems[0]}", "cells": cells()}
    tfix = "" if base.get("self") else "，把这一格改成含它的写法"
    if why is not None:
        return {**base, "verdict": "fail", "message": f"{why}；按规范这一格里应有“{want}”{tfix}", "cells": cells()}
    if _squash_text(want) in _squash_text(cur):
        return {**base, "verdict": "pass", "cells": cells()}
    if base.get("self"):
        peers = [k for k in sorted(reads) if k != (at[0]._index, at[1], at[2])]
        return {**base, "verdict": "fail", "message": _self_read_text(t, me, f"“{cur}”", src, peers), "cells": cells()}
    return {**base, "verdict": "fail", "message": f"{me} 现为“{cur}”；按规范这一格里应有“{want}”（按 {'、'.join(x.lstrip('=') for x in re.findall(r'[{]([^{}]+)[}]', tpl)) or '规范'}），把这一格改成含它的写法", "cells": cells()}


# 2.6.4 残差契约口径（mengosv2 工程设计-残差契约口径 2026-12-01 §T.2；用户 2026-12-01 逐字确认 F1–F6）：failed 只报各条核对项的
#   未满足部分——哪条核对项、哪几处、还差多少；不报原因、不报改法、不复述表里现在的值。原因与现值照旧在 checks 各条目里（审核记录）。
#   F1 cell、text 类：核对项“{src}”未满足（位置就在原文里）
#   F2 整类带 where：核对项“{src}”未满足：{where 前 5 项，用“、”连}，超过 5 项再接 等 {n} 处
#   F3 被核的表不存在：核对项“{src}”未满足：缺表 {表名}（按本工具自己的判定 MISSING_SHEET_KEY，不解析 reason）
#   F4 rows：核对项“{src}”未满足：还差 {k} 行 / 多了 {k} 行
#   F5 其余整类：核对项“{src}”未满足
#   F6 作者写的“# 提示”：句尾接 。提示：{hint}（HINT_JOIN 不变）
#   改句只改这几个常量。
FAIL_HEAD = "核对项“{src}”未满足"
FAIL_DETAIL = "：{detail}"
FAIL_WHERE_SEP = "、"
FAIL_WHERE_MAX = 5
FAIL_WHERE_MORE = " 等 {n} 处"
FAIL_MISSING_SHEET = "缺表 {sheet}"
FAIL_ROWS_SHORT = "还差 {k} 行"
FAIL_ROWS_OVER = "多了 {k} 行"
FAIL_CELL_JOIN = "；"
# 被核的表不存在时，本工具在条目上暂记表名（只给 failed_items 用；回执里的 checks 不带它，见 public_checks）
MISSING_SHEET_KEY = "_missing_sheet"
# 2.7.6（工-13 引-8）：sheets 核对项里名单上有、工作簿里没有的表（只给 failed_items 用；回执里不带）。句子沿用 F3“缺表 …”，表名用“、”连
LISTED_MISSING_KEY = "_listed_missing"


# 2.6.5（mengosv2 17 TL-4c、TL-21a 条目契约，立法者 2026-12-01）：output 的 checks 条目只含要求、位置、结论与适用性。
#   reason、expected、actual、problems、message、self、tol、note 等诊断字段只进 check-report.json（table_tool 写）。
CONTRACT_KEYS = ("line", "src", "kind", "verdict", "na", "hint", "cells", "restates", "inputs", "where")


def contract_checks(checks):
    """output 里的 checks：每条只留 CONTRACT_KEYS（次序、cells 的形状不变）。"""
    return [{k: c[k] for k in CONTRACT_KEYS if k in c} for c in checks]


def public_checks(checks):
    """回执里的 checks：去掉只给 failed_items 用的内部记号，条目与 2.6.3 逐字相同。"""
    internal = (MISSING_SHEET_KEY, ORDER_KEY, NO_ROWS_SHEET_KEY, LISTED_MISSING_KEY, RESULT_ROWS_KEY)
    return [{k: v for k, v in c.items() if k not in internal} if any(k in c for k in internal) else c for c in checks]


def _no_rows_text(c):
    return NO_ROWS_FAILED.format(name=c[NO_ROWS_SHEET_KEY]) + (NO_ROWS_USERS.format(users="、".join(c["used_by"])) if c.get("used_by") else "")


def _caused_note(c):
    return CAUSED_BY.format(names="、".join(f"“{n}”" for n in c["caused_by"])) if c.get("caused_by") else ""


def _fail_head(c):
    return FAIL_HEAD.format(src=c["src"])


def _with_fail_hint(s, c):
    return s + HINT_JOIN + c["hint"] if c.get("hint") else s


def _whole_fail_text(c):
    s = _fail_head(c)
    if c.get(MISSING_SHEET_KEY) is not None:
        s += FAIL_DETAIL.format(detail=FAIL_MISSING_SHEET.format(sheet=c[MISSING_SHEET_KEY]))
    elif c.get(RESULT_ROWS_KEY):
        rows = c[RESULT_ROWS_KEY]
        d = FAIL_CELL_JOIN.join(rows[:FAIL_WHERE_MAX])
        if len(rows) > FAIL_WHERE_MAX:
            d += FAIL_WHERE_MORE.format(n=len(rows))
        s += FAIL_DETAIL.format(detail=d)
    elif c.get(LISTED_MISSING_KEY):
        s += FAIL_DETAIL.format(detail=FAIL_MISSING_SHEET.format(sheet=FAIL_WHERE_SEP.join(c[LISTED_MISSING_KEY])))
    elif c.get("kind") == "rows" and isinstance(c.get("actual"), int) and isinstance(c.get("expected"), dict):
        n, exp = c["actual"], c["expected"]
        if exp.get("min") is not None and n < exp["min"]:
            s += FAIL_DETAIL.format(detail=FAIL_ROWS_SHORT.format(k=exp["min"] - n))
        elif exp.get("max") is not None and n > exp["max"]:
            s += FAIL_DETAIL.format(detail=FAIL_ROWS_OVER.format(k=n - exp["max"]))
    elif isinstance(c.get("where"), list) and c["where"]:
        where = c["where"]
        act = c.get("actual")
        n = max(len(where), act if isinstance(act, int) and not isinstance(act, bool) else 0)
        d = FAIL_WHERE_SEP.join(str(w) for w in where[:FAIL_WHERE_MAX])
        if n > FAIL_WHERE_MAX:
            d += FAIL_WHERE_MORE.format(n=n)
        s += FAIL_DETAIL.format(detail=d)
    return _with_fail_hint(s, c)


# ═══ 工-09（判-13 第二节第 2 条）：回话按上下游排 ═══
#   表与表之间的引用：列公式里的跨表汇总、派生表的来源、格公式里的 表/行/列（含算不出的，按写法认表）。
#   给下一轮看的逐条未过项（failed）里，被别的表取数的表的毛病在前（按引用次序，上游先），
#   由没有行的源表引起的下游症状排在最后，注明“由某表没有行引起”。checks 的次序不变；只排次序、加注明，不改判定。

def _sheet_named(t, sn):
    sn = squash(sn)
    sheets = getattr(t, "book", None) or t.sheets
    sh = next((x for x in sheets if squash(x.id) == sn or squash(x.name) == sn), None)
    if sh is None:
        cands = [x for x in sheets if squash(x.name).startswith(sn) or sn.startswith(squash(x.name))]
        sh = cands[0] if len(cands) == 1 else None
    return sh


def upstream(t):
    """{表: 它取数的表（直接）}，表用 t.sheets 里的对象。"""
    from model import _sheet_deps
    by_id = {sh.id: sh for sh in t.sheets if sh.id}
    out = {}
    for sh in t.sheets:
        ups = set()
        try:
            ups |= {by_id[x] for x in _sheet_deps(sh, t) if x in by_id}
        except Exception:
            pass
        for (src, _n) in (getattr(sh, "exprs", None) or {}).values():
            for addr in _CELL_ADDR.findall(src or ""):
                o = _sheet_named(t, addr.split("/")[0])
                if o is not None:
                    ups.add(o)
        ups.discard(sh)
        out[sh] = ups
    return out


def _closure(up, sh):
    seen, stack = set(), [sh]
    while stack:
        for o in up.get(stack.pop(), ()):
            if o not in seen:
                seen.add(o)
                stack.append(o)
    seen.discard(sh)
    return seen


def _rank(t, up):
    """上游先：被取数的表排在取它的表前面；互不相干的照表序。"""
    order, state = [], {}

    def visit(sh):
        if state.get(sh):
            return
        state[sh] = 1
        for o in sorted(up.get(sh, ()), key=t.sheets.index):
            visit(o)
        order.append(sh)
    for sh in t.sheets:
        visit(sh)
    return {sh: i for i, sh in enumerate(order)}


def _param_sheets(t, params):
    names = []
    if params.get("sheet") == "*":
        return list(t.sheets)
    names.append(params.get("sheet"))
    for k in ("against", "from"):
        if params.get(k):
            names += params[k].split(",")
    out = []
    for n in names:
        sh = t.sheets[0] if n is None else _find_sheet(t, n.strip())[0]
        if sh is not None and sh not in out:
            out.append(sh)
    return out


def _cell_sheets(t, c, src):
    out = []
    cc = c.get("cells") or {}
    for p in ([cc["target"]] if cc.get("target") else []) + list(cc.get("reads") or []):
        sh = t.book[p["sheet"]]
        if sh in t.sheets and sh not in out:
            out.append(sh)
    if not out:
        sh = _sheet_named(t, src[5:].split("=", 1)[0].strip().split("/")[0])
        if sh is not None:
            out.append(sh)
    return out


def arrange(t, checks, sheets_of=None):
    sheets_of = dict(sheets_of or {})
    by_name = {sh.name: sh for sh in t.sheets}
    for c in checks:
        if c["line"] == 0 and id(c) not in sheets_of:
            name = c["src"][len("(内置) "):].split("：", 1)[0]
            sheets_of[id(c)] = [by_name[name]] if name in by_name else []
    up = upstream(t)
    rank = _rank(t, up)
    # 没有行的源表（2.7.5，判-13 第十一节）：核对项 rows 写了 min≥1、这张表一行都没有、没过的那几条
    marks = []
    for c in checks:
        exp, shs = c.get("expected"), sheets_of.get(id(c)) or []
        if c.get("kind") == "rows" and c["verdict"] == "fail" and c.get("actual") == 0 and len(shs) == 1 \
                and isinstance(exp, dict) and (exp.get("min") or 0) >= 1:
            c[NO_ROWS_SHEET_KEY] = shs[0].name
            marks.append(c)
    mark_ids = {id(c) for c in marks}
    empty = [sheets_of[id(c)][0] for c in marks]
    for c in marks:
        e = sheets_of[id(c)][0]
        users = [sh.name for sh in sorted(t.sheets, key=rank.get) if e in _closure(up, sh)]
        if users:
            c["used_by"] = users
    bad, rest = [], []
    for i, c in enumerate(checks):
        if c["verdict"] != "fail":
            rest.append(c)
            continue
        shs = sheets_of.get(id(c), [])
        causes = []
        if id(c) not in mark_ids:
            for e in empty:
                if e not in shs and any(e in _closure(up, sh) for sh in shs):
                    causes.append(e)
        if causes:
            c["caused_by"] = [e.name for e in causes]
        r = min((rank[sh] for sh in shs), default=len(rank))
        bad.append(((0 if id(c) in mark_ids else 2 if causes else 1), r, i, c))
    bad.sort(key=lambda x: x[:3])
    for n, x in enumerate(bad):
        x[3][ORDER_KEY] = n               # failed 按这个次序；checks 本身的次序不变（金样按下标核）
    return checks


def failed_items(checks):
    """各条核对项的未满足部分（verify_report.pointer，17 TL-21a report）。
    2.6.3（修法 A）：先收整表类（kind 不是 cell / text、verdict 为 fail、不带 na），每条一句，次序同 checks——缺表、缺列排在前面。
    再接按格两类。r17y：按格的同一行（表/行）几条并成一句，句与句之间用“；”。
    2.6.4（残差契约口径）：句式见上面 F1–F6；pass、na、unknown 不报。"""
    # 工-09：按 arrange 排好的次序（没有行的源表在前、上游在前、由它引起的下游在后）；没排过的照原次序
    checks = sorted(checks, key=lambda c: c.get(ORDER_KEY, len(checks)))
    whole = [(_no_rows_text(c) if NO_ROWS_SHEET_KEY in c else _whole_fail_text(c)) + _caused_note(c) for c in checks
             if c.get("kind") not in ("cell", "text") and c["verdict"] == "fail" and not c.get("na")]
    groups, order = {}, []
    for c in checks:
        if c.get("kind") not in ("cell", "text") or c["verdict"] != "fail" or c.get("na"):
            continue
        left = c["src"][5:].split("=", 1)[0].strip()
        key = "/".join(left.split("/")[:2])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(_with_fail_hint(_fail_head(c), c) + _caused_note(c))
    return whole + [FAIL_CELL_JOIN.join(groups[k]) for k in order]
