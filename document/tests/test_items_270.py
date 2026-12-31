"""2.7.0（17 TL-30n）：声明收逐项数据；照声明并进来的那种写法交回整份入参，拿它再调一次，成品一样。"""
import json
from pathlib import Path

import jsonschema

import doc_tool

ROOT = Path(__file__).resolve().parents[1]
UNITS = {u["tool_id"]: u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"]}
SCHEMA = UNITS["doc.build"]["signature"]["input_schema"]
LONG = "这一段说明超过八十个字，要排在表的后面而不是放进格子里。" * 4
MERGED = {"doc": {"title": "审核意见", "note": "两笔已核。", "whole": [{"name": "合计", "value": 570}], "sections": [
    {"id": "r1", "heading": "请客", "fields": [{"name": "金额", "value": 480}, {"name": "经过", "value": LONG}]},
    {"id": "r2", "heading": "打车", "fields": [{"name": "金额", "value": 90}]}]}}


def build(payload, tmp_path, name):
    w = tmp_path / name
    w.mkdir()
    jsonschema.validate(payload, SCHEMA)
    r = doc_tool.run({"tool": "doc.build", "payload": payload, "workdir": str(w)})
    assert r["ok"], r
    return r["output"]


def at(value, pointer):
    for key in pointer.split("/")[1:]:
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def test_whole_input_rebuilds_the_same_document_and_says_where_each_place_came_from(tmp_path):
    out = build(MERGED, tmp_path, "a")
    whole = out["input_whole"]
    assert [s["heading"] for s in whole["doc"]["sections"]] == ["说明", "请客", "打车", "整体"]
    assert all("fields" not in s for s in whole["doc"]["sections"])
    again = build(whole, tmp_path, "b")
    assert again["doc_sha256"] == out["doc_sha256"] and "input_whole" not in again
    for p in out["input_whole_from"]:
        value = at(MERGED, p["from"])
        got = at(whole, p["at"])
        assert got == value or (isinstance(value, str) and value in got), p


def test_a_document_written_whole_returns_nothing_extra(tmp_path):
    assert "input_whole" not in build({"doc": {"title": "T", "sections": [{"id": "s1", "heading": "一", "body": "正文"}]}}, tmp_path, "a")
