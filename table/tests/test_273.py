"""2.7.3 草（负责人 2026-12-04 00:18 定 28 号第 7 件甲）：× ÷ 与全角括号是 * / ( ) 的同义符号，格公式、列公式都收；
Excel 导出照旧是标准写法；双引号里的文字不换；√、²、全角逗号不收。卡上与报错里的句子是占位。"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import formula as F  # noqa: E402
import table_tool  # noqa: E402


def _build(tmp_path, cols, rows, formats=None):
    T = {"title": "出量", "sheets": [{"id": "chuliang", "name": "出量表", "columns": cols, "rows": rows}]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": formats or []}, "workdir": str(tmp_path)})
    assert r.get("ok"), r
    return r["output"]


@pytest.mark.parametrize("src,want", [("2 × 3", "2  *  3"), ("6÷2", "6 / 2"), ("（1+2）", "(1+2)"),
                                      ('if(a = "×", 1, 2)', 'if(a = "×", 1, 2)'), ("if(a = “（÷）”, 1, 2)", "if(a = “（÷）”, 1, 2)")])
def test_synonyms_outside_quotes_only(src, want):
    assert F._synonyms(src) == want


def test_tokens_same_as_standard():
    assert F.tokenize("（单价 × 数量）÷ 2") == F.tokenize("(单价 * 数量) / 2")


def test_cell_and_column_formulas_accept_synonyms(tmp_path):
    import openpyxl
    out = _build(tmp_path, [{"title": "名称"}, {"title": "数量", "type": "number"}, {"title": "两倍", "type": "number", "formula": "数量 × 2"}],
                 [{"名称": "立柱", "数量": {"$expr": "2 × （3 + 1）"}}, {"名称": "横梁", "数量": {"$expr": "出量表/立柱/数量÷2"}},
                  {"名称": "底脚", "数量": {"$expr": "12÷3÷2"}}], ["xlsx"])
    assert out["unfilled"] == []
    xl = next(f["path"] for f in out["files"] if f["path"].endswith(".xlsx"))
    ws = openpyxl.load_workbook(tmp_path / xl).worksheets[0]
    got = [[c.value for c in r] for r in ws.iter_rows(min_row=2, max_row=4, max_col=3)]
    assert [g[1] for g in got] == ["=2*(3+1)", "=B2/2", "=(12/3)/2"]          # 标准写法
    assert all("×" not in str(g[2]) and "*" in str(g[2]) for g in got)


@pytest.mark.parametrize("src", ["√(4)", "3²", "min(1，2)", "2 ＞ 1"])
def test_other_forms_still_rejected(tmp_path, src):
    out = _build(tmp_path, [{"title": "名称"}, {"title": "数量", "type": "number"}], [{"名称": "立柱", "数量": {"$expr": src}}])
    assert out["unfilled"] == ["出量表/立柱/数量 没有算出值"]


def test_placeholders_present():
    sys.path.insert(0, str(ROOT / "tools"))
    import make_registration as MR
    assert "× ÷" in MR.CARD_273_OPS
    assert "× ÷ 也收" in F.HINT_BAD_CHAR


# ---- sumifs（架构线 12-04 00:27 审：最多 4 对条件、单表、等值匹配，跨表逐张相加；导出照 sumif 出 SUMPRODUCT）
def _bz(tmp_path, formula, formats=None):
    fb = lambda i, rows: {"id": f"fb0{i}", "name": f"分部{i}", "columns": [{"key": "name", "title": "名称"}, {"key": "spec", "title": "规格/型号"},
                                                                     {"key": "qty", "title": "数量", "type": "integer"}], "rows": rows}
    T = {"title": "标准件", "sheets": [fb(1, [["螺栓", "M8*30", 4], ["螺栓", "M10", 2], ["垫片", "M8*30", 9]]), fb(2, [["螺栓", "M8*30", 6], ["螺母", "M8", 3]]),
                                    {"id": "bz", "name": "标准件表", "columns": [{"key": "name", "title": "名称"}, {"key": "spec", "title": "规格/型号"},
                                                                             {"key": "chk", "title": "复核数量", "type": "integer", "formula": formula}],
                                     "rows": [["螺栓", "M8*30", None], ["螺栓", "M10", None], ["螺母", "M8", None], ["螺钉", "M5", None]]}]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": formats or []}, "workdir": str(tmp_path)})
    assert r.get("ok"), r
    return r["output"]


SUMIFS_2 = "sumifs(fb01.qty, fb01.name, name, fb01.spec, spec) + sumifs(fb02.qty, fb02.name, name, fb02.spec, spec)"


def _col(tmp_path, out, sheet="标准件表", j=2):
    import json
    v = json.loads((tmp_path / next(f["path"] for f in out["files"] if f["path"].endswith(".view.json"))).read_text(encoding="utf-8"))
    return [r[j] for r in next(s for s in v["sheets"] if s["name"] == sheet)["rows"]]


def test_sumifs_two_conditions_across_sheets_by_key(tmp_path):
    out = _bz(tmp_path, SUMIFS_2, ["xlsx"])
    assert out["unfilled"] == []
    assert _col(tmp_path, out) == ["10", "2", "3", "0"]     # 垫片 M8*30 不算进螺栓；没有对上的行是 0


def test_sumifs_excel_is_exact_match_sumproduct(tmp_path):
    import openpyxl
    out = _bz(tmp_path, SUMIFS_2, ["xlsx"])
    ws = openpyxl.load_workbook(tmp_path / next(f["path"] for f in out["files"] if f["path"].endswith(".xlsx")))["标准件表"]
    f = ws["C2"].value
    assert "SUMIFS" not in f and "SUMIF(" not in f
    assert f.count("SUMPRODUCT(") == 2 and "--('分部1'!$A$2:$A$4=A2),--('分部1'!$B$2:$B$4=B2),'分部1'!$C$2:$C$4" in f


def test_sumifs_titles_also_work(tmp_path):
    out = _bz(tmp_path, "sumifs(fb01.数量, fb01.名称, 名称) ")
    assert _col(tmp_path, out) == ["6", "6", "0", "0"]


@pytest.mark.parametrize("formula", ["sumifs(fb01.qty)", "sumifs(fb01.qty, fb01.name)",
                                     "sumifs(fb01.qty, fb02.name, name)",
                                     "sumifs(fb01.qty, fb01.name, name, fb01.spec, spec, fb01.name, name, fb01.spec, spec, fb01.name, name)",
                                     "sumifs(fb01.name, fb01.name, name)", "sumifs(fb01.qty, fb01.qty, name)"])
def test_sumifs_rejected_forms(tmp_path, formula):
    out = _bz(tmp_path, formula)
    assert out["unfilled"] and "复核数量" in out["unfilled"][0]


def _nomatch(tmp_path, out):
    import json
    p = next((f["path"] for f in out["files"] if f["path"].endswith(".diagnostics.json")), None)
    ws = [] if p is None else json.loads((tmp_path / p).read_text(encoding="utf-8"))["warnings"]
    return [w["message"] for w in ws if w["code"] == "ref_no_match"]


def test_ref_no_match_judged_on_whole_formula(tmp_path):
    """架构线 12-04 00:33：几张表的汇总相加，只在其中一张对上的行不报；整条式子都对不上的行（螺钉 M5）才报，原句不变。"""
    out = _bz(tmp_path, SUMIFS_2)
    assert _nomatch(tmp_path, out) == ["“复核数量”的跨表汇总在第 4 行一行也对不上（结果为 0）；请核对两张表的写法是否一致"]


def test_ref_no_match_single_summary_unchanged(tmp_path):
    out = _bz(tmp_path, "sumifs(fb02.qty, fb02.name, name, fb02.spec, spec)")
    assert _nomatch(tmp_path, out) == ["“复核数量”的跨表汇总在第 2 行、第 4 行一行也对不上（结果为 0）；请核对两张表的写法是否一致"]


def test_sheets_id_sentence_placeholder_only_on_build_card():
    import json
    sys.path.insert(0, str(ROOT / "tools"))
    import make_registration as MR
    reg = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
    desc = {u["tool_id"]: u["signature"]["input_schema"]["properties"]["table"]["description"] for u in reg["units"]
            if "table" in u["signature"]["input_schema"].get("properties", {})}
    assert desc["table.build"].count(MR.CARD_273_SHEETS) == 1 and MR.CARD_273_SHEETS_OLD not in desc["table.build"]
    assert all(MR.CARD_273_SHEETS not in d for t, d in desc.items() if t != "table.build")
    assert desc["table.build"].count("title 标题（不带 base 时必填）。") == 1 and "title 标题。" not in desc["table.build"]


def test_top_level_id_still_rejected_and_title_rule(tmp_path):
    """工具行为不变（32 号：顶层不收 id）；不带 base 时 title 必填（model.py 读 table.title 必填，拒收原句“必填”，where table.title）。"""
    one = {"columns": ["名"], "rows": [["1"]]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": {"title": "t", "id": "a", **one}}, "workdir": str(tmp_path)})
    assert r["error"]["where"] == "table.id" and r["error"]["message"].startswith("不认识的字段：id")
    r = table_tool.run({"tool": "table.build", "payload": {"table": {"sheets": [{"id": "a", "name": "x", **one}]}}, "workdir": str(tmp_path)})
    assert r["error"] == {"code": "BAD_INPUT", "message": "必填", "where": "table.title"}


# ---- 同名行（架构线 42 号第五节）：所要那一格有值的都相等就取第一行有值的；不等或全空照旧 dup
def _dup(tmp_path, b_val):
    T = {"title": "读数", "sheets": [
        {"id": "duqi", "name": "读数表", "columns": [{"title": "量"}, {"title": "读法"}, {"key": "value", "title": "值", "type": "number"}],
         "rows": [["下立柱高", "a", 3], ["下立柱高", "b", b_val], ["上立柱高", "a", 2]]},
        {"id": "out", "name": "出量表", "columns": [{"title": "名称"}, {"title": "高", "type": "number"}],
         "rows": [{"名称": "立柱", "高": {"$expr": "读数表/下立柱高/value + 读数表/上立柱高/value"}}]}]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": []}, "workdir": str(tmp_path)})
    assert r.get("ok"), r
    return r["output"]


@pytest.mark.parametrize("b_val,ok", [(3, True), (None, True), (4, False)])
def test_same_name_rows_equal_values_resolve(tmp_path, b_val, ok):
    out = _dup(tmp_path, b_val)
    if ok:
        assert out["unfilled"] == []
        assert _col(tmp_path, out, "出量表", 1) == ["5"]
    else:
        assert out["unfilled"] == ["出量表/立柱/高 没有算出值"]


def test_same_name_rows_all_empty_still_dup(tmp_path):
    T = {"title": "读数", "sheets": [
        {"id": "duqi", "name": "读数表", "columns": [{"title": "量"}, {"key": "value", "title": "值", "type": "number"}],
         "rows": [["h", None], ["h", None]]},
        {"id": "out", "name": "出量表", "columns": [{"title": "名称"}, {"title": "高", "type": "number"}],
         "rows": [{"名称": "x", "高": {"$expr": "读数表/h/value + 1"}}]}]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": []}, "workdir": str(tmp_path)})
    assert r["output"]["unfilled"] == ["出量表/x/高 没有算出值"]


def test_unfilled_single_placeholder(tmp_path):
    """架构线 42 号第六节：最上一层没有收的键，未填项补“带 base 时写成 null 去掉”（占位，送逐字批中）。"""
    T = {"title": "t", "rows": [["1"]], "sheets": [{"id": "a", "name": "x", "columns": ["名"], "rows": [["1"]]}]}
    r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": []}, "workdir": str(tmp_path)})
    assert r["output"]["unfilled"][0] == "表的最上一层的 rows 没有收：有 sheets 时这些写进各张表里；最上一层的这几个键要去掉，带 base 时把它们各写成 null"
