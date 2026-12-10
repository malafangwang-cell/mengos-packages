"""工-09（判-13 第二节）：核对回话先说上游原因。2.7.5 起照判-13 第十一节、十一之二改：
  · 没有内置“有数据行”了。核对项 rows 写了 min≥1、这张表一行都没有、没过的，就是“没有行的源表”；
    没写下限、或写 min=0 的表没有行不算没过（建表回执的 no_rows 警告照旧告知）。
  · failed 里没有行的源表排第一，下游的未过项排在后面并注明“由某表没有行引起”；checks 本身的次序不变。
  · 整列为空、占位字只提醒：verdict 一律 pass，有的时候带 where。
  · 读数表（K-3 五列）里 state 为 todo、出处与读数都空的行是如实的“没读出”，不提醒占位；别处的“待补”“TODO”照旧提醒。"""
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
    assert out["failed"][0] == "读数表 没有行，只有列名；排布事实、总清单 从它取数，先把这张表的行写出来"
    assert any("由“读数表”没有行引起" in x for x in out["failed"][1:])
    assert not any(c["kind"] == "no_rows" for c in out["checks"])          # 2.7.5：内置“有数据行”撤了
    own = next(c for c in out["checks"] if c["src"] == "rows sheet=读数表 min=1")
    assert own["verdict"] == "fail" and own["used_by"] == ["排布事实", "总清单"] and "caused_by" not in own
    assert all("_no_rows_sheet" not in c for c in out["checks"])
    nonempty = next(c for c in out["checks"] if c["src"].startswith("nonempty"))
    assert nonempty["verdict"] == "fail" and nonempty["caused_by"] == ["读数表"]
    assert all("_order" not in c for c in out["checks"])
    assert "问题表" not in "".join(out["failed"])                         # 问题表 rows min=0：没有行不算没过


def test_empty_sheet_without_rows_min_is_not_a_failure():
    """表该不该有行由核对项说；没写下限的空表不算没过，也不当作源表。"""
    out = check(book([]), "nonempty 数量 sheet=总清单")
    assert out["failed"] == ["核对项“nonempty 数量 sheet=总清单”未满足：总清单!B2"]
    assert not any(c.get("caused_by") for c in out["checks"])


def test_rows_min_above_actual_but_not_zero_is_ordinary():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows), "rows sheet=读数表 min=3")
    assert out["failed"] == ["核对项“rows sheet=读数表 min=3”未满足：还差 2 行"]


def test_checks_order_unchanged():
    out = check(book([]))
    mine = [c["src"] for c in out["checks"] if c["line"] > 0]
    assert mine == EXPECT.splitlines()


def test_no_rows_not_reported_when_rows_present():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows))
    assert out["failed"] == []


def test_no_expect_empty_sheets_pass():
    out = check(book([]), None)
    assert out["verdict"] == "pass" and out["failed"] == []


def _placeholder(out, name):
    return next(c for c in out["checks"] if c["src"] == f"(内置) {name}：有没有“待补”“TODO”之类占位")


def test_honest_unread_is_not_placeholder():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.a", "state": "todo", "where": "", "value": None},
            {"$id": "k2", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows))
    assert _placeholder(out, "读数表")["verdict"] == "pass" and "where" not in _placeholder(out, "读数表")


def test_honest_unread_with_reason_in_where_is_not_placeholder():
    """2.8.0（工-13）：drawq 1.9.0 起没读出的行 where 写一句原因，照样不算占位。"""
    rows = [{"$id": "k1", "name": "列数", "how": "列数.a", "state": "todo", "where": "图纸上没有含“水平交叉层”字样的单元", "value": None},
            {"$id": "k2", "name": "列数", "how": "列数.b", "state": "read", "where": "主视图 3 处", "value": 33}]
    out = check(book(rows))
    assert _placeholder(out, "读数表")["verdict"] == "pass" and "where" not in _placeholder(out, "读数表")


def test_placeholder_still_reported_without_receipt_status():
    rows = [{"$id": "k1", "name": "列数", "how": "列数.a", "state": "todo", "where": "", "value": 12},      # 有读数却写 todo：不是回执的“没读出”
            {"$id": "k2", "name": "列数", "how": "待补", "state": "read", "where": "主视图 3 处", "value": 33}]
    tb = book(rows)
    tb["sheets"][1]["rows"].append({"$id": "x", "项名": "TODO", "值": 1})
    out = check(tb)
    p = _placeholder(out, "读数表")
    assert p["verdict"] == "pass" and p["actual"] == 2 and p["reason"] == "有 2 格写着“待补”之类；只提醒，不算没过"
    assert _placeholder(out, "排布事实")["where"] and _placeholder(out, "排布事实")["verdict"] == "pass"
    assert not any("占位" in x for x in out["failed"])


def test_todo_outside_readings_template_is_placeholder():
    tb = {"title": "T", "sheets": [{"id": "s", "name": "表", "columns": [{"key": "state", "title": "来历"}, {"key": "value", "title": "读数"}],
                                    "rows": [{"来历": "todo", "读数": None}, {"来历": "x", "读数": 1}]}]}
    out = check(tb, None)
    p = _placeholder(out, "表")
    assert p["verdict"] == "pass" and p["where"] and out["verdict"] == "pass"


def test_empty_column_only_reminds():
    tb = {"title": "T", "sheets": [{"id": "s", "name": "表", "columns": [{"title": "名称"}, {"title": "备注"}],
                                    "rows": [["a", None], ["b", None]]}]}
    out = check(tb, None)
    c = next(c for c in out["checks"] if c["kind"] == "empty_column")
    assert c["src"] == "(内置) 表：有没有整列为空的列" and c["verdict"] == "pass" and c["where"] == ["备注"]
    assert c["reason"] == "有 1 列一个值都没有；只提醒，不算没过"
    assert out["verdict"] == "pass" and out["failed"] == []
    out = check(tb, "optional 备注")                                         # optional 照旧：点名的列不提醒
    assert "where" not in next(c for c in out["checks"] if c["kind"] == "empty_column")


def test_formula_divide_by_zero_still_fails():
    tb = {"title": "T", "columns": [{"title": "a", "key": "a", "type": "number"}, {"title": "b", "key": "b", "type": "number"},
                                    {"title": "r", "key": "r", "type": "number", "formula": "a / b"}], "rows": [[1, 0, None]]}
    out = check(tb, None)
    assert next(c for c in out["checks"] if c["kind"] == "formula")["verdict"] == "fail" and out["verdict"] == "fail"
