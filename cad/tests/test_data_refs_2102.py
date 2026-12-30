"""2.10.2：现成的回执内容可整块引用的入参位置，写明是数据位置（17 TL-30b）。只加声明，其余登记不变。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNITS = {u["tool_id"]: u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"]}
DATA = "x-mengos-data"


def test_compare_takes_both_feature_tables_by_reference():
    props = UNITS["cad.compare"]["signature"]["input_schema"]["properties"]
    assert {k: v.get(DATA) for k, v in props.items()} == {"old": True, "new": True}


def test_assemble_fields_given_by_upstream_tool_are_all_referable():
    props = UNITS["cad.assemble"]["signature"]["input_schema"]["properties"]
    assert {k for k, v in props.items() if v.get(DATA) is not True} == {"base", "name"}


def test_build_feature_table_is_referable():
    out = UNITS["cad.build"]["signature"]["output_schema"]["properties"]
    assert {k for k, v in out.items() if v.get("x-mengos-ref") is True} == {"features", "part"}
