"""2.8.6（工具-待-07，架构组 12-12 04:40）：被合计或列公式引用、没写 type 的列，按内容认成数；有文字才拒，话里说出哪几格、该写成什么。
用例取自合流实验轮次 4 运行 2：总重被合计（sum）引用，没写 type，回执 BAD_INPUT，12 轮没改对。"""
import tempfile

import pytest

from model import BadInput
from table_tool import table_build


def build(sheet):
    with tempfile.TemporaryDirectory() as d:
        return table_build({"table": {"title": "t", "sheets": [sheet]}, "formats": ["csv"]}, d)


COLS = [{"title": "名称"}, {"title": "数量"}, {"title": "单重"}, {"title": "总重"}]


def test_sum_untyped_numbers_ok():
    out = build({"name": "甲", "columns": COLS, "totals": [{"column": "总重", "fn": "sum"}],
                 "rows": [{"名称": "a", "总重": 12.5}, {"名称": "b", "总重": "3"}, {"名称": "c"}]})
    assert out["unfilled"] == []
    assert not any("type" in str(w.get("message", "")) for w in out.get("warnings", []))


def test_sum_untyped_with_cell_formulas_ok():
    out = build({"name": "甲", "columns": COLS, "totals": [{"column": "总重", "fn": "sum"}],
                 "rows": [{"名称": "a", "数量": 2, "单重": 1.5, "总重": {"$expr": "甲/a/数量 * 甲/a/单重"}}]})
    assert out["unfilled"] == []


def test_formula_column_ref_untyped_ok_and_no_rows_ok():
    cols = [{"title": "名称"}, {"title": "数量"}, {"title": "单重"}, {"title": "总重", "formula": "数量 * 单重"}]
    assert build({"name": "甲", "columns": cols, "rows": [{"名称": "a", "数量": 2, "单重": 1.5}]})["unfilled"] == []
    build({"name": "甲", "columns": cols, "rows": []})


def test_count_untyped_text_ok():
    build({"name": "甲", "columns": COLS, "totals": [{"column": "名称", "fn": "count"}], "rows": [{"名称": "a"}]})


def test_sum_with_text_rejected_with_what_to_write():
    with pytest.raises(BadInput) as e:
        build({"name": "甲", "columns": COLS, "totals": [{"column": "总重", "fn": "sum"}],
               "rows": [{"名称": "a", "总重": 12}, {"名称": "b", "总重": "约3"}]})
    assert str(e.value) == "“总重”被合计（sum）引用，要按数算，可这一列有文字：第 2 行“约3”"
    assert e.value.hint == "把这几格改成数，这一列写成 {\"title\": \"总重\", \"type\": \"number\"}；不是数的话就不要拿它做合计或公式"
