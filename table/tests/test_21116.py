"""2.11.16：整本填好的表，核对、导出也收，和一张一张交的逐字节相同；清单写了 closed 的表不收另写的行；回执逐格写来处和自称的等级。"""
import copy
import json
from pathlib import Path

import jsonschema
import pytest

from fill_plan import check
from filled import book_of
from table_tool import run
from test_21115 import ASK, by_hand, issues
from test_2119_marks import filled, one_sentence, plan, spot
from test_fill import EXAMPLE

REG = {u["tool_id"]: u["signature"] for u in json.loads((Path(__file__).resolve().parents[1] / "registration.json").read_text(encoding="utf-8"))["units"]}
SAID = {"title": "来处", "fill": [{"if": {"件.basis.count": ["推断"]}, "text": "推断：照规矩"}, {"if": {"件.basis.count": ["人答"]}, "text": "照人答的"}, {"text": "读出：件表"}],
        "from": ["B4"], "grade": {"of": "数量", "proved": ["读出"], "inferred": ["推断"]}}


def table(p, i):
    return next(t for t in p["tables"] if t["id"] == i)


def graded(p):
    one_sentence(p)
    table(p, "list")["columns"].insert(-2, copy.deepcopy(SAID))
    table(p, "list")["closed"] = table(p, "readings")["closed"] = True      # 2.11.18：写了 grade 的表要写 closed
    table(p, "readings")["columns"][2]["grade"] = {"of": ["读数"], "proved": ["read"], "inferred": ["guess"]}


def shut(p):
    one_sentence(p)
    table(p, "list")["closed"] = True


def make(change=one_sentence, basis=("推断", "人答")):
    return filled(basis, todraw=[spot("inferred", "p1"), spot("answered", "p2")], change=change)


def call(tool, payload, where):
    where.mkdir()
    return run({"tool": tool, "payload": payload, "workdir": str(where)}), {p.name: p.read_bytes() for p in where.iterdir()}


EXPECT = "columns 序号 名称 sheet=下料单\ntotal 数量 sum=6 sheet=下料单\nnonempty * sheet=下料单\nunique 问题 sheet=问题表"


@pytest.mark.parametrize("tool, more", [("table.check", {"expect": EXPECT}), ("table.check", {}), ("table.export", {"formats": ["xlsx", "csv", "md", "json"]})])
def test_checked_and_exported_the_same_as_sheet_by_sheet(tmp_path, tool, more):
    out, e = make()
    a, b = call(tool, {"table": by_hand(out, e), **more}, tmp_path / "a"), call(tool, {"table": {"filled": out["book"]}, **more}, tmp_path / "b")
    assert a[0]["ok"] and a == b and a[1]


def test_a_built_table_can_be_checked_and_exported_from_its_record(tmp_path):
    """交付物的产出记录里写的是整本，核对、导出照样取得出表。"""
    out, e = make()
    s = issues(out)
    whole, hand = {"filled": out["book"], "sheets": [{"id": s["id"], "rows": [ASK]}]}, by_hand(out, e)
    next(x for x in hand["sheets"] if x["id"] == s["id"])["rows"] = [*next(x for x in hand["sheets"] if x["id"] == s["id"])["rows"], ASK]
    record = lambda t: {"tool": "table.build", "args": {"table": t, "name": "单"}}      # noqa: E731
    for tool, more in (("table.check", {"expect": EXPECT}), ("table.export", {"formats": ["xlsx", "csv"]})):
        a, b = call(tool, {"object": record(hand), **more}, tmp_path / f"a{tool}"), call(tool, {"object": record(whole), **more}, tmp_path / f"b{tool}")
        assert a[0]["ok"] and a == b


BOOK = {"schema": "mengos.table.filled/1", "title": "单", "notice": "提示", "closed": False, "sheets": [
    {"id": "a", "name": "甲", "columns": [{"title": "名"}, {"title": "数", "type": "number", "required": True}, {"title": "缺数原因"}],
     "parts": [[{"$id": "a1", "名": "柱", "数": 2}], [{"$id": "a2", "名": "梁", "缺数原因": "数空：图上没有标"}]]}]}


def test_a_blank_with_a_reason_is_told_where_it_was_written(tmp_path):
    """填好的行指到整本里，自己另写的行指到自己写的地方。"""
    mine = {"$id": "z", "名": "板", "缺数原因": "数空：等人确认"}
    ask = {"table": {"filled": BOOK, "sheets": [{"id": "a", "rows": [mine]}]}, "expect": "result 数 reason=缺数原因 sheet=甲"}
    plain = {"title": "单", "notice": "提示", "sheets": [{**{k: v for k, v in BOOK["sheets"][0].items() if k != "parts"}, "rows": [y for p in BOOK["sheets"][0]["parts"] for y in p] + [mine]}]}
    a, b = (call("table.check", x, tmp_path / n)[0] for n, x in (("a", {**ask, "table": plain}), ("b", ask)))
    assert a["ok"] and b["ok"], (a, b)
    assert [x["row"] for x in a["output"]["blank_reasoned"]] == ["/table/sheets/0/rows/1", "/table/sheets/0/rows/2"]
    assert [x["row"] for x in b["output"]["blank_reasoned"]] == ["/table/filled/sheets/0/parts/1/0", "/table/sheets/0/rows/0"]
    rest = lambda o: {**o["output"], "files": None, "blank_reasoned": [{**x, "row": None} for x in o["output"]["blank_reasoned"]]}      # noqa: E731
    assert rest(a) == rest(b)


def test_a_closed_sheet_takes_no_more_rows(tmp_path):
    out, _ = make(shut)
    assert [s["id"] for s in out["sheets"] if s.get("closed")] == [s["id"] for s in out["book"]["sheets"] if s.get("closed")] == ["list"] and out["book"]["closed"] is False
    ask = lambda **kw: {"table": {"filled": out["book"], "sheets": [{"id": "list", **kw}]}}      # noqa: E731
    r, _ = call("table.build", ask(rows=[{"$id": "z", "名称": "柱", "数量": 999}]), tmp_path / "a")
    assert not r["ok"] and r["error"]["where"] == "table.sheets[0].rows" and "不收另写的行" in r["error"]["message"]
    r, _ = call("table.build", ask(closed=False), tmp_path / "b")
    assert not r["ok"] and "不能改" in r["error"]["message"] and "只写 id 和 rows" not in r["error"]["message"]
    s = issues(out)
    ok, _ = call("table.build", {"table": {"filled": out["book"], "sheets": [{"id": "list", "rows": []}, {"id": s["id"], "rows": [ASK]}, {"id": "mine", "name": "另记", "columns": ["记"], "rows": [["一句"]]}]}}, tmp_path / "c")
    assert ok["ok"], ok


def test_a_closed_book_takes_no_more_sheets(tmp_path):
    out, _ = make(lambda p: (one_sentence(p), p.update(closed=True)))
    assert out["book"]["closed"] is True and not any("closed" in s for s in out["book"]["sheets"])
    r, _ = call("table.build", {"table": {"filled": out["book"], "sheets": [{"id": "mine", "name": "另记", "columns": ["记"], "rows": [["一句"]]}]}}, tmp_path / "a")
    assert not r["ok"] and r["error"]["where"] == "table.sheets[0]" and "不收另加的表" in r["error"]["message"]
    assert call("table.build", {"table": {"filled": out["book"], "sheets": [{"id": issues(out)["id"], "rows": [ASK]}]}}, tmp_path / "b")[0]["ok"]


def test_closing_changes_nothing_that_is_filled():
    a, b = make()[0], make(lambda p: (shut(p), p.update(closed=True)))[0]
    drop = lambda o: {k: [{a: c for a, c in s.items() if a != "closed"} for s in v] if k == "sheets" else v for k, v in o.items() if k not in ("plan", "book", "closed")}      # noqa: E731
    assert drop(a) == drop(b) and drop(a["book"]) == drop(b["book"])


def test_what_each_number_claims_to_be():
    out, _ = make(graded)
    got = {c["level"]: c["at"] for c in out["claims"]}
    n = next(i for i, s in enumerate(out["sheets"]) if s["id"] == "list")
    rows = [(f"/sheets/{n}/parts/{i}/{j}/数量", y) for i, p in enumerate(out["sheets"][n]["parts"]) for j, y in enumerate(p)]
    want = {"proved": [], "inferred": [], "unsaid": []}
    for at, y in rows:
        if y.get("数量") is not None:
            want["proved" if y.get("来处", "").startswith("读出") else "inferred" if y.get("来处", "").startswith("推断") else "unsaid"].append(at)
    assert want["inferred"] and want["unsaid"]
    book = [(f"/book/sheets/0/parts/0/{j}/value", y) for j, y in enumerate(out["book"]["sheets"][0]["parts"][0])]
    for at, y in book:
        if y.get("value") is not None:
            want["proved" if y["state"] == "read" else "unsaid"].append(at)
    assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in want.items() if v}
    assert not any("grade" in c for s in out["sheets"] for c in s["columns"])


def test_nothing_is_claimed_when_the_plan_does_not_say():
    assert make()[0]["claims"] == []


def pointed(o, ptr):
    for k in ptr[1:].split("/"):
        o = o[int(k) if isinstance(o, list) else k.replace("~1", "/").replace("~0", "~")]
    return o


def test_a_block_moved_whole_says_where_each_cell_came_from():
    out, e = make()
    by = {at: x["from"] for x in out["origins"] for at in x["at"]}
    n = 0
    for i, s in enumerate(out["book"]["sheets"]):
        if "source" in out["sheets"][i]:
            for j, y in enumerate(s["parts"][0]):
                for k, v in y.items():
                    at = f"/book/sheets/{i}/parts/0/{j}/{k}"
                    if k[0] != "$" and v not in (None, ""):
                        (ptr,) = by[at]
                        assert pointed(e, ptr) == v == pointed(out, at)
                        n += 1
                    else:
                        assert at not in by
    assert n > 10


def test_a_block_moved_in_two_pieces_points_into_the_right_one():
    e = copy.deepcopy(EXAMPLE)
    one = next(x for x in e["sources"] if x["name"] == "读数")
    a, b = one["block"][:3], one["block"][3:]
    i = e["sources"].index(one)
    e["sources"][i:i + 1] = [{"name": "读数", "block": a}, {"name": "读数", "block": b}]
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"], r
    got = {x["at"][0]: x["from"] for x in r["output"]["origins"] if x["at"][0].startswith("/book/")}
    assert got["/book/sheets/0/parts/0/3/name"] == [f"/sources/{i + 1}/block/0/name"]


@pytest.mark.parametrize("change, said", [
    (lambda p: p.update(closed=False), "closed：只能写 true"),
    (lambda p: table(p, "list").update(closed="是"), "closed 只能写 true"),
    (lambda p: table(p, "list")["columns"][-3].pop("grade"), None),
    (lambda p: table(p, "list")["columns"][-3]["grade"].pop("inferred"), "少写了 inferred"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(proved=[]), "不能空"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(proved="读出"), "不能空"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(inferred=["读出但是推的"]), "分不开"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(of="来处"), "别的列"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(of=["没有这列"]), "别的列"),
    (lambda p: table(p, "list")["columns"][-3]["grade"].update(of="备注"), "不是照填法填的"),
    (lambda p: table(p, "list")["columns"][1].update(grade={"of": "数量", "proved": ["甲"], "inferred": ["乙"]}), "两列的 grade"),
])
def test_the_plan_is_checked(change, said):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    graded(p)
    assert check(p) == []
    change(p)
    bad = check(p)
    assert bad == [] if said is None else any(said in x for x in bad), bad


def test_the_contract():
    out, _ = make(lambda p: (graded(p), shut(p)))
    schema = REG["table.fill"]["output_schema"]
    jsonschema.validate(out, {**schema, "required": [k for k in schema["required"] if k != "files"]})
    mark = schema["properties"]["book"]["properties"]["sheets"]["items"]["properties"]["parts"]["x-mengos-derived-rows"]
    assert mark["under"] == "/book" and mark["claims"] == {"list": "/claims", "at": "at", "level": "level"}
    assert schema["properties"]["claims"]["x-mengos-engine-only"] is True
    for t, more in (("table.check", {}), ("table.export", {"formats": ["csv"]})):
        sig = REG[t]["input_schema"]
        f = sig["properties"]["table"]["properties"]["filled"]
        assert f["x-mengos-ref-only"] is f["x-mengos-data"] is True
        ok = jsonschema.Draft202012Validator(sig).is_valid
        assert ok({"table": {"filled": {}}, **more}) and ok({"table": {"filled": {}, "sheets": [{"id": "a", "rows": []}]}, **more})
        assert ok({"table": {"title": "x", "sheets": [{"columns": ["x"], "rows": []}]}, **more})
        assert not ok({"table": {"sheets": [{"columns": ["x"]}]}, **more}) and not ok({"table": {"title": "x", "sheets": [{"id": "a", "rows": []}]}, **more})


def test_every_top_key_is_always_written():
    """改一版时整本按键合并：没写 closed 的也要写出假的，不然旧的留着。"""
    assert set(book_of({"title": "x", "notice": "", "sheets": []}, {})) == {"schema", "title", "notice", "closed", "sheets"}
