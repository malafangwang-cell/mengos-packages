"""2.7.2：TB-3 单格引用写法说清楚（卡上一句、算不出时的两句准原因）；TB-4 样式加 editable（可否更改）。

依据：mengosv2 一期 06 施工卡 TB-3、TB-4（架构线 2026-12-03 23:01–23:05；负责人 22:59“不可更改只是一个样式气质”，23:04 要正向属性）。
进模型的字都是占位，定稿只改 tools/make_registration.py 的 CARD_272_* 与 model.py 的 HINT_*。
TB-4 的用例与读图器无关：一张报价表，“合同单价”列不可更改。
"""
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import diag  # noqa: E402
import make_registration as MR  # noqa: E402
import model  # noqa: E402
import render  # noqa: E402
import table_tool  # noqa: E402

REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
TIDS = ("table.build", "table.check", "table.export")


def _desc(tid):
    return UNITS[tid]["signature"]["input_schema"]["properties"]["table"]["description"]


def _build(table):
    with tempfile.TemporaryDirectory() as wd:
        r = table_tool.run({"tool": "table.build", "payload": {"table": table, "formats": ["csv"]}, "workdir": wd})
        return r, (diag.warnings(r["output"], wd) if r.get("ok") else [])


# ---------------------------------------------------------------- TB-3
BOOK = {"title": "出量", "sheets": [
    {"id": "duqi", "name": "读数表", "columns": [{"title": "量"}, {"title": "value", "type": "number"}], "rows": [["列数", 5], ["排数", 3]]},
    {"id": "chuliang", "name": "出量表", "columns": [{"title": "名称"}, {"title": "数量", "type": "number"}], "rows": [["立柱", 0], ["底脚", 0]]}]}


def _with(cells):
    t = json.loads(json.dumps(BOOK))
    for ri, src in enumerate(cells):
        t["sheets"][1]["rows"][ri][1] = {"$expr": src}
    return t


def _fail_msgs(ws):
    return [w["message"] for w in ws if w.get("code") == "expr_fail"]


@pytest.mark.parametrize("tid", TIDS)
def test_card_ref_sentence_once(tid):
    assert _desc(tid).count(MR.CARD_272_REF) == 1


def test_slash_paths_compute_same_and_cross_table():
    r, ws = _build(_with(["2 * (读数表/列数/value + 1) * duqi/排数/value", "出量表/立柱/数量 * 2"]))
    assert r["ok"] and _fail_msgs(ws) == []


def test_dot_path_hint():
    r, ws = _build(_with(["2 * (duqi.列数.value + 1) * duqi.排数.value", "1"]))
    assert r["ok"]
    assert _fail_msgs(ws) == ["出量表/立柱/数量 算不出：格公式“2 * (duqi.列数.value + 1) * duqi.排数.value”写法不对："
                              + model.HINT_DOT_PATH.format(dot="duqi.列数.value", slash="duqi/列数/value")]


def test_dot_path_without_a_cell_keeps_old_reason():
    r, ws = _build(_with(["duqi.立柱.value", "1"]))      # 立柱 不在读数表里：换成斜杠也对不上，不给这句
    msgs = _fail_msgs(ws)
    assert len(msgs) == 1 and "指单格要写成" not in msgs[0]


def test_row_name_hint():
    r, ws = _build(_with(["1", "立柱"]))
    assert _fail_msgs(ws) == ["出量表/底脚/数量 算不出：格公式“立柱”写法不对："
                              + model.HINT_ROW_NAME.format(name="立柱", sheet="出量表")]


def test_plain_unknown_name_keeps_old_reason():
    r, ws = _build(_with(["1", "层高"]))
    msgs = _fail_msgs(ws)
    assert len(msgs) == 1 and "不是这张表的列；引用别的格写 表名/行名/列名" in msgs[0]


# ---------------------------------------------------------------- TB-4
def _quote(price_style=None, row_style=None):
    col = {"title": "合同单价", "type": "money"}
    if price_style is not None:
        col["style"] = price_style
    rows = [["投影仪", 12800, 2], ["幕布", 900, 3]]
    if row_style is not None:
        rows[1] = {"品名": "幕布", "合同单价": 900, "数量": 3, "$style": row_style}
    return {"title": "报价", "columns": [{"title": "品名"}, col, {"title": "数量", "type": "integer"}], "rows": rows}


def _editable_map(table):
    v = render.to_view(model.normalize(table))["sheets"][0]
    styles = v.get("styles", [])
    return {(r, j): styles[k].get("editable") for r, j, k in v.get("cell_styles", [])}


def test_not_written_means_editable():
    assert all(x is None for x in _editable_map(_quote()).values())


def test_column_false_and_cell_true_unlocks():
    m = _editable_map(_quote({"editable": False}, {"cells": {"合同单价": {"editable": True}}}))
    assert m[(0, 1)] is False and m[(1, 1)] is True
    assert (0, 0) not in m and (0, 2) not in m


def test_row_level_false():
    m = _editable_map(_quote(None, {"row": {"editable": False}}))
    assert m[(1, 0)] is False and m[(1, 1)] is False and m[(1, 2)] is False and (0, 1) not in m


@pytest.mark.parametrize("where", ["rules", "header_style", "row_styles"])
def test_only_three_static_layers(where):
    t = _quote()
    if where == "rules":
        t["rules"] = [{"when": "数量 > 2", "style": {"editable": False}}]
    elif where == "header_style":
        t["header_style"] = {"editable": False}
    else:
        t["totals"] = ["数量"]
        t["row_styles"] = [{"kind": "total", "style": {"editable": False}}]
    with pytest.raises(model.BadInput) as e:
        model.normalize(t)
    assert str(e.value) == model.EDITABLE_WHERE or e.value.args[0] == model.EDITABLE_WHERE


def test_build_accepts_and_keeps_editable_in_model():
    r, _ = _build(_quote({"editable": False}))
    assert r["ok"]


@pytest.mark.parametrize("tid", TIDS)
def test_card_editable_sentences_once(tid):
    d = _desc(tid)
    assert d.count(MR.CARD_272_RO_STYLE) == 1 and d.count(MR.CARD_272_RO_WHERE) == 1


def test_schema_style_has_editable_only_in_static_layers():
    t = UNITS["table.build"]["signature"]["input_schema"]["properties"]["table"]
    sheet = t["properties"]["sheets"]["items"]["properties"]
    col_obj = next(x for x in sheet["columns"]["items"]["oneOf"] if x.get("type") == "object")
    assert col_obj["properties"]["style"]["properties"]["editable"] == {"type": "boolean"}
    assert "editable" not in sheet["header_style"]["properties"]


def test_renderer_reads_style_not_host_locks():
    html = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
    assert "s.styles[k].editable === false" in html
    assert "m.locks" not in html and "lockHit" not in html
    assert 'const RO_TEXT = "这一格设为不可更改，不能选，也不能直接改。"' in html
    assert "cursor: not-allowed" in html


def test_renderer_draws_human_from_marks():
    """人填走 mengos.marks（架构线 12-03 23:15 定，不进样式、不进契约 0.3）：只画 upto 那一步的 human，字是 C2 定稿“人填”。"""
    html = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
    assert 'if (m.type === "mengos.marks") onMarks(m);' in html
    assert 'const HUMAN_TEXT = "人填";' in html
    assert 'x.step === m.upto' in html and 'h.kind === "human"' in html
