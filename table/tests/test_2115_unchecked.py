"""2.11.5：只在给空的步子的条件里看过、又没读到的读数，是核对没做成，写进 origins 的 absent；会改变给出来的是哪个数的，仍写在 from。样本是书桌的下料单，内容和真图无关。"""
import pytest

from test_fill import HALVES, PLAN, Out, T, two_ways

# 图上没标整腿长：拿它核的那一行就没有出，核对做不成
SAME = {"name": "对一遍", "value": [{"expr": "[整腿长] - [上半截]"}], "when": {"读数.整腿长": "有"}, "from": ["B2"]}
CHECK = {"if": {"[对一遍]": ["1"]}, "blank": "和整腿长对不上"}
CHECKED = {"name": "核过的", "value": [CHECK, {"read": "上半截"}], "from": ["B2"]}                    # 没核成，照给上半截


def leg(*steps, rows=(), change=None):
    """桌腿长照 steps 填，另加几行 → (用到哪几条读数, 另列着哪几条, 值)。"""
    first, more = two_ways(*steps, rows=rows)
    def plan(p):
        first(p)
        if change:
            change(p)
    o = Out(plan, more)
    n = next(i for i, s in enumerate(o.receipt["sheets"]) if s["id"] == "calc")
    at, r = next((f"/sheets/{n}/parts/0/{i}", r) for i, r in enumerate(o.rows("calc")) if r["项名"] == "桌腿长")
    e = next((e for e in o.receipt["origins"] if at in e["at"] or at + "/值" in e["at"]), {"from": []})
    called = lambda ptr: o.material["sources"]["读数"][int(ptr.rsplit("/", 1)[1])]["name"] if "/block/" in ptr else ptr       # noqa: E731
    return {called(x) for x in e["from"]}, {called(x) for x in e.get("absent", [])}, r.get("值")


@pytest.mark.parametrize("give, used", [({"read": "上半截"}, {"上半截"}), ({"expr": "[上半截]"}, {"上半截"}), (HALVES, {"上半截", "下半截"})])
@pytest.mark.parametrize("check", [{"if": {"读数.整腿长": "有"}, "blank": "有整的就不拼"}, CHECK, {"if": {"any": [{"[对一遍]": ["1"]}, {"[对一遍]": ["2"]}]}, "blank": "对不上"}])
def test_a_check_that_could_not_be_done_is_listed_apart(check, give, used):
    """核对要用的数没读到：照给数，来处只算给数用到的，没读到的那一个另列。"""
    got, gone, value = leg(check, give, rows=[SAME])
    assert (got, gone) == (used, {"整腿长"}) and value is not None


def test_a_check_that_was_done_no_longer_counts():
    """核对要用的数读到了、没有拦下：原来都算用到，设计线 2026-12-23 16:05 改定不算（2.11.13，细处在 test_21113.py）。"""
    assert leg({"if": {"[下半截]": ["1"]}, "blank": "对不上"}, {"read": "上半截"})[:2] == ({"上半截"}, set())


@pytest.mark.parametrize("steps", [
    [CHECK, {"if": {"读数.整腿长": "空"}, "read": "上半截"}, {"read": "下半截"}],                      # 给数的步子也看了它
    [{"if": {"读数.整腿长": "有"}, "read": "下半截"}, CHECK, {"read": "上半截"}],
    [CHECK, {"if": {"any": [{"[对一遍]": ["2"]}, {"读数.上半截": "有"}]}, "read": "上半截"}],
    [CHECK, {"read": "整腿长"}, {"expr": "[上半截] + 0"}],                              # 先取它、没取到，拿 0 顶替的
])
def test_a_reading_that_picks_the_way_counts_as_used(steps):
    got, gone, value = leg(*steps, rows=[SAME])
    assert "整腿长" in got and gone == set() and value is not None


def test_a_shared_way_chosen_by_it_counts_as_used():
    """走不走共用的那几步，也是选路。"""
    def shared(p):
        p.setdefault("shared", {})["整的"] = [{"read": "下半截"}]
    got, gone, _ = leg({"if": {"读数.整腿长": "有"}, "use": "整的"}, CHECK, {"read": "上半截"}, rows=[SAME], change=shared)
    assert "整腿长" in got and gone == set()


def test_it_stays_apart_when_the_number_is_passed_on():
    """拿这个数接着算：用到的还是给数的那几处，没核成的照样另列。"""
    assert leg({"expr": "[核过的] + [下半截]"}, rows=[SAME, CHECKED])[:2] == ({"上半截", "下半截"}, {"整腿长"})


@pytest.mark.parametrize("steps", [
    [{"if": {"[核过的]": "空"}, "read": "下半截"}, {"expr": "[核过的]"}],                              # 那一格核不上会空，空了就走别的路：给出来的是哪个数跟着变
    [{"if": {"[核过的]": "有"}, "read": "下半截"}, {"read": "上半截"}],
])
def test_a_way_picked_by_a_checked_cell_counts_as_used(steps):
    got, gone, value = leg(*steps, rows=[SAME, CHECKED])
    assert "整腿长" in got and gone == set() and value is not None


def test_a_row_that_depends_on_a_checked_cell_counts_it():
    """有没有这一行看着那一格空不空：别处加哪几项、走哪一步会跟着变，算用到。"""
    row = {"name": "垫", "value": [{"read": "下半截"}], "when": {"[核过的]": "有"}, "from": ["B2"]}
    got, gone, _ = leg({"expr": "[垫] + [上半截]"}, rows=[SAME, CHECKED, row])
    assert got == {"上半截", "下半截", "整腿长"} and gone == set()


def test_nothing_on_the_sheets_changes():
    """只改来处怎么写：表上那一格照旧是给数的那一步写的，原样例的整本一格不变。"""
    first, more = two_ways(CHECK, HALVES, rows=[SAME, CHECKED])
    row = next(r for r in Out(first, more).rows("calc") if r["项名"] == "桌腿长")
    first, more = two_ways(HALVES, rows=[SAME, CHECKED])
    assert row == next(r for r in Out(first, more).rows("calc") if r["项名"] == "桌腿长")
    assert T(PLAN, "calc") and not any("~" in x for e in Out().receipt["origins"] for x in e["from"] + e.get("absent", []))


# ---------------------------------------------------------------- 审核线二找的五种反例：整腿长读到 725，给出来的就是另一个数
WHOLE = "整腿长"
LOOK = {"if": {"读数.整腿长": "有", "件.state": ["别的"]}, "blank": "复核不过"}      # 整腿长没读到，这一步就不走
OTHER = {"in": "规格文字", "called": ["件名"], "by": [{"same": "{读数.整腿长}"}]}


def part(whole, *steps, links=None, shared=None, again=None):
    """下料单里桌腿那一行的数量照 steps 填；again 再加一列“再取” → (那一列的值, 整腿长算用到、另列着、只拿来核过，还是没提)。"""
    def plan(p):
        T(p, "calc")["rows"].insert(0, {"name": WHOLE, "value": [{"read": WHOLE}], "from": ["B2"]})
        T(p, "list")["rows"][0]["rows"][0]["count"] = list(steps)
        T(p, "list")["links"].update(links or {})
        if shared:
            p["shared"] = shared
        if again:
            T(p, "list")["columns"].insert(-2, {"title": "再取", "type": "number", "fill": again, "from": ["B4"]})

    def more(m):
        m["sources"]["读数"].append({"$id": "t0", "name": WHOLE, "how": WHOLE, "state": "read" if whole else "empty", "where": "图上没标", "value": whole})
        for i, r in enumerate(m["sources"]["件表"]):
            r["big"] = 70 + i
        m["sources"]["规格文字"] += [{"$id": "s8", "text": "甲", "state": "read", "件名": "725", "数": 31}, {"$id": "s9", "text": "乙", "state": "read", "件名": "桌腿乙", "数": 32}]
    o = Out(plan, more)
    n = next(i for i, s in enumerate(o.receipt["sheets"]) if s["id"] == "list")
    i, r = next((i, r) for i, r in enumerate(o.rows("list")) if r["名称"] == "桌腿")
    at, col, last = f"/sheets/{n}/parts/0/{i}", "再取" if again else "数量", f"/sources/0/block/{len(o.material['sources']['读数']) - 1}"
    e = next(e for e in o.receipt["origins"] if at in e["at"] or f"{at}/{col}" in e["at"])
    return r.get(col), "用到" if last in e["from"] else "另列" if last in e.get("absent", []) else "核过" if last in e.get("checked", []) else "没提"


def test_the_plain_case_is_let_through():
    assert part(None, LOOK, {"pick": "件.count"}) == (4, "另列") and part(725, LOOK, {"pick": "件.count"}) == (4, "核过")      # 读到了、没拦下，也不算用到（2.11.13）


@pytest.mark.parametrize("with_it, steps, more", [
    (70, [{"if": {"读数.整腿长": "有"}, "use": "大的"}, {"pick": "件.count"}], {"shared": {"大的": [{"pick": "件.big"}]}}),                        # 走不走共用的那几步
    (31, [{"pick": "另.数"}], {"links": {"另": {**OTHER, "by": [*OTHER["by"], {"same": "{@name}乙"}]}}}),                                   # 配哪条记录，配不上换一种叫法
    (31, [{"pick": "另.数"}, {"pick": "件.count"}], {"links": {"另": OTHER}}),                                                             # 前一步照它去配，没配上
    ({"$expr": "读数表/t0/value"}, [{"read": WHOLE}, {"pick": "件.count"}], {}),                                                           # 前一步直接读它
    (70, [{"pick": "件.count"}], {"again": [{"if": {"[单.@name/数量]": "有"}, "pick": "件.count"}, {"pick": "件.big"}]}),                      # 下一格看这一格有没有数
])
def test_a_reading_that_would_change_the_number_counts_as_used(with_it, steps, more):
    look = {"if": {"读数.整腿长": "有"}, "blank": "另有写法"} if "again" in more else LOOK
    without, said = part(None, look, *steps, **more)
    assert part(725, look, *steps, **more)[0] == with_it != without and said == "用到"


@pytest.mark.parametrize("give", [{"expr": "[定.桌面厚]"}, {"expr": "1"}])
def test_a_number_from_the_pack_does_not_gain_by_it(give):
    """给出来的是域包自己写的定值：没有料里的来处，没核成的那一处仍算用到，不会因为少记一处反而显得有出处。"""
    got, gone, value = leg({"if": {"读数.整腿长": "有"}, "blank": "有整的就不用定值"}, give)
    assert "整腿长" in got and gone == set() and value is not None


def test_a_check_against_a_row_that_did_not_come_out_leaves_the_cell_blank():
    """条件写成算式、引到没有出的行：这一格照旧空着，来处照旧算。"""
    got, gone, value = leg({"if": "[对一遍] > 0", "blank": "对不上"}, {"read": "上半截"}, rows=[SAME])
    assert value is None and gone == set()


@pytest.mark.parametrize("fill", [[{"text": "{[核过的]?没有}"}], [{"text": "{[核过的]}"}, {"text": "没有"}]])
def test_words_put_in_when_a_checked_cell_is_blank_count_as_picked_by_it(fill):
    """那一格空着就换成别的字：也是照它选的。"""
    def plan(p):
        first(p)
        T(p, "calc")["columns"].insert(2, {"title": "说明", "fill": fill, "from": ["B2"]})
    first, more = two_ways({"read": "上半截"}, rows=[SAME, CHECKED])
    o = Out(plan, more)
    whole = next(i for i, r in enumerate(o.material["sources"]["读数"]) if r["name"] == WHOLE)
    said = [e for e in o.receipt["origins"] if any(a.endswith("/说明") for a in e["at"])]
    assert said and all(f"/sources/0/block/{whole}" in e["from"] for e in said)
