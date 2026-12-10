"""2.7.8（工-13 引-20，判-16：核对项核写法，不核结果）：cell / text 核对项在缺数时不判不过。"""
import diag

FACTS = {"id": "facts", "name": "排布事实", "columns": [
    {"title": "项名", "type": "text"},
    {"title": "值", "type": "number"}]}
READS = {"id": "reads", "name": "读数表", "columns": [
    {"title": "量名", "type": "text"},
    {"title": "值", "type": "number"}]}


def _t(facts_rows, read_rows):
    return {"title": "T", "sheets": [{**READS, "rows": read_rows}, {**FACTS, "rows": facts_rows}]}


def one(t, src):
    r = diag.check_full({"table": t, "expect": src})
    assert r["ok"], r
    out = r["output"]
    return next(c for c in out["checks"] if c.get("line") == 1), out


def test_value_cell_blank_and_no_formula_fails():
    """架构组例一：值格空、也没写公式 ⟹ 语句没写，判不过，话照旧。"""
    t = _t([{"$id": "a", "项名": "立柱长"}], [{"$id": "r", "量名": "立柱长", "值": 1200}])
    c, out = one(t, "cell 排布事实/立柱长/值 = 读数表/立柱长/值")
    assert c["verdict"] == "fail" and not c.get("na")
    assert c["message"].endswith("按规范它应等于 读数表/立柱长/值，把这一格改成它")
    assert out["failed"]


def test_value_cell_same_ref_with_empty_reading_passes():
    """架构组例二：值格写了同式引用、读数为空 ⟹ 写对了，pass（甲），不看值。"""
    t = _t([{"$id": "a", "项名": "立柱长", "值": {"$expr": "读数表/立柱长/值"}}], [{"$id": "r", "量名": "立柱长"}])
    c, out = one(t, "cell 排布事实/立柱长/值 = 读数表/立柱长/值")
    assert c["verdict"] == "pass" and c.get("restates") is True and not c.get("na")
    assert not out["failed"]


def test_same_formula_passes_without_value():
    t = _t([{"$id": "a", "项名": "总长", "值": {"$expr": "读数表/甲/值 * 2"}}], [{"$id": "r", "量名": "甲"}])
    c, _ = one(t, "cell 排布事实/总长/值 = 读数表/甲/值 * 2")
    assert c["verdict"] == "pass" and not c.get("na")


def test_other_formula_upstream_empty_is_na():
    """乙二：被核的格是别的格公式，上游空而算不出 ⟹ na，不进 failed，汇总计入“这次不适用”。"""
    t = _t([{"$id": "a", "项名": "总长", "值": {"$expr": "读数表/甲/值 + 读数表/甲/值"}}], [{"$id": "r", "量名": "甲"}])
    c, out = one(t, "cell 排布事实/总长/值 = 读数表/甲/值 * 2")
    assert c["verdict"] == "pass" and c.get("na") is True
    assert not out["failed"] and "1 条这次不适用" in out["summary"]


def test_expr_input_empty_is_na():
    """乙一：算式里引用的格为空 ⟹ na。"""
    t = _t([{"$id": "a", "项名": "总长", "值": 30}], [{"$id": "r", "量名": "甲"}])
    c, out = one(t, "cell 排布事实/总长/值 = 读数表/甲/值 * 2")
    assert c["verdict"] == "pass" and c.get("na") is True and not out["failed"]


def test_self_check_blank_is_na():
    """乙四：自检类（min 范围）被核的格为空 ⟹ na。"""
    t = _t([{"$id": "a", "项名": "层高"}], [])
    c, _ = one(t, "cell 排布事实/层高/值 = min(排布事实/层高/值, 3000)")
    assert c.get("self") is True and c["verdict"] == "pass" and c.get("na") is True


def test_written_number_compares_as_before():
    """丙：写的是数、两边都有数 ⟹ 照旧比值。"""
    t = _t([{"$id": "a", "项名": "总长", "值": 30}], [{"$id": "r", "量名": "甲", "值": 10}])
    c, _ = one(t, "cell 排布事实/总长/值 = 读数表/甲/值 * 2")
    assert c["verdict"] == "fail" and c["message"] == "排布事实/总长/值 现为 30；按规范它应等于 读数表/甲/值 * 2，把这一格改成它"
    t2 = _t([{"$id": "a", "项名": "总长", "值": 20}], [{"$id": "r", "量名": "甲", "值": 10}])
    assert one(t2, "cell 排布事实/总长/值 = 读数表/甲/值 * 2")[0]["verdict"] == "pass"


def test_missing_row_still_fails():
    t = _t([{"$id": "a", "项名": "总长", "值": 1}], [])
    c, _ = one(t, "cell 排布事实/没有/值 = 1")
    assert c["verdict"] == "fail" and not c.get("na")


def test_text_template_ref_empty_is_na_and_blank_target_fails():
    t = _t([{"$id": "a", "项名": "规格", "值": {"$expr": "读数表/甲/值"}}, {"$id": "b", "项名": "说明"}],
           [{"$id": "r", "量名": "甲"}])
    c, out = one(t, 'text 排布事实/规格/项名 = "{读数表/甲/值}"')
    assert c["verdict"] == "pass" and c.get("na") is True and not out["failed"]
    c2, _ = one(_t([{"$id": "a", "项名": "规格"}], [{"$id": "r", "量名": "甲", "值": 5}]), 'text 排布事实/规格/值 = "长{读数表/甲/值}"')
    assert c2["verdict"] == "fail" and not c2.get("na")
