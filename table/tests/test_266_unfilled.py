"""2.6.6 未填项按子要求报（mengosv2 实验-残差口径对照 2026-12-01 §16.4–16.5；立法者 2026-12-02 批句式）。

“公式算得出”不是一条要求，而是几条子要求；未填项逐条报未满足的那一处：
  ① 用了不在可用函数里的函数：「表 {表} 列 {列}（{标题}）的公式用了不在可用函数里的 {f1}、{f2}」／「{格} 的格公式用了不在可用函数里的 {f…}」
  ② 引用的格没有值：「{格} 的格公式引用的 {Z} 没有值」
  ③ 除数为零：「{格} 的格公式除数为零」
  其他算不出的情形仍是 U5／U6 兜底。不给“（可用：…）”、现值、改法、原因；原文照旧进诊断文件。
  2.6.7：① 的两句句末接“；可用函数：…”（完整清单，见 test_267_fn_list.py）；②③与兜底不变。
判定取求值器的结构化结果（formula.FormulaError.fns、model 的 t.expr_fail 种类），不解析原因文本。数据全部虚构。"""
import json
import sys
from pathlib import Path

import pytest

import diag
import formula as F
import model
import table_tool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_registration as MR  # noqa: E402
from test_265_contract import FORBIDDEN, allow_fn_list  # noqa: E402  整份 output 禁用字样（含“可用：”）照旧；2.6.7 起“可用函数：”只许在两句句末

REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}


def _cg(rows, formula=None):
    cols = [{"key": "name", "title": "零件", "type": "text"}, {"key": "a", "title": "用量", "type": "number"},
            {"key": "q", "title": "需求数量", "type": "integer", "required": True, **({"formula": formula} if formula else {})}]
    return {"title": "采购", "sheets": [{"id": "cg", "name": "采购", "columns": cols, "rows": rows}]}


def build(table, workdir):
    r = table_tool.run({"tool": "table.build", "payload": {"table": table}, "workdir": str(workdir)})
    assert r["ok"], r
    return r["output"]


CASES = {
    # ① 列公式：两个不认的函数，同名不分大小写只报一次，照原样拼写、按出现先后
    "col_fn": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="ceil(a * 2.5) + mod(a, 2) + CEIL(a)"),
               "表 cg 列 q（需求数量）的公式用了不在可用函数里的 ceil、mod" + model.UNFILLED_FN_AVAIL),
    # ① 格公式
    "cell_fn": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "ceil(采购/垫圈/用量 * 2) + Mod(3, 2)"}},
                     {"$id": "r2", "零件": "垫圈", "用量": 2, "需求数量": 1}]),
                "采购/螺栓/需求数量 的格公式用了不在可用函数里的 ceil、Mod" + model.UNFILLED_FN_AVAIL),
    # ② 引用的格没有值
    "cell_empty": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/垫圈/用量 * 2"}},
                        {"$id": "r2", "零件": "垫圈", "需求数量": 1}]),
                   "采购/螺栓/需求数量 的格公式引用的 采购/垫圈/用量 没有值"),
    # ③ 除数为零
    "cell_divzero": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/垫圈/用量 / 采购/垫片/用量"}},
                          {"$id": "r2", "零件": "垫圈", "用量": 4, "需求数量": 1},
                          {"$id": "r3", "零件": "垫片", "用量": 0, "需求数量": 1}]),
                     "采购/螺栓/需求数量 的格公式除数为零"),
    # 兜底 U6：指不到的行
    "cell_other": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/没有这行/用量 * 2"}}]),
                   "采购/螺栓/需求数量 没有算出值"),
    # 兜底 U5：列公式写了不是列的名字，没有不认的函数
    "col_other": (_cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="roundup(重量 * 2)"),
                  "表 cg 列 q（需求数量）的公式没有算出值"),
}


@pytest.mark.parametrize("cid", ["col_fn", "cell_fn"])
def test_pos_unknown_function_names_which(cid, tmp_path):
    table, want = CASES[cid]
    assert want in build(table, tmp_path)["unfilled"]


def test_pos_ref_without_value_names_which_cell(tmp_path):
    table, want = CASES["cell_empty"]
    out = build(table, tmp_path)
    assert want in out["unfilled"]
    assert "采购/螺栓/需求数量 未填" not in out["unfilled"]           # 同一格不再报一次未填


def test_pos_divisor_zero(tmp_path):
    table, want = CASES["cell_divzero"]
    assert want in build(table, tmp_path)["unfilled"]


@pytest.mark.parametrize("cid", ["cell_other", "col_other"])
def test_pos_fallback_keeps_u5_u6(cid, tmp_path):
    table, want = CASES[cid]
    out = build(table, tmp_path)
    assert want in out["unfilled"], out["unfilled"]
    assert not any("不在可用函数里" in x or "除数为零" in x or "引用的" in x for x in out["unfilled"])


def test_pos_judged_from_structure_not_reason_text(tmp_path):
    """写法错误先报的不是“不认识的函数”（原文是“公式多出了内容”），子要求①照样按 FormulaError.fns 判出。"""
    with pytest.raises(F.FormulaError) as ei:
        F.parse("a b + ceil(a)", lambda n: n)
    assert "不认识的函数" not in str(ei.value) and ei.value.fns == ("ceil",)
    out = build(_cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="a b + ceil(a)"), tmp_path)
    assert "表 cg 列 q（需求数量）的公式用了不在可用函数里的 ceil" + model.UNFILLED_FN_AVAIL in out["unfilled"]
    t = model.normalize(CASES["cell_empty"][0])
    why = next(iter(t.expr_fail.values()))
    assert why[0] == "empty" and why[2][0] == "cell"         # 引用的格是结构里的定位，不是文字


def test_pos_formula_error_fns_default_and_known():
    assert F.FormulaError("x").fns == ()
    with pytest.raises(F.FormulaError) as ei:
        F.parse("round(a, b)", lambda n: n)                  # 写法错，但函数都认
    assert ei.value.fns == ()
    assert F.parse("ceiling(a) + total(a)", lambda n: n)     # 可用函数照常


@pytest.mark.parametrize("cid", sorted(CASES))
def test_neg_whole_output_has_no_forbidden_words(cid, tmp_path):
    out = build(CASES[cid][0], tmp_path)
    s = allow_fn_list(json.dumps(out, ensure_ascii=False))
    hit = [w for w in FORBIDDEN if w in s]
    assert not hit, (cid, hit)


@pytest.mark.parametrize("cid,needle", [("col_fn", "不认识的函数 ceil（可用："), ("cell_fn", "不认识的函数 ceil（可用："),
                                        ("cell_empty", "算不出：它要用的 采购/垫圈/用量 还是空的"),
                                        ("cell_divzero", "算不出：算式里除数为零")])
def test_pos_original_reason_still_in_diagnostics_file(cid, needle, tmp_path):
    out = build(CASES[cid][0], tmp_path)
    assert any(needle in w["message"] for w in diag.warnings(out, tmp_path)), diag.warnings(out, tmp_path)


def test_pos_card_s4_covers_sub_requirements():
    b = UNITS["table.build"]["signature"]
    assert MR.CARD_S4_UNFILLED in b["input_schema"]["description"]
    assert "（用了不在可用函数里的哪些函数、引用的哪一格没有值、除数为零）" in MR.CARD_S4_UNFILLED
    assert "可用：" not in MR.CARD_S4_UNFILLED
