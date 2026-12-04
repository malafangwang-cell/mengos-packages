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
