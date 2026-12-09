"""calc 2.2.6 修法 D（mengosv2 工程设计-E6修法 2026-12-01 §D）：
% 仍是百分号，但 % 后面紧跟着能开始一个量的记号（数、名字、左括号）⟹ BAD_INPUT，提示求余写 mod(a, b)。
E6 run2 第 12、13 轮：模型写 10275 % 600 想求余，旧版按 10275% × 600 算出 61650 照收。
落仓时放 mengos-packages/calc/tests/。"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from calc_tool import run  # noqa: E402


def ev(expr, bindings=None):
    payload = {"expr": expr, **({"bindings": bindings} if bindings else {})}
    return run({"tool": "calc.evaluate", "payload": payload})


# ── 正例：这些写法现在报错，不再静默给数 ─────────────────────────────

@pytest.mark.parametrize("expr", [
    "10275 % 600",          # E6 原样
    "10275%600",
    "15% x",                # % 后接名字（隐式乘法）
    "50%(2)",               # % 后接括号
    "a % b",
])
def test_pos_percent_followed_by_operand_is_bad_input(expr):
    r = ev(expr, {"x": 3, "a": 10275, "b": 600})
    assert r["ok"] is False, r
    assert r["error"]["code"] == "BAD_INPUT"
    assert "mod(" in r["error"]["message"]          # 告诉模型求余怎么写


def test_pos_check_equal_same_rule():
    r = run({"tool": "calc.check_equal", "payload": {"left": "10275 % 600", "right": "75"}})
    assert r["ok"] is False and r["error"]["code"] == "BAD_INPUT", r
    assert "mod(" in r["error"]["message"]


# ── 反例：百分号的正常写法不受影响 ──────────────────────────────────

@pytest.mark.parametrize("expr,value", [
    ("200 * 15%", "30"),
    ("15% * 200", "30"),
    ("15%", "3/20"),
    ("(1 + 5%) * 100", "105"),
    ("50% + 50%", "1"),
    ("mod(10275, 600)", "75"),
])
def test_neg_percent_ordinary_uses_unchanged(expr, value):
    r = ev(expr)
    assert r["ok"] is True, r
    assert r["output"]["value"] == value


def test_neg_card_sentence_updated_everywhere():
    """卡上“% 是百分号”一句在 calc.evaluate 的 expr 与 calc.check_equal 的 left 两处都换成新句，旧句不再单独出现。"""
    import json
    reg = (ROOT / "registration.json").read_text(encoding="utf-8")
    new = "% 是百分号，只写在数的后面（如 15%），后面不能再接数；求余写 mod(a, b)"
    assert reg.count(json.dumps(new, ensure_ascii=False)[1:-1]) >= 2
