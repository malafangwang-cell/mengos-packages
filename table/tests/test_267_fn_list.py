"""2.6.7（mengosv2 实验-残差口径对照 2026-12-01 §17.5、§17.7；立法者 2026-12-02「同意。」）。

① 未填项里“用了不在可用函数里的”两句，句末接完整的可用函数清单：「；可用函数：round、abs、…、countif」，
   清单由求值器的函数表生成（formula.FN_LIST，次序同 FUNCS、AGG、XFUNCS），顿号连；不加现值、应值、改法、原因。
   其他句子（引用缺值、除数为零、兜底 U5／U6）不动。
② 表格卡上的可用函数合成一处完整清单（make_registration.CARD_FN），同样从函数表生成；写明取整五个函数一个或两个参数都可用
   （照 FUNCS 的元数）；别处列举函数的地方改成指向这一处。核对、导出两份与 build 一份一起改。数据全部虚构。"""
import json
import re
import sys
from pathlib import Path

import pytest

import formula as F
import model
import table_tool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_registration as MR  # noqa: E402
from test_265_contract import FORBIDDEN, allow_fn_list  # noqa: E402
from test_266_unfilled import CASES, _cg, build  # noqa: E402

REG = __import__("diag").strip_272(json.loads((ROOT / "registration.json").read_text(encoding="utf-8")))   # 2.7.2：去掉 readonly 再比早先的钉值
UNITS = {u["tool_id"]: u for u in REG["units"]}
TABLE_ORDER = [*F.FUNCS, *F.AGG, *F.XFUNCS]          # 函数表的次序
FULL = "、".join(TABLE_ORDER)


# ── ① 两句加清单：正例 ─────────────────────────────────────────────────

def test_pos_column_formula_sentence_ends_with_full_list(tmp_path):
    out = build(CASES["col_fn"][0], tmp_path)
    assert "表 cg 列 q（需求数量）的公式用了不在可用函数里的 ceil、mod；可用函数：" + FULL in out["unfilled"]


def test_pos_cell_formula_sentence_ends_with_full_list(tmp_path):
    out = build(CASES["cell_fn"][0], tmp_path)
    assert "采购/螺栓/需求数量 的格公式用了不在可用函数里的 ceil、Mod；可用函数：" + FULL in out["unfilled"]


def test_pos_list_in_sentence_equals_function_table(tmp_path):
    """从实际输出里取出清单，逐个与函数表比：名字、次序、个数都一致，每个名字求值器都认。"""
    out = build(CASES["col_fn"][0], tmp_path)
    line = next(x for x in out["unfilled"] if "不在可用函数里" in x)
    head, tail = line.split("；可用函数：")
    names = tail.split("、")
    assert names == TABLE_ORDER == list(F.FN_NAMES)
    assert {"sqrt", "sumif", "countif", "ceiling", "floor"} <= set(names)
    for n in names:
        assert n not in F.unknown_fns(F.tokenize(f"{n}(a)"))
    assert model.UNFILLED_FN_AVAIL == "；可用函数：" + F.FN_LIST and F.FN_LIST == FULL


def test_pos_list_not_hand_written():
    """清单不手写：formula.py 从函数表拼出 FN_LIST；求值器、未填项、卡三处的源码里都没有手写的函数名单。"""
    src = (ROOT / "formula.py").read_text(encoding="utf-8")
    assert "FN_NAMES = (*FUNCS, *AGG, *XFUNCS)" in src and 'FN_LIST = "、".join(FN_NAMES)' in src
    for f in ("formula.py", "model.py"):
        code = (ROOT / f).read_text(encoding="utf-8")
        assert FULL not in code and "sqrt、" not in code, f      # 没有手写的整份名单
    # 卡上那一处由 _fn_card() 从函数表拼出（见 test_pos_card_list_generated_from_function_table）


# ── ① 反例：其他句子不动，不加现值、应值、改法、原因 ─────────────────────

@pytest.mark.parametrize("cid", ["cell_empty", "cell_divzero", "cell_other", "col_other"])
def test_neg_other_sentences_unchanged(cid, tmp_path):
    table, want = CASES[cid]
    out = build(table, tmp_path)
    assert want in out["unfilled"]
    assert not any("可用函数：" in x for x in out["unfilled"])


def test_neg_fn_sentences_add_nothing_but_the_list(tmp_path):
    out = build(CASES["col_fn"][0], tmp_path)
    line = next(x for x in out["unfilled"] if "不在可用函数里" in x)
    assert line == model.UNFILLED_FORMULA_FN.format(label="cg", key="q", title="需求数量", fns="ceil、mod")
    for w in ("现为", "应等于", "改成", "改为", "原因", "因为", "（可用：", "不认识的函数"):
        assert w not in line


@pytest.mark.parametrize("cid", sorted(CASES))
def test_neg_fn_list_label_only_in_the_two_sentences(cid, tmp_path):
    """整份 output 的禁用表照旧（含“可用：”）；“可用函数：”只许出现在两句句末，别处一律算禁用字样。"""
    out = build(CASES[cid][0], tmp_path)
    s = allow_fn_list(json.dumps(out, ensure_ascii=False))
    assert "可用函数：" in FORBIDDEN
    assert not [w for w in FORBIDDEN if w in s], cid
    for x in out["unfilled"]:
        if "可用函数：" in x:
            assert re.search(r"(的公式|的格公式)用了不在可用函数里的 [^；]+；可用函数：", x) and x.endswith(F.FN_LIST)


def test_neg_allow_fn_list_does_not_hide_stray_label():
    assert "可用函数：" in allow_fn_list("表 cg 的说明；可用函数：" + F.FN_LIST)


# ── ② 卡上清单：完整、单一来源 ─────────────────────────────────────────

def _table_desc(tid):
    return UNITS[tid]["signature"]["input_schema"]["properties"]["table"]["description"]


def test_pos_card_list_generated_from_function_table():
    assert MR.CARD_FN == MR._fn_card()
    assert MR.CARD_FN.startswith("可用函数：" + FULL + "。")
    assert UNITS["table.build"]["capability"]["constraints"]["formula_functions"] == TABLE_ORDER


def test_pos_card_states_single_argument_rounding_per_arity():
    grp = [n for n in TABLE_ORDER if F.FUNCS.get(n) == (1, 2)]
    assert grp == ["round", "roundup", "rounddown", "ceiling", "floor"]
    assert "、".join(grp) + " 写一个或两个参数" in MR.CARD_FN
    assert "ceiling(x)" in MR.CARD_FN and "ceiling(x, 50)" in MR.CARD_FN
    for n in grp:
        F.parse(f"{n}(a)", lambda x: x)                   # 单参数求值器照收
        F.parse(f"{n}(a, 2)", lambda x: x)


@pytest.mark.parametrize("tid", ["table.build", "table.check", "table.export"])
def test_pos_card_has_one_complete_list_and_no_other_enumeration(tid):
    d = _table_desc(tid)
    assert d.count(MR.CARD_FN) == 1 and d.count(FULL) == 1
    rest = d.replace(MR.CARD_FN, "").replace("（没有 round、ceiling、if）", "")   # 后者说的是计算器没有的函数，不是本表的清单
    names = "|".join(sorted(map(re.escape, TABLE_ORDER), key=len, reverse=True))
    pair = re.compile(rf"(?<![\w(])({names})、({names})(?![\w(])")
    assert not pair.search(rest), pair.search(rest)        # 卡上别处不再列举函数名
    for old in ("可用 round、abs、min、max", "公式还可用", "ceiling(x, 倍数)、floor(x, 倍数)", "位数可省", "if 等"):
        assert old not in d, old


def test_pos_build_card_division_sentence_points_to_the_list():
    d = _table_desc("table.build")
    assert "函数用上面的可用函数。" in d and d.index(MR.CARD_FN) < d.index("函数用上面的可用函数。")
    assert d.index(MR.CARD_FN) < d.index("式里可用数、可用函数、")


def test_neg_card_edits_only_function_list():
    """2.6.7 的卡上改动只有 CARD_267 四处：还原后与 2.6.6 的卡逐字相同（钉 2.6.6 说明的哈希）。"""
    import hashlib
    import diag
    pinned = {"table.build": "08a89e50162572e6", "table.check": "66319ce1ff41672f", "table.export": "66319ce1ff41672f"}
    for tid, h in pinned.items():
        d = _table_desc(tid)
        for new, old in diag.card_286_edits() + diag.card_w15_edits() + diag.card_272_edits() + diag.card_269_edits() + diag.card_267_edits():   # 2.7.7 表 id 那一句先还原
          # 2.6.9 引用句定稿先还原
            d = d.replace(new, old)
        assert hashlib.sha256(d.encode()).hexdigest()[:16] == h, tid
