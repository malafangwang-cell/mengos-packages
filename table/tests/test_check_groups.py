"""2.11.0：一条核对项管一组表、一组行，五种新的核对。样本是图书馆的登记册，工具里没有任何一行的词。"""
import copy

import pytest

import table_tool
from checker import ExpectError, public_checks, run_checks

COLS = [{"title": "序号", "type": "integer"}, {"title": "书名"}, {"title": "编号"}, {"title": "册数", "type": "number"},
        {"title": "单价/元", "key": "price", "type": "number"}, {"title": "金额", "type": "number"}, {"title": "状态"}, {"title": "备注"}]


def row(i, name, no, n=None, price=None, amount=None, state="在架", note=None):
    return {"序号": i, "书名": name, "编号": no, "册数": n, "price": price, "金额": amount, "状态": state, "备注": note}


BOOK = {"title": "登记册", "sheets": [
    {"id": "total", "name": "总册", "columns": COLS, "rows": [row(1, "茶经", "A-1", 2, 10, 20), row(2, "水经注", "A-2", 3, 1.5, 4.5), row(3, "山海经", "A-3", None, 8, None, "借出", "册数空：没点")]},
    {"id": "a1", "name": "一楼", "columns": COLS, "rows": [row(1, "茶经", "A-1", 2, 10, 20), row(2, "水经注", "A-2", 3, 1.5, 4.5)]},
    {"id": "a2", "name": "二楼", "columns": COLS, "rows": [row(1, "山海经", "A-3", None, 8, None, "借出", "册数空：没点")]},
    {"id": "a3", "name": "三楼", "columns": COLS, "rows": []},
    {"id": "facts", "name": "清点", "columns": [{"title": "项"}, {"title": "数", "type": "number"}],
     "rows": [["茶经的册数", 2], ["水经注的册数", 3], ["一楼架数", 4]]},
]}


def book(change=None):
    b = copy.deepcopy(BOOK)
    if change:
        change({s["id"]: s for s in b["sheets"]}, b)
    return b


def one(src, change=None, full=False):
    b = book(change)
    out = table_tool.table_check({"table": b, "expect": src})
    c = next(x for x in out["checks"] if x["line"])
    if full:
        c = next(x for x in public_checks(run_checks(table_tool._table({"table": b}), src)[0]) if x["line"])
    return c, out


def verdict(src, change=None):
    c, _ = one(src, change)
    return "na" if c.get("na") else c["verdict"]


def put(sheet, ri, col, v):
    return lambda s, b: s[sheet]["rows"][ri].__setitem__(col, v)


# 写法, 改之前, 改哪里, 改之后没过的那句（“未满足”后面的）
CASES = [
    ("unique 编号 sheet=a*", "pass", put("a2", 0, "编号", "A-1"), "：一楼!C2、二楼!C2"),
    ("rows min=1 sheet=* except=a*", "pass", lambda s, b: s["total"]["rows"].clear(), "：总册"),
    ("rows min=1 sheet=* except=a3", "pass", lambda s, b: s["facts"]["rows"].clear(), "：清点"),
    ("rows max=2 sheet=a*", "pass", lambda s, b: s["a1"]["rows"].append(row(3, "x", "x")), "：一楼"),
    ("range 册数 min=1 int sheet=total", "pass", put("total", 0, "册数", 2.5), "：总册!D2"),
    ("range 册数 int sheet=a*", "pass", put("a1", 1, "册数", 2.5), "：一楼!D3"),
    ("range 册数 min=1 int sheet=a*", "pass", put("a1", 1, "册数", 0), "：一楼!D3"),
    ("filled 册数 min=2 sheet=total", "pass", put("total", 0, "册数", None), "：总册 的 册数 还差 1 格有值"),
    ("filled 编号 sheet=a*", "pass", put("a2", 0, "编号", None), "：二楼 的 编号 还差 1 格有值"),
    ("numbered 序号 sheet=a*", "pass", put("a1", 1, "序号", 9), "：一楼!A3"),
    ("numbered 序号 from=1 sheet=total", "pass", put("total", 1, "序号", None), "：总册!A3"),
    ("oneof 状态 在架 借出 sheet=a*", "pass", put("a1", 0, "状态", "丢失"), "：一楼!G2"),
    ("oneof 册数 2 3 sheet=total", "pass", put("total", 0, "册数", 4), "：总册!D2"),
    ("row 金额 = 册数 * price tol=0.01 sheet=total", "pass", put("total", 1, "金额", 5), "：总册!F3"),
    ("sheet=a* row 金额 = 册数 * price", "pass", put("a1", 0, "金额", 21), "：一楼!F2"),
    ("match 册数 sheet=total key=编号 against=a*", "pass", put("a1", 0, "册数", 7), "：总册!D2"),
    ("sum_equal 册数 sheet=total by=编号 from=a*", "pass", lambda s, b: s["a1"]["rows"].pop(), "：总册!D3"),
    ("nonempty 书名 sheet=a*", "pass", put("a2", 0, "书名", None), "：二楼!B2"),
    ("result 编号 册数 reason=备注 sheet=a*", "pass", put("a2", 0, "备注", None), "：二楼/山海经 的 册数 还没有结果：没有值，备注里也没有一句“册数空：<理由>”"),
    ("columns 序号 书名 sheet=a*", "pass", lambda s, b: s["a3"].update(columns=COLS[1:]), "：三楼/序号"),
    ("order 序号 书名 编号 册数 price 金额 状态 备注 only sheet=total", "pass", lambda s, b: s["total"]["columns"].append({"title": "架位"}), "：多了列 架位"),
    ("order 序号 书名 编号 册数 price 金额 状态 备注 only sheet=a*", "pass", lambda s, b: s["a3"].update(columns=[*COLS, {"title": "架位"}]), "：多了列 架位"),
    ("sheet_order total a* facts only", "pass", lambda s, b: b["sheets"].insert(1, b["sheets"].pop()), "：先后不对的表 清点、一楼、二楼、三楼"),
    ("sheet_order total a* facts only", "pass", lambda s, b: b["sheets"].append({"id": "z", "name": "附页", "columns": ["x"], "rows": []}), "：多了表 附页"),
    ("sheet_order total facts", "pass", lambda s, b: b["sheets"].pop(), "：缺表 facts"),
    ('cell 总册/茶经/册数 = 清点/茶经的册数/数', "pass", put("total", 0, "册数", 5), ""),
    ("cell 一楼/…/册数 = 清点/…的册数/数", "pass", put("a1", 1, "册数", 5), "：一楼/水经注/册数"),
    ("cell 清点/…的册数/数 = 总册/…/册数", "pass", put("facts", 0, 1, 9), "：清点/茶经的册数/数"),
    ('text 清点/…的册数/项 = "{总册/…/书名}"', "pass", None, None),
]


@pytest.mark.parametrize("src,before,change,said", CASES)
def test_passes_then_catches_the_change(src, before, change, said):
    assert verdict(src) == before
    if change:
        c, out = one(src, change)
        assert c["verdict"] == "fail" and not c.get("na")
        assert [f for f in out["failed"] if src in f] == [f"核对项“{src}”未满足{said}"]
        assert out["verdict"] == "fail" and "1 条核对项未满足" in out["summary"]


def test_matched_lists_what_the_line_covered():
    assert one("unique 编号 sheet=a*")[0]["matched"] == ["一楼", "二楼", "三楼"]
    assert one("unique 编号 sheet=a* except=a3,total")[0]["matched"] == ["一楼", "二楼"]
    assert one("match 册数 sheet=total key=编号 against=a* except=a3")[0]["matched"] == ["一楼", "二楼"]
    assert one("cell 一楼/…/册数 = 清点/…的册数/数")[0]["matched"] == ["一楼/茶经", "一楼/水经注"]
    assert "matched" not in one("unique 编号 sheet=total")[0]


@pytest.mark.parametrize("src,spec", [
    ("unique 编号 sheet=q*", "q*"), ("rows min=1 sheet=q*", "q*"), ("numbered 序号 sheet=a* except=a*", "a*"),
    ("match 册数 sheet=total key=编号 against=q*", "q*"), ("cell 一楼/本草…/册数 = 1", "一楼/本草…"), ("sheet_order q*", "q*")])
def test_nothing_matched_is_said_not_passed_over(src, spec):
    c, out = one(src)
    assert c["na"] is True and c["matched"] == []
    assert f"“{spec}”没有对上哪一张表（或哪一行），1 条核对项用到它，这一部分没有核" in out["summary"] and out["failed"] == []
    two = table_tool.table_check({"table": book(), "expect": f"{src}\n{src}"})
    assert f"“{spec}”没有对上哪一张表（或哪一行），2 条核对项用到它，这一部分没有核" in two["summary"]


@pytest.mark.parametrize("src,change", [
    ("numbered 序号 sheet=a3", None), ("row 金额 = 册数 * price sheet=a2", None), ("range 册数 int sheet=a2", None),
    ("unique 编号 sheet=a* except=a1,a2", None), ("row 金额 = 册数 * price sheet=a* except=a1", None),
    ("filled 册数 sheet=a3", None), ("oneof 状态 在架 sheet=a3", None)])
def test_nothing_to_check_is_not_applicable(src, change):
    assert verdict(src, change) == "na"


def test_old_range_without_int_still_says_unknown():
    assert verdict("range 册数 min=1 sheet=a2") == "unknown"
    assert verdict("range 册数 min=1 sheet=*") == "unknown"
    assert verdict("range 册数 min=1 sheet=a*") == "pass"           # 一组表里有一张整列都空：那一张没有可核的


def test_one_bad_sheet_fails_the_line_and_the_rest_are_still_reported():
    def change(s, b):
        s["a1"]["rows"][0]["序号"] = 5
        s["a2"]["rows"][0]["序号"] = 6
    c, _ = one("numbered 序号 sheet=a*", change, full=True)
    assert c["by"] == {"一楼": "fail", "二楼": "fail"} and c["where"] == ["一楼!A2", "二楼!A2"] and c["actual"] == 2


def test_long_failures_count_every_place():
    def change(s, b):
        s["total"]["rows"] = [row(7, f"书{i}", f"N-{i}") for i in range(30)]
        s["a1"]["rows"] = [row(7, f"书{i}", f"N-{i}") for i in range(30)]
    _, out = one("numbered 序号 sheet=a*", change)
    assert out["failed"][0].endswith(" 等 29 处")          # 第 7 行正好是 7


def test_named_column_missing_in_one_of_the_group_fails():
    drop = lambda s, b: s["a2"].update(columns=COLS[:3], rows=[[1, "山海经", "A-3"]])      # noqa: E731
    for src in ("range 册数 int sheet=a*", "row 金额 = 册数 * price sheet=a*", "oneof 状态 在架 借出 sheet=a*"):
        c, _ = one(src, drop)
        assert c["verdict"] == "fail" and c["where"][0].startswith("二楼/"), src
    c, _ = one("unique 册数 sheet=a*", drop)
    assert c["verdict"] == "fail" and c["where"] == ["二楼/册数"]


def test_row_marks_the_line_when_cells_are_written_with_the_same_formula():
    src = "row 金额 = 册数 * price sheet=total"
    assert "restates" not in one(src)[0]
    byrow = lambda s, b: [r.__setitem__("金额", {"$expr": f"总册/{r['书名']}/册数 * 总册/{r['书名']}/price"}) for r in s["total"]["rows"]]      # noqa: E731
    assert one(src, byrow)[0]["restates"] is True
    bycol = lambda s, b: s["total"].update(columns=[*COLS[:5], {"title": "金额", "type": "number", "formula": "册数 * price"}, *COLS[6:]],      # noqa: E731
                                         rows=[{k: v for k, v in r.items() if k != "金额"} for r in s["total"]["rows"]])
    assert one(src, bycol)[0]["restates"] is True
    assert "restates" not in one("row 金额 = price * 册数 + 0 sheet=total", byrow)[0]


def test_row_reads_numbers_kept_as_text_and_reports_words():
    text = lambda *v: lambda s, b: (s["total"].update(columns=[{**c, "type": "text"} if c["title"] == "单价/元" else c for c in COLS]),      # noqa: E731
                                    [r.__setitem__("price", x) for r, x in zip(s["total"]["rows"], v)])
    src = "row 金额 = 册数 * price sheet=total"
    assert verdict(src, text("10", "1.5", None)) == "pass"
    c, _ = one(src, text("10元", "1.5", None))
    assert c["verdict"] == "fail"


def test_row_names_with_slash_or_space_can_be_bound():
    def change(s, b):
        s["a1"]["rows"][0]["书名"] = "茶/经 (上)"
        s["facts"]["rows"][0][0] = "茶/经 (上)的册数"
    assert verdict("cell 一楼/…/册数 = 清点/…的册数/数", change) == "pass"
    assert verdict("cell 一楼/…/册数 = 清点/…的册数/数", lambda s, b: (change(s, b), s["facts"]["rows"][0].__setitem__(1, 8))) == "fail"


def test_bound_row_without_counterpart_fails():
    c, _ = one("cell 清点/…/数 = 总册/…/册数")
    assert c["verdict"] == "fail" and len(c["where"]) == 3


def test_a_row_really_named_with_dots_is_read_as_before():
    named = put("total", 0, "书名", "茶…经")
    c, _ = one("cell 总册/茶…经/册数 = 2", named)
    assert c["verdict"] == "pass" and "matched" not in c


def test_int_and_only_can_still_be_column_names():
    b = {"title": "x", "sheets": [{"name": "s", "columns": [{"title": "int", "type": "number"}, {"title": "only"}], "rows": [[1.5, "a"]]}]}
    for src in ("range int max=2", 'order int "only"'):
        assert table_tool.table_check({"table": b, "expect": src})["verdict"] == "pass"


@pytest.mark.parametrize("src", [
    "row 金额", "row 金额 =", "row 金额 = 册数 *", "row 金额 = 2", "row 金额 = sum(册数)", "row 金额 = 总册/茶经/册数", "row 金额 = 册数 > 1",
    "oneof 状态", "numbered 序号 编号", "filled", "sheet_order", "sheet_order total sheet=a1", "unique 编号 sheet=total except=a1",
    "numbered 序号 sheet=*"])
def test_wrong_writing_is_refused(src):
    with pytest.raises(ExpectError):
        run_checks(table_tool._table({"table": book()}), src)


def test_sheet_line_and_hint_work_with_groups():
    out = table_tool.table_check({"table": book(put("a1", 1, "序号", 9)), "expect": "sheet=a*\nnumbered 序号 # 提示：每层从 1 编起\nsheet_order total a*"})
    a, b = [c for c in out["checks"] if c["line"]]
    assert a["matched"] == ["一楼", "二楼", "三楼"] and b["verdict"] == "pass"
    assert out["failed"] == ["核对项“numbered 序号”未满足：一楼!A3。提示：每层从 1 编起"]


def test_optional_covers_a_group():
    out = table_tool.table_check({"table": book(), "expect": "optional 册数 金额 备注 sheet=a*"})
    assert not any(c.get("where") for c in out["checks"] if c["kind"] == "empty_column" and "二楼" in c["src"])


def test_too_many_bound_rows_are_refused_with_another_way():
    many = lambda s, b: s["a1"].update(rows=[row(i, f"书{i}", f"N-{i}", 1) for i in range(501)])      # noqa: E731
    with pytest.raises(ExpectError) as e:
        run_checks(table_tool._table({"table": book(many)}), "cell 一楼/…/册数 = 1")
    assert "501 行" in e.value.message and "match" in e.value.hint


# ---------------------------------------------------------------- 没核到的要说出来
def clear(sheet, col):
    return lambda s, b: [r.__setitem__(col, None) for r in s[sheet]["rows"]]


@pytest.mark.parametrize("src,change,left", [
    ("range 册数 min=1 int sheet=a*", None, ["三楼", "二楼"]),
    ("unique 编号 sheet=a*", clear("a2", "编号"), ["三楼", "二楼"]),
    ("filled 编号 sheet=a*", None, ["三楼"]),
    ("match 册数 sheet=total key=编号 against=a*", None, ["三楼"]),
    ("sum_equal 册数 sheet=a1 from=total,z*", None, ["z*"]),
    ("sheet_order total a* z* facts only", None, ["z*"]),
    ("row 金额 = 册数 * price sheet=total", None, ["总册/山海经"]),
    ("row 金额 = 册数 * price sheet=total", put("total", 0, "金额", None), ["总册/茶经", "总册/山海经"]),
    ("row 金额 = 册数 * price sheet=a*", None, ["三楼", "二楼"]),
])
def test_what_was_not_covered_is_listed(src, change, left):
    c, out = one(src, change)
    assert c["unchecked"] == left and not c.get("na")
    assert ("“z*”没有对上哪一张表（或哪一行），1 条核对项用到它，这一部分没有核" in out["summary"]) == ("z*" in left)


@pytest.mark.parametrize("src,change", [
    ("oneof 状态 在架 sheet=total", clear("total", "状态")),
    ("oneof 状态 在架 sheet=a2*", clear("a2", "状态")),
    ("unique 编号 sheet=a2*", clear("a2", "编号")),
    ("filled 编号 min=5 sheet=a3", None),
    ("filled 编号 min=5 sheet=a3*", None),
    ("row 金额 = 册数 * price sheet=total", clear("total", "金额")),
    ("row 编号 = 备注 * 2 sheet=a1", None),
])
def test_nothing_to_compare_is_not_applicable(src, change):
    c, out = one(src, change)
    assert c["na"] is True and c["verdict"] == "pass" and out["failed"] == []
    assert out["verdict"] == "pass" and "条这次不适用" in out["summary"]


def test_row_formula_that_gives_blank_wants_a_blank():
    """算式给空的那一行，格里有数就是没过；格也空着才算过。"""
    src = 'row 金额 = if(册数>2, 册数*price, "") sheet=total'
    c, _ = one(src)
    assert c["verdict"] == "fail" and c["where"] == ["总册!F2"]
    assert verdict(src, put("total", 0, "金额", None)) == "pass"


@pytest.mark.parametrize("src", ["filled 架位 sheet=a3", "numbered 架位 sheet=a3", "oneof 架位 甲 sheet=a3", "row 架位 = 册数 sheet=a3"])
def test_missing_column_fails_even_without_rows(src):
    c, out = one(src)
    assert c["verdict"] == "fail" and not c.get("na") and out["verdict"] == "fail"
