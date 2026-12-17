"""2.9.1 担保范围声明（17 TL-30h；共同说明第 4 条）。

量出处显式写 x-mengos-warrants ["value"]（与缺省相同；证据门只认写过担保范围的工具为新契约）。担保范围与来源声明写在同一节点，
不写在回执根上；table.check 的 verdict 两层（/verdict、/checks/*/verdict）不写任何 x-mengos- 关键字。
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
P, W = "x-mengos-provenance", "x-mengos-warrants"
CODES = {"value", "quote", "calc", "compare", "searched", "none_all", "comply", "derive"}


def _walk(s, path=""):
    if isinstance(s, dict):
        yield path, s
        for k, v in (s.get("properties") or {}).items():
            yield from _walk(v, f"{path}/{k}")
        if isinstance(s.get("items"), dict):
            yield from _walk(s["items"], f"{path}/*")


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_measured_nodes_carry_value_warrant(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    assert W not in out
    nodes = [(p, n) for p, n in _walk(out) if p]
    assert any(W in n for _, n in nodes), "每件工具至少显式写一处"
    for p, n in nodes:
        if n.get(P) == "measured":
            assert n.get(W) == ["value"], (tid, p)
        if W in n:
            assert P in n and set(n[W]) <= CODES, (tid, p)


def test_check_verdict_nodes_untouched_and_measured_leaves_explicit():
    out = UNITS["table.check"]["signature"]["output_schema"]
    pr = out["properties"]
    assert not [k for k in pr["verdict"] if k.startswith("x-mengos-")]
    items = pr["checks"]["items"]["properties"]
    assert not [k for k in items["verdict"] if k.startswith("x-mengos-")]
    for node in (pr["failed"], items["where"], items["na"]):
        assert node[P] == "measured" and node[W] == ["value"]
