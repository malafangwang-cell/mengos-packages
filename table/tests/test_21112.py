"""2.11.12：回执 origins 记到用了记录里的哪一栏；靠哪几栏配上、挑上的，也算用到；上方没有说的话，cover、rest 都不算。"""
import copy

import pytest

from fill import Line, way_to
from fill_plan import check
from table_tool import run
from test_2119_marks import EXAMPLE, T, filled, sheet
from test_fill import _of


def came(e, name, row, col, change=lambda p: None):
    e = copy.deepcopy(e)
    change(e)
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"], r
    return _of(r["output"], name, row, col)


def spec(p):
    return next(t for t in p["plan"]["tables"] if t["id"] == "list")


NAME = spec(EXAMPLE)["name"]


@pytest.mark.parametrize("y, b, way", [
    ({"a": 1}, "a", "/a"), ({"a": None}, "a", "/a"), ({"a": 1}, "b", ""), ({"a": {"b": 1}}, "a.b", "/a/b"), ({"a.b": 1}, "a.b", "/a.b"),
    ({"a": {"b": 1}}, "a.c", ""), ({"a": 1}, "a.b", ""), ({"a/b~": 1}, "a/b~", "/a~1b~0"), (Line(字="一段字"), "字", "")])
def test_where_a_column_is(y, b, way):
    assert way_to(y, b) == way


def test_a_cell_names_the_column_it_took_not_the_whole_record():
    """数量只用了件数那一栏，加上这种组的 only 挑它看的那一栏；名称那一格不牵连数量。"""
    got = came(EXAMPLE, NAME, 0, "数量")
    assert set(got) == {"/sources/2/block/0/count", "/sources/2/block/0/state"}
    assert "/sources/2/block/0/count" not in came(EXAMPLE, NAME, 0, "名称")


def test_the_columns_it_was_matched_by_count_as_used():
    """规格是从配上的那条文字来的：靠件名配的、看 state 合不合用，都算用到。"""
    got = set(came(EXAMPLE, NAME, 0, "规格"))
    assert {"/sources/1/block/0/件名", "/sources/1/block/0/state", "/sources/1/block/0/尺寸"} <= got
    assert "/sources/1/block/0" not in got and "/sources/1/block/0/text" not in got


def test_an_unusable_or_doubled_match_still_names_the_whole_record():
    def unread(e):
        e["sources"][1]["block"][0]["state"] = "odd"
    def twice(e):
        e["sources"][1]["block"].append(dict(e["sources"][1]["block"][0]))
    for change in (unread, twice):
        e = copy.deepcopy(EXAMPLE)
        change(e)
        out = run({"tool": "table.fill", "payload": e})["output"]
        assert any("/sources/1/block/0" in x["from"] for x in out["origins"])


def test_a_column_the_record_does_not_have_names_the_whole_record():
    def gone(e):
        del e["sources"][2]["block"][0]["drawing_no"]
    r = copy.deepcopy(EXAMPLE)
    gone(r)
    out = run({"tool": "table.fill", "payload": r})["output"]
    assert any("/sources/2/block/0" in x["from"] for x in out["origins"])


def test_every_place_it_names_is_there():
    """记下的每一处，入参里都真有。"""
    out, e = filled(("推断", "人答"), todraw=[{"part": "横档", "view": "侧视图", "fix": "补画", "rows": ["p2"]}])
    n = 0
    for p in {p for x in out["origins"] for p in x["from"] + x.get("absent", [])}:
        if p.startswith("/plan/"):
            continue
        v = e
        for k in p.split("/")[1:]:
            k = k.replace("~1", "/").replace("~0", "~")
            v = v[int(k)] if isinstance(v, list) else v[k]
        n += 1
    assert n > 10


def test_a_mark_whose_words_come_out_empty_was_not_told():
    """一条的话写出来是空的，上方没有说它：cover 要当它没有标过，rest 还要把它的行算进来。"""
    def rest(p):
        t = T(p, "list")
        t["marks"][0]["say"] = [{"if": {"入参.装箱": "没有"}, "say": "说不到的半句"}]
        t["marks"][1] = {"rest": True, "if": {"件.count": "有"}, "columns": ["数量"], "say": "另有 {n} 行。", "from": ["B4"]}
    out, _ = filled(("推断", "看到"), change=rest)
    assert sheet(out, "list")["banner"] == "另有 2 行。"


NAMED = "/sources/2/block/0/name"


def only_when(how):
    """件表来的那一行，写明什么时候才出；数量照旧只取件数那一栏。"""
    def go(e):
        x = next(x for x in spec(e)["rows"] if "each" in x)["rows"][0]
        x.update(how)
    return go


@pytest.mark.parametrize("how", [{"when": {"件.name": ["桌腿", "横档"]}}, {"unless": {"件.name": ["没有这一件"]}}])
def test_the_columns_that_let_the_row_out_count_as_used(how):
    """名字是推的、件数是量的，这一行只在“名字是某件”时才出：件数写在这一件名下，凭的也是名字。写进组的 only 也一样。"""
    def in_group(e):
        e["plan"]["groups"]["件"]["only"] = {"件.state": "matched", "件.name": ["桌腿", "横档"]}
    assert NAMED not in came(EXAMPLE, NAME, 0, "数量")
    got = came(EXAMPLE, NAME, 0, "数量", only_when(how))
    assert set(got) == {NAMED, "/sources/2/block/0/count", "/sources/2/block/0/state"} == set(came(EXAMPLE, NAME, 0, "数量", in_group))


def test_other_records_the_row_looked_at_are_not_added():
    """行的条件里看的读数、别的记录，这一格没有用到，照旧不添。"""
    got = came(EXAMPLE, NAME, 0, "数量", only_when({"when": {"读数.桌高": "有", "字.state": "read", "件.name": "有"}}))
    assert set(got) == {NAMED, "/sources/2/block/0/count", "/sources/2/block/0/state"}


def test_what_let_the_first_row_out_goes_with_the_row_made_from_it():
    """一行是从另一张表的一行来的：那一行凭什么出的，也跟过来。"""
    def second(e):
        only_when({"when": {"件.name": ["桌腿"]}, "seen": {"件名": "桌腿"}})(e)
        e["plan"]["groups"]["出了的"] = {"table": "list", "has": "seen"}
        e["plan"]["tables"][-1]["rows"].insert(0, {"each": "出了的", "rows": [{"say": "这一件数了几个", "where": "下料单", "source": "B2", "detail": "{件.count} 个", "from": ["B2"]}]})
    assert {NAMED, "/sources/2/block/0/count"} <= set(came(EXAMPLE, "问题表", 0, "依据", second))


# ---------------------------------------------------------------- row_free：写明不靠行的条件的那一列
def col(e, **more):
    next(c for c in spec(e)["columns"] if c["title"] == "数量").update(more)


@pytest.mark.parametrize("how", ["only", "when", "unless"])
def test_a_column_that_says_so_does_not_lean_on_the_row(how):
    """三种写法一个规矩：默认都算；写明 row_free 的那一列都不算，旁边的列照旧算。"""
    def go(e):
        if how == "only":
            e["plan"]["groups"]["件"]["only"] = {"件.state": "matched", "件.name": ["桌腿", "横档"]}
        else:
            only_when({how: {"件.name": ["桌腿" if how == "when" else "没有这一件"]}})(e)

    def free(e):
        go(e)
        col(e, row_free=True)
    assert NAMED in came(EXAMPLE, NAME, 0, "数量", go)
    assert came(EXAMPLE, NAME, 0, "数量", free) == ["/sources/2/block/0/count"]
    assert came(EXAMPLE, NAME, 0, "图号", free) == came(EXAMPLE, NAME, 0, "图号", go)


def test_what_the_cell_itself_looks_at_still_counts():
    """写了 row_free，填这一格时自己看过的名字照旧算。"""
    def go(e):
        only_when({"when": {"件.name": ["桌腿", "横档"]}})(e)
        x = next(x for x in spec(e)["rows"] if "each" in x)["rows"][0]
        x["count"] = [{"if": {"件.name": ["桌腿"]}, "pick": "件.count"}, {"pick": "件.count"}]
        col(e, row_free=True)
    assert NAMED in came(EXAMPLE, NAME, 0, "数量", go)


@pytest.mark.parametrize("bad", [False, 1, "true"])
def test_the_plan_check_tells_a_wrong_row_free(bad):
    e = copy.deepcopy(EXAMPLE)
    col(e, row_free=True)
    assert check(e["plan"]) == []
    col(e, row_free=bad)
    assert any("row_free 只能写 true" in x for x in check(e["plan"]))


# ---------------------------------------------------------------- tells：合条件的行，这一格要写明那几个字
GUESS = "件名是程序猜的"


def book(tail, tells=None):
    """下料单多一列“来处”，写着“读出”，后面接 tail；件名靠猜的行要写明。"""
    e = copy.deepcopy(EXAMPLE)
    c = {"title": "来处", "fill": [{"if": {"件.name": "有"}, "text": "读出" + tail}, {"const": ""}], "from": ["B2"],
         "tells": tells or [{"if": {"件.guess": ["guessed"]}, "has": GUESS}]}
    T(e["plan"], "list")["columns"].insert(-2, c)
    parts = next(x for x in e["sources"] if x["name"] == "件表")["block"]
    parts[0]["guess"], parts[1]["guess"] = "guessed", "read"
    return e


def fill(e):
    return run({"tool": "table.fill", "payload": e})


def test_a_guessed_name_must_be_told():
    assert fill(book("；" + GUESS))["ok"]
    r = fill(book(""))
    assert not r["ok"] and GUESS in r["error"]["message"] and "下料单/桌腿" in r["error"]["message"] and "这次没有写" in r["error"]["message"]


def test_a_blank_cell_and_other_rows_need_not_tell():
    e = book("")
    next(x for x in e["sources"] if x["name"] == "件表")["block"][0]["guess"] = "read"
    assert fill(e)["ok"]                                                      # 没有一行是猜的
    e = book("")
    T(e["plan"], "list")["columns"][-3]["fill"] = [{"if": {"件.guess": ["guessed"]}, "blank": "说不出来处"}, {"const": ""}]
    assert fill(e)["ok"]                                                      # 空着的格没有话要写明
    T(e["plan"], "list")["columns"][-3]["fill"] = [{"const": ""}]
    assert fill(e)["ok"]                                                      # 写了空字的，也是空着


def test_checking_changes_nothing_else():
    a, b = book("；" + GUESS), book("；" + GUESS)
    del b["plan"]["tables"][[t["id"] for t in b["plan"]["tables"]].index("list")]["columns"][-3]["tells"]
    x, y = fill(a)["output"], fill(b)["output"]
    assert {k: v for k, v in x.items() if k != "plan"} == {k: v for k, v in y.items() if k != "plan"}


@pytest.mark.parametrize("tells, said", [
    ([{"if": {"件.guess": ["guessed"]}}], "少写了 has"), ([{"has": "字"}], "至少写一样"), ({"has": "字"}, "要写成对象"),
    ([{"if": {"件.guess": ["guessed"]}, "has": " "}], "不能空"), ([{"if": {"没有这个.x": ["1"]}, "has": "字"}], "没有这个")])
def test_the_plan_check_tells_a_wrong_tells(tells, said):
    assert check(book("")["plan"]) == []
    assert any(said in x for x in check(book("", tells=tells)["plan"])), check(book("", tells=tells)["plan"])


@pytest.mark.parametrize("guess", ["guessed", "没见过的写法", None, "没有这一栏"])
def test_told_unless_it_was_read(guess):
    """反着写：除非是图上写的，都要写明；没见过的写法、空的、没有这一栏的，也拦得住。"""
    def go(tail, guess):
        e = book(tail, [{"if": {"件.name": "有"}, "unless": {"件.guess": ["read"]}, "has": GUESS}])
        parts = next(x for x in e["sources"] if x["name"] == "件表")["block"]
        parts[0]["guess"] = guess
        if guess == "没有这一栏":
            del parts[0]["guess"]
        return fill(e)
    assert check(book("", [{"if": {"件.name": "有"}, "unless": {"件.guess": ["read"]}, "has": GUESS}])["plan"]) == []
    assert not go("", guess)["ok"] and go("；" + GUESS, guess)["ok"] and go("", "read")["ok"]


@pytest.mark.parametrize("count, title", [
    ([{"pick": "件.count", "note": "照图上数的"}], "备注"),
    ([{"if": {"件.count": "有"}, "blank": "数不清"}], "缺数原因"),
    ([{"if": {"[单.桌腿/定]": "有"}, "blank": "数不清"}], "缺数原因")])                 # 引自己这一行的一格，没有用到那条记录
def test_what_it_says_in_other_columns_still_leans_on_the_row(count, title):
    """写了 row_free 的那一格，备注、缺数原因收进别的列，那几列照没有写时一样算。"""
    def go(e):
        only_when({"when": {"件.name": ["桌腿", "横档"]}})(e)
        next(x for x in spec(e)["rows"] if "each" in x)["rows"][0]["count"] = count
        spec(e)["columns"].insert(1, {"title": "定", "fill": [{"const": "甲"}], "from": ["B4"]})

    def free(e):
        go(e)
        col(e, row_free=True)
    assert NAMED in came(EXAMPLE, NAME, 0, title, go)
    assert set(came(EXAMPLE, NAME, 0, title, free)) == set(came(EXAMPLE, NAME, 0, title, go))
