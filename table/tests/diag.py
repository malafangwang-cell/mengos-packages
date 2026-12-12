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


def card_280_edits():
    """2.8.0（工-13）卡上改字：期望清单说明多一句 result：[(新, 旧)]，用来把卡还原成 2.7.9。"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import make_registration as MR
    return [(MR.CHECK_EXPECT_280, "")]


def card_286_edits():
    """2.8.6（工-13 工具-待-07）卡上改字：被引用列没写 type 那一句：[(新, 旧)]，用来把卡还原成 2.8.4。"""
    return [("被公式或合计当数用、没写 type 的列按数认，这一列里有文字时报错）、",
             "被公式或合计引用的列必须写 type，只做 count 的列也要写 type（text 即可））、")]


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
