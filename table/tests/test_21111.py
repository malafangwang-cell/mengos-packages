"""2.11.11：打开时先停在哪一张（open）；只上色的一条不算核对过；单写一段的话也看 if；写错的共用话自查说；没出的表的 marks 也记没做到。"""
import copy
import io

import openpyxl
import pytest

from fill_plan import check
from model import BadInput, normalize
from render import to_view
from test_2119_marks import EXAMPLE, T, fill_four, filled, four, one_sentence, plan, sheet, spot, table_of
from xlsx_writer import to_xlsx

TWO = {"title": "本", "sheets": [{"id": i, "name": n, "columns": [{"title": "名"}], "rows": [["x"]], "banner": "上方有字"} for i, n in (("a", "甲"), ("b", "乙"))]}


def opened(book):
    t = normalize(book, True)
    return openpyxl.load_workbook(io.BytesIO(to_xlsx(t))).active.title, [s.get("open") for s in to_view(t)["sheets"]], normalize(t.to_json(), True).sha == t.sha


def test_it_opens_at_the_sheet_that_says_so():
    assert opened(TWO) == ("甲", [None, None], True)
    b = copy.deepcopy(TWO)
    b["sheets"][1]["open"] = True
    assert opened(b) == ("乙", [None, True], True)
    b["sheets"][1]["open"] = False
    assert opened(b) == ("甲", [None, None], True)


@pytest.mark.parametrize("a, b", [(True, True), (None, 1), (None, "true")])
def test_a_bad_open_is_refused(a, b):
    book = copy.deepcopy(TWO)
    book["sheets"][0]["open"], book["sheets"][1]["open"] = a, b
    with pytest.raises(BadInput, match="open"):
        normalize(book, True)


def test_the_plan_says_which_sheet_and_the_receipt_carries_it():
    out, e = filled(("推断", "看到"), change=lambda p: T(p, "list").update(open=True))
    assert [s["id"] for s in out["sheets"] if s.get("extra", {}).get("open")] == ["list"]
    book = table_of(out, e)
    for x, y in zip(book["sheets"], out["sheets"]):
        x.update(y.get("extra", {}))
    assert opened(book)[0] == sheet(out, "list")["name"]


@pytest.mark.parametrize("change, said", [
    (lambda p: [t.update(open=True) for t in p["tables"][:2]], "只能先停在一张表"),
    (lambda p: T(p, "list").update(open=1), "open 只能写 true"),
    (lambda p: T(p, "box{k}").update(open=True), "open 只能写 true"),
    (lambda p: T(p, "list").update(caption="no_such_word"), "words 里没有“no_such_word”"),
])
def test_the_plan_check_tells(change, said):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    assert check(p) == []
    change(p)
    assert any(said in x for x in check(p)), check(p)


def test_a_mark_that_only_colours_does_not_cover(monkeypatch):
    import test_2119_marks as X

    def silent(p):
        four(p)
        T(p, "list")["marks"][3].pop("say")
        T(p, "list")["marks"][3]["style"] = {"fill": "浅黄"}
    todraw = [spot("inferred", "p1")]
    how = (("推断", "看到"), ("推断：图上没画", "读出：图上数的"))
    assert fill_four(*how, todraw)["ok"]
    monkeypatch.setattr(X, "four", silent)
    r = fill_four(*how, todraw)
    assert not r["ok"] and "这样写了、没有标的行" in r["error"]["message"]


def test_a_note_written_alone_keeps_its_condition():
    def note(v):
        def change(p):
            next(e for e in T(p, "list")["rows"] if "each" in e)["rows"][0]["notes"] = [{"if": {"件.basis.count": [v]}, "say": "带条件的一句"}]
        return change
    rows = lambda v: [y.get("备注") or "" for p in sheet(filled(("推断", "看到"), change=note(v))[0], "list")["parts"] for y in p]      # noqa: E731
    assert ["带条件的一句" in x for x in rows("推断")][:2] == [True, False]
    assert not any("带条件的一句" in x for x in rows("从来没有的"))


def test_marks_of_a_sheet_that_is_not_there_are_listed():
    def gone(p):
        one_sentence(p)
        T(p, "todraw")["marks"] = [{"if": {"补.part": "有"}, "columns": ["件"], "say": "{n} 处", "from": ["B5"]}]
    out, _ = filled(("看到", "看到"), change=gone)
    assert "todraw/marks/1" in [n["item"] for n in out["not_applied"]]
