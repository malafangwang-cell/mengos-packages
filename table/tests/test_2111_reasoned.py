"""2.11.1：核对回执列出空着而写明了原因的格（blank_reasoned）：在哪一行、哪一格、理由、未填项里说到它的那一句（逐字相同）。"""
import json
from pathlib import Path

import model
from checker import public_checks, reasoned_cells, run_checks
from table_tool import table_build, table_check

ROOT = Path(__file__).resolve().parents[1]
LINE = "result 数量 单重 总重 reason=缺数原因 because=规格库没有… sheet={sheet}"
COLS = [{"title": "名称"}, {"title": "数量", "type": "number", "count": True}, {"title": "单重", "type": "number"},
        {"title": "总重", "type": "number"}, {"title": "缺数原因", "type": "text"}]
WHY = "单重空：规格库没有这一件；总重空：规格库没有这一件的单重"


def table(rows, sheet="清单"):
    """rows：[(名称, 数量, 单重, 缺数原因)]；总重写格公式。"""
    return {"title": "单", "sheets": [{"id": sheet, "name": sheet, "columns": COLS, "rows": [
        {"$id": f"r{i}", "名称": n, "数量": q, "单重": w, "总重": {"$expr": f"{sheet}/r{i}/数量 * {sheet}/r{i}/单重"}, "缺数原因": why}
        for i, (n, q, w, why) in enumerate(rows)]}]}


def both(rows, tmp_path, expect=LINE.format(sheet="清单")):
    t = table(rows)
    return table_build({"table": t}, str(tmp_path))["unfilled"], table_check({"table": t, "expect": expect})


def lines(r, left):
    """各格说到的未填项，按 unfilled 里的次序"""
    got = {x["unfilled"] for x in r.get("blank_reasoned", []) if "unfilled" in x}
    assert got <= set(left)
    return [x for x in left if x in got]


def test_only_reasoned_cells_are_listed_verbatim(tmp_path):
    left, r = both([("甲", 1, 2, None), ("乙", 1, None, WHY), ("丙", 1, None, "单重空：规格库没有丙；总重空：不想算"), ("丁", 1, None, None)], tmp_path)
    assert len(left) == 3
    assert lines(r, left) == [x for x in left if x.startswith("清单/乙/")]


def test_each_blank_cell_with_row_and_reason(tmp_path):
    left, r = both([("甲", 1, 2, None), ("乙", 1, None, WHY), ("丁", 1, None, None)], tmp_path)
    a, b = r["blank_reasoned"]
    assert a == {"row": "/table/sheets/0/rows/1", "cell": "清单/乙/单重", "reason": "规格库没有这一件"}
    assert b == {"row": "/table/sheets/0/rows/1", "cell": "清单/乙/总重", "reason": "规格库没有这一件的单重", "unfilled": left[0]}
    # 只有一张表、不写 sheets 的写法；一行写在前面而没有收下时，位置仍按入参里的行号
    one = {"title": "单", **{k: v for k, v in table([("乙", 1, None, WHY)])["sheets"][0].items() if k in ("columns", "rows")}}
    one["rows"][0]["总重"] = None
    got = table_check({"table": one, "expect": "result 单重 总重 reason=缺数原因"})["blank_reasoned"]
    assert {x["row"] for x in got} == {"/table/rows/0"} and [x["reason"] for x in got] == ["规格库没有这一件", "规格库没有这一件的单重"]


def test_blank_required_cell_with_reason(tmp_path):
    left, r = both([("乙", None, 2, "数量空：规格库没有数量；总重空：规格库没有数量"), ("丁", None, 2, None)], tmp_path)
    assert "清单/乙/数量 未填" in left and "清单/丁/数量 未填" in left
    assert lines(r, left) == [x for x in left if x.startswith("清单/乙/")]


def test_absent_without_result_check_or_blanks(tmp_path):
    assert "blank_reasoned" not in both([("乙", 1, None, WHY)], tmp_path, "nonempty 名称 sheet=清单")[1]
    assert "blank_reasoned" not in both([("甲", 1, 2, None)], tmp_path)[1]


def test_one_check_saying_no_wins(tmp_path):
    stricter = LINE.format(sheet="清单") + "\nresult 总重 reason=缺数原因 because=图纸没有… sheet=清单"
    # 单重的理由两条都没说不合，照列；总重有一条说不合，不列
    assert [x["cell"] for x in both([("乙", 1, None, WHY)], tmp_path, stricter)[1]["blank_reasoned"]] == ["清单/乙/单重"]


def test_group_and_whole_book(tmp_path):
    for sheet in ("清*", "*"):
        left, r = both([("乙", 1, None, WHY)], tmp_path, LINE.format(sheet=sheet))
        assert lines(r, left) == left


def test_overflow_line_only_when_all_the_rest_are_explained(tmp_path, monkeypatch):
    monkeypatch.setattr(model, "UNFILLED_MAX", 3)
    ok, no = ("乙", 1, None, WHY), ("丁", 1, None, None)
    left, r = both([ok] * 5, tmp_path)
    assert left[-1] == "还有 3 处未列出" and lines(r, left) == left
    left, r = both([ok] * 4 + [no], tmp_path)
    assert lines(r, left) == left[:-1]


def test_internal_mark_not_in_receipt_and_schema_marks():
    t = model.normalize(table([("乙", 1, None, WHY)]))
    checks, _ = run_checks(t, LINE.format(sheet="清单"))
    assert reasoned_cells(checks) == {(0, 0, 2): "规格库没有这一件", (0, 0, 3): "规格库没有这一件的单重"}
    assert not any(k.startswith("_") for c in public_checks(checks) for k in c)
    unit = next(u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"] if u["tool_id"] == "table.check")
    node = unit["signature"]["output_schema"]["properties"]["blank_reasoned"]
    assert set(node["x-mengos-blank-reasoned"].values()) == set(node["items"]["properties"]) and node["x-mengos-engine-only"] is True
