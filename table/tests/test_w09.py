"""工-09（判-13 第二节）：核对回话先说上游原因。
  · 内置检查“有数据行”：一张表只有列名、没有行就报；期望清单里写了 rows 不限下限或 min=0 的表不报；有行时不出这一条。
  · failed 里没有行的源表排第一，下游的未过项排在后面并注明“由某表没有行引起”；checks 本身的次序不变。
  · 读数表（K-3 五列）里 state 为 todo、出处与读数都空的行是如实的“没读出”，不报占位；别处的“待补”“TODO”照旧报。"""
import table_tool

READ_COLS = [{"key": "name", "title": "量名"}, {"key": "how", "title": "读法"}, {"key": "state", "title": "来历"},
             {"key": "where", "title": "出处"}, {"key": "value", "title": "读数", "type": "number"}]
FACT_COLS = [{"title": "项名"}, {"title": "值", "type": "number"}]
TOTAL_COLS = [{"title": "产品名称", "type": "text"}, {"title": "数量", "type": "integer"}]


def book(readings_rows):
    return {"title": "分解单", "sheets": [
        {"id": "total", "name": "总清单", "columns": TOTAL_COLS,
         "rows": [{"$id": "p1", "产品名称": "下立柱", "数量": {"$expr": "排布事实/列数/值 * 2"}}]},
        {"id": "facts", "name": "排布事实", "columns": FACT_COLS,
         "rows": [{"$id": "f01", "项名": "列数", "值": {"$expr": "读数表/列数.b/value"}}]},
        {"id": "readings", "name": "读数表", "columns": READ_COLS, "rows": readings_rows},
        {"id": "issues", "name": "问题表", "columns": [{"title": "问题"}], "rows": []},
    ]}


EXPECT = "\n".join([
    "rows sheet=问题表 min=0",
    "cell 总清单/下立柱/数量 = 排布事实/列数/值 * 2",
    "nonempty 数量 sheet=总清单",
    "rows sheet=读数表 min=1",
])


def check(tb, expect=EXPECT):
    """failed 与带内部字段的 checks（回执文件里的那份；output 的 checks 只留契约字段）。"""
    from checker import arrange, failed_items, public_checks, run_checks
    import model
    out = table_tool.table_check({"table": tb, "expect": expect})
    t = table_tool._table({"table": tb})
    checks, _ = run_checks(t, expect)
    return {**out, "checks": public_checks(checks)}


def test_empty_readings_reported_first_and_downstream_annotated():
    out = check(book([]))
    assert out["failed"][0].startswith("读数表 没有行，只有列名")
    assert "排布事实" in out["failed"][0] and "总清单" in out["failed"][0]
    assert any("由“读数表”没有行引起" in x for x in out["failed"][1:])
    no_rows = [c for c in out["checks"] if c["kind"] == "no_rows"]
    assert [c["src"] for c in no_rows] == ["(内置) 读数表：有数据行"]       # 问题表 rows min=0：不报
    nonempty = next(c for c in out["checks"] if c["src"].startswith("nonempty"))
    assert nonempty["verdict"] == "fail" and nonempty["caused_by"] == ["读数表"]
    own = next(c for c in out["checks"] if c["src"] == "rows sheet=读数表 min=1")
    assert "caused_by" not in own                                          # 读数表自己的核对项不是下游症状
    assert all("_order" not in c for c in out["checks"])


def test_checks_order_unchanged():
    out = check(book([]))
    mine = [c["src"] for c in out["checks"] if c["line"] > 0]
    assert mine == EXPECT.splitlines()


def test_no_rows_not_reported_when_rows_present():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows))
    assert not any(c["kind"] == "no_rows" for c in out["checks"])
    assert out["failed"] == []


def test_no_rows_without_expect_reports_every_empty_sheet():
    out = check(book([]), None)
    assert {c["src"] for c in out["checks"] if c["kind"] == "no_rows"} == {"(内置) 读数表：有数据行", "(内置) 问题表：有数据行"}


def _placeholder(out, name):
    return next(c for c in out["checks"] if c["src"] == f"(内置) {name}：没有“待补”“TODO”之类占位")


def test_honest_unread_is_not_placeholder():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.a", "state": "todo", "where": "", "value": None},
            {"$id": "k2", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows))
    assert _placeholder(out, "读数表")["verdict"] == "pass"


def test_placeholder_still_reported_without_receipt_status():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.a", "state": "todo", "where": "", "value": 12},      # 有读数却写 todo：不是回执的“没读出”
            {"$id": "k2", "name": "列数", "how": "待补", "state": "read", "where": "主视图 3 处", "value": 33}]
    tb = book(rows)
    tb["sheets"][1]["rows"].append({"$id": "x", "项名": "TODO", "值": 1})
    out = check(tb)
    p = _placeholder(out, "读数表")
    assert p["verdict"] == "fail" and p["actual"] == 2
    assert _placeholder(out, "排布事实")["verdict"] == "fail"


def test_todo_outside_readings_template_is_placeholder():
    tb = {"title": "T", "sheets": [{"id": "s", "name": "表", "columns": [{"key": "state", "title": "来历"}, {"key": "value", "title": "读数"}],
                                    "rows": [{"来历": "todo", "读数": None}, {"来历": "x", "读数": 1}]}]}
    out = check(tb, None)
    assert _placeholder(out, "表")["verdict"] == "fail"
