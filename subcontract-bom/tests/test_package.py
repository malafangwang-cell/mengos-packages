"""安装包清单自检（WP-W6 §2；TL-31）。r19（本地实验，功能清单 A3、A5）：rack.layout 拆掉，排布推算写成事实表里的格公式。

A3/A5 的回放用例要用到表格包（model.normalize、table.check）：按 MENGOS_TABLE_SRC 或 ../table（包仓布局，须为 table 2.6.0 及以上）找，找不到就跳过。
"""
import hashlib
import json
import re
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
CODES = [re.search(r"（([A-Z]\d+(?:\.\d+)?)）", n).group(1) for n in M["norms"]]
NORM = dict(zip(CODES, M["norms"]))
CHECKS = M["checks"][0]["expect"]
T_READING_CHECKS = json.loads((ROOT / "design" / "tables.json").read_text(encoding="utf-8"))["reading_sheets"]["checks"]
GOLDEN = json.loads((ROOT / "tests" / "fixtures" / "rack_layout_golden.json").read_text(encoding="utf-8"))

_TABLE = next((p for p in ([Path(os.environ["MENGOS_TABLE_SRC"])] if os.environ.get("MENGOS_TABLE_SRC") else []) + [ROOT.parent / "table"] if (p / "model.py").is_file()), None)
needs_table = pytest.mark.skipif(_TABLE is None, reason="没有表格包源码")
if _TABLE is not None:
    sys.path.insert(0, str(_TABLE))


def test_norms_r19():
    """r19：D13、G2、G3、G5、G6 改写（推算量写成格公式），R7.0 的数量格改写成格公式；共 94 条，条文里不再有排布计算工具与 $calc。"""
    assert len(M["norms"]) == 104 and M["for"] == ["table"]           # 0.8.0 D-1 改稿：加总则 F0；r22：去掉 R9.2、T0，加生成的 F1；0.7.0（LD-D1）：加 Q1–Q10
    assert CODES.index("R7.0") + 1 == CODES.index("R7.1")
    for n in M["norms"]:
        assert "排布计算" not in n and "rack.layout" not in n and "$calc" not in n
    w = "本条算出的量在事实表里写成格公式"
    assert [c for c, n in zip(CODES, M["norms"]) if n.endswith(w)] == []     # r22：写法归表格工具，四条的尾句去掉
    d = NORM["D13"]
    assert "推算量（算式见 F1）" in d and "层段数" in d and "总长" in d and "F1" in CODES
    assert "count: true" not in d and "count: true" not in NORM["R1.1"]      # r22：包里不写表格工具的写法
    assert "$" not in "".join(M["norms"]) and "R9.2" not in CODES and "T0" not in CODES
    assert "count.series 的 chain" in NORM["G3"]                     # 读图规则一字不动
    assert "不为整数的列入问题表" in NORM["G5"]


def test_no_tools_no_types():
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}
    assert "runtime" not in M and "tool_titles" not in M and "certification_material" not in M
    assert not (ROOT / "registration.json").exists() and not (ROOT / "rack_tool.py").exists()


def test_content_hash_is_current():
    from make_package import content_hash
    assert M["content_hash"] == content_hash()


def test_checks_r19():
    assert len(CHECKS) == 96                       # 0.8.0 D-1 改稿（28 号）：+ 14（新增推算量各一条算式核对）；r22：83 − 10（口径待客户定的数量行不生成）+ 2（G8 读数自检）+ 4（T0 的算式进算式表）；0.7.0 E-2：+ 3（读数表至少 1 行、人补表 who/when 可整列为空、人补表注释行）
    for row in ("列数", "横梁层数", "托盘区一每格每层托盘数", "托盘区二排数", "托盘区一双深位组数", "托盘区二巷道数", "合计排数", "合计双深位组数", "合计巷道数"):
        assert any(c.startswith(f"cell 排布事实/{row}/值 = ") for c in CHECKS), row
    assert any(c.startswith("cell 排布事实/托盘区一排数/值 = floor(排布事实/托盘区一排数/值)") for c in CHECKS)
    assert not any("rack" in c for c in CHECKS)


# r20（功能清单补一 D3）：原 rack.layout 的那句提示（W3，逐字）作为作者提示放回“各区排数是整数”两条核对项的行尾
HINT_R20 = "排数应为整数；层间距的段数只数一条竖向尺寸链上的（G3），主视图上的那条链最可靠。层段数取数串回执里层间距那个值出现的次数，它比横梁层数少 1。"   # r22g 加了后一句


def test_d3_integer_rows_hint_r20():
    for zz in ("托盘区一", "托盘区二"):
        line = f"cell 排布事实/{zz}排数/值 = floor(排布事实/{zz}排数/值) # 提示：{HINT_R20}"
        assert line in CHECKS, zz
    assert sum(1 for c in CHECKS if "# 提示：" in c) == 5          # r22：再加 G8 两条读数自检的提示


@needs_table
def test_d3_hint_shown_when_rows_not_integer():
    import model
    from checker import run_checks
    line = next(c for c in CHECKS if c.startswith("cell 排布事实/托盘区一排数/值 = floor("))
    t = model.normalize({"title": "T", "sheets": [{"id": "facts", "name": "排布事实", "columns": [{"title": "项名", "type": "text"}, {"title": "值", "type": "number"}],
                                                   "rows": [{"项名": "托盘区一托盘数", "值": 100}, {"项名": "列数", "值": 3}, {"项名": "横梁层数", "值": 11},
                                                            {"项名": "托盘区一排数", "值": {"$expr": "排布事实/托盘区一托盘数/值 / (排布事实/列数/值 * 排布事实/横梁层数/值)"}}]}]})
    res, _ = run_checks(t, line)
    c = [x for x in res if x["line"] > 0][0]
    assert c["verdict"] == "fail" and c["message"].endswith("。提示：" + HINT_R20)
    assert "重新读它用到的读出量：排布事实/托盘区一托盘数/值、排布事实/列数/值、排布事实/横梁层数/值" in c["message"]


def _row_names():
    """D13 与 R7.0 写明的项名、行名（引号里的名字）。"""
    t = json.loads((ROOT / "design" / "tables.json").read_text(encoding="utf-8"))   # r22：名字在名册里定义一次
    return set(t["facts_read"]) | set(t["facts_derived"]) | set(t["master_rows"])


def test_check_rows_are_named_in_norms():
    """按条文写出的表，核对项全部找得到行：核对项左右两边用到的每个行名，D13（事实）或 R7.0（总清单）里都写明了。"""
    names = _row_names()
    missing = set()
    for c in CHECKS:
        for sheet, row in re.findall(r"(排布事实|总清单)/([^/\s{}]+)/", c):
            if row not in names and row.replace("托盘区二", "托盘区一") not in names:   # “托盘区一……这样”：托盘区二照此类推
                missing.add(f"{sheet}/{row}")
    assert not missing, sorted(missing)


# ───────────── A3、A5 验收 3：拿 rack.layout 的金样回放 ─────────────
ZONE = {"甲": "托盘区一", "乙": "托盘区二"}


def _fact_rows(fd):
    """按条文写一张事实表：读出量填数，算出量写核对项里的那些式子（区按金样里给了的写）。"""
    zones = [z for z in ("甲", "乙") if z in fd.get("zones", {})]
    R = lambda name: f"排布事实/{name}/值"
    rows = []

    def put(name, value):
        if value is not None:
            rows.append({"项名": name, "$count": {"值": value}})
    put("总长", fd.get("run_length"))
    put("列距", fd.get("column_pitch"))
    put("层段数", fd.get("level_segments"))
    put("横梁净长CE", fd.get("beam_clear"))
    if "columns_read" in fd:
        put("列数", fd["columns_read"])
    else:
        put("列数", {"$expr": f"{R('总长')} / {R('列距')}"})
    put("每排立柱片数", {"$expr": f"{R('列数')} + 1"})
    put("横梁层数", {"$expr": f"{R('层段数')} + 1"})
    for z in zones:
        zz, p = ZONE[z], fd["zones"][z]
        put(f"{zz}托盘数", p.get("pallets"))
        put(f"{zz}托盘平面尺寸甲", p.get("pallet_plan_a"))
        put(f"{zz}托盘平面尺寸乙", p.get("pallet_plan_b"))
        put(f"{zz}每格每层托盘数", {"$expr": f"floor({R('横梁净长CE')} / min({R(zz + '托盘平面尺寸甲')}, {R(zz + '托盘平面尺寸乙')}))"})
        put(f"{zz}排数", {"$expr": f"{R(zz + '托盘数')} / ({R('列数')} * {R('横梁层数')} * {R(zz + '每格每层托盘数')})"})
        put(f"{zz}双深位组数", {"$expr": f"{R(zz + '排数')} / 2"})
        put(f"{zz}巷道数", {"$expr": f"{R(zz + '双深位组数')} / 2"})
    for tot, item in (("合计排数", "排数"), ("合计双深位组数", "双深位组数"), ("合计巷道数", "巷道数")):
        put(tot, {"$expr": " + ".join(R(ZONE[z] + item) for z in zones)} if zones else None)
    return rows


def _table(fd):
    return {"title": "排布", "sheets": [{"id": "facts", "name": "排布事实", "columns": [
        {"title": "项名", "type": "text"}, {"title": "取数/算式", "type": "text"}, {"title": "值", "type": "number", "required": True, "count": True}],
        "rows": _fact_rows(fd)}]}


def _flat_expected(computed):
    out = {}
    for k, name in (("columns", "列数"), ("frames_per_row", "每排立柱片数"), ("levels", "横梁层数")):
        if k in computed:
            out[name] = computed[k]
    for z, d in computed.get("zones", {}).items():
        for k, name in (("pallets_per_cell", "每格每层托盘数"), ("rows", "排数"), ("groups", "双深位组数"), ("aisles", "巷道数")):
            if k in d:
                out[ZONE[z] + name] = d[k]
    for k, name in (("rows", "合计排数"), ("groups", "合计双深位组数"), ("aisles", "合计巷道数")):
        if k in computed.get("total", {}):
            out[name] = computed["total"][k]
    return out


@needs_table
@pytest.mark.parametrize("case", [c for c in GOLDEN if "expect" in c and "computed" in c.get("expect", {})], ids=lambda c: c["id"])
def test_a3_formula_table_equals_rack_layout_golden(case):
    import model
    fd = case["payload"]["from_drawing"]
    if not all(isinstance(v, (int, float)) for k, v in fd.items() if k != "zones"):
        pytest.skip("数以字符串送达的用例只考工具的入参校验")
    t = model.normalize(_table(fd))
    sh = t.sheets[0]
    got = {r[0]: r[2] for r in sh.rows}
    want = _flat_expected(case["expect"]["computed"])
    assert want, case["id"]
    for name, v in want.items():
        assert got.get(name) == Decimal(v), (case["id"], name, got.get(name), v)


NEW_ROWS_28 = ("每片斜撑根数", "设水平交叉拉杆的横梁层数", "背交叉面数", "背交叉对数", "背交叉竖向格数", "背交叉节点层数",
               "托盘区一横撑长度", "托盘区二横撑长度", "托盘区一斜撑长度", "托盘区二斜撑长度",
               "托盘区一水平交叉拉杆长度", "托盘区二水平交叉拉杆长度", "背交叉斜拉杆长度", "背交叉水平拉杆长度")


def test_d1_28_f0_and_names():
    """28 号 7 件落地：总则 F0 写全三样；新增行在 D13、F1 里都有；T、K、G 条文的叫法统一成项名。"""
    f0, d13, f1 = NORM["F0"], NORM["D13"], NORM["F1"]
    assert "照回执写数" not in f0 and "值格写成对那张回执里那个数的引用（写法照表格卡），不抄数" in f0   # 数不从模型来（架构线 12-04 00:25）；包里不写 $ref（r22）
    assert "算式照原样写，不改写、不拆括号，只把名字换成格引用" in f0 and "写成 排布事实/名字/值" in f0 and "引本表的格也写表名" in f0
    for n in NEW_ROWS_28:
        assert f"{n} = " in f1, n
        assert n in d13 or n.replace("托盘区一", "").replace("托盘区二", "") in d13, n
    assert "合用背交叉面数、单独背交叉面数" in d13 and "背交叉面数，以及每个托盘区的托盘数" not in d13
    assert "合计巷道数 × 2" in NORM["T7"] and "合计巷道数 − 1" in NORM["G7"] and "合计双深位组数 ×" in NORM["T3.3"]
    assert "双边、双中背交叉连接件乘合用背交叉面数" in NORM["T3.2"] and "对应的背交叉面数" not in NORM["T3.2"]
    assert "合计排数 × 设水平交叉拉杆的列数 × 设水平交叉拉杆的横梁层数 × 2" in NORM["T2.1"]
    for code in ("T1.3", "T2.2", "T3.2"):
        assert "√" not in NORM[code] and "²" not in NORM[code], code   # 算式只在 F1 一处


@needs_table
def test_a5_new_fact_checks_pass_on_golden_table():
    import model
    from checker import run_checks
    case = next(c for c in GOLDEN if c["id"] == "P0-正例")
    t = model.normalize(_table(case["payload"]["from_drawing"]))
    # r21 的层段数读数核对要层间距、立柱高，rack.layout 的金样里没有这几项（它的验收见 test_r21_*）
    fact_checks = [c for c in CHECKS if c.startswith("cell 排布事实/") and "架深" not in c and "立柱总高" not in c and "设水平交叉拉杆" not in c
                   and not c.startswith(("cell 排布事实/立柱片总数/", "cell 排布事实/托盘区一立柱片数/", "cell 排布事实/托盘区二立柱片数/"))   # r22 新进算式表的几项不是原 rack.layout 的输出，金样里没有
                   and not any(c.startswith(f"cell 排布事实/{n}/") for n in NEW_ROWS_28)]   # 0.8.0 D-1 改稿新增的行同理
    res, _ = run_checks(t, "\n".join(fact_checks))
    bad = [c for c in res if c["line"] > 0 and c["verdict"] != "pass"]
    assert not bad, bad


# ───────────── A1 验收 2：核对项清单里每一条 cell 算式写成格公式建表，再用原核对项核，全过 ─────────────
@needs_table
def test_a1_round_trip_every_cell_check():
    import model
    from checker import run_checks
    cell_checks = [c for c in CHECKS if c.startswith("cell ")]
    addr = re.compile(r"(排布事实|总清单)/([^/\s(),]+)/(值|数量)")
    done = 0
    for c in cell_checks:
        left, right = (x.strip() for x in c[5:].split("=", 1))
        if left in right:
            continue                                   # “是整数”这类自指的核对（排数 = floor(排数)）不是式子，不往返
        cells = {left} | {"/".join(m) for m in addr.findall(right)}
        sheets = {"排布事实": [], "总清单": []}
        for i, a in enumerate(sorted(cells)):
            sname, row, col = a.split("/")
            val = {"$expr": right} if a == left else 2 + i % 5   # 读到的格填非零的数
            sheets[sname].append({"名": row, col: val})
        t = {"title": "往返", "sheets": [
            {"id": "facts", "name": "排布事实", "columns": [{"title": "名", "type": "text"}, {"title": "值", "type": "number"}], "rows": sheets["排布事实"] or [{"名": "空"}]},
            {"id": "bom", "name": "总清单", "columns": [{"title": "名", "type": "text"}, {"title": "数量", "type": "number"}], "rows": sheets["总清单"] or [{"名": "空"}]}]}
        tm = model.normalize(t)
        assert not tm.expr_fail, (c, tm.expr_fail)
        res, _ = run_checks(tm, c)
        assert [x["verdict"] for x in res if x["line"] > 0] == ["pass"], (c, res)
        done += 1
    assert done == len(cell_checks) - 5           # 两条“排数是整数”、层段数读数核对、G8 两条读数自检（都自指）不往返


# ───────────── r21（立法者 2026-11-24 批）─────────────
TIER_R21 = ("cell 排布事实/层段数/值 = min(排布事实/层段数/值, floor(排布事实/立柱总高/值 / 排布事实/层间距/值)) "
            "# 提示：层段数 × 层间距不超过立柱总高（下立柱高 + 上立柱高）。超过了，是层间距或层段数读错了：层间距是同一条竖向尺寸链上重复次数最多的那一段的长度，"
            "层段数是它重复的次数，两个都从数串回执的 most 里取（G3），只数一条链。")


def test_r22_norm_texts():
    assert NORM["R6.4"] == "[约束] （R6.4）主件数量是推算量，每个因子都是一项排布事实，定值只用 T9 与 R6.6 的；立库货架的按本规范 T 开头的推算规则"
    assert "计算器" not in "".join(M["norms"]) and "不心算" not in NORM["D13"]
    f1 = NORM["F1"]
    for piece in ("列数 = 总长 ÷ 列距", "立柱片总数 = 合计排数 × 每排立柱片数", "托盘区一立柱片数 = 托盘区一排数 × 每排立柱片数", "立柱总高 = 下立柱高 + 上立柱高"):
        assert piece in f1, piece


def test_r21_tier_check_present_after_beam_levels():
    assert TIER_R21 in CHECKS
    i = CHECKS.index(TIER_R21)
    assert CHECKS[i - 1].startswith("cell 排布事实/横梁层数/值 = ")


def _tier_table(n, pitch, upper=5000):
    import model
    rows = [{"项名": "层段数", "值": n}, {"项名": "层间距", "值": pitch}, {"项名": "下立柱高", "值": 6000}]
    if upper is not None:
        rows.append({"项名": "上立柱高", "值": upper})
    rows.append({"项名": "立柱总高", "值": {"$expr": "排布事实/下立柱高/值 + 排布事实/上立柱高/值"}})   # r22：立柱总高是事实表里的算式格
    return model.normalize({"title": "T", "sheets": [{"id": "facts", "name": "排布事实", "columns": [{"title": "项名", "type": "text"}, {"title": "值", "type": "number"}], "rows": rows}]})


@needs_table
def test_r21_tier_check_r19a_passes_r20a_fails():
    from checker import run_checks
    ok = [x for x in run_checks(_tier_table(9, 1200), TIER_R21)[0] if x["line"] > 0][0]       # 9 段 × 1200 ≤ 立柱总高 11000
    assert ok["verdict"] == "pass"
    bad = [x for x in run_checks(_tier_table(10, 1500), TIER_R21)[0] if x["line"] > 0][0]     # 10 段 × 1500 > 11000
    assert bad["verdict"] == "fail" and "把这一格改成它" not in bad["message"]
    assert "重新读这一格和它一起被核的格：排布事实/立柱总高/值、排布事实/层间距/值。提示：层段数 × 层间距不超过立柱总高" in bad["message"]


@needs_table
def test_r21_tier_check_one_piece_upright_not_evaluable():
    from checker import run_checks
    c = [x for x in run_checks(_tier_table(9, 1200, upper=None), TIER_R21)[0] if x["line"] > 0][0]
    assert c["verdict"] == "fail" and "排布事实/立柱总高/值 还是空的" in c["message"]      # r22：立柱总高是算式格，缺上立柱高时它算不出


# ───────────── 0.7.0（LD-D1）：读数表、人补表模板与读图器规范句 Q1–Q10 ─────────────
# 依据：K-3 取数回执约定（1.0.0-草 4）四章、五章；送审稿《读图器落地》A1–A8、A16。
# Q3–Q10 逐字取 K-4 定稿句（K4-01..K4-05、K4-06..K4-08 的 2.1 线句，2026-12-03 用户回“照建议”）；Q5 为 K4-03 建议句（换掉送审稿 A3 原句）。Q1、Q2 为 12-03 用户逐字定稿句（加表 id，人补表带 who、when）。
K3_READINGS_ROW_KEYS = ["$id", "name", "how", "state", "where", "value"]     # K-3 4.1
K3_HUMAN_ROW_KEYS = ["$id", "name", "action", "reason", "value", "who", "when"]  # K-3 5.2；1.1.0 加 who、when（导出格式 1.1.0 增补，时间字段 12-03 用户定名 when）
A_2_1 = {
    "Q1": "[形态] （Q1）读数表：表 id 写 readings，表名“读数表”，列依次为 name（量名）、how（读法）、state（来历）、where（出处）、value（读数），列的 key 照这五个英文名写。行是取数回执里 readings.rows 那一整块",
    "Q2": "[形态] （Q2）人补表：表 id 写 human，表名“人补表”，列依次为 name（量名）、action（怎么补的）、reason（原因）、value（数）、who（谁补的）、when（补的时间），列的 key 照这六个英文名写；各列都不必填。行是取数回执里 human.rows 那一整块",                                                                    # 送审稿 A 部分，2.1 线建议句（码号 Qn = A(n-2)）
    "Q3": "[约束] （Q3）读数表、人补表的数只许整块引用取数工具的回执，不得逐格填写，不得改写。",
    "Q4": "[约束] （Q4）读出量只许引用读数表的格（写法见 F0），不得照读数手填。",
    "Q5": "[定义] （Q5）取数回执人补块（human）里的行，是人在读图器里补的或判的，不是从图上读出的；只有人填了数的行带数。",
    "Q6": "[定义] （Q6）读数表有待办：取数回执的未填项清单不为空。",
    "Q7": "[约束] （Q7）读数表有待办时，缺的量不得自行估算或从别处抄；问发起人，或留空并写进问题表。",
    "Q8": "[定义] （Q8）读数表过期：人在读图器里做的决定是在另一版解析库下做的，取数工具整次不出数。这时告知发起人去读图器卡上清掉过期的补注。",
    "Q9": "[约束] （Q9）量清单由人在读图器卡上写；清单里的量只用取数回执的读数表与人补表，不得再用别的工具单独取同一个量。",
    "Q10": "[约束] （Q10）量清单里没有的量，才用取数、计数工具单独取。",
}
SHEETS = {s["id"]: s for s in json.loads((ROOT / "design" / "tables.json").read_text(encoding="utf-8"))["reading_sheets"]["sheets"]}


def test_ld_d1_q_norms_placed_after_r93_in_order():
    i = CODES.index("R9.3")
    assert CODES[i + 1:i + 11] == [f"Q{k}" for k in range(1, 11)] and CODES[i + 11:i + 14] == ["F0", "D13", "F1"]   # 0.8.0：总则 F0 在 D13 前
    for code, text in A_2_1.items():
        assert NORM[code] == text, code


def test_ld_d1_template_columns_equal_receipt_block_keys():
    """K-3 4.1 规定 2、5.2：模板的列 key 与回执块的行键逐字相同（$id 是行 id，不作列）；读数表 value 必填，人补表 value 不必填。"""
    r, h = SHEETS["readings"], SHEETS["human"]
    assert (r["block"], h["block"]) == ("readings.rows", "human.rows")
    assert ["$id"] + [c["key"] for c in r["columns"]] == K3_READINGS_ROW_KEYS
    assert ["$id"] + [c["key"] for c in h["columns"]] == K3_HUMAN_ROW_KEYS
    # 只收引用的表列不写 required（17 第三节第 6 条、T-11；架构线 12-03 裁 Q1 去“value 列必填”，H7）
    assert [c["key"] for c in r["columns"] if c.get("required")] == []
    assert [c["key"] for c in h["columns"] if c.get("required")] == []


def test_ld_d1_template_norms_say_the_same_as_tables_json():
    """条文 Q1、Q2 与 tables.json 的模板是同一份内容：表名、列的次序、key、中文标题、必填。"""
    for code, sid, req in (("Q1", "readings", "列的 key 照这五个英文名写。"), ("Q2", "human", "各列都不必填")):
        sh, n = SHEETS[sid], NORM[code]
        assert n.startswith(f"[形态] （{code}）{sh['name']}：表 id 写 {sh['id']}，表名“{sh['name']}”，列依次为 ")
        assert "、".join(f"{c['key']}（{c['title']}）" for c in sh["columns"]) in n
        assert req in n and n.endswith(f"行是取数回执里 {sh['block']} 那一整块")


V2_READINGS = [{"$id": "q1", "name": "甲长", "how": "pick", "state": "read", "where": "区块1/尺寸标注/3", "value": 2400},
               {"$id": "q2", "name": "丙高", "how": "pick", "state": "todo", "where": "", "value": None}]     # K-3 V2（量名虚构）
V4_HUMAN = [{"$id": "q3", "name": "庚长", "action": "human_value", "reason": "图上漏标", "value": 1200},
            {"$id": "q4", "name": "戊深", "action": "absent", "reason": "", "value": None}]                  # K-3 V4（量名虚构）


def _template_sheet(sid, rows):
    sh = SHEETS[sid]
    return {"id": sh["id"], "name": sh["name"], "columns": [dict(c) for c in sh["columns"]], "rows": [dict(r) for r in rows]}


@needs_table
def test_ld_d1_template_takes_receipt_rows_as_is():
    """K-3 10.4 第 1–4、7 条的表格一侧（引擎整块代入之后表格收到的就是这些行）：
    回执两块原样作模板两张表的行，成表、不多出列；读数表 todo 那一格不进表格未填项（列不写 required，缺项只在读图器那头报，T-11、H7）；出表的式子引读数表、人补表的格算得出。"""
    import model
    out = {"id": "out", "name": "出表", "columns": [{"title": "名", "type": "text"}, {"title": "数", "type": "number"}],
           "rows": [{"名": "甲", "数": {"$expr": "读数表/q1/value * 2"}}, {"名": "乙", "数": {"$expr": "读数表/甲长/读数 + 人补表/庚长/数"}}]}
    t = model.normalize({"title": "D1", "sheets": [_template_sheet("readings", V2_READINGS), _template_sheet("human", V4_HUMAN), out]})
    assert not t.warnings and not t.expr_fail
    by = {s.name: s.rows for s in t.sheets}
    assert [r[0] for r in by["读数表"]] == ["甲长", "丙高"] and by["读数表"][0][4] == Decimal(2400)
    assert [r[0] for r in by["人补表"]] == ["庚长", "戊深"] and by["人补表"][0][3] == Decimal(1200)
    assert [r[1] for r in by["出表"]] == [Decimal(4800), Decimal(3600)]
    assert model.unfilled(t) == []


V4_HUMAN_110 = [{**r, "who": "u1", "when": "2026-12-03T10:00:00Z"} for r in V4_HUMAN]           # 1.1.0：人补行带 who、when（值虚构）


@needs_table
@pytest.mark.parametrize("rows", [V4_HUMAN, V4_HUMAN_110], ids=["1.0.0", "1.1.0"])
def test_ld_d1_human_template_takes_1_0_and_1_1_rows(rows):
    """人补表加 who、when 两列后：1.1.0 的人补行原样成表、不多出列；1.0.0 的行没有这两个键，两格留空，也不进未填项。"""
    import model
    t = model.normalize({"title": "D1", "sheets": [_template_sheet("human", rows)]})
    assert not t.warnings and model.unfilled(t) == []
    assert [r[0] for r in t.sheets[0].rows] == ["庚长", "戊深"] and t.sheets[0].rows[0][3] == Decimal(1200)
    if "who" in rows[0]:
        assert t.sheets[0].rows[0][4:6] == ["u1", "2026-12-03T10:00:00Z"]


def test_e2_ref_only_declared_on_template_sheet_ids():
    """E-2（E2-7，12-03 立法者签）：读数表、人补表两张表的 rows 只收引用；at 的表 id 段与 tables.json 模板、Q1、Q2 的表 id 一致。"""
    assert M["ref_only"] == [{"tool": "table.build", "at": f"/table/sheets/{sid}/rows"} for sid in ("readings", "human")]
    for code, sid in (("Q1", "readings"), ("Q2", "human")):
        assert SHEETS[sid]["id"] == sid and f"表 id 写 {sid}，" in NORM[code]


def test_e2_checks_lines():
    """E-2 E2-6（12-03 用户定写法；12-03 负责人同意两处修正）：核对项末尾三行——读数表至少 1 行用 table.check 的 rows 写法；
    人补表 who、when 两列按规定可以整列为空（没有人补决定署名时是空串）；人补表那条要看回执，作注释行（table.check 跳过，留人工审批）。"""
    assert CHECKS[-3:] == ["rows sheet=readings min=1", "optional who when sheet=human", "# 取数回执的 human.rows 不为空时，工作簿里有 id 为 human 的表。"]
    assert CHECKS[-3:] == T_READING_CHECKS


@needs_table
def test_e2_readings_check_runs_in_table_check():
    """读数表那条在 table.check 里核得出：有 id 为 readings 的表且至少 1 行 ⟹ 过；没有这张表或 0 行（例如违反只收引用被置空）⟹ 不过；注释行不报错。"""
    import model, checker
    expect = "\n".join(CHECKS[-3:])
    has = model.normalize({"title": "D1", "sheets": [_template_sheet("readings", V2_READINGS)]})
    other = model.normalize({"title": "D1", "sheets": [{**_template_sheet("readings", V2_READINGS), "id": "r2", "name": "读数"}]})
    empty = model.normalize({"title": "D1", "sheets": [_template_sheet("readings", [])]})
    assert [c["verdict"] for c in checker.run_checks(has, expect)[0] if c.get("kind") == "rows"] == ["pass"]
    assert [c["verdict"] for c in checker.run_checks(other, expect)[0] if c.get("kind") == "rows"] == ["fail"]
    assert [c["verdict"] for c in checker.run_checks(empty, expect)[0] if c.get("kind") == "rows"] == ["fail"]


@needs_table
def test_e2_human_who_when_may_be_all_empty():
    """没有人补决定署名时人补行 who、when 是空串：内置“没有整列为空”不报这两列；其余列整列为空照报。"""
    import model, checker
    expect = "\n".join(CHECKS[-3:])
    blank = [{**r, "who": "", "when": ""} for r in V4_HUMAN]
    t = model.normalize({"title": "D1", "sheets": [_template_sheet("human", blank)]})
    ec = [c for c in checker.run_checks(t, expect)[0] if c.get("kind") == "empty_column"]
    assert [c["verdict"] for c in ec] == ["pass"]
    assert [c["verdict"] for c in checker.run_checks(t, "rows sheet=readings min=1")[0] if c.get("kind") == "empty_column"] == ["fail"]   # 不声明就报
    t2 = model.normalize({"title": "D1", "sheets": [_template_sheet("human", [{**r, "reason": ""} for r in blank])]})
    ec2 = [c for c in checker.run_checks(t2, expect)[0] if c.get("kind") == "empty_column"]
    assert [c["verdict"] for c in ec2] == ["fail"] and ec2[0]["where"] == ["原因"]


def test_r1_4_console_declared_for_the_reading_tool():
    """一期 R1-4（格式三件 17 二之二，条文 T-3）：包清单声明读图器 2.1 线的控制台；本包不带工具，tools 写本包所用的预读工具。
    控制台登记号须已登记且是“工具的控制台”（装包时由引擎核，不过整包拒装）。不进模型。"""
    assert M["console"] == {"id": "drawing-console", "tools": ["cadmonster.preread"]}
    assert list(M).index("console") == list(M).index("ref_only") + 1

