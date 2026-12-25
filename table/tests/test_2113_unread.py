"""2.11.3：核对项 unread——别的表都不从点名的表取数（格公式、列公式、派生三条路）。表名由写核对项的人给，样本是图书馆的登记册。"""
import copy

import pytest

import table_tool
from checker import ExpectError, run_checks

COLS = [{"title": "书名"}, {"title": "册数", "type": "number"}]
BOOK = {"title": "登记册", "sheets": [
    {"id": "facts", "name": "清点", "columns": COLS, "rows": [{"$id": "f1", "书名": "茶经", "册数": 2}]},
    {"id": "total", "name": "总册", "columns": COLS, "rows": [{"$id": "t1", "书名": "茶经", "册数": {"$expr": "清点/茶经/册数 * 2"}}]},
    {"id": "notes", "name": "手记", "columns": COLS, "rows": [{"$id": "n1", "书名": "水经注", "册数": 9}, {"$id": "n2", "书名": "合计", "册数": {"$expr": "总册/茶经/册数 + 手记/水经注/册数"}}]},
]}


def check(src, change=None):
    b = copy.deepcopy(BOOK)
    if change:
        change({s["id"]: s for s in b["sheets"]}, b)
    out = table_tool.table_check({"table": b, "expect": src})
    return next(c for c in out["checks"] if c["line"]), out


def test_nobody_reads_it_and_its_own_formulas_are_free():
    c, out = check("unread notes")
    assert c["verdict"] == "pass" and not c.get("na") and c["matched"] == ["手记"] and out["failed"] == []


@pytest.mark.parametrize("where,change", [
    ("总册/茶经/册数", lambda s, b: s["total"]["rows"][0].update(册数={"$expr": "清点/茶经/册数 + 手记/水经注/册数"})),
    ("总册/茶经/册数", lambda s, b: s["total"]["rows"][0].update(册数={"$expr": "@notes/n1.册数"})),
    ("总册/架上", lambda s, b: s["total"].update(columns=[*COLS, {"title": "架上", "type": "number", "formula": "册数 + total(notes.册数)"}])),
    ("总册/架上", lambda s, b: s["total"].update(columns=[*COLS, {"title": "架上", "type": "number", "formula": "sumif(notes.书名, 书名, notes.册数)"}])),
    ("汇总", lambda s, b: b["sheets"].append({"id": "sum", "name": "汇总", "columns": COLS, "derive": {"from": ["total", "notes"], "by": ["书名"], "agg": {"册数": "sum"}}})),
])
@pytest.mark.parametrize("src", ["unread notes", "unread 手记", "unread n*"])
def test_every_way_of_reading_it_is_caught(src, where, change):
    c, out = check(src, change)
    assert c["verdict"] == "fail" and c["where"] == [where]
    assert [f for f in out["failed"] if src in f] == [f"核对项“{src}”未满足：从手记取了数的 {where}"]


def test_several_sheets_may_be_named():
    c, _ = check("unread notes facts")
    assert c["verdict"] == "fail" and c["where"] == ["总册/茶经/册数"] and c["matched"] == ["清点", "手记"]


def test_absent_sheet_is_not_applicable():
    c, _ = check("unread gone")
    assert c["na"] is True and c["matched"] == []


@pytest.mark.parametrize("src", ["unread", "unread notes sheet=total", "unread notes except=total"])
def test_wrong_writing_is_refused(src):
    with pytest.raises(ExpectError):
        run_checks(table_tool._table({"table": copy.deepcopy(BOOK)}), src)


def test_sheet_line_does_not_leak_into_it():
    out = table_tool.table_check({"table": copy.deepcopy(BOOK), "expect": "sheet=total\nunread notes"})
    assert next(c for c in out["checks"] if c["line"])["verdict"] == "pass"
