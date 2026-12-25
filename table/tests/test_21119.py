"""2.11.19：没有出处的数在页面和 Excel 里标出来。标的是引擎报来的那几格，出表和重新导出的 Excel 一样；没有记号的表一字不差。"""
import io
import json
from pathlib import Path

import openpyxl
import pytest

import model
from render import to_markdown, to_view
from table_tool import run

LIGHT = "FFFFF2CC"
COLS = [{"title": "名称"}, {"title": "数量", "type": "integer"}, {"title": "数量来处"}]
ROWS = [["横梁", 999, "读出：图上数到的"], ["立柱", 15, "读出：读数工具数到 15 处"], ["斜撑", 9, "推断：照图上画法认的"]]
PAGE = (Path(__file__).resolve().parents[1] / "renderer" / "index.html").read_text(encoding="utf-8")


def made(marked=(0,), **sheet):
    rows = [{"$id": f"r{i}", **{c["title"]: {"$unaudited": v} if i in marked and c["title"] == "数量" else v for c, v in zip(COLS, r)}} for i, r in enumerate(ROWS)]
    return {"title": "横梁和立柱清单", "sheets": [{"id": "a", "name": "清单", "columns": COLS, "rows": rows, **sheet}]}


def files(tool, payload, d):
    r = run({"tool": tool, "payload": payload, "workdir": str(d)})
    assert r["ok"], r
    return {f["format"]: (d / f["path"]).read_bytes() for f in r["output"]["files"]}, r["output"]


def yellow(data):
    ws = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
    return ws, [c.value for row in ws.iter_rows() for c in row if c.fill.fill_type and c.fill.fgColor.rgb == LIGHT]


def test_the_built_workbook_is_marked_and_same_as_the_exported_one(tmp_path):
    t = made()
    built, out = files("table.build", {"table": t}, tmp_path)
    again, _ = files("table.export", {"object": {"tool": "table.build", "args": {"table": t}}, "formats": ["xlsx"]}, tmp_path)
    assert built["xlsx"] == again["xlsx"]
    ws, got = yellow(built["xlsx"])
    assert got == [999]
    assert ws.cell(ws.max_row, 1).value == "有 1 个数没有出处（浅黄的格），是模型自己写的，同一行写的来处不能当真；用它算出来的数也不能当真。"
    assert "没有出处" not in json.dumps(out, ensure_ascii=False)


def test_the_page_gets_the_same_cells_and_the_same_words():
    v = to_view(model.normalize(made(marked=(0, 2))))["sheets"][0]
    assert v["no_source"] == {"cells": [[0, 1], [2, 1]], "note": model.NO_SOURCE_NOTE.format(n=2)}
    assert 'const NO_SOURCE_TEXT = "没有出处";' in PAGE and "未严格审计" not in PAGE


def test_nothing_changes_without_a_mark_and_the_table_itself_never_says_it():
    plain, marked = model.normalize(made(marked=())), model.normalize(made())
    assert "no_source" not in to_view(plain)["sheets"][0]
    assert plain.sha == marked.sha and to_markdown(plain) == to_markdown(marked)


@pytest.mark.parametrize("more", [{"banner": "这张表有 1 行是推的。"}, {"group": {"by": "heads", "heads": [{"row": "r0", "label": "推的"}, {"row": "r1", "label": "读的"}]}},
                                  {"totals": [{"column": "数量", "fn": "sum"}]}])
def test_banner_groups_and_totals(more, tmp_path):
    built, _ = files("table.build", {"table": made(marked=(1,), **more)}, tmp_path)
    ws, got = yellow(built["xlsx"])
    assert [v for v in got if v != more.get("banner")] == [15]
    assert ws.cell(ws.max_row, 1).value == model.NO_SOURCE_NOTE.format(n=1)


def test_grouping_that_moves_rows_keeps_the_mark_on_its_number():
    t = made(marked=(1,), group={"by": "名称"})
    t["sheets"][0]["rows"][2]["名称"] = "横梁"                 # 第 3 行挪到第 1 行后面
    s = to_view(model.normalize(t))["sheets"][0]
    (r, j), = s["no_source"]["cells"]
    assert s["rows"][r][j] == "15"


def test_a_marked_blank_is_not_counted():
    t = made(marked=(0, 1))
    t["sheets"][0]["rows"][1]["数量"] = {"$unaudited": None}
    assert to_view(model.normalize(t))["sheets"][0]["no_source"] == {"cells": [[0, 1]], "note": model.NO_SOURCE_NOTE.format(n=1)}


@pytest.mark.parametrize("values", [[999, 3], [9.5, 3], [7, None], ["999", 3], ["约 9", 3]])
def test_the_mark_does_not_change_the_type_of_a_column_without_one(values):
    """2.11.20：原来列上没写类型时，一个记号就让整列成了文字，靠左、不能求和。"""
    def table(first):
        return model.normalize({"title": "T", "columns": ["名称", "数量"], "rows": [["横梁", first], ["立柱", values[1]]]})
    plain, marked = table(values[0]), table({"$unaudited": values[0]})
    assert marked.sheets[0].columns[1].type == plain.sheets[0].columns[1].type
    assert marked.sheets[0].rows == plain.sheets[0].rows and marked.sha == plain.sha


@pytest.mark.parametrize("value", [9.5, "约 9"])
@pytest.mark.parametrize("count", [False, True])
def test_a_refused_number_gets_the_same_reason_with_and_without_the_mark(value, count, tmp_path):
    """2.11.21：原来带记号的数不合这一列时，退回的话说成“这里放的是一整块”。真放了一整块的，照旧那样说。"""
    def told(v):
        t = {"title": "T", "columns": ["名称", {"title": "数量", "type": "integer"}], "rows": [{"$id": "r1", "名称": "横梁", **({"$count": {"数量": v}} if count else {"数量": v})}]}
        given = json.dumps(t, ensure_ascii=False)
        r = run({"tool": "table.build", "payload": {"table": t}, "workdir": str(tmp_path)})
        assert r["ok"] and json.dumps(t, ensure_ascii=False) == given
        return r["output"]["unfilled"]
    assert told({"$unaudited": value}) == told(value) and told(value)[0] == "T/横梁/数量 没有收"
    if not count:
        assert "这里放的是一整块（1 项）" in told({"件数": 9})[0]
