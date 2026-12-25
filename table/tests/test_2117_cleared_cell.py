"""2.11.7：人在导出的 Excel 里清掉一格，用到它的算式都空着，不把空当 0；公式写不进 Excel 的（超过 8192 个字符），那一格写算好的数。"""
import io

import openpyxl
import pytest

import formula as F
from model import normalize
from outer_layer import same
from test_2116_blank_branch import book, formula, needs_office, opened
from xlsx_writer import FIXED, to_xlsx

PLAIN = [["长", 3], ["宽", 20], ["周", {"$expr": "量/长/值 + 量/宽/值"}], ["面", {"$expr": "量/长/值 * 量/宽/值"}], ["再加", {"$expr": "量/周/值 + 量/长/值"}]]


@needs_office
@pytest.mark.parametrize("change, want", [({}, [23, 60, 26]), ({"B3": None}, [None] * 3), ({"B2": None}, [None] * 3), ({"B3": 0}, [3, 0, 6])])
def test_a_cleared_cell_is_not_zero(tmp_path, change, want):
    got = opened(book(PLAIN), tmp_path, **change)
    assert [got[x] for x in ("B4", "B5", "B6")] == want


@needs_office
def test_a_cleared_cell_blanks_the_row_formula(tmp_path):
    cols = [{"title": "项名"}, {"title": "数", "key": "n", "type": "number"}, {"title": "单价", "key": "p", "type": "number"}, {"title": "价", "type": "number", "formula": "n * p"}]
    got = opened(book([["板", 2, 5], ["钉", 4, 1]], cols), tmp_path, C2=None)
    assert got["D2"] is None and got["D3"] == 4


def nested(k):
    return "量/长/值" if k == 0 else f"if({nested(k - 1)} > 9, 量/宽/值, 量/高/值)"


@pytest.mark.parametrize("high", [2, None])
@pytest.mark.parametrize("deep", range(1, 9))
def test_a_formula_that_does_not_fit_is_written_as_the_number(deep, high):
    """条件里套条件，导出翻着倍变长：放得下的写公式，放不下的写算好的数，数一样，每一格都不超过上限。"""
    rows = [["长", 3], ["宽", 20], ["高", high], ["选", {"$expr": nested(deep)}]]
    t = normalize({"title": "书架", "sheets": [{"id": "q", "name": "量", "columns": [{"title": "项名"}, {"title": "值", "type": "number"}], "rows": rows}]}, True)
    data, value = to_xlsx(t), t.sheets[0].rows[3][1]
    got = formula(data, "B5")
    if deep < 4 and value is not None:
        assert got.startswith("=IF(")
    if deep > 7:
        assert not isinstance(got, str)
    assert not isinstance(got, str) or len(got) <= F.MAX_EXCEL
    said = openpyxl.load_workbook(io.BytesIO(data))["量"]["B5"].comment
    assert (said and said.text) == (FIXED if value is not None and not isinstance(got, str) else None)      # 写成数的那一格有批注，别的没有
    assert openpyxl.load_workbook(io.BytesIO(data), data_only=True)["量"]["B5"].value == (None if value is None else float(value))


@pytest.mark.parametrize("new, old, ok", [
    ('=IF(COUNT(B2,B3)=2,B2+B3,"")', "=B2+B3", True), ("=B2+B3", "=B2+B3", False),
    ('=IF(IF(COUNT(B2)=1,IF(B2=2,COUNT(B3)=1,TRUE),FALSE),IF(B2=2,B3,1),"")', '=IF(COUNT(B2,B3)=2,IF(B2=2,B3,1),"")', True),
    ('=IF(COUNT(B2,B3)=2,B2-B3,"")', "=B2+B3", False), ('=IF(COUNT(B9)=1,B2+B3,"")', "=B2+B3", False), ('=IF(COUNT(B2)=1,B2+B3,0)', "=B2+B3", False), (None, "=B2", False),
    # 审核线二 2026-12-23 11:20：看的格少一格、条件里的格数写错、根本没有套，都不算一样
    ('=IF(COUNT(B2)=1,B2+B3,"")', "=B2+B3", False), ('=IF(COUNT(B2,B3)=1,B2+B3,"")', "=B2+B3", False), ('=IF(COUNT(B2,B3)>=0,B2+B3,"")', "=B2+B3", False),
    ('=IF(OR(COUNT(B2)=1,COUNT(B3)=1),B2+B3,"")', "=B2+B3", False), ('=IF(AND(COUNT(B2)=1,TRUE),B2+B3,"")', "=B2+B3", False),
    ("=B2+B3", '=IF(COUNT(B2,B3)=2,B2+B3,"")', False), ('=IF(COUNT(B2)=1,B2+B3,"")', '=IF(COUNT(B2,B3)=2,B2+B3,"")', False),
    ('=IF(LEN("COUNT(")=0,B2+B3,"")', "=B2+B3", False), ('=IF(COUNT(B2,B3,B4)=3,B2+B3,"")', "=B2+B3", False),
    # 合计只对一段或几行求和，空的本来就跳过，不用套；混着别的格的要套
    ("=SUM(B2:B5)", "=SUM(B2:B5)", True), ("=ROUND(SUBTOTAL(9,B2:B5,B7),2)", "=ROUND(SUBTOTAL(9,B2:B5,B7),2)", True), ("=SUM(B2:B5)*C2", "=SUM(B2:B5)*C2", False),
])
def test_what_counts_as_the_same_formula(new, old, ok):
    """旧样本是剥掉外面那一层再比的：这把尺子自己先验一遍。"""
    assert same(new, old) is ok


def test_only_a_plain_sum_in_a_derived_sheet_may_go_without_the_layer():
    assert same("='甲'!C2+'乙'!C3", "='甲'!C2+'乙'!C3", True) and same("='甲'!C2", "='甲'!C2", True)
    assert not same("='甲'!C2+'乙'!C3", "='甲'!C2+'乙'!C3")                    # 不在派生表里的不算
    assert not same("='甲'!C2*'乙'!C3", "='甲'!C2*'乙'!C3", True)              # 派生表里的算式也要套
