"""2.6.3 修法 A（mengosv2 工程设计-E6修法 2026-12-01 §A；已知问题 4）：
table.check 回执的 failed（verify_report.pointer）收齐“逐条未过项”——整表类没过的核对项也进，不只按格两类。
句式：核对项“<原文>”没过：<reason>[：<where 前 5 项>][（现有 <actual>，要求 <expected>）]。整表类排在按格类前面。
verdict、checks、summary 不变。数据全部虚构。落仓时放 mengos-packages/table/tests/。
2.6.4（残差契约口径）：failed 的句式改为 F1–F6（核对项“<原文>”未满足[：<位置或计数>]），不再带 reason、现有、要求；
本文件按新句式改断言，被核的内容不变。新句式的全套验收在 test_264_contract.py。"""
import json
from pathlib import Path

import jsonschema

import diag  # 2.6.5：诊断与解释到产出文件里取（tests/diag.py）
import table_tool

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
COLS = [{"key": "name", "title": "名称"}, {"key": "qty", "title": "数量", "type": "number"}]


def book(*sheets):
    """sheets: (id, 表名, 行)。"""
    return {"title": "虚构分解单", "sheets": [{"id": i, "name": n, "columns": COLS, "rows": rows} for i, n, rows in sheets]}


def check(table, lines):
    out = table_tool.table_check({"table": table, "expect": "\n".join(lines)})
    jsonschema.validate(out, UNITS["table.check"]["signature"]["output_schema"])
    return out


ZONG = ("zong", "总表", [{"名称": "螺栓", "数量": 4}])


# ── 正例 ─────────────────────────────────────────────────────────────

def test_pos_missing_sheet_goes_into_failed():
    """E6 run2/run3 的情形：核对项点名的表不存在 ⟹ failed 里有一句说出表名。"""
    out = check(book(ZONG), ["rows min=1 sheet=分表"])
    assert out["verdict"] == "fail"
    assert len(out["failed"]) == 1
    assert out["failed"][0] == "核对项“rows min=1 sheet=分表”未满足：缺表 分表"          # 2.6.4：F3；带核对项原文，模型知道是哪一条


def test_pos_missing_columns_lists_where():
    out = check(book(ZONG), ["columns 名称 规格 型号 sheet=总表"])
    assert len(out["failed"]) == 1
    assert out["failed"][0] == "核对项“columns 名称 规格 型号 sheet=总表”未满足：规格、型号"     # 2.6.4：F2，不带“表里没有这些列”


def test_pos_rows_count_without_reason_states_actual_and_expected():
    """rows 类没过时 checks 里只有 actual/expected、没有 reason ⟹ 2.6.4：句子里说出还差几行（F4），不复述现有几行。"""
    out = check(book(("zong", "总表", [])), ["rows min=3 sheet=总表"])
    assert out["failed"] == ["总表 没有行，只有列名"]   # 2.7.5：rows 写了下限、一行都没有，用已签的那句（判-13 第十一节）
    out = check(book(("zong", "总表", [{"名称": "螺栓", "数量": 4}])), ["rows min=3 sheet=总表"])
    assert out["failed"] == ["核对项“rows min=3 sheet=总表”未满足：还差 2 行"]     # 有行但不够：照旧 F4


def test_pos_whole_table_items_come_before_cell_items():
    """下一轮只看得到前几条：整表类（缺表、缺列）排在按格类前面。"""
    out = check(book(ZONG), ["cell 总表/螺栓/数量 = 5", "rows min=1 sheet=分表"])
    assert len(out["failed"]) == 2
    assert out["failed"][0].endswith("缺表 分表")
    assert "总表/螺栓/数量" in out["failed"][1]


def test_pos_every_fail_in_checks_is_spoken_in_failed():
    """契约口径：checks 里 verdict=fail 的每一条，failed 里都有对应的一句（按格同一行的几条并成一句）。"""
    lines = ["rows min=1 sheet=分表", "columns 名称 规格 sheet=总表", "cell 总表/螺栓/数量 = 5", "range 数量 max=1 sheet=总表"]
    out = check(book(ZONG), lines)
    fails = [c for c in out["checks"] if c["verdict"] == "fail"]
    spoken = "\n".join(out["failed"])
    for c in fails:
        key = f"核对项“{c['src']}”未满足"       # 2.6.4：每条没过的核对项都按原文说出（F1–F5），不再带 message
        assert key in spoken, (c, out["failed"])


# ── 反例 ─────────────────────────────────────────────────────────────

def test_neg_passing_whole_table_items_not_in_failed():
    out = check(book(ZONG), ["rows min=1 sheet=总表", "columns 名称 数量 sheet=总表"])
    assert out["verdict"] == "pass"
    assert out["failed"] == []


def test_neg_na_and_unknown_not_in_failed():
    """2.6.2 的 na（被核的表没有数据行）与 unknown（核不了）不是“没过”，不进 failed。"""
    out = check(book(("zong", "总表", [])), ["range 数量 min=1 sheet=总表"])
    assert out["failed"] == []                    # range 照旧 na 不报；2.7.5 起没有内置“有数据行”


def test_neg_cell_items_unchanged():
    """按格两类：同一行几条并成一句，用“；”隔开（r17y 不变）。2.6.4：每句改为 F1（核对项“<原文>”未满足），不再是“现为…应等于…”。"""
    out = check(book(("zong", "总表", [{"名称": "螺栓", "数量": 4}])), ["cell 总表/螺栓/数量 = 5", "cell 总表/螺栓/数量 = 6"])
    assert len(out["failed"]) == 1
    assert out["failed"][0] == "核对项“cell 总表/螺栓/数量 = 5”未满足；核对项“cell 总表/螺栓/数量 = 6”未满足"


def test_neg_verdict_and_checks_unchanged_by_fix():
    """只改 failed，不改 verdict、checks 的条目。"""
    out = check(book(ZONG), ["rows min=1 sheet=分表"])
    c = [x for x in out["checks"] if x["line"] == 1][0]
    # 2.6.5（17 TL-4c）：output 的条目只留契约字段；reason 在 check-report.json 里，与 2.6.4 相同
    assert c == {"line": 1, "src": "rows min=1 sheet=分表", "kind": "rows", "verdict": "fail"}
    full = diag.check_full({"table": book(ZONG), "expect": "rows min=1 sheet=分表"})["output"]
    c = [x for x in full["checks"] if x["line"] == 1][0]
    assert c == {"line": 1, "src": "rows min=1 sheet=分表", "kind": "rows", "verdict": "fail", "reason": "没有名为“分表”的表"}
