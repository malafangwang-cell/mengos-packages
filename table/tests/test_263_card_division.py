"""2.6.3 修法 E（mengosv2 工程设计-E6修法 2026-12-01 §E）：表格卡写明“表里要算的格写 $expr、由本工具算”，
并说明 $calc 交计算器另算、只认计算器的函数。只改说明，执行体不改。句子是草稿，逐字以用户批的为准（改了这里跟着改）。
落仓时放 mengos-packages/table/tests/。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}

DIVISION_263 = ("表里要算的格写格公式 {\"$expr\": …}，由本工具算，函数用本说明里的（round、roundup、rounddown、ceiling、floor、if 等）。"
                "不要写成 {\"$calc\": …}：$calc 交给计算器另算，计算器只认它自己的函数（没有 round、ceiling、if），算不出的格不收。")
# 2.6.7（实验-残差口径对照 §17.7）：卡上可用函数合成一处，分工句里的部分清单改成指向那一处，其余逐字不变
DIVISION = DIVISION_263.replace("函数用本说明里的（round、roundup、rounddown、ceiling、floor、if 等）。", "函数用上面的可用函数。")


def _descs(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "description" and isinstance(v, str):
                acc.append(v)
            else:
                _descs(v, acc)
    elif isinstance(o, list):
        for x in o:
            _descs(x, acc)
    return acc


def build_text():
    return "\n".join(_descs(UNITS["table.build"]["signature"]["input_schema"], []))


# ── 正例 ─────────────────────────────────────────────────────────────

def test_pos_division_sentence_in_build_card_verbatim():
    assert DIVISION in build_text()


def test_pos_calc_mentioned_only_in_division_sentence():
    """$calc 只在分工这一句里出现（2.6.1 起说明里不举 $calc 的例子，这条不变）。"""
    t = build_text().replace(DIVISION, "")
    assert "$calc" not in t


# ── 反例 ─────────────────────────────────────────────────────────────

def test_neg_function_list_unchanged():
    """函数集、元数声明不变：只改说明，不加 ceil 之类别的工具的写法。"""
    rows = json.dumps(UNITS["table.build"]["signature"]["input_schema"], ensure_ascii=False)
    assert '"x-mengos-expr-params": {"round": [2], "roundup": [2], "rounddown": [2], "ceiling": [2], "floor": [2]}' in rows
    assert "ceil(" not in build_text()


def test_neg_check_and_export_cards_do_not_gain_calc():
    """table.check、table.export 不收 $calc / $expr 入参，不加这句。"""
    for tid in ("table.check", "table.export"):
        assert DIVISION not in "\n".join(_descs(UNITS[tid]["signature"]["input_schema"], []))
