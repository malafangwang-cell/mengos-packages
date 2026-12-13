"""工-13（2.8.0，负责人 12-10 10:39、10:40）：result 核对项——每一格要么有值，要么这一行理由列里有一句“<列名>空：<理由>”。
理由的样子由 because= 给，工具不内置哪种理由算数；只核有没有、合不合样子。"""
import pytest

import table_tool
from checker import ExpectError, public_checks, run_checks

COLS = [{"title": "产品名称"}, {"title": "图纸号"}, {"title": "规格"}, {"title": "数量", "type": "integer"}, {"title": "备注"}]
BEC = "because=图纸上没有…,规格库…没有…"
SRC = f"result 图纸号 规格 数量 reason=备注 {BEC} sheet=总清单"


def book(rows, extra=None):
    sheets = [{"id": "total", "name": "总清单", "columns": COLS, "rows": rows}]
    return {"title": "分解单", "sheets": sheets + (extra or [])}


def check(tb, expect):
    out = table_tool.table_check({"table": tb, "expect": expect})
    checks, _ = run_checks(table_tool._table({"table": tb}), expect)
    return {**out, "all": public_checks(checks)}


def one(out, src):
    return next(c for c in out["checks"] if c["src"] == src)


def test_values_or_listed_reasons_pass():
    rows = [
        {"产品名称": "立柱", "图纸号": "LZ-01", "规格": "80x60", "数量": 4},
        {"产品名称": "螺栓", "数量": 8, "备注": "图纸号、规格空：规格库K7里没有‘螺栓M8’的卡"},
        {"产品名称": "横梁", "图纸号": "HL-02", "规格": "100", "备注": "L为孔到孔距离；数量空：图纸上没有横梁的件数"},
    ]
    assert one(check(book(rows), SRC), SRC)["verdict"] == "pass"


def test_missing_or_wrong_kind_of_reason_fails_one_sentence_per_cell():
    rows = [
        {"产品名称": "立柱", "图纸号": "LZ-01", "数量": 4},                                   # 规格空、备注空
        {"产品名称": "螺栓", "规格": "M8", "数量": 8, "备注": "图纸号空：读不出来"},           # 理由不合样子
        {"产品名称": "横梁", "图纸号": "HL-02", "规格": "100", "备注": "规格空：图纸上没有"},  # 说的是别的列
    ]
    out = check(book(rows), SRC)
    c = one(out, SRC)
    assert c["verdict"] == "fail" and c["where"] == ["总清单!C2", "总清单!B3", "总清单!D4"]
    because = "“图纸上没有…”或“规格库…没有…”"
    assert out["failed"] == [
        f"核对项“{SRC}”未满足："
        f"总清单/立柱 的 规格 还没有结果：没有值，备注里也没有一句“规格空：<理由>”，理由要写成{because}的样子；"
        f"总清单/螺栓 的 图纸号 还没有结果：没有值，备注里也没有一句“图纸号空：<理由>”，理由要写成{because}的样子；"
        f"总清单/横梁 的 数量 还没有结果：没有值，备注里也没有一句“数量空：<理由>”，理由要写成{because}的样子"]
    assert all("_result_rows" not in x for x in out["all"])


def test_without_because_any_reason_counts():
    src = "result 规格 reason=备注 sheet=总清单"
    ok = check(book([{"产品名称": "立柱", "备注": "规格空：随便什么"}]), src)
    assert one(ok, src)["verdict"] == "pass"
    bad = check(book([{"产品名称": "立柱", "备注": "规格空："}]), src)
    assert bad["failed"] == [f"核对项“{src}”未满足：总清单/立柱 的 规格 还没有结果：没有值，备注里也没有一句“规格空：<理由>”"]


def test_whole_book_and_no_rows_na():
    part = {"id": "p1", "name": "01立柱", "columns": COLS, "rows": [{"产品名称": "立柱", "图纸号": "LZ-01", "数量": 2}]}
    src = f"result 图纸号 规格 reason=备注 {BEC} sheet=*"
    out = check(book([{"产品名称": "立柱", "图纸号": "LZ-01", "规格": "80"}], [part]), src)
    c = one(out, src)
    assert c["verdict"] == "fail" and c["where"] == ["01立柱!C2"]
    empty = check(book([]), SRC)
    assert one(empty, SRC).get("na") is True and empty["failed"] == []


def test_bad_forms_are_rejected():
    for src in ("result 图纸号 sheet=总清单", "result 备注 reason=备注 sheet=总清单"):
        with pytest.raises(ExpectError):
            run_checks(table_tool._table({"table": book([{"产品名称": "立柱"}])}), src)


def test_missing_reason_column_fails():
    src = "result 图纸号 reason=理由 sheet=总清单"
    c = one(check(book([{"产品名称": "立柱"}]), src), src)
    assert c["verdict"] == "fail" and c["where"] == ["理由"]


def test_three_kinds_of_reason_including_contradiction():
    bec = "because=图纸上没有…,规格库…没有…,…有矛盾，不能给数"
    src = f"result 数量 reason=备注 {bec} sheet=总清单"
    ok = check(book([{"产品名称": "立柱", "备注": "数量空：数量.a是4，数量.b是6，有矛盾，不能给数"}]), src)
    assert one(ok, src)["verdict"] == "pass"
    bad = check(book([{"产品名称": "立柱", "备注": "数量空：读不出来"}]), src)
    assert bad["failed"] == [f"核对项“{src}”未满足：总清单/立柱 的 数量 还没有结果：没有值，备注里也没有一句“数量空：<理由>”，"
                             "理由要写成“图纸上没有…”或“规格库…没有…”或“…有矛盾，不能给数”的样子"]
