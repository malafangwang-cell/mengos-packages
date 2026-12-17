"""2.6.1 担保范围声明（17 TL-30h；共同说明第 4 条）。

量出处显式写 x-mengos-warrants ["value"]（与缺省相同；证据门只认写过担保范围的工具为新契约）。担保范围与来源声明写在同一节点，
不写在回执根上；doc.check 的 verdict 两层（verify 指着的 /verdict、checks 下 verdict）不写任何 x-mengos- 关键字。
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
P, W = "x-mengos-provenance", "x-mengos-warrants"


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
        if n.get(P) in ("measured", "lookup"):
            assert n.get(W) == ["value"], (tid, p)
        if W in n:
            assert P in n, (tid, p)


def test_check_verdict_nodes_untouched_and_inherited_leaves_explicit():
    u = UNITS["doc.check"]
    out = u["signature"]["output_schema"]
    assert u["verify"]["predicate"]["pointer"] == "/verdict"
    assert out[P] == "measured"
    pr = out["properties"]
    assert not [k for k in pr["verdict"] if k.startswith("x-mengos-")]
    items = pr["checks"]["items"]["properties"]
    assert not [k for k in items["verdict"] if k.startswith("x-mengos-")]
    for node in (pr["covered"], pr["gaps"], items["actual"], items["where"]):
        assert node[P] == "measured" and node[W] == ["value"]
