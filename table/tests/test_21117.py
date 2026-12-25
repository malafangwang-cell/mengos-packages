"""2.11.17：核对条目里每一格直接写它在入参里的位置；清单写明是约定的定值，用了它的格在来处里说明。"""
import copy

import pytest

from fill_plan import check
from table_tool import run
from test_21116 import BOOK, pointed
from test_fill import EXAMPLE

COLS = [{"title": "名称"}, {"title": "数量", "type": "number", "count": True}, {"key": "w", "title": "单重", "type": "number"}, {"title": "总重", "type": "number"}]


def places(table, expect, **more):
    r = run({"tool": "table.check", "payload": {"table": table, "expect": expect, **more}})
    assert r["ok"], r
    return [p for c in r["output"]["checks"] for p in [*([c["cells"]["target"]] if c.get("cells", {}).get("target") else []), *c.get("cells", {}).get("reads", []), *c.get("inputs", [])]]


def test_each_cell_is_told_where_it_was_written():
    t = {"title": "单", "sheets": [{"id": "a", "name": "甲", "columns": COLS, "rows": [
        {"$id": "r1", "名称": "柱", "$count": {"数量": 2}, "单重": 3, "总重": {"$expr": "甲/柱/数量 * 甲/柱/单重"}},
        {"$id": "r2", "名称": "梁/横", "数量": 5, "w": 4, "总重": 20}]}]}
    got = {p["label"]: p["at"] for p in places(t, "cell 甲/柱/总重 = 甲/柱/数量 * 甲/柱/单重\ncell 甲/r2/总重 = 甲/r2/数量 * 甲/r2/单重")}
    assert {at for at in got.values()} == {"/table/sheets/0/rows/0/总重", "/table/sheets/0/rows/0/$count/数量", "/table/sheets/0/rows/0/单重",
                                           "/table/sheets/0/rows/1/总重", "/table/sheets/0/rows/1/数量", "/table/sheets/0/rows/1/w"}
    for at in got.values():
        assert pointed({"table": t}, at) is not None


def test_rows_written_as_lists_and_a_key_with_a_slash():
    t = {"title": "单", "columns": [{"title": "名"}, {"title": "数", "type": "number"}], "rows": [["甲", 1], ["乙", 2]]}
    assert [p["at"] for p in places(t, "cell 单/乙/数 = 2")] == ["/table/rows/1/1"]
    d = {"title": "单", "columns": [{"title": "名"}, {"title": "件/套", "type": "number"}], "rows": [{"名": "甲", "件/套": 1}, {"名": "乙"}]}
    from model import _cell_pointer, normalize
    sh = normalize(d).sheets[0]
    assert _cell_pointer(sh, d["rows"][0], 1) == _cell_pointer(sh, d["rows"][1], 1) == "/件~1套"      # 没有写的，指到该写的键
    assert _cell_pointer(sh, ["甲", 1], 1) == "/1" and _cell_pointer(sh, ["甲"], 1) == ""


def test_the_whole_book_and_what_is_added_to_it():
    """填好的行、接在后面的行、另加的表，各指到各自写的地方。"""
    ask = {"filled": BOOK, "sheets": [{"id": "own", "name": "另记", "columns": ["名", {"title": "数", "type": "number"}], "rows": [["丙", 9]]}, {"id": "a", "rows": [{"$id": "z", "名": "板", "数": 7}]}]}
    got = [p["at"] for p in places(ask, "cell 甲/柱/数 = 2\ncell 甲/板/数 = 7\ncell 另记/丙/数 = 9")]
    assert got == ["/table/filled/sheets/0/parts/0/0/数", "/table/sheets/1/rows/0/数", "/table/sheets/0/rows/0/1"]
    assert [pointed({"table": ask}, at) for at in got] == [2, 7, 9]


def test_sheet_order_does_not_move_the_places():
    one = lambda i, v: {"id": i, "name": i, "columns": ["名", {"title": "数", "type": "number"}], "rows": [["甲", v]]}      # noqa: E731
    t = {"title": "单", "sheets": [one("a", 1), one("b", 2)], "sheet_order": ["b", "a"]}
    assert [pointed({"table": t}, p["at"]) for p in places(t, "cell a/甲/数 = 1\ncell b/甲/数 = 2")] == [1, 2]


def assumed(mark):
    e = copy.deepcopy(EXAMPLE)
    for c in e["plan"]["constants"]:
        if mark:
            c["assumed"] = True
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"], r
    return r["output"], e


def test_a_number_that_leans_on_a_convention_says_so():
    a, b = assumed(False)[0], assumed(True)[0]
    assert not any("assumed" in x for x in a["origins"])
    with_it = [x for x in b["origins"] if "assumed" in x]
    assert with_it and all(x["assumed"] == [f for f in x["from"] if f.startswith("/plan/constants/")] for x in with_it)
    assert not any(f.startswith("/plan/constants/") for x in b["origins"] if "assumed" not in x for f in x["from"])
    drop = lambda o: {**o, "plan": None, "origins": [{k: v for k, v in x.items() if k != "assumed"} for x in o["origins"]]}      # noqa: E731
    assert drop(a) == drop(b)


@pytest.mark.parametrize("bad", [False, "是"])
def test_the_mark_can_only_be_true(bad):
    p = copy.deepcopy(EXAMPLE["plan"])
    p["constants"][0]["assumed"] = bad
    assert any("assumed 只能写 true" in x for x in check(p))
