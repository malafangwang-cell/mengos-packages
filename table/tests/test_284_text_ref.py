"""2.8.4（PK 赛工具问题一，负责人 2026-12-10 19:36 同意修）：文字列的格公式只写一个“表名/行名/列名”时，原样带出被引那一格。
  · 被引的是文字 ⟹ 照抄（2.8.3 报“不是数”，分部表的缺数原因只能逐格照抄）；被引的是数 ⟹ 与 2.8.3 相同；
  · 被引的是空的文字格 ⟹ 这一格跟着空，不进未填；被引的是空的数值格 ⟹ 照旧进未填；
  · 数值列里引用文字、式里不止一个引用 ⟹ 与 2.8.3 相同（算不出）。"""
import io

import openpyxl

from test_220 import files, run

TOTAL = [{"key": "name", "title": "产品名称", "type": "text"},
         {"key": "qty", "title": "数量", "type": "integer"},
         {"key": "why", "title": "缺数原因", "type": "text"}]
PART = [{"key": "name", "title": "产品名称", "type": "text"},
        {"key": "qty", "title": "数量", "type": "integer"},
        {"key": "why", "title": "缺数原因", "type": "text"}]
WHY = "数量空：任务没有给现场地坪标高"


def build(tmp_path, part_rows, total_rows=None, name="c"):
    total_rows = total_rows or [{"$id": "t1", "产品名称": "调节地脚", "缺数原因": WHY},
                                {"$id": "t2", "产品名称": "下立柱", "数量": 12}]
    r, w = run("table.build", {"table": {"title": "分解单", "sheets": [
        {"id": "total", "name": "总清单", "columns": TOTAL, "rows": total_rows},
        {"id": "p1", "name": "01立柱", "columns": PART, "rows": part_rows}]}}, tmp_path, name)
    assert r["ok"], r
    return r["output"], files(r, w)


def part(fs, formulas=False):
    wb = openpyxl.load_workbook(io.BytesIO(fs["xlsx"]), data_only=not formulas)
    return [[c.value for c in row] for row in wb["01立柱"].iter_rows(min_row=2)]


def test_text_cell_is_copied(tmp_path):
    out, fs = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/调节地脚/缺数原因"}}])
    assert out["unfilled"] == []
    assert part(fs) == [["调节地脚", None, WHY]]
    assert part(fs, formulas=True)[0][2] == "=IF('总清单'!C2=\"\",\"\",'总清单'!C2)"     # Excel 里改了总清单，分部表跟着变
    assert f"| 调节地脚 |  | {WHY} |" in fs["md"].decode("utf-8").split("## 01立柱")[1]


def test_blank_text_cell_stays_blank_and_not_unfilled(tmp_path):
    out, fs = build(tmp_path, [{"$id": "a", "产品名称": "下立柱", "数量": {"$expr": "总清单/下立柱/数量"},
                                "缺数原因": {"$expr": "总清单/下立柱/缺数原因"}}])
    assert out["unfilled"] == []
    assert part(fs) == [["下立柱", 12, None]]


def test_blank_number_cell_still_unfilled(tmp_path):
    out, _ = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "数量": {"$expr": "总清单/调节地脚/数量"}}])
    assert out["unfilled"] == ["01立柱/调节地脚/数量 的格公式引用的 总清单/调节地脚/数量 没有值"]


def test_blank_number_cell_into_text_column_still_unfilled(tmp_path):
    out, _ = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/调节地脚/数量"}}])
    assert out["unfilled"] == ["01立柱/调节地脚/缺数原因 的格公式引用的 总清单/调节地脚/数量 没有值"]


def test_text_into_number_column_still_fails(tmp_path):
    out, fs = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "数量": {"$expr": "总清单/调节地脚/缺数原因"}}])
    assert out["unfilled"] == ["01立柱/调节地脚/数量 没有算出值"]
    assert part(fs) == [["调节地脚", None, None]]


def test_number_into_text_column_same_as_before(tmp_path):
    out, fs = build(tmp_path, [{"$id": "a", "产品名称": "下立柱", "缺数原因": {"$expr": "总清单/下立柱/数量"}}])
    assert out["unfilled"] == []
    assert part(fs) == [["下立柱", None, "12"]]


def test_more_than_one_reference_is_not_a_copy(tmp_path):
    out, _ = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/调节地脚/缺数原因 + 总清单/下立柱/数量"}}])
    assert out["unfilled"] == ["01立柱/调节地脚/缺数原因 没有算出值"]


def test_chain_of_copies(tmp_path):
    out, fs = build(tmp_path, [{"$id": "a", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/调节地脚/缺数原因"}},
                               {"$id": "b", "产品名称": "乙", "缺数原因": {"$expr": "01立柱/调节地脚/缺数原因"}}])
    assert out["unfilled"] == []
    assert [r[2] for r in part(fs)] == [WHY, WHY]


def test_copy_of_itself_is_a_cycle(tmp_path):
    out, _ = build(tmp_path, [{"$id": "a", "产品名称": "甲", "缺数原因": {"$expr": "01立柱/乙/缺数原因"}},
                              {"$id": "b", "产品名称": "乙", "缺数原因": {"$expr": "01立柱/甲/缺数原因"}}])
    assert sorted(out["unfilled"]) == ["01立柱/乙/缺数原因 没有算出值", "01立柱/甲/缺数原因 没有算出值"]


# ───────── 不写 type 的列（端到端里的实际写法：乙组底子 run，分部表每列都不写 type、整行逐格引用总清单） ─────────
UNTYPED = [{"title": "产品名称"}, {"title": "数量"}, {"title": "单位"}, {"title": "图纸号"}, {"title": "缺数原因"}]


def build_untyped(tmp_path, part_rows):
    total = [{"$id": "p01", "产品名称": "调节地脚", "单位": "套", "图纸号": "", "缺数原因": WHY},
             {"$id": "p02", "产品名称": "下立柱", "数量": 12, "单位": "件", "图纸号": "LZ-01", "缺数原因": ""}]
    r, w = run("table.build", {"table": {"title": "分解单", "sheets": [
        {"id": "total", "name": "总清单", "columns": UNTYPED, "rows": total},
        {"id": "p1", "name": "01立柱", "columns": UNTYPED, "rows": part_rows}]}}, tmp_path, "c")
    assert r["ok"], r
    return r["output"], files(r, w)


def test_untyped_column_of_text_references_is_copied(tmp_path):
    ref = lambda rid, col: {"$expr": f"总清单/{rid}/{col}"}
    out, fs = build_untyped(tmp_path, [
        {"$id": "s1", "产品名称": "调节地脚", "数量": ref("p01", "数量"), "单位": ref("p01", "单位"), "图纸号": ref("p01", "图纸号"), "缺数原因": ref("p01", "缺数原因")},
        {"$id": "s2", "产品名称": "下立柱", "数量": ref("p02", "数量"), "单位": ref("p02", "单位"), "图纸号": ref("p02", "图纸号"), "缺数原因": ref("p02", "缺数原因")}])
    assert part(fs) == [["调节地脚", None, "套", None, WHY], ["下立柱", 12, "件", "LZ-01", None]]
    assert out["unfilled"] == ["01立柱/调节地脚/数量 的格公式引用的 总清单/调节地脚/数量 没有值"]     # 数量照旧；文字格空的不进未填


def test_untyped_column_with_a_computed_cell_stays_number(tmp_path):
    out, fs = build_untyped(tmp_path, [
        {"$id": "s1", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/p01/缺数原因"}},
        {"$id": "s2", "产品名称": "下立柱", "缺数原因": {"$expr": "总清单/p02/数量 * 2"}}])
    assert part(fs) == [["调节地脚", None, None, None, None], ["下立柱", None, None, None, 24]]
    assert out["unfilled"] == ["01立柱/调节地脚/缺数原因 没有算出值"]


def test_untyped_copy_of_a_copy_column(tmp_path):
    r, w = run("table.build", {"table": {"title": "分解单", "sheets": [
        {"id": "total", "name": "总清单", "columns": UNTYPED, "rows": [{"$id": "p01", "产品名称": "调节地脚", "缺数原因": WHY}]},
        {"id": "p2", "name": "02横梁", "columns": UNTYPED, "rows": [{"$id": "x", "产品名称": "调节地脚", "缺数原因": {"$expr": "01立柱/s1/缺数原因"}}]},
        {"id": "p1", "name": "01立柱", "columns": UNTYPED, "rows": [{"$id": "s1", "产品名称": "调节地脚", "缺数原因": {"$expr": "总清单/p01/缺数原因"}}]}]}}, tmp_path, "c")
    assert r["ok"] and r["output"]["unfilled"] == []
    wb = openpyxl.load_workbook(io.BytesIO(files(r, w)["xlsx"]), data_only=True)
    assert wb["02横梁"]["E2"].value == WHY and wb["01立柱"]["E2"].value == WHY
