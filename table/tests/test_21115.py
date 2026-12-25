"""2.11.15（试通用的最小一份）：填表回执带整本（book），出表的 table 写 filled 收它，出来的和照旧一张一张交的逐字节相同；另加的行接在后面，填好的行动不了。"""
import copy
import json
from pathlib import Path

import jsonschema
import pytest

from filled import BOOK, back
from table_tool import run
from test_2119_marks import filled, one_sentence, spot, table_of

REG = {u["tool_id"]: u["signature"] for u in json.loads((Path(__file__).resolve().parents[1] / "registration.json").read_text(encoding="utf-8"))["units"]}
ASK = {"$id": "m1", "问题": "桌脚的颜色没有说"}


@pytest.fixture(scope="module")
def made():
    return filled(("推断", "人答"), todraw=[spot("inferred", "p1"), spot("answered", "p2")], change=one_sentence)


def build(table, where):
    where.mkdir()
    r = run({"tool": "table.build", "payload": {"table": table, "formats": ["xlsx", "csv"]}, "workdir": str(where)})
    return r, {p.name: p.read_bytes() for p in where.iterdir()}


def by_hand(out, e):
    """照旧的交法：每张表的编号、名字、列和别的键照回执写，行一段一段引。"""
    t = table_of(out, e)
    for s, x in zip(t["sheets"], out["sheets"]):
        s.update(x.get("extra", {}))
    return t


def issues(out):
    return next(s for s in out["book"]["sheets"] if any("问题" == c["title"] for c in s["columns"]))


def test_the_whole_book_gives_the_same_bytes_as_sheet_by_sheet(made, tmp_path):
    out, e = made
    (a, fa), (b, fb) = build(by_hand(out, e), tmp_path / "a"), build({"filled": copy.deepcopy(out["book"])}, tmp_path / "b")
    assert a["ok"] and a == b and fa == fb and len(fa) >= 5


def test_places_in_the_book_are_places_in_the_receipt(made):
    out, _e = made
    assert out["book"]["schema"] == BOOK and [s["id"] for s in out["book"]["sheets"]] == [s["id"] for s in out["sheets"]]
    for s, x in zip(out["book"]["sheets"], out["sheets"]):
        assert "source" in x or s["parts"] == x["parts"]


def test_columns_the_sheet_has_no_room_for_are_left_out(tmp_path):
    """材料里多出来的栏（一串记录）整块搬进表时放不下，book 里不带。"""
    from test_fill import EXAMPLE
    e = copy.deepcopy(EXAMPLE)
    for y in next(x for x in e["sources"] if x["name"] == "读数")["block"]:
        y["用到的答话"] = [{"x": 1}]
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"] and "用到的答话" not in json.dumps(r["output"]["book"], ensure_ascii=False)
    assert build({"filled": r["output"]["book"]}, tmp_path / "a")[0]["ok"]


def test_a_row_of_ones_own_goes_after_the_filled_ones(made, tmp_path):
    out, _e = made
    s = issues(out)
    (a, fa), (b, fb) = build({"filled": out["book"]}, tmp_path / "a"), build({"filled": out["book"], "sheets": [{"id": s["id"], "rows": [ASK]}]}, tmp_path / "b")
    assert a["ok"] and b["ok"], b
    model = lambda fs: {x["id"]: x for x in json.loads(next(v for n, v in fs.items() if n.endswith(".table.json")))["sheets"]}      # noqa: E731
    a, b = model(fa), model(fb)
    assert b[s["id"]]["rows"][:-1] == a[s["id"]]["rows"] and ASK["问题"] in b[s["id"]]["rows"][-1].values()
    assert {k: v for k, v in a.items() if k != s["id"]} == {k: v for k, v in b.items() if k != s["id"]}


def test_a_sheet_of_ones_own_goes_last(made, tmp_path):
    out, _e = made
    own = {"id": "mine", "name": "另记", "columns": ["记"], "rows": [["一句"]]}
    r, _ = build({"title": "另起的标题", "filled": out["book"], "sheets": [own]}, tmp_path / "a")
    assert r["ok"] and r["output"]["title"] == "另起的标题" and [s["name"] for s in r["output"]["sheets"]] == [s["name"] for s in out["sheets"]] + ["另记"]


def first(b):
    return next(s for s in b["sheets"] if s["parts"] and "$id" in s["parts"][0][0])


@pytest.mark.parametrize("change, where, said", [
    (lambda b: {"filled": "x"}, "table.filled", "只收填表回执里的整本"),
    (lambda b: {"filled": {**b, "schema": "别的"}}, "table.filled", "只收填表回执里的整本"),
    (lambda b: {"filled": b, "rows": [["x"]]}, "table.rows", "最上一层就不写 rows"),
    (lambda b: {"filled": b, "sheet_order": ["x"]}, "table.sheet_order", "最上一层就不写 sheet_order"),
    (lambda b: {"filled": b, "notice": "都核对过"}, "table.notice", "照填表结果"),
    (lambda b: {"filled": b, "sheets": [{"id": first(b)["id"], "columns": ["x"]}]}, "table.sheets[0].columns", "照填表结果，不能改"),
    (lambda b: {"filled": b, "sheets": [{"id": first(b)["id"], "parts": first(b)["parts"]}]}, "table.sheets[0].parts", "照填表结果，不能改"),
    (lambda b: {"filled": b, "sheets": [{"id": first(b)["id"], "rows": [{"$id": first(b)["parts"][0][0]["$id"]}]}]}, "table.sheets[0].rows[0]", "已经填好，不能改"),
    (lambda b: {"filled": b, "sheets": [{"id": first(b)["id"], "rows": []}] * 2}, "table.sheets[1]", "写了两次"),
    (lambda b: {"filled": b, "sheets": [{"id": "mine", "name": first(b)["name"], "columns": ["x"], "rows": []}]}, "table.sheets[0].name", "重名"),
])
def test_what_is_filled_cannot_be_touched(made, tmp_path, change, where, said):
    r, _ = build(change(copy.deepcopy(made[0]["book"])), tmp_path / "a")
    assert not r["ok"] and r["error"]["where"] == where and said in r["error"]["message"], r


def test_a_row_that_would_change_a_filled_number_is_refused(tmp_path):
    book = {"schema": BOOK, "title": "单", "notice": "提示", "sheets": [
        {"id": "a", "name": "甲", "columns": [{"title": "名"}, {"title": "数", "type": "number"}], "parts": [[{"$id": "a1", "名": "柱", "数": 2}]]},
        {"id": "b", "name": "乙", "columns": [{"title": "名"}, {"title": "和", "type": "number"}], "parts": [[{"$id": "b1", "名": "总", "和": {"$expr": "甲/柱/数 * 3"}}]]}]}
    ok, _ = build({"filled": book, "sheets": [{"id": "a", "rows": [{"$id": "z", "名": "梁", "数": 5}]}]}, tmp_path / "a")
    assert ok["ok"], ok
    r, _ = build({"filled": book, "sheets": [{"id": "a", "rows": [{"$id": "z", "名": "柱", "数": 5}]}]}, tmp_path / "b")
    assert not r["ok"] and "变了数" in r["error"]["message"], r


def test_errors_point_to_where_they_were_written():
    way = [("table.filled.sheets[0]", ["table.filled.sheets[0].parts[0][0]", "table.sheets[1].rows[0]"]), ("table.sheets[0]", None)]
    assert back("table.sheets[0].rows[1][2]", way) == "table.sheets[1].rows[0][2]" and back("table.sheets[0].rows[0]", way) == "table.filled.sheets[0].parts[0][0]"
    assert back("table.sheets[1].rows[3]", way) == "table.sheets[0].rows[3]" and back("table.title", way) == "table.title" and back(None, way) is None


def test_the_contract(made):
    """filled 只收一条引用；写了它，标题、列都可以不写；没写的照旧要。整本不给模型看，工具说明里要写着怎么引。"""
    sig = REG["table.build"]["input_schema"]
    f = sig["properties"]["table"]["properties"]["filled"]
    assert f["x-mengos-ref-only"] is f["x-mengos-data"] is True
    ok = jsonschema.Draft202012Validator(sig).is_valid
    assert ok({"table": {"filled": {}, "sheets": [{"id": "a", "rows": [{"问": "x"}]}]}}) and ok({"table": {"filled": {}}})
    assert not ok({"table": {"sheets": [{"id": "a", "columns": ["x"]}]}}) and not ok({"table": {"title": "x", "sheets": [{"id": "a", "rows": []}]}})
    assert ok({"base": "r", "table": {"sheets": [{"id": "a", "rows": []}]}})
    out = REG["table.fill"]["output_schema"]
    jsonschema.validate(made[0], {**out, "required": [k for k in out["required"] if k != "files"]})
    assert out["properties"]["book"]["x-mengos-engine-only"] is out["properties"]["book"]["x-mengos-ref"] is True
    assert "#/book" in REG["table.fill"]["input_schema"]["description"]
