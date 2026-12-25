"""2.6.4 残差契约口径（mengosv2 工程设计-残差契约口径 2026-12-01 §T；用户 2026-12-01 批的一句话规则）：
failed（TL-21a report.pointer）与 unfilled（TL-30e）只报“未满足部分”——哪条要求、哪几处、还差多少；
不报原因、不报改法、不复述对方现在写了什么。checks（逐条核验结果）照旧，含 reason / message，供引擎与人查。
句式原文见工程设计稿 §T.2（逐字待用户确认；改了这里跟着改）。数据全部虚构。落仓：mengos-packages/table/tests/。"""
import json
from pathlib import Path

import jsonschema
import pytest

import diag  # 2.6.5：诊断与解释到产出文件里取（tests/diag.py）
import model
import table_tool

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}

# 进模型的字样里不该再出现的（原因、改法、复述对方现值）
FORBIDDEN = ["没过：没有名为", "表里没有这些列", "现为", "应等于", "改成它", "不认识的函数", "可用：", "重新读", "不要直接改", "它要用的", "没有收：",
             "（现有", "这些列一个值都没有"]


def check(table, lines):
    out = table_tool.table_check({"table": table, "expect": "\n".join(lines)})
    jsonschema.validate(out, UNITS["table.check"]["signature"]["output_schema"])
    return out


def build(table, tmp_path):
    r = table_tool.run({"tool": "table.build", "payload": {"table": table}, "workdir": str(tmp_path)})
    assert r["ok"], r
    return r["output"]


ZONG = {"title": "虚构", "sheets": [{"id": "zong", "name": "总表", "columns": [{"title": "物品"}, {"title": "数量", "type": "integer"}],
                                    "rows": [{"物品": "螺栓", "数量": 4}, {"物品": "", "数量": None}]}]}


# ── failed：正例（句式） ──────────────────────────────────────────────

@pytest.mark.parametrize("line,want", [
    ("rows min=1 sheet=分表", "核对项“rows min=1 sheet=分表”未满足：缺表 分表"),
    ("columns 物品 规格 型号 sheet=总表", "核对项“columns 物品 规格 型号 sheet=总表”未满足：规格、型号"),
    ("nonempty 物品 数量 sheet=总表", "核对项“nonempty 物品 数量 sheet=总表”未满足：总表!A3、总表!B3"),
    ("rows min=5 sheet=总表", "核对项“rows min=5 sheet=总表”未满足：还差 3 行"),
    ("rows max=1 sheet=总表", "核对项“rows max=1 sheet=总表”未满足：多了 1 行"),
    ("sum_equal 数量 sheet=总表 from=分表 by=物品", "核对项“sum_equal 数量 sheet=总表 from=分表 by=物品”未满足：缺表 分表"),
    ("cell 总表/螺栓/数量 = 5", "核对项“cell 总表/螺栓/数量 = 5”未满足"),
])
def test_pos_failed_contract_sentence(line, want):
    out = check(ZONG, [line])
    assert out["failed"] == [want]


def test_pos_author_hint_is_part_of_requirement_and_kept():
    out = check(ZONG, ["cell 总表/螺栓/数量 = 5 # 提示：数量按图上数"])
    assert out["failed"] == ["核对项“cell 总表/螺栓/数量 = 5”未满足。提示：数量按图上数"]


def test_pos_where_list_truncated_with_count():
    rows = [{"物品": "", "数量": None} for _ in range(8)]
    out = check({"title": "x", "sheets": [{"id": "zong", "name": "总表", "columns": [{"title": "物品"}, {"title": "数量", "type": "integer"}], "rows": rows}]},
                ["nonempty 物品 sheet=总表"])
    # 落仓时改：8 行全空时内置“没有整列为空”也没过、排在前面，取 nonempty 那一句来核（草稿取的是 failed[0]）
    item = next(x for x in out["failed"] if x.startswith("核对项“nonempty"))
    assert item.endswith("等 8 处")
    assert item.count("总表!") == 5


def test_pos_whole_before_cell_and_cells_grouped_by_row():
    out = check(ZONG, ["cell 总表/螺栓/数量 = 5", "cell 总表/螺栓/物品 = 螺母", "rows min=1 sheet=分表"])
    assert out["failed"][0].endswith("缺表 分表")
    assert out["failed"][1] == "核对项“cell 总表/螺栓/数量 = 5”未满足；核对项“cell 总表/螺栓/物品 = 螺母”未满足"


# ── failed：反例 ──────────────────────────────────────────────────────

def test_neg_no_reason_no_fix_in_failed():
    out = check(ZONG, ["rows min=5 sheet=总表", "rows min=1 sheet=分表", "columns 物品 规格 sheet=总表", "nonempty 物品 数量 sheet=总表",
                       "cell 总表/螺栓/数量 = 5", "sum_equal 数量 sheet=总表 from=分表 by=物品"])
    text = "\n".join(out["failed"])
    for w in FORBIDDEN:
        assert w not in text, (w, out["failed"])


def test_neg_pass_na_unknown_not_reported():
    empty = {"title": "x", "sheets": [{"id": "zong", "name": "总表", "columns": [{"title": "物品"}, {"title": "数量", "type": "integer"}], "rows": []}]}
    out = check(empty, ["range 数量 min=1 sheet=总表", "columns 物品 数量 sheet=总表"])
    assert out["failed"] == []                    # pass、na 照旧不报；2.7.5 起没有内置“有数据行”


def test_neg_checks_entries_unchanged_for_audit_trail():
    """checks 的全字段（reason / message）照旧在审核记录里，只有 failed 改口径。
    2.6.5（17 TL-4c）：审核记录从 output.checks 挪到 check-report.json；output.checks 只留契约字段（见 test_265_contract.py）。"""
    out = diag.check_full({"table": ZONG, "expect": "rows min=1 sheet=分表\ncell 总表/螺栓/数量 = 5"})["output"]
    by = {c["line"]: c for c in out["checks"] if c["line"] > 0}
    assert by[1]["reason"] == "没有名为“分表”的表"
    assert "现为 4" in by[2]["message"]
    assert out["verdict"] == "fail"


# ── unfilled（table.build，TL-30e）─────────────────────────────────────

def _cg(rows, formula=None):
    cols = [{"key": "name", "title": "零件", "type": "text"}, {"key": "a", "title": "用量", "type": "number"},
            {"key": "q", "title": "需求数量", "type": "integer", "required": True, **({"formula": formula} if formula else {})}]
    return {"title": "采购", "sheets": [{"id": "cg", "name": "采购", "columns": cols, "rows": rows}]}


def test_pos_unfilled_formula_not_computed_says_only_which_column(tmp_path):
    out = build(_cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="ceil(a * 2.5)"), tmp_path)
    # 2.6.6：用了不在可用函数里的函数时报出是哪个（子要求①）；其他写不通的列公式仍是 U5（见 test_266_unfilled.py）
    # 2.6.7：句末接可用函数清单（test_267_fn_list.py）
    assert "表 cg 列 q（需求数量）的公式用了不在可用函数里的 ceil" + model.UNFILLED_FN_AVAIL in out["unfilled"]


def test_pos_unfilled_cell_expr_not_computed(tmp_path):
    out = build(_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/垫圈/用量 * 2"}}]), tmp_path)
    assert any(x.endswith("没有算出值") and "需求数量" in x for x in out["unfilled"]), out["unfilled"]


def test_pos_unfilled_plain_missing_and_sheet_without_rows_unchanged(tmp_path):
    t = _cg([{"$id": "r1", "零件": "螺栓", "用量": 3}])
    t["sheets"].append({"id": "zz", "name": "总表", "columns": [{"title": "物品"}]})          # 漏写 rows（2.9.2：明写空数组的见 test_292_notices.py）
    out = build(t, tmp_path)
    assert "采购/螺栓/需求数量 未填" in out["unfilled"]
    assert any(x.startswith("表 zz") and x.endswith("没有数据行") for x in out["unfilled"])


def test_neg_unfilled_has_no_reason_or_fix(tmp_path):
    out = build(_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/垫圈/用量 * 2"}},
                     {"$id": "r2", "零件": "垫圈", "用量": "x"}], formula=None), tmp_path)
    out2 = build(_cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="mod(a, 2)"), tmp_path)
    from test_265_contract import allow_fn_list   # 2.6.7：“；可用函数：…”只许在那两句句末
    text = allow_fn_list("\n".join(out["unfilled"] + out2["unfilled"]))
    for w in FORBIDDEN + ["可用函数："]:
        assert w not in text, (w, text)


def test_neg_card_and_function_list_unchanged():
    s = json.dumps(UNITS["table.build"]["signature"]["input_schema"], ensure_ascii=False)
    assert '"x-mengos-expr-params": {"round": [2], "roundup": [2], "rounddown": [2], "ceiling": [2], "floor": [2]}' in s
