"""2.13.0（17 TL-30n）：声明收逐项数据；照声明并进来的那种写法交回整份入参，拿它再调一次，成品一样。"""
import json
from pathlib import Path

import jsonschema

import table_tool

ROOT = Path(__file__).resolve().parents[1]
UNITS = {u["tool_id"]: u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"]}
SCHEMA = UNITS["table.build"]["signature"]["input_schema"]
MERGED = {"table": {"title": "审核表", "list_name": "花费", "columns": [{"title": "事由"}, {"title": "金额"}],
                    "rows": [{"$id": "r1", "事由": "请客", "金额": 480}, {"$id": "r2", "事由": "打车", "金额": 90}],
                    "whole": [{"name": "合计", "value": 570}]}}


def build(payload, tmp_path, name):
    w = tmp_path / name
    w.mkdir()
    jsonschema.validate(payload, SCHEMA)
    r = table_tool.run({"tool": "table.build", "payload": payload, "workdir": str(w)})
    assert r["ok"], r
    return r["output"]


def at(value, pointer):
    for key in pointer.split("/")[1:]:
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def test_whole_input_rebuilds_the_same_table_and_says_where_each_place_came_from(tmp_path):
    out = build(MERGED, tmp_path, "a")
    whole = out["input_whole"]
    assert [s["name"] for s in whole["table"]["sheets"]] == ["花费", "整体"]
    again = build(whole, tmp_path, "b")
    assert again["table_sha256"] == out["table_sha256"] and "input_whole" not in again
    for p in out["input_whole_from"]:
        assert at(whole, p["at"]) == at(MERGED, p["from"]), p


def test_without_whole_results_the_sheet_is_named_as_before(tmp_path):
    table = {k: v for k, v in MERGED["table"].items() if k != "whole"}
    out = build({"table": table}, tmp_path, "a")
    assert [s["name"] for s in out["sheets"]] == ["审核表"]
    assert out["input_whole"] == {"table": {k: v for k, v in table.items() if k != "list_name"}}
    assert build(out["input_whole"], tmp_path, "b")["table_sha256"] == out["table_sha256"]


def test_a_table_written_whole_returns_nothing_extra(tmp_path):
    assert "input_whole" not in build({"table": {"title": "T", "columns": ["a"], "rows": [[1]]}}, tmp_path, "a")
