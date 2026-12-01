"""2.6.3 修法 A（mengosv2 工程设计-E6修法 2026-12-01 §A；已知问题 4）：
table.check 回执的 failed（verify_report.pointer）收齐“逐条未过项”——整表类没过的核对项也进，不只按格两类。
句式：核对项“<原文>”没过：<reason>[：<where 前 5 项>][（现有 <actual>，要求 <expected>）]。整表类排在按格类前面。
verdict、checks、summary 不变。数据全部虚构。落仓时放 mengos-packages/table/tests/。"""
import json
from pathlib import Path

import jsonschema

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
    assert "没有名为“分表”的表" in out["failed"][0]
    assert "rows min=1 sheet=分表" in out["failed"][0]          # 带核对项原文，模型知道是哪一条


def test_pos_missing_columns_lists_where():
    out = check(book(ZONG), ["columns 名称 规格 型号 sheet=总表"])
    assert len(out["failed"]) == 1
    assert "表里没有这些列" in out["failed"][0] and "规格" in out["failed"][0] and "型号" in out["failed"][0]


def test_pos_rows_count_without_reason_states_actual_and_expected():
    """rows 类没过时 checks 里只有 actual/expected、没有 reason ⟹ 句子里说出现有几行、要求几行。"""
    out = check(book(("zong", "总表", [])), ["rows min=3 sheet=总表"])
    assert len(out["failed"]) == 1
    s = out["failed"][0]
    assert "0" in s and "3" in s


def test_pos_whole_table_items_come_before_cell_items():
    """下一轮只看得到前几条：整表类（缺表、缺列）排在按格类前面。"""
    out = check(book(ZONG), ["cell 总表/螺栓/数量 = 5", "rows min=1 sheet=分表"])
    assert len(out["failed"]) == 2
    assert "没有名为“分表”的表" in out["failed"][0]
    assert "总表/螺栓/数量" in out["failed"][1]


def test_pos_every_fail_in_checks_is_spoken_in_failed():
    """契约口径：checks 里 verdict=fail 的每一条，failed 里都有对应的一句（按格同一行的几条并成一句）。"""
    lines = ["rows min=1 sheet=分表", "columns 名称 规格 sheet=总表", "cell 总表/螺栓/数量 = 5", "range 数量 max=1 sheet=总表"]
    out = check(book(ZONG), lines)
    fails = [c for c in out["checks"] if c["verdict"] == "fail"]
    spoken = "\n".join(out["failed"])
    for c in fails:
        key = c.get("message") or c["src"]
        assert key in spoken, (c, out["failed"])


# ── 反例 ─────────────────────────────────────────────────────────────

def test_neg_passing_whole_table_items_not_in_failed():
    out = check(book(ZONG), ["rows min=1 sheet=总表", "columns 名称 数量 sheet=总表"])
    assert out["verdict"] == "pass"
    assert out["failed"] == []


def test_neg_na_and_unknown_not_in_failed():
    """2.6.2 的 na（被核的表没有数据行）与 unknown（核不了）不是“没过”，不进 failed。"""
    out = check(book(("zong", "总表", [])), ["range 数量 min=1 sheet=总表"])
    assert out["failed"] == []


def test_neg_cell_items_unchanged():
    """按格两类照旧：同一行几条并成一句，用“；”隔开，不带核对项原文前缀。"""
    out = check(book(("zong", "总表", [{"名称": "螺栓", "数量": 4}])), ["cell 总表/螺栓/数量 = 5", "cell 总表/螺栓/数量 = 6"])
    assert len(out["failed"]) == 1
    assert out["failed"][0].count("；") >= 1
    assert not out["failed"][0].startswith("核对项“")


def test_neg_verdict_and_checks_unchanged_by_fix():
    """只改 failed，不改 verdict、checks 的条目。"""
    out = check(book(ZONG), ["rows min=1 sheet=分表"])
    c = [x for x in out["checks"] if x["line"] == 1][0]
    assert c == {"line": 1, "src": "rows min=1 sheet=分表", "kind": "rows", "verdict": "fail", "reason": "没有名为“分表”的表"}
