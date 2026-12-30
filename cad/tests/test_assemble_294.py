"""cad 2.9.4（负责人 2026-12-09 签；原拟 2.9.2）：cad.assemble 的 layout、formats 说明不用方括号与竖线表示“可选”“几种取一种”，
改写成“可加 …”“二者写一个”；摆位表遇到 [ ] | 时给摆位表自己的提示，不借零件计划的提示。"""
from __future__ import annotations

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from assembly import run  # noqa: E402
from cad_dsl import _HINTS as PLAN_HINTS  # noqa: E402

BRACKET = "摆位表里不写方括号；说明里“可加”的参数要写时直接写在行里，例如 p1: put 立柱 at=(0,0,0) rot=(0,0,90)"
BAR = "竖线不写进摆位表；几种取一种时只写其中一种，例如 flush 或 gap=2"


def _reg_unit():
    reg = json.loads(open(os.path.join(HERE, "registration.json"), encoding="utf-8").read())
    return reg, next(u for u in reg["units"] if u["tool_id"] == "cad.assemble")


def _call(layout):
    payload = {"name": "t", "parts": [{"id": "立柱", "plan": "body: box 60 40 100"}], "layout": layout, "formats": []}
    return run({"tool": "cad.assemble", "payload": payload})


@pytest.mark.parametrize("layout,ch,hint", [
    ("b: fix 立柱 [at=(0,0,0)]", "[", BRACKET),
    ("b: fix 立柱 at=(0,0,0)]", "]", BRACKET),
    ("b: fix 立柱\ns: put 立柱 face=bottom to=b.top gap=2 | flush", "|", BAR),
])
def test_layout_notation_gets_layout_hint(layout, ch, hint):
    r = _call(layout)
    assert r["ok"] is False and r["error"]["code"] == "BAD_INPUT"
    assert r["error"]["message"].startswith("摆位表：") and f"“{ch}”无法识别" in r["error"]["message"]
    assert r["error"]["hint"] == hint


def test_plan_hints_unchanged():
    assert PLAN_HINTS["["].startswith("计划里不写方括号") and PLAN_HINTS["|"].startswith("竖线只是说明里")


def test_layout_example_in_hint_parses():
    r = _call("b: fix 立柱\np1: put 立柱 at=(0,0,0) rot=(0,0,90)")
    assert r["ok"] is True, r


def test_assemble_descriptions_have_no_bracket_notation():
    reg, u = _reg_unit()
    props = u["signature"]["input_schema"]["properties"]
    for k in ("layout", "formats"):
        d = props[k]["description"]
        assert "[" not in d and "]" not in d and "|" not in d, k
    assert "下文各行里，“可加”后面列的参数可以不写。" in props["layout"]["description"]
    src = props["source"]["description"]
    assert src.count("通常由上一步工具给出，整块引用即可。") == 1
    assert reg["family_version"] == "2.10.2"   # 2.9.4 起登记文字变一次就升；2.10.0 加来源声明；2.10.1 补显式担保范围；2.10.2 补数据位置
