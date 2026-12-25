"""2.11.13：只会让格空着的核对，看过的不算这一格的来处，通过、拦下都一样，写在 origins 的 checked；选路的、行的条件、空着的原因，照旧算。"""
import pytest

from test_2115_unchecked import part
from test_21112 import EXAMPLE, NAME, came, only_when, spec
from test_fill import Out, two_ways

PASS = {"if": {"[下半截]": ["1"]}, "blank": "对不上"}                       # 下半截读到了，不是 1：通过
STOP = {"if": {"[下半截]": "有"}, "blank": "对不上：{[下半截]}"}            # 拦下，原因里写着那个数
CHECKED = {"name": "核过的", "value": [PASS, {"read": "上半截"}], "from": ["B2"]}


def of(*steps, rows=()):
    """桌腿长那一格、缺数原因那一格的来处：(from, checked)，写成读数的名字。"""
    first, more = two_ways(*steps, rows=rows)
    o = Out(first, more)
    n = next(i for i, s in enumerate(o.receipt["sheets"]) if s["id"] == "calc")
    at = next(f"/sheets/{n}/parts/0/{i}" for i, r in enumerate(o.rows("calc")) if r["项名"] == "桌腿长")
    called = lambda p: o.material["sources"]["读数"][int(p.rsplit("/", 1)[1])]["name"] if "/block/" in p else p      # noqa: E731
    got = {}
    for c in ("值", "缺数原因"):
        e = next((e for e in o.receipt["origins"] if f"{at}/{c}" in e["at"] or at in e["at"]), {"from": []})
        got[c] = {called(p) for p in e["from"]}, {called(p) for p in e.get("checked", [])}
    return got


def test_what_a_passed_check_looked_at_is_listed_apart():
    assert of(PASS, {"read": "上半截"})["值"] == ({"上半截"}, {"下半截"})


def test_what_a_check_that_stopped_it_looked_at_counts_for_the_reason_only():
    """拦下了：那一格空着，本来就不写来处；为什么空着那句话说的就是它，照旧算。"""
    got = of({"if": {"[下半截]": "有"}, "blank": "对不上"}, {"read": "上半截"})
    assert got["值"] == (set(), set()) and "下半截" in got["缺数原因"][0]
    assert "下半截" in of(STOP, {"read": "上半截"})["缺数原因"][0]


@pytest.mark.parametrize("steps", [
    [{"if": {"[核过的]": "空"}, "read": "下半截"}, {"expr": "[核过的]"}],
    [{"if": {"[核过的]": "有"}, "read": "上半截"}, {"read": "图上腿长"}],
    [PASS, {"if": {"[下半截]": "有"}, "read": "上半截"}, {"read": "图上腿长"}],                  # 给数的步子也看了它
    [PASS, {"expr": "[上半截] + [下半截]"}],                                                     # 给数用到了它
])
def test_it_counts_when_it_picks_the_way_or_makes_the_number(steps):
    got = of(*steps, rows=[CHECKED])["值"]
    assert "下半截" in got[0] and "下半截" not in got[1]


def test_it_stays_apart_when_the_number_is_passed_on():
    assert of({"expr": "[核过的] + [图上腿长]"}, rows=[CHECKED])["值"] == ({"上半截", "图上腿长"}, {"下半截"})


@pytest.mark.parametrize("give", [{"expr": "[定.桌面厚]"}, {"expr": "1"}])
def test_a_number_from_the_pack_does_not_gain_by_it(give):
    assert "下半截" in of(PASS, give)["值"][0]


def test_another_record_with_a_guessed_name_does_not_pull_it_down():
    """件数和别的行比过、通过了：别的行的名字只拿来核过；行的条件看过的名字照旧算。"""
    def go(e):
        only_when({"when": {"件.name": ["桌腿", "横档"]}})(e)
        x = next(x for x in spec(e)["rows"] if "each" in x)["rows"][0]
        x["count"] = [{"if": {"件.count": [99], "字.件名": "有"}, "blank": "对不上"}, {"pick": "件.count"}]
    got = came(EXAMPLE, NAME, 0, "数量", go)
    assert "/sources/2/block/0/name" in got and "/sources/2/block/0/count" in got and not any(p.startswith("/sources/1/") for p in got)


def test_every_cell_is_the_same():
    """只改来处怎么写。"""
    a, b = (two_ways(*s, rows=[CHECKED]) for s in ([PASS, {"read": "上半截"}], [{"read": "上半截"}]))
    assert Out(*a).rows("calc") == Out(*b).rows("calc")
    assert all(not set(e.get("checked", [])) & set(e["from"]) for e in Out(*a).receipt["origins"])
    assert part(725, {"if": {"读数.整腿长": "有", "件.state": ["别的"]}, "blank": "x"}, {"pick": "件.count"})[1] == "核过"
