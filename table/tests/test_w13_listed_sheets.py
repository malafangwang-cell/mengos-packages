"""工-13 引-8（2.7.6）：核对语言加两种不写死表名的写法。
  · sheets 列 sheet=名单表：名单表这一列里写的每个表名，工作簿里都要有这张表；没过时 failed 写“缺表 A、B”。
  · sheet=* 可加 except=表[,表]：整本类核对项不核这几张表。"""
import pytest

import table_tool
from checker import ExpectError, public_checks, run_checks

COLS = [{"title": "产品名称"}, {"title": "数量", "type": "integer"}]
PARTS = ["01立柱", "02横梁", "03层板", "04拉杆", "05地脚", "06背拉", "07护栏"]


def book(present, listed=PARTS, total_rows=None):
    sheets = [
        {"id": "total", "name": "总清单", "columns": COLS,
         "rows": total_rows if total_rows is not None else [{"$id": "p1", "产品名称": "立柱", "数量": 4}]},
        {"id": "names", "name": "表名单", "columns": [{"title": "表名"}], "rows": [{"表名": n} for n in listed]},
    ]
    for i, n in enumerate(present):
        sheets.append({"id": f"s{i}", "name": n, "columns": COLS, "rows": [{"$id": f"r{i}", "产品名称": "立柱", "数量": 1}]})
    return {"title": "分解单", "sheets": sheets}


def check(tb, expect):
    out = table_tool.table_check({"table": tb, "expect": expect})
    t = table_tool._table({"table": tb})
    checks, _ = run_checks(t, expect)
    return {**out, "all": public_checks(checks)}


LISTED = "sheets 表名 sheet=表名单"


def test_seven_listed_five_present_fails_and_names_the_two_missing():
    out = check(book(PARTS[:5]), LISTED)
    c = next(c for c in out["checks"] if c["src"] == LISTED)
    assert c["verdict"] == "fail" and c["where"] == ["06背拉", "07护栏"]
    assert out["failed"] == [f"核对项“{LISTED}”未满足：缺表 06背拉、07护栏"]
    assert all("_listed_missing" not in x for x in out["all"])


def test_all_listed_present_passes():
    out = check(book(PARTS), LISTED)
    assert next(c for c in out["checks"] if c["src"] == LISTED)["verdict"] == "pass"
    assert out["failed"] == []


def test_more_listed_tables_wins_over_fewer():
    """引-7 的那种情况：两版其余核对一样，名单上的表齐的那一版多过这一条。"""
    full = {c["src"] for c in check(book(PARTS), LISTED)["checks"] if c["verdict"] == "pass"}
    part = {c["src"] for c in check(book([]), LISTED)["checks"] if c["verdict"] == "pass"}
    assert full > part


def test_names_match_by_id_and_after_nfkc_trim():
    tb = book(["０１立柱 "], listed=["01立柱", "total"])
    assert next(c for c in check(tb, LISTED)["checks"] if c["src"] == LISTED)["verdict"] == "pass"


def test_empty_list_is_not_applicable():
    out = check(book([], listed=[]), LISTED)
    c = next(c for c in out["checks"] if c["src"] == LISTED)
    assert c.get("na") is True and out["failed"] == []


def test_list_sheet_missing_is_missing_sheet():
    out = check(book(PARTS), "sheets 表名 sheet=没有这张")
    assert out["failed"] == ["核对项“sheets 表名 sheet=没有这张”未满足：缺表 没有这张"]


def test_list_column_missing():
    out = check(book(PARTS), "sheets 名字 sheet=表名单")
    assert next(c for c in out["checks"] if c["kind"] == "sheets")["verdict"] == "fail"


def test_sheets_needs_one_column():
    with pytest.raises(ExpectError):
        run_checks(table_tool._table({"table": book(PARTS)}), "sheets sheet=表名单")


def test_except_leaves_named_sheets_out_of_whole_book_check():
    tb = book(PARTS[:2], total_rows=[{"$id": "p1", "产品名称": "立柱"}])   # 总清单的数量空着
    src_all = "nonempty 数量 sheet=*"
    src_ex = "nonempty 数量 sheet=* except=总清单"
    out = check(tb, src_all + "\n" + src_ex)
    by = {c["src"]: c for c in out["checks"]}
    assert by[src_all]["verdict"] == "fail"
    assert by[src_ex]["verdict"] == "pass"


def test_except_only_with_whole_book():
    with pytest.raises(ExpectError):
        run_checks(table_tool._table({"table": book(PARTS)}), "nonempty 数量 sheet=总清单 except=表名单")
