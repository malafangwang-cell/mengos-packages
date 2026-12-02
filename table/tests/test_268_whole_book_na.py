"""2.6.8（mengosv2 实验-图纸端到端E7 §11.1；09 LP-16a、17 TL-21a 补句，立法者 2026-12-02「同意」）：
整本类核对项（sheet=*）以每张表为对象逐张判适用——没有数据行的表，这条对它不适用，不计入该条的结论；
核对范围里的表全都没有数据行时，整条标 na。一张按要求只留表头的空表，不再把整条拖成 unknown。
真不过的照样不过；单表的核对项、跨表两类、cell / text 不受影响。数据全部虚构。"""
import json
from pathlib import Path

import jsonschema

import checker
import table_tool

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
COLS = [{"key": "name", "title": "名称"}, {"key": "qty", "title": "数量", "type": "number"}, {"key": "kind", "title": "类别"}]
FACT_COLS = [{"key": "item", "title": "量"}, {"key": "val", "title": "数值", "type": "number"}]


def book(**rows):
    """总表、甲件、乙件（同列）、空丙（同列，按要求只留表头）、事实（不同列）。"""
    sheets = [{"id": sid, "name": name, "columns": COLS, "rows": rows.get(sid, [])}
              for sid, name in (("zong", "总表"), ("jia", "甲件"), ("yi", "乙件"), ("bing", "丙件"))]
    sheets.append({"id": "shi", "name": "事实", "columns": FACT_COLS, "rows": rows.get("shi", [])})
    return {"title": "虚构分解单", "sheets": sheets}


def check(table, lines):
    out = table_tool.table_check({"table": table, "expect": "\n".join(lines)})
    jsonschema.validate(out, UNITS["table.check"]["signature"]["output_schema"])
    return out


def one(table, line):
    return [c for c in check(table, [line])["checks"] if c["line"] == 1][0]


def raw_one(table, line):
    import model
    checks, _ = checker.run_checks(model.normalize(table), line)
    return [c for c in checks if c["line"] == 1][0]


OK = [["螺栓", 4, "外购"], ["横梁", 2, "自制"]]
ZERO = [["螺栓", 0, "外购"]]
RANGE = "range 数量 min=1 sheet=*"


def test_empty_sheet_no_longer_makes_range_unknown():
    # 2.6.7 里这一条是 unknown（丙件、乙件没有数值）；2.6.8 空表不计入，其余都过 ⟹ pass，不标 na
    c = one(book(zong=OK, jia=OK), RANGE)
    assert c["verdict"] == "pass" and "na" not in c
    raw = raw_one(book(zong=OK, jia=OK), RANGE)          # 工具内部逐表结论：空表不在其中
    assert raw["actual"] == {"总表": "pass", "甲件": "pass"}


def test_real_fail_still_fails_with_empty_sheets_around():
    c = one(book(zong=OK, jia=ZERO), RANGE)
    assert c["verdict"] == "fail" and "na" not in c
    assert raw_one(book(zong=OK, jia=ZERO), RANGE)["actual"] == {"总表": "pass", "甲件": "fail"}


def test_unknown_from_a_non_empty_sheet_is_kept():
    # 有数据行、但数量列没有数值的表仍是“核不了”，不当作不适用
    c = one(book(zong=OK, jia=[["螺栓", None, "外购"]]), RANGE)
    assert c["verdict"] == "unknown" and "na" not in c


def test_scope_all_empty_is_na_even_if_other_sheets_have_rows():
    # 有“数量”列的四张表都没有数据行；只有列不同的“事实”有行 ⟹ 核对范围全空，整条 na
    c = one(book(shi=[["列数", 3]]), RANGE)
    assert c["na"] is True


def test_whole_book_all_empty_still_na():
    assert one(book(), RANGE)["na"] is True


def test_nonempty_and_unique_whole_book_unchanged_by_empty_sheet():
    t = book(zong=OK, jia=[["角码", 6, "外购"]])
    ne = one(t, "nonempty 名称 数量 sheet=*")
    assert ne["verdict"] == "pass" and "na" not in ne
    un = one(t, "unique 名称 sheet=*")
    assert un["verdict"] == "pass" and "na" not in un      # 空表本来不贡献行
    dup = one(book(zong=OK, jia=OK), "unique 名称 sheet=*")
    assert dup["verdict"] == "fail"


def test_no_table_has_columns_still_fail_not_na():
    c = one(book(zong=OK), "range 重量 min=1 sheet=*")
    assert c["verdict"] == "fail" and "na" not in c


def test_single_sheet_checks_unchanged():
    t = book(zong=OK)
    assert one(t, "range 数量 min=1 sheet=丙件")["na"] is True          # 2.6.2 原样
    c = one(t, "range 数量 min=1 sheet=总表")
    assert c["verdict"] == "pass" and "na" not in c


def test_scope_helper_matches_columns():
    import model
    t = model.normalize(book(zong=OK))
    assert [sh.name for sh, _ in checker._whole_book_scope(t, ["数量"])] == ["总表", "甲件", "乙件", "丙件"]
