"""2.6.5（mengosv2 17 TL-4c 回执即模型所见）测试用的取数帮手：诊断与解释不在 output 里了，到产出文件里取。

· table.build、table.export：原 output.warnings 全文在 <名>.diagnostics.json（files 里 role table.diagnostics；没有告警时不写）。
· table.check：带全字段的逐条结果（reason、expected、actual、problems、message、self……）在 check-report.json
  （files 里 role table.check.report；只在给了 workdir 时写）。
旧用例里断言 warnings 或 checks 诊断字段的，改为经这里取。"""
import json
import tempfile
from pathlib import Path

import table_tool

DIAG_ROLE = "table.diagnostics"
REPORT_ROLE = "table.check.report"


def _file(out, workdir, role):
    f = next((f for f in out.get("files", []) if f["role"] == role), None)
    return None if f is None else json.loads((Path(workdir) / f["path"]).read_text(encoding="utf-8"))


def warnings(out, workdir):
    """build、export 的告警全文（2.6.4 的 output.warnings）；没有诊断文件 ⟹ []。"""
    d = _file(out, workdir, DIAG_ROLE)
    return [] if d is None else d["warnings"]


def table_files(out):
    """files 里去掉诊断文件（与 2.6.4 及更早录的金样比文件集合用）。"""
    return [f for f in out["files"] if f["role"] != DIAG_ROLE]


def as_264(out, workdir):
    """build、export 的 output 还原成 2.6.4 的形状（warnings 放回、files 去掉诊断文件）；stats 不再有 warnings 计数。"""
    return {**out, "warnings": warnings(out, workdir), "files": table_files(out)}


def report(out, workdir):
    """table.check 的 check-report.json（2.6.4 形状的整份结果）。"""
    r = _file(out, workdir, REPORT_ROLE)
    assert r is not None, "没有 check-report.json"
    return r


def check_full(payload):
    """在临时 workdir 里跑 table.check，返回 {"ok", "output": check-report 的内容} 或失败回执——即 2.6.4 的回执形状。"""
    with tempfile.TemporaryDirectory() as wd:
        r = table_tool.run({"tool": "table.check", "payload": payload, "workdir": wd})
        if not r.get("ok"):
            return r
        return {**r, "output": report(r["output"], wd)}


def card_267_edits():
    """2.6.7 卡上可用函数合成一处（实验-残差口径对照 §17.7）：[(新, 旧)]，用来把卡还原成 2.6.6 的原句、比对更早的钉值。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(new, old) for old, new in reversed(MR.CARD_267)]


def card_269_edits():
    """2.6.9 表格卡引用说明句定稿（用户 2026-12-03，逐字）：[(新, 旧)]，用来把卡还原成 2.6.8 的原句、比对更早的钉值。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(new, old) for old, new in reversed(MR.CARD_269)]


def card_265_edits():
    """2.6.5 卡上改字（工程设计 §3.1 K1–K5、§3.2 S 句进入参说明）：[(新, 旧)]，用来把卡还原成 2.6.4 的原句、比对更早的钉值。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CARD_K1_CHECK + MR.CARD_S2_FAILED + "。" + MR.CARD_S3_CHECKS + "。" + MR.CARD_S5_UNMET,
             "每条给出 pass / fail / unknown 与原因（附出问题的单元格位置），并给总判定。"),
            (MR.CARD_K2_EXPECT, "每条问题写明表、行、现值、应值。"),
            (MR.CARD_K3_BUILD + MR.CARD_S4_UNFILLED + "。", "产出台与 Excel 重算一致；个别取整或比较的边界值可能不一致时会告警，点名到格。"),
            (MR.CARD_K4_RECALC, "个别边界值不一致时告警（excel_float）"),
            (MR.CARD_K5_EXPR, "核对项里‘应等于’后面的算式可以原样写进来。")]


def card_w09_edits():
    """工-09 与 2.7.5 卡上改字（table.check 的内置核对那一句）：[(新, 旧)]，用来把卡还原成 2.7.2 的原句。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CHECK_BUILTIN, MR.CHECK_BUILTIN_272)]


def card_w13_edits():
    """2.7.6（工-13 引-8）卡上改字：期望清单说明多一句 sheets / except=：[(新, 旧)]，用来把卡还原成 2.7.5。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CHECK_EXPECT_W13, "")]


def card_2110_edits():
    """2.11.0 卡上改字：期望清单说明多一段新写法：[(新, 旧)]，用来把卡还原成 2.10.0。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CHECK_EXPECT_2110, "")]


def card_280_edits():
    """2.8.0（工-13）卡上改字：期望清单说明多一句 result：[(新, 旧)]，用来把卡还原成 2.7.9。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CHECK_EXPECT_280, "")]


def card_w15_edits():
    """2.7.7（工-13 引-15）卡上改字：表 id 的那一句：[(新, 旧)]，用来把卡还原成 2.7.6。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.SHEET_ID_DESC, MR.SHEET_ID_DESC_276)]


def strip_277(node):
    """2.7.7（工-13 引-15）：入参签名里表 id 的 pattern 换回 2.7.6 的英文 id 规则，表 id 那一句换回原句。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    if node == MR.SHEET_ID:
        return dict(MR.ID)
    if isinstance(node, dict):
        return {k: strip_277(v) for k, v in node.items()}
    if isinstance(node, list):
        return [strip_277(x) for x in node]
    if isinstance(node, str) and MR.SHEET_ID_DESC in node:
        return node.replace(MR.SHEET_ID_DESC, MR.SHEET_ID_DESC_276)
    return node


def card_272_edits():
    """2.7.2 卡上改字（TB-3 单格引用写法、TB-4 样式 editable 两句）：[(新, 旧)]，用来把卡还原成 2.7.1 的原句、比对更早的钉值。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(new, old) for old, new in reversed(MR.CARD_272)]


FILLED_SAME = {"type": ["object", "array"], "x-mengos-data": True, "x-mengos-ref-only": True,      # 2.11.16：核对、导出的
               "description": "填表结果整本：一条引用 {\"$ref\": \"回执id#/book\"}，回执是 table.fill 的。写法和 table.build 的 table 一样，那时在 sheets 里另加的行、另加的表照样写上。"}
ADDED_TOP = {"filled": {"type": ["object", "array"], "x-mengos-data": True, "x-mengos-ref-only": True, "description": "填表结果整本：一条引用 {\"$ref\": \"回执id#/book\"}，回执是 table.fill 的。填好的各张表照它出，不用再写；要在其中一张表里加行，sheets 里写那张表的 id 和 rows，接在填好的行后面；标着 closed 的表不收。"},      # 2.11.15
             "open": {"type": "boolean", "description": "打开时先停在这一张表，最多一张写 true。由引擎照填表回执放上，不用写"},      # 2.11.11
             "notice": {"type": "string", "title": "表上那句提示", "maxLength": 1000, "description": "标在总标题旁边的一句话。由引擎照填表回执放上，不用写"},      # 2.11.8
             "heads": {"type": "array", "minItems": 1, "maxItems": 50, "description": "by 写 \"heads\" 时用：从哪几行起分段，每段上方写一句话。由引擎照填表回执放上，不用写",
                       "items": {"type": "object", "required": ["row", "label"], "additionalProperties": False, "properties": {
                           "row": {"type": "string", "minLength": 1}, "label": {"type": "string", "minLength": 1, "maxLength": 500}}}},      # 2.11.9
             "banner": {"type": "string", "maxLength": 500, "description": "写在这张表上方的字，Excel 里在列名上面一行。由引擎照填表回执放上，不用写"}}      # 2.11.9


PICTURES_212 = {"type": "array", "maxItems": 50, "description": "表里的图，格的类型是 picture 的列写图的 id。由引擎照填表回执放上，不用写",      # 2.12.0
                "items": {"type": "object", "required": ["id"], "additionalProperties": False, "properties": {
                    "id": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,40}$"}, "file": {"type": "object", "x-mengos-attachment-file": True},
                    "caption": {"type": "string", "maxLength": 200}, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}}}
INTAKE_212 = {"media_types": ["image/png"], "max_bytes": 5 * 1024 * 1024, "max_total_bytes": 80 * 1024 * 1024, "max_count": 50}
TYPES_212 = ["text", "integer", "number", "money", "percent", "date", "bool", "picture"]


WHOLE_213 = {'type': 'array', 'maxItems': 1000, 'x-mengos-data': True, 'items': {'type': 'object', 'required': ['name', 'value'], 'additionalProperties': False, 'properties': {'name': {'type': 'string', 'maxLength': 200}, 'value': {'anyOf': [{'type': ['string', 'number', 'boolean', 'null']}, {'type': 'object', 'required': ['$expr'], 'additionalProperties': False, 'properties': {'$expr': {'type': 'string', 'minLength': 1, 'maxLength': 500}}}]}}}}
ITEMS_213 = {'id': '$id', 'columns': {'at': '/table/columns', 'title': 'title'}, 'product': '/table/title', 'note': '/table/note', 'whole': {'at': '/table/whole', 'name': 'name', 'value': 'value'}, 'list': '/table/list_name'}


def strip_213(node):
    """2.13.0（17 TL-30n 收逐项数据的声明）：去掉 table 多收的 whole 和 rows 上的声明，写法要正好是这样，差一点就不去。"""
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == "x-mengos-items" and v == ITEMS_213:
                continue
            if k == "properties" and isinstance(v, dict) and v.get("whole") == WHOLE_213:
                assert v.get("list_name") == {"type": "string", "maxLength": 200}
                v = {kk: vv for kk, vv in v.items() if kk not in ("whole", "list_name")}
            out[k] = strip_213(v)
        return out
    if isinstance(node, list):
        return [strip_213(x) for x in node]
    return node


def strip_212(node):
    """2.12.0：去掉格里放图加的几处（pictures、列类型 picture、收图声明），写法要正好是这样，差一点就不去。2.13.0 加的先去掉。"""
    node = strip_213(node)
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if (k == "attachment_file" and v == INTAKE_212):
                continue
            if k == "properties" and isinstance(v, dict):
                v = {kk: vv for kk, vv in v.items() if not (kk == "pictures" and vv == PICTURES_212)}
                if isinstance(v.get("filled"), dict) and v["filled"].get("properties") == {"pictures": PICTURES_212}:
                    v["filled"] = {kk: vv for kk, vv in v["filled"].items() if kk != "properties"}
            if k in ("enum", "column_types") and v == TYPES_212:
                v = v[:-1]
            out[k] = strip_212(v)
        return out
    if isinstance(node, list):
        return [strip_212(x) for x in node]
    return node


def strip_2118(node):
    """2.11.8、2.11.9：去掉新增的 notice、banner、heads、open（这一栏的写法要正好是这样，差一点就不去），还原成 2.11.7 的入参签名。2.12.0 的图先去掉。"""
    node = strip_212(node)
    if isinstance(node, dict):
        if node.get("if") == {"required": ["filled"]}:      # 2.11.15：写了 filled 的不要标题、列；没写的照旧，还原成只有照旧那一支
            assert node["then"] == {}
            rest, whole = {k: v for k, v in node.items() if k not in ("if", "then", "else")}, node["else"]
            if rest:                                        # 2.11.16：核对、导出原来把这两处必填直接写在 table 和它的 sheets 上
                assert whole == {"required": ["title"], "properties": {"sheets": {"items": {"required": ["columns"]}}}} and "required" not in rest
                sheets = rest["properties"]["sheets"]
                assert "required" not in sheets["items"]
                rest["required"] = ["title"]
                rest["properties"] = {**rest["properties"], "sheets": {**sheets, "items": {**sheets["items"], "required": ["columns"]}}}
                node = rest
            else:
                node = whole
        return {k: strip_2118({kk: vv for kk, vv in v.items() if not (kk in ADDED_TOP and vv in (ADDED_TOP[kk], FILLED_SAME if kk == "filled" else None))} if k == "properties" and isinstance(v, dict) else v)
                for k, v in node.items()}
    if isinstance(node, list):
        return [strip_2118(x) for x in node]
    return node


def strip_272(node):
    """2.7.2 TB-4：去掉样式 schema 里的 editable 与能力声明 style_properties 里的 editable（还原成 2.7.1 的签名形状）。"""
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == "properties" and isinstance(v, dict) and "italic" in v and "editable" in v:
                v = {kk: vv for kk, vv in v.items() if kk != "editable"}
            if k == "style_properties" and isinstance(v, list):
                v = [x for x in v if x != "editable"]
            out[k] = strip_272(v)
        return out
    if isinstance(node, list):
        return [strip_272(x) for x in node]
    return node


def strip_places(checks):
    """2.11.17：核对条目里每一格多写一栏 at（写在入参里的哪里）；去掉它再和从前比。每一格都要有，写法也查。"""
    def one(p):
        assert p["at"].startswith("/table/")
        return {k: v for k, v in p.items() if k != "at"}
    out = []
    for c in checks:
        c = dict(c)
        if "cells" in c:
            c["cells"] = {k: one(v) if isinstance(v, dict) else [one(p) for p in v] for k, v in c["cells"].items()}
        if "inputs" in c:
            c["inputs"] = [one(p) for p in c["inputs"]]
        out.append(c)
    return out
