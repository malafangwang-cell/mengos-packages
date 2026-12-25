"""2.9.2（mengosv2 方案-读数对标准答案 第三十六节第 3 条、补之二、补之三）：rows 是空的表、表最上一层没有收又不带数据的键
不是该填没填，不进 unfilled，单列在回执的 notices；漏写 rows 的表照旧进 unfilled。"""
import json
from pathlib import Path

import table_tool
from model import normalize

ROOT = Path(__file__).resolve().parents[1]
UNITS = {u["tool_id"]: u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"]}
FULL = {"id": "a", "name": "清单", "columns": [{"key": "n", "title": "名", "required": True}], "rows": [["x"]]}
DROPPED = "表的最上一层的 name 没有收：有 sheets 时，这些写在 sheets 里的那一张表中"


def _build(table, tmp_path):
    return table_tool.table_build({"table": table}, str(tmp_path))


def _sheet(**kw):
    return {"id": "b05", "name": "问题", "columns": [{"key": "q", "title": "问题", "required": True}], **kw}


def test_rows_given_as_empty_array_is_a_notice(tmp_path):
    out = _build({"title": "t", "sheets": [FULL, _sheet(rows=[])]}, tmp_path)
    assert out["unfilled"] == [] and out["notices"] == ["表 b05 的 rows 是空的，没有行"]


def test_rows_left_out_is_still_unfilled(tmp_path):
    out = _build({"title": "t", "sheets": [FULL, _sheet()]}, tmp_path)
    assert out["unfilled"] == ["表 b05 没有数据行"] and "notices" not in out


def test_rows_given_but_none_taken_is_still_unfilled():
    """写了行、一行都没收下的，不是“rows 是空的”。"""
    from model import notices, unfilled
    t = normalize({"title": "t", "sheets": [FULL, _sheet(rows=[{"别的列": 1}])]}, build=True)
    assert notices(t) == [] and any("没有收" in x for x in unfilled(t))


def test_single_table_form(tmp_path):
    out = _build({"title": "T", "columns": ["a"], "rows": []}, tmp_path)
    assert out["unfilled"] == [] and out["notices"] == ["表 “T” 的 rows 是空的，没有行"]


def test_top_level_key_is_a_notice_and_reason_stays_in_diagnostics(tmp_path):
    out = _build({"title": "t", "name": "x", "sheets": [FULL, _sheet(rows=[])]}, tmp_path)
    assert out["unfilled"] == [] and out["notices"] == [DROPPED, "表 b05 的 rows 是空的，没有行"]
    diag = next(f["path"] for f in out["files"] if f["role"] == "table.diagnostics")
    warnings = json.loads((tmp_path / diag).read_text(encoding="utf-8"))["warnings"]
    assert [w["code"] for w in warnings if w["code"] == "top_level_dropped"] == ["top_level_dropped"]


def test_top_level_keys_with_data_stay_unfilled(tmp_path):
    """最上一层的 columns、rows、totals 里可能有数没进表：仍是未填项；同时写的 name 分开进 notices。"""
    out = _build({"title": "t", "name": "x", "columns": ["甲"], "rows": [[1]], "sheets": [FULL]}, tmp_path)
    assert out["unfilled"] == ["表的最上一层的 columns、rows 没有收：有 sheets 时，这些写在 sheets 里的那一张表中"]
    assert out["notices"] == [DROPPED]


def test_no_notice_no_field(tmp_path):
    assert "notices" not in _build({"title": "t", "sheets": [FULL]}, tmp_path)


def test_declared_as_echo_not_missing_and_not_an_unfilled_position():
    node = UNITS["table.build"]["signature"]["output_schema"]["properties"]["notices"]
    assert node["x-mengos-provenance"] == "echo" and "x-mengos-unfilled" not in node
    assert "notices" not in UNITS["table.build"]["signature"]["output_schema"]["required"]
