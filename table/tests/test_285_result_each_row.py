"""2.8.5（实验版，负责人 2026-12-11：进展要细，修在工具和域包，不在引擎）：result … each=row ⟹ 回执里一行一条，
各有各的过与不过；引擎照旧数“过了几条”，补对一行就多过一条。不写 each 的行为与 2.8.4 逐字相同。"""
import pytest
import table_tool
from test_280_result import BEC, book, check, one

SRC = f"result 图纸号 规格 数量 reason=备注 {BEC} sheet=总清单"
ROWS = [
    {"$id": "a", "产品名称": "立柱", "图纸号": "LZ-01", "规格": "80x60", "数量": 4},
    {"$id": "b", "产品名称": "螺栓", "规格": "M8", "数量": 8, "备注": "图纸号空：图纸上没有螺栓的图纸号"},
    {"$id": "c", "产品名称": "横梁", "图纸号": "HL-02"},
]


def test_one_entry_per_row_each_with_its_own_verdict():
    out = check(book(ROWS), SRC + " each=row")
    got = {c["src"]: c["verdict"] for c in out["checks"] if c["src"].startswith("result")}
    assert got == {f"{SRC} each=row 行=总清单/立柱": "pass", f"{SRC} each=row 行=总清单/螺栓": "pass", f"{SRC} each=row 行=总清单/横梁": "fail"}
    bad = one(out, f"{SRC} each=row 行=总清单/横梁")
    assert bad["line"] == 1 and bad["kind"] == "result"
    assert [(p["row"], p.get("title") or p.get("col")) for p in bad["cells"]["reads"]] == [(2, "规格"), (2, "备注"), (2, "数量")]
    assert len(out["failed"]) == 1 and "总清单/横梁 的 规格 还没有结果" in out["failed"][0] and "立柱" not in out["failed"][0]


def test_fixing_one_row_passes_one_more_entry():
    rows = [dict(r) for r in ROWS]
    rows[2]["备注"] = "规格、数量空：图纸上没有横梁的规格和件数"
    out = check(book(rows), SRC + " each=row")
    assert all(c["verdict"] == "pass" for c in out["checks"] if c["src"].startswith("result"))
    assert out["verdict"] == "pass"


def test_without_each_is_one_entry_as_before():
    out = check(book(ROWS), SRC)
    assert [c["src"] for c in out["checks"] if c["src"].startswith("result")] == [SRC]


def test_missing_sheet_or_no_rows_stays_one_entry():
    out = check(book(ROWS), SRC.replace("sheet=总清单", "sheet=没有这张表") + " each=row")
    assert len([c for c in out["checks"] if c["src"].startswith("result")]) == 1
    out = check(book([]), SRC + " each=row")
    cs = [c for c in out["checks"] if c["src"].startswith("result")]
    assert len(cs) == 1 and cs[0].get("na") is True


def test_each_only_with_result():
    with pytest.raises(Exception):
        table_tool.table_check({"table": book(ROWS), "expect": "nonempty 数量 sheet=总清单 each=row"})
    with pytest.raises(Exception):
        table_tool.table_check({"table": book(ROWS), "expect": SRC + " each=sheet"})


def test_each_col_one_entry_per_column_keeps_the_cell_name_rule():
    out = check(book(ROWS), SRC + " each=col")
    got = {c["src"].split(" 列=")[1]: c["verdict"] for c in out["checks"] if " 列=" in c["src"]}
    assert got == {"总清单/图纸号": "pass", "总清单/规格": "fail", "总清单/数量": "fail"}
    rows = [dict(r) for r in ROWS]
    rows[2]["备注"] = "图纸上没有横梁的规格和件数"          # 没写格名：几列一起核的口径下不认，按列展开后也不认
    out = check(book(rows), SRC + " each=col")
    assert {c["verdict"] for c in out["checks"] if " 列=" in c["src"]} == {"pass", "fail"}
    rows[2]["备注"] = "规格空：图纸上没有横梁的规格"
    out = check(book(rows), SRC + " each=col")
    got = {c["src"].split(" 列=")[1]: c["verdict"] for c in out["checks"] if " 列=" in c["src"]}
    assert got == {"总清单/图纸号": "pass", "总清单/规格": "pass", "总清单/数量": "fail"}
