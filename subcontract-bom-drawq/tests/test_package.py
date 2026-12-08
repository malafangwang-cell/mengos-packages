# 承: 立法草案《读图器2.2 S5至S8》S5-3 验收 4（共用条文与 0.6.0 逐字相同、同源生成）+ 契约 CT-M4、CT-T2 · 层: T 纯规范包·测试 + 读图器落地 D-2 · 版本: subcontract-bom-drawq/0.4.0
"""本包清单自检。subcontract-bom 在包仓里与本包同级（生成器读它的清单与 tables.json）。
content_hash 照安装器口径算（mengosv2 engine/tools/package-hash.ts），由安装器的上传核对复核，不在这里另写一份。"""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "subcontract-bom"
sys.path.insert(0, str(ROOT / "tools"))
import gen_pack  # noqa: E402

M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
B = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
T = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
X = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
RT = json.loads((ROOT / "design" / "reading_tables.json").read_text(encoding="utf-8"))
RM = json.loads((ROOT / "design" / "读法模板.json").read_text(encoding="utf-8"))
RR = json.loads((ROOT / "design" / "行规则表.json").read_text(encoding="utf-8"))
KV = json.loads((ROOT / "design" / "定值.json").read_text(encoding="utf-8"))
NB = len(B["norms"]) - sum(1 for e in RT["shared_edits"] if e.get("drop"))   # 0.9.0：K1–K7 整条撤（80 号）
TAG = lambda n: n.split("）", 1)[0].split("（", 1)[1]
L = gen_pack.lane_tables(T, X)                     # 0.8.0：排数由巷道数推，共用 tables.json 在本包里换过的那份
F1 = next(n for n in M["norms"] if "（F1）" in n)


def test_identity():
    assert (M["package"], M["version"], M["stage"], M["for"]) == (gen_pack.PACKAGE, "0.9.4", "beta", ["table"])
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}


def test_shared_norms_and_checks_identical_to_base():
    """S5-3：共用条文、核对项与共用包同源；title、summary 照原文。本包对共用条文只改 D13、F1、G5 三条：
    D13 照 12-03 用户裁定（读数表的格）与 0.8.0 名单（排数由巷道数推），F1 由生成器按 lane 式子重写，G5 改读侧视图具名尺寸；0.8.1 删 G1、G2、G3、G9 与 D13 里的经验提示和 2.1 旧话（75 号第七节第 3 处）。
    核对项：共用包的 F1 式子、读出核对（架深由托盘推）与排数自查换成 lane 的式子，其余逐字不动、次序不变。"""
    for k in ("for", "title", "summary", "publisher", "scope", "uses_platform_types"):
        assert M[k] == B[k], k
    dropped = [e["clause"] for e in RT["shared_edits"] if e.get("drop")]
    assert dropped == ["K1", "K2", "K3", "K4", "K5", "K6", "K7"]
    bm = {TAG(n): n for n in B["norms"]}
    assert [TAG(n) for n in M["norms"][:NB]] == [TAG(n) for n in B["norms"] if TAG(n) not in dropped]
    diff = [TAG(n) for n in M["norms"][:NB] if n != bm[TAG(n)]]
    assert diff == ["D8", "R2.5", "R2.6", "R7.0", "R8.1", "R8.2", "D13", "F1", "G1", "G2", "G3", "G5", "G9", "T1.1", "T1.3", "T2.1", "T2.2", "T3.2"]
    d13 = next(n for n in M["norms"] if TAG(n) == "D13")
    assert "读出量（按 G 开头的读图规则读，值格用出表式子引用读数表的格；" in d13 and "托盘数" not in d13 and "托盘区二巷道数" in d13
    assert F1.split("：", 1)[1] == "；".join(gen_pack._eq(f) for f in L["facts_formulas"])
    g5 = next(n for n in M["norms"] if "（G5）" in n)
    assert "托盘区二巷道宽" in g5 and "最多两个托盘区" in g5 and "比该托盘沿架深方向边长小 100" not in g5
    assert M["norms"][NB:] == gen_pack.build_norms(RT, L, RM, RR)
    exp = M["checks"][0]["expect"]
    assert exp[:len(RT["checks_head"])] == RT["checks_head"]
    assert not any(re.search("托盘数|托盘平面尺寸|每格每层", e) for e in exp)
    for f in L["facts_formulas"]:
        assert f"cell {f['cell']} = {f['formula']}" in exp
    gone = [f"cell {f['cell']} = {f['formula']}" for f in T["facts_formulas"]] + [gen_pack._check_line(c) for c in T["reading_checks"]]
    kept = [e for e in B["checks"][0]["expect"] if e not in gone and not re.search("托盘区[一二]排数/值 = floor", e) and not e.startswith("text 总清单/")]
    lane = {f"cell {f['cell']} = {f['formula']}" for f in L["facts_formulas"]}
    assert [e for e in exp if e in B["checks"][0]["expect"] and e not in lane] == [e for e in kept if e not in lane]


def test_manifest_is_generated():
    """清单就是生成器的产物（改 tables.json、model.json、reading_tables.json、读法模板或共用条文后没重跑生成器 ⟹ 红）。"""
    want = gen_pack.build(B, T, X, RT, RM, M["content_hash"], RR)
    assert json.dumps(want, ensure_ascii=False, indent=2) == json.dumps(M, ensure_ascii=False, indent=2)


def test_relations_same_source_as_f1():
    """CT-M4：F1#1…F1#n 与条文 F1 的等式一一对应、次序相同（0.8.0 同由 model.json 的 lane 式子生成）。"""
    eqs = F1.split("：", 1)[1].split("；")
    rel = [r for r in M["model"]["relations"] if r["clause"] == "F1"]
    assert len(rel) == len(eqs) == len(L["facts_formulas"])
    for i, (r, e) in enumerate(zip(rel, eqs), 1):
        assert r["id"] == f"F1#{i}"
        assert f"{r['lhs']} = {r['rhs']}".replace(" * ", " × ").replace(" / ", " ÷ ") == e


def test_lane_rows_from_aisles():
    """0.8.0：排数由巷道数推（不读托盘）。虚构：合计巷道数 5、托盘区二巷道数 1 ⟹ 排数 16、4，合计 20，双深位组 10。"""
    f = {"合计巷道数": 5, "托盘区二巷道数": 1}
    for r in M["model"]["relations"]:
        if r["clause"] == "F1" and r["lhs"] not in f and all(n in f for n in re.findall(r"[一-鿿A-Za-z]+", r["rhs"])):
            f[r["lhs"]] = eval(r["rhs"], {}, f)
    assert (f["托盘区一排数"], f["托盘区二排数"], f["合计排数"], f["合计双深位组数"]) == (16, 4, 20, 10)
    names = [p["name"] for p in M["model"]["params"]]
    assert not any(re.search("托盘数|托盘平面尺寸|每格每层", n) for n in names) and "巷道宽" not in names


def test_relations_extra_only_t11():
    """S5-3：F1 之外只加 T1.1 的立柱根数 = 立柱片总数 × 2（式里的 2 在 T1.1 正文里）；
    0.7.0 加 G7：背交叉面数 = 2 × 合计巷道数 − 背靠背合用处数（T3.1 化简：背靠背净距共 合计巷道数 − 1 处，合用的每处 1 面，其余每处 2 面，最外两侧各 1 面）。"""
    rest = [r for r in M["model"]["relations"] if r["clause"] != "F1"]
    assert rest == [{"id": "T1.1#1", "clause": "T1.1", "lhs": "立柱根数", "rhs": "立柱片总数 * 2"},
                    {"id": "RD12#1", "clause": "RD12", "lhs": "背交叉面数", "rhs": "2 * 合计巷道数 - 背靠背合用处数"}]
    assert "× 2" in next(n for n in M["norms"] if "（T1.1）" in n)
    assert "* 2" in next(n for n in M["norms"] if n.split("）", 1)[0].endswith("（RD12"))          # 0.7.2：关系里的数要在所挂条文正文里写明（17 TL-31 ⑫，安装器核）
    for aisles in range(1, 9):                     # 化简与 T3.1 原式逐一相等：合用 s 处、单独 g − s 处（g = 巷道数 − 1）
        for s_ in range(aisles):
            assert 2 * aisles - s_ == s_ + 2 * (aisles - 1 - s_) + 2


def test_params_are_d13_names():
    """参数名照 D13（lane 换过的名册）加立柱根数、背靠背合用处数与两个分组项；关系里的名字都已声明；integers 即 kind 为 integer 的参数。"""
    names = [p["name"] for p in M["model"]["params"]]
    assert names == list(L["facts_read"]) + list(L["facts_derived"]) + ["立柱根数", "背靠背合用处数", "背靠背净距", "平面图吊梁"]
    declared = set(names)
    for r in M["model"]["relations"]:
        for side in (r["lhs"], r["rhs"]):
            used = set(re.findall(r"[A-Za-z_一-鿿][A-Za-z0-9_一-鿿]*", side)) - {"floor", "min", "max"}
            assert used <= declared, (r["id"], used - declared)
    assert M["model"]["settings"]["integers"] == [p["name"] for p in M["model"]["params"] if p["kind"] == "integer"]


def test_branches_no_numbers_no_constants():
    """S5-2：读法不用常量入参与参数入参；编号形如 量名.a；没有 when。67 号条件②：读法里的数只许是条文定值，
    写在 range=( ) 里、在 G7、T3.1、G9 正文里原样写明，不写图上的数。"""
    ids = [b["id"] for b in M["model"]["branches"]]
    assert len(set(ids)) == len(ids)
    law = "".join(next(n for n in M["norms"] if f"（{c}）" in n) for c in ("G7", "T3.1", "G9"))
    for b in M["model"]["branches"]:
        assert re.fullmatch(re.escape(b["param"]) + r"\.[a-z]", b["id"]) and set(b) == {"param", "id", "query"}
        assert not re.search(r"%|\$", b["query"]), b["id"]
        for x in re.findall(r"\d+", b["query"]):
            assert x in law and "range=(" in b["query"], (b["id"], x)


def test_branches_no_block_names():
    """S5-3 验收 4（12-03 用户批 P12）：包内 query 不用 `blocks` 的 `name=`、`like=`（块名不进包）。
    按行拆步，只看原语为 blocks 的步；`dims name=` 是按名取尺寸，合法。"""
    for b in M["model"]["branches"]:
        for line in b["query"].split("\n"):
            step = line.split(":", 1)[1].split() if ":" in line else line.split()
            if step and step[0] == "blocks":
                keys = {t.split("=", 1)[0] for t in step[1:] if "=" in t}
                assert not keys & {"name", "like"}, (b["id"], line)


# 解析库 SPEC §2a 的视图类闭集（单元的 view_class；未知、混合、非视图不作读法范围）
VIEW_CLASSES = {"主视图", "平面图", "侧视图", "立面图", "剖面", "详图", "视图"}


def test_branches_generic_by_view_class_not_title():
    """工作流 E（并行工作流 v2）：读法按视图类与角色写——范围用 units class=（类名取 SPEC §2a 闭集），
    不用 unit=、region、entity；title= 只许量词典“图名”里、在条文正文原样点名的图名（架构线 72 号裁定：G9 的“一层平面图”）。"""
    names = RM["量词典"]["图名"]
    for n in names:
        assert any(f"“{n}”" in x for x in M["norms"]), n
    for b in M["model"]["branches"]:
        for line in b["query"].split("\n"):
            op = line.split(":", 1)[1].split()
            assert op[0] not in ("region", "entity"), (b["id"], line)
            if op[0] == "units":
                keys = {t.split("=", 1)[0] for t in op[1:]}
                assert keys in ({"class"}, {"title"}), (b["id"], line)
                if keys == {"class"}:
                    assert re.search(r'class="([^"]+)"', line).group(1) in VIEW_CLASSES, (b["id"], line)
                else:
                    assert re.search(r'title="([^"]+)"', line).group(1) in names, (b["id"], line)


def test_branches_words_only_from_vocabulary():
    """架构线 72 号④：读法里出现的词（引号里的名字、标记词、图层词、图名）只许来自量词典与视图类名，多一个词出不了包；
    图层只写通用词（不写带编号的整个图层名）。量词典里的词都有读法用到（需求清单照它生成）。"""
    V = RM["量词典"]
    vocab = set(V["尺寸名"]) | set(V["标记词"]) | set(V["图层词"]) | set(V["图名"]) | VIEW_CLASSES
    used = set()
    for b in M["model"]["branches"]:
        words = re.findall(r'"([^"]*)"', b["query"])
        assert set(words) <= vocab, (b["id"], set(words) - vocab)
        used |= set(words)
    assert (vocab - VIEW_CLASSES) <= used, (vocab - VIEW_CLASSES) - used
    for w in V["图层词"]:
        assert not re.search(r"\d", w)


def test_branches_are_template_closed_set():
    """读法全由 design/读法模板.json 生成：每条都是某个模板填槽所得，模板的 since 不高于包所认的 drawq；
    model.json 不再手写 branches。"""
    assert "branches" not in X
    level = gen_pack._ver(RM["drawq"])
    used = [r for q in RM["quantities"] for r in q["读"] if gen_pack._ver(RM["templates"][r["模板"]]["since"]) <= level]
    assert len(used) == len(M["model"]["branches"])
    assert [b["param"] for b in M["model"]["branches"]] == [q["量"] for q in RM["quantities"] for r in q["读"] if r in used]
    assert set(RM["templates"]) == {r["模板"] for q in RM["quantities"] for r in q["读"]}   # 没有用不到的模板


def test_branches_level_gate():
    """生成器只收 since 不高于 drawq 的模板：认 1.3.1 时没有 1.4.0 的原语（dims all、mode、filter、bands）；认 1.4.0 时没有 1.6.0 的
    group 与 dir=@步名；1.6.0 也没有施工方那些未并入的原语。"""
    old = gen_pack.build_branches({**RM, "drawq": "1.3.1"})
    assert old and len(old) < len(M["model"]["branches"])
    for b in old:
        assert not re.search(r"dims all|: mode |: filter |: bands ", b["query"]), b
    mid = gen_pack.build_branches({**RM, "drawq": "1.4.0"})
    assert len(mid) == len(M["model"]["branches"]) - 2 and not any(re.search(r": group |dir=@", b["query"]) for b in mid)
    assert RM["drawq"] == "1.6.0"
    for b in M["model"]["branches"]:
        assert not re.search(r": (pick|exclude|card|match) |texts match", b["query"]), b["id"]


def test_branches_param_distribution():
    """0.8.0 读法分布（量词典次序）：排数由巷道数推（合计巷道数、托盘区二巷道数按名计数），托盘不读，巷道宽分区读；
    背靠背净距与平面图吊梁是列表项（按成员出行）；立柱根数、背交叉面数、设背交叉的列数、合计排数不带读法。"""
    got = {}
    for b in M["model"]["branches"]:
        got[b["param"]] = got.get(b["param"], 0) + 1
    assert got == {"总长": 1, "列距": 1, "横梁净长CE": 2, "层段数": 2, "层间距": 2, "下立柱高": 1, "上立柱高": 1,
                   "托盘区一架深": 1, "托盘区二架深": 1, "托盘区一巷道宽": 1, "托盘区二巷道宽": 1, "合计巷道数": 1, "托盘区二巷道数": 1,
                   "列数": 2, "设水平交叉拉杆的层数": 1, "设水平交叉拉杆的列数": 1, "背靠背合用处数": 1, "背靠背净距": 1, "平面图吊梁": 1}
    assert {"立柱根数", "背交叉面数", "设背交叉的列数", "合计排数"} <= set(RM["未带读法"])
    last = {b["param"]: b["query"].split("\n")[-1].split(":", 1)[1].split()[0] for b in M["model"]["branches"]}
    assert [p for p, op in last.items() if op in ("list", "group")] == ["背靠背净距", "平面图吊梁"] and last["平面图吊梁"] == "group"
    # 0.9.4：巷道方向由读法定（G9）：吊梁按长线（长度不小于总长、不筛图层与方向）的方向筛 rel=垂直；G9 不再点名长线、水平/竖直两张列表
    q = next(b["query"] for b in M["model"]["branches"] if b["param"] == "平面图吊梁")
    assert "a: segs in=@u\nr: filter of=@a by=value range=(@t, @h)" in q and "dir=@r rel=垂直" in q
    g9 = next(n for n in M["norms"] if TAG(n) == "G9")
    assert "平面图吊梁的各组" in g9 and "平面图长线" not in g9 and "取哪一张" not in g9


# ---------------------------------------------------------------- 读图器落地 D-2
# K-3 取数回执约定 第 4 稿 S3、S10：读数块、人补块每行的键（含 $id）。drawq.readings（LD-T2）照此出块。
READINGS_ROW_KEYS = ["$id", "name", "how", "state", "where", "value"]
PENDING = "【逐字待定（K-4）】"
NORM_FORM = re.compile(r"^\[(定义|约束|形态)\] (\S[\s\S]*)$")   # mengosv2 engine/tools/installer/norms.ts 的条目体例
# K-4 定稿句（2026-12-03 用户回“照建议”），超级线句：K4-01、02、04、05、06、07、08（K4-03 人补只放 2.1 线）
RD1 = ("[形态] （RD1）读数表：表 id 写 readings，表名“读数表”，列依次为 name（量名）、how（读法）、state（来历）、where（出处）、value（读数），"
       "列的 key 照这五个英文名写；value 列必填。行是取数回执里 readings.rows 那一整块")   # 12-03 用户定稿，与 subcontract-bom 0.7.0 Q1 同句
K4 = [
    "[约束] （RD2）读数表的数只许整块引用取数工具的回执，不得逐格填写，不得改写。",
    "[约束] （RD3）总清单与各分部表的数量格只写格公式 {\"$expr\": 式} 或回执引用 {\"$ref\": 回执id#路径}，不得手填数：由排布推算的件，式子只引排布事实表的格（R6.4、RD10）；图上逐件的件，引认件回执里那张卡的件数。引到的格或回执行读不出时，这一格留空并写进问题表（RD5、R9.3），不得估。",
    "[定义] （RD4）读数表有待办：取数回执的未填项清单不为空。",
    "[约束] （RD5）读数表有待办时，缺的量不得自行估算或从别处抄，留空并写进问题表。图上能读的量（尺寸、文字、图层、视图里画的东西）和条文已写明算法、定值的，不问发起人，自己读、照条文算；只有图上和条文都没有、必须由发起人定的事（如客户口径）才问，一次问齐。条文已定、不要问的：T9 的定值；立柱拉杆的横撑、斜撑根数与长度（T1.3 写明）；横梁 X 值、深位次序与四行的分法（T2.1 写明）；背靠背净距与背交叉面的算法；产品编号的写法（R2.5）；交付哪些表（总清单、排布事实、各分部表与问题表）。",
    "[定义] （RD6）读数表过期：导出的读数表所对的图纸与本任务的图纸不是同一份。过期的读数表不用，告知发起人重新导出。",
    "[约束] （RD7）量清单里的量，只用取数回执的读数表；不得再用别的工具单独取同一个量。",
    "[约束] （RD8）量清单里没有的量，才用查询工具单独取。",
]


def _tpl(tid):
    return next(t for t in RT["templates"] if t["id"] == tid)


def test_reading_template_columns_verbatim_receipt_block():
    """D-2 ①：读数表的列 key 与 readings.rows 的键（去 $id）逐字相同、次序相同；value 必填。超级线没有人补表模板（12-03 裁定）。"""
    assert [t["id"] for t in RT["templates"]] == ["readings"]
    r = _tpl("readings")
    assert [c["key"] for c in r["columns"]] == READINGS_ROW_KEYS[1:] and r["block"] == "readings.rows"
    assert [c["key"] for c in r["columns"] if c.get("required")] == ["value"]
    assert M["norms"][NB] == RD1
    assert "人补" not in "".join(M["norms"][NB:])


def test_own_norms():
    """D-2 ③④：专有条文 RD1–RD14（0.8.0 去掉 RD9：这一轮不用认件），条文号不与共用条文撞号；每条合条目体例、不带占位。RD1 模板句（12-03 定稿）；
    RD2–RD8 K-4 定稿句；RD10 由生成器按主件名单写；RD12 数量算式；RD13 背交叉连接件与天轨吊梁；RD14 同一量几条读法读数不一时不挑。"""
    own = M["norms"][NB:]
    shared_ids = set(re.findall(r"^\[[^\]]+\] （([^）]+)）", "\n".join(B["norms"]), re.M))
    nums = [int(re.match(r"^\[[^\]]+\] （RD(\d+)）", n).group(1)) for n in own]
    assert nums == [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15]
    for n in own:
        assert NORM_FORM.fullmatch(n) and PENDING not in n, n
    assert not shared_ids & {f"RD{i}" for i in nums}
    assert own[1:8] == K4
    assert own[8] == gen_pack.source_norm(L, RM)
    assert own[9].startswith("[形态] （RD11）")
    assert own[10] == gen_pack.quantity_norm(L, rr=RR)


def test_quantity_source_every_master_part_once():
    """架构评审 G6：每个主件恰好一种数量来源；图上逐件只能是主件名单里的；现为空（会签图只画代表件），RD10 写明认件件数不作主件数量。"""
    parts = [f["cell"].split("/")[1] for f in T["quantity_formulas"]]
    assert RM["件类数量来源"]["图上逐件"] == []
    rd10 = next(n for n in M["norms"] if "（RD10）" in n)
    for p in parts:
        assert p in rd10
    assert "认件回执里的件数不作主件数量" in rd10
    alt = gen_pack.source_norm(T, {"件类数量来源": {"图上逐件": [parts[0]]}})
    assert "图上逐件的是" + parts[0] in alt and "不与推算的数量相加" in alt
    with pytest.raises(AssertionError):
        gen_pack.source_norm(T, {"件类数量来源": {"图上逐件": ["不是主件"]}})


def test_rd3_quantities_only_refs():
    """架构评审 G5：数量格只写 $expr / $ref，读不出留空进问题表、不得估。"""
    rd3 = next(n for n in M["norms"] if "（RD3）" in n)
    assert "$expr" in rd3 and "$ref" in rd3 and "不得手填数" in rd3 and "不得估" in rd3


def test_no_stdlib_this_round():
    """69 号：这一轮域包不接规格库——RD9（认件）去掉，控制台只带 drawq.readings。"""
    assert not any("（RD9）" in n for n in M["norms"])
    assert "stdlib" not in json.dumps(M["console"])


def test_unread_goes_to_problem_table_not_guessed():
    """负责人 12-08“不确定的量不猜”（72 号补二）：读不出的量进问题表、不估值、不拿别的量顶替；同一量几条读法读数不一时不挑（72 号补）。"""
    rd = {c: next(n for n in M["norms"] if n.split("）", 1)[0].endswith(f"（{c}")) for c in ("RD3", "RD5", "RD12", "RD13", "RD14")}
    assert "留空并写进问题表" in rd["RD5"] and "不得自行估算或从别处抄" in rd["RD5"]
    assert "不得估" in rd["RD3"] and "不得填 1 或估一个数" in rd["RD12"] and "不拿托盘尺寸推架深" in rd["RD12"]
    assert "数量留空，写进问题表" in rd["RD5"] or "天轨吊梁各行不写，写进问题表" in rd["RD13"]
    assert "不挑其中一个" in rd["RD14"] and "留空，写进问题表" in rd["RD14"]


def test_rd13_unnamed_rows_algorithm():
    """0.8.0 RD13：背交叉连接件与天轨吊梁的算法照 T3.1、T3.2、T4.1、T9；数全是虚构的。
    虚构：立柱总高 12000、设背交叉的列数 4、合计巷道数 4、背靠背净距逐处 700、500、700（另有一处 1200 不合用）；巷道宽两区 1500、1400。"""
    import math
    H, cols, aisles, nets = 12000, 4, 4, [700, 500, 700]
    layers = math.floor(H / 2775) + 1
    edge, mid = cols / 2 * 2 * layers, cols / 2 * layers
    faces = 2 * aisles - len(nets)
    assert (layers, edge, mid, faces) == (5, 20, 10, 5)
    groups = sorted(set(nets + [1200]))                                # 0.9.4：drawq group 按值从小到大分组；值大于 1000 的组不是合用处（T3.1）
    assert [g for g in groups if g <= 1000] == [500, 700] and [nets.count(g) * edge for g in (500, 700)] == [20, 40]
    assert ((faces - len(nets)) * edge, (faces - len(nets)) * mid) == (40, 20)
    # 0.8.1：长短吊梁按 G6 几何分（长吊梁盖住两组、每组前后 2 排 ⟹ 线长不小于 巷道宽 + 2 × 2 × 架深，两区取较小），不用长度阈值；单区不引第二区
    w1, w2, d1, d2 = 1500, 1400, 1000, 900
    def spec(x, zones=2):
        lim = min(w1 + 2 * 2 * d1, w2 + 2 * 2 * d2) if zones == 2 else w1 + 2 * 2 * d1
        return x - 100 if x >= lim else (x + 10 if x == w1 or (zones == 2 and x == w2) else x)
    assert [spec(x) for x in (1400, 1500, 1650, 4999, 5000, 6200)] == [1410, 1510, 1650, 4999, 4900, 6100]
    assert [spec(x, 1) for x in (1400, 1500, 5000, 5500)] == [1400, 1510, 5000, 5400]
    rd13 = next(n for n in M["norms"] if "（RD13）" in n)
    for k in ("2775", "169", "长吊梁下限", "2 * 2 *", "托盘区二巷道数/值 > 0", "- 100", "+ 10", "值大于 1000 的组不是合用处", "背靠背净距k处数", "平面图吊梁的各组"):
        assert k in rd13, k
    t9 = next(n for n in M["norms"] if "（T9）" in n)
    assert all(x in t9 for x in ("2775", "169", "吊梁端部扣减 100", "短吊梁加长 10"))


_TABLE = next((p for p in ([Path(os.environ["MENGOS_TABLE_SRC"])] if os.environ.get("MENGOS_TABLE_SRC") else [])
               + [ROOT.parent / "table"] if (p / "model.py").is_file()), None)


def _cols(t):
    return [{k: v for k, v in c.items() if k in ("key", "title", "type", "required")} for c in t["columns"]]


@pytest.mark.skipif(_TABLE is None, reason="没有表格包源码（MENGOS_TABLE_SRC 或 ../table）")
def test_templates_take_receipt_rows_as_is():
    """K-3 10.4 第 1、7 条的模板一侧：读数块原样作 rows（K-3 V2 的形状，名字虚构），成表、无多余列告警；读数表未填项恰为 todo 那一格。"""
    sys.path.insert(0, str(_TABLE))
    import model
    v2 = [{"$id": "q1", "name": "甲长", "how": "甲长.a", "state": "read", "where": "h1>h2", "value": 2400},
          {"$id": "q2", "name": "丙高", "how": "丙高.a", "state": "todo", "where": "", "value": None}]
    assert all(list(x) == READINGS_ROW_KEYS for x in v2)
    r = _tpl("readings")
    t = model.normalize({"title": "读数", "sheets": [{"id": r["id"], "name": r["table"], "columns": _cols(r), "rows": v2}]}, build=True)
    assert len(t.sheets[0].rows) == 2 and not t.warnings
    assert model.unfilled(t) == ["读数表/丙高/读数 未填"]


def test_e2_ref_only_readings_rows():
    """E-2（E2-7，12-03 立法者签）：只声明读数表 rows 只收引用（超级线没有人补表）；at 的表 id 段与模板、RD1 的表 id 一致。"""
    assert M["ref_only"] == [{"tool": "table.build", "at": "/table/sheets/readings/rows"}]
    assert _tpl("readings")["id"] == "readings" and "表 id 写 readings，" in M["norms"][NB]


def test_e11_tool_inputs_reads_from_branches():
    """E11（17 TL-31 tool_inputs）：只这一段；from 指得到 model.branches，fields 三个包字段每条读法都有。"""
    assert M["tool_inputs"] == [{"tool": "drawq.readings", "at": "/reads", "from": "/model/branches",
                                 "fields": {"key": "id", "name": "param", "query": "query"}}]
    assert list(M)[-4:] == ["tool_inputs", "console", "drawings_by_tool", "uses_tools"] and list(M)[-5] == "ref_only"
    for b in M["model"]["branches"]:
        assert all(k in b for k in ("id", "param", "query")) and "$" not in b["query"]


def test_sc1_console_is_drawq_console():
    """S-C1（EG-5，17 TL-31 console）：drawq.readings 对应超级线控制台 drawq-console；0.8.0 不带认件（69 号）。"""
    assert M["console"] == {"id": "drawq-console", "tools": ["drawq.readings"]}


def test_drawings_by_tool():
    """62 号、#1131：图纸这类附件由工具读、不进模型；只认 true（计入 tools lock）。0.9.4 起后面接 uses_tools。"""
    assert M["drawings_by_tool"] is True and list(M)[-2] == "drawings_by_tool"


def test_094_uses_tools_names_lookup():
    """0.9.4（88 号写法 A、引擎 #1142）：清单点名查卡工具 stdlib.lookup，排在最后；1 到 32 个、不重复、非空（照引擎 norms.ts 的形状核）。
    lock 由引擎装包时计入（recomputeToolsLock 追加 (uses_tools)），包仓不另存 lock。不进条文与核对项。"""
    u = M["uses_tools"]
    assert u == ["stdlib.lookup"] and list(M)[-1] == "uses_tools"
    assert 1 <= len(u) <= 32 and len(set(u)) == len(u) and all(isinstance(t, str) and 0 < len(t) <= 128 for t in u)
    assert "uses_tools" not in "\n".join(M["norms"])


def test_head_checks_missing_sheets_first():
    """0.6.1：总清单至少 22 行（R7.0 的 22 个主件）、13 列按 R1.1 次序，排最前；再是 44 号第八节二的缺表核对（七张分部表，带顿号的照写）。"""
    head = M["checks"][0]["expect"][:12]
    assert head[0] == "rows sheet=总清单 min=22"
    r11 = next(n for n in B["norms"] if "（R1.1）" in n)
    cols = r11.split("从左到右依次为：", 1)[1].split("。", 1)[0].split("、")
    assert len(cols) == 13 and head[1] == "order " + " ".join(cols) + " sheet=总清单"
    assert len(T["quantity_formulas"]) == 22
    parts = ["01立柱", "02横梁", "03背交叉", "04吊梁、天轨", "05三脚架", "06地轨", "07撞头"]
    assert head[2:9] == [f"rows sheet={p} min=1" for p in parts]
    # 0.6.2：标准件表、问题表的 min=0 去掉（e2e-0.6.1 会签图第 7 轮丢了问题表那条，GATE 拒掉更好的版本）
    # 0.9.3（88 号）：问题表这一条加回来，只要求表在，不要求行数（第三轮 51 条全过后没有问题表）
    assert [h for h in head if h.endswith("min=0")] == ["rows sheet=问题表 min=0"]
    assert head[9].startswith("optional ") and head[9].endswith(" sheet=*")


def test_rd11_example_is_valid_table_build_row():
    """0.6.1 RD11：示例行的 $id 合 table 的 KEY_RE；表名与核对项、D13 的写法一致（总清单、排布事实，不带“表”字）；数量与值都是格公式。"""
    rd11 = next(n for n in M["norms"] if "（RD11）" in n)
    rows = [json.loads(m) for m in re.findall(r"\{\"\$id\".*?\}\}", rd11)]
    assert len(rows) == 2
    for r in rows:
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,31}", r["$id"])
        assert any(isinstance(v, dict) and set(v) == {"$expr"} for v in r.values())
    assert rows[0]["数量"]["$expr"] == next(f["formula"] for f in T["quantity_formulas"] if f["cell"] == "总清单/下立柱/数量")
    assert "排布事实/" in rows[0]["数量"]["$expr"] and "排布事实表" not in rd11.replace("排布事实表名", "")


def test_pending_quantity_checks_reproduce_hq_answers():
    """0.6.3：P14/P15/P19 的 10 条数量算式代入会签图测试版的排布事实，等于分解清单答案。"""
    import math, re
    pend = gen_pack.pending_quantity_checks(T)
    assert len(pend) == 10 and all(p.startswith("cell 总清单/") for p in pend)
    f = {"合计排数": 24, "托盘区一排数": 16, "托盘区二排数": 8, "列数": 33, "横梁层数": 10, "设水平交叉拉杆的列数": 12,
         "设水平交叉拉杆的层数": 6, "设背交叉的列数": 12, "立柱总高": 21525, "背交叉面数": 8}
    want = {"横梁1": 6480, "横梁2": 6480, "横梁3": 1440, "横梁4": 1440, "托盘区一水平交叉拉杆": 2304, "托盘区二水平交叉拉杆": 1152,
            "背交叉斜拉杆": 1344, "背交叉水平拉杆": 768, "背交叉接地拉杆": 192, "背拉接地件": 192}
    got, todo = {}, list(pend)
    while todo:                                   # 横梁1 引横梁3：按依赖次序算
        p = todo.pop(0)
        cell, rhs = p[5:].split(" = ", 1)
        if any(n not in got for n in re.findall(r"总清单/([^/ ]+)/数量", rhs)):
            todo.append(p)
            continue
        expr = re.sub(r"排布事实/([^/ ]+)/值", lambda m: str(f[m.group(1)]), rhs)
        expr = re.sub(r"总清单/([^/ ]+)/数量", lambda m: str(got[m.group(1)]), expr)
        got[cell.split("/")[1]] = eval(expr, {"floor": math.floor})
    assert got == want


def test_rd12_lists_every_quantity_formula():
    """0.6.4 RD12：22 个主件的数量算式逐条写进条文，与核对项的算式逐字相同；横梁 1–4 的型号与深位次序与图纸号模板一致。"""
    rd12 = next(n for n in M["norms"] if n.split("）", 1)[0].endswith("（RD12"))
    assert len(T["quantity_formulas"]) == 22
    for q in T["quantity_formulas"]:
        assert f"{q['cell'].split('/')[1]} = {q['formula']}" in rd12
        assert f"cell {q['cell']} = {q['formula']}" in M["checks"][0]["expect"]
    dwg = {t["cell"].split("/")[1]: t["template"] for t in T["text_templates"] if t["cell"].endswith("/图纸号") and "横梁" in t["cell"]}
    assert [("AC" if "AC" in dwg[f"横梁{i}"] else "BC") for i in range(1, 5)] == ["AC", "AC", "BC", "BC"]
    assert "横梁1、横梁2、横梁3、横梁4 依次是 横梁A-C型第 1 深位（X=65）、横梁A-C型第 2 深位（X=10）、横梁B-C型第 1 深位（X=65）、横梁B-C型第 2 深位（X=10）" in rd12


def test_g7_checks_reproduce_hq_back_faces():
    """0.7.0：会签图 合计巷道数 6、背靠背合用处数 4 ⟹ 背交叉面数 8（44 项答案）；合用处数大于 巷道数 − 1 时自检不过。"""
    import math, re
    face, cap = gen_pack.G7_CHECKS
    ev = lambda rhs, f: eval(re.sub(r"排布事实/([^/ ]+)/值", lambda m: str(f[m.group(1)]), rhs.split(" # ")[0]), {"min": min})
    f = {"合计巷道数": 6, "背靠背合用处数": 4}
    assert ev(face.split(" = ", 1)[1], f) == 8 and ev(cap.split(" = ", 1)[1], f) == 4
    assert ev(cap.split(" = ", 1)[1], {"合计巷道数": 1, "背靠背合用处数": 5}) == 0      # 德智佳3 那样读多了 ⟹ 自检不过
    rd12 = next(n for n in M["norms"] if n.split("）", 1)[0].endswith("（RD12"))
    assert "托盘区一立柱拉杆斜撑 的长度 = round(sqrt(" in rd12 and "排布事实/合计巷道数/值 * 2 - 排布事实/背靠背合用处数/值" in rd12


def test_relation_numbers_stated_in_clause_like_installer():
    """0.7.2：照安装器（engine/tools/installer/norms.ts packageModelProblem，17 TL-31 ⑫）：关系两边的数都要在所挂条文正文里写明。"""
    num = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?")
    for r in M["model"]["relations"]:
        text = next(n for n in M["norms"] if n.split("）", 1)[0].endswith(f"（{r['clause']}"))       # 照安装器 clauseTexts：按条号开头认
        stated = {float(x) for x in num.findall(text.split("）", 1)[1])}
        for side in (r["lhs"], r["rhs"]):
            for x in re.findall(r"(?<![A-Za-z0-9_.一-鿿])\d+(?:\.\d+)?", side):
                assert float(x) in stated, (r["id"], x)


def test_no_rule_of_thumb_or_21_words():
    """0.8.1（75 号第七节第 3 处）：模型可见的条文里不再有从一两张图看出来的经验提示和 2.1 时代的说法。"""
    text = "\n".join(M["norms"])
    for w in ("线段统计", "count.series", "数串", "比列距小约", "行数最多", "5000", "单元标题不一定是图名"):
        assert w not in text, w
    g9 = next(n for n in M["norms"] if "（G9）" in n)
    assert "不小于该区巷道宽 + 2 × 2 × 该区架深" in g9 and "每组前后 2 排（G6）" in g9 and "长度不小于 1000" in g9


def test_rows_from_rule_table():
    """0.8.1（75 号第七节第 4 处）：总清单点名行由行规则表生成；每行注条号，条号都是本包的条文；按区的行对 G5 的每个区各一行。"""
    rows = gen_pack.rows_of(RR)
    assert [(r["cell"], r["formula"], r["clause"]) for r in rows] == [(q["cell"], q["formula"], q["clause"]) for q in T["quantity_formulas"]]
    rd12 = next(n for n in M["norms"] if n.split("）", 1)[0].endswith("（RD12"))
    tags = {n.split("）", 1)[0].split("（", 1)[1] for n in M["norms"]}
    for r in rows:
        assert f"{r['cell'].split('/')[1]} = {r['formula']}（{r['clause']}" + (f"，{r['type']}）" if r.get("type") else "）") in rd12
        assert r["clause"] in tags, r["clause"]
    zones = RR["区"]["名"]
    per = [r for r in RR["规则"] if r.get("按区")]
    assert sum(1 for r in rows if r["cell"].split("/")[1].startswith(tuple(zones))) == len(zones) * sum(len(r["件"]) for r in per)
    assert "只有一个托盘区时不出托盘区二的行" in rd12 and "最多两个托盘区" in next(n for n in M["norms"] if "（G5）" in n)


def test_constants_have_provenance():
    """0.8.1（75 号第七节第 2 处与末尾“补”）：T9 列的每个定值都在定值表里、有出处与计分口径；定值表每项都在所写条文里写明。"""
    clause = lambda c: next(n for n in M["norms"] if n.split("）", 1)[0].endswith(f"（{c}"))
    for k in KV["定值"]:
        assert k["出处"] and k["状态"] in ("计成绩", "单列不计，待客户确认"), k
        for c in k["条"]:
            assert k["值"] in clause(c).split("）", 1)[1], (k["值"], c)
    t9 = clause("T9").split("：", 1)[1]
    items = [x for x in t9.split("；") if "见 R6.6" not in x]
    named = {k["T9名"]: k for k in KV["定值"] if k["T9名"]}
    assert len(items) == len(named)
    for x in items:
        hit = [n for n in named if x.startswith(n)]
        assert len(hit) == 1 and named[hit[0]]["值"] in x, x
    assert sorted(k["值"] for k in KV["定值"] if k["状态"] != "计成绩") == ["10", "100", "169"]


def test_back_to_back_count_not_hand_built():
    """0.9.3（88 号补、重跑线程实测 table 2.7.2）：格公式里 countif 与“if 逐行相加”都算不出。0.9.4：处数由 drawq 1.6.0 group 出（每组条数），
    模型只引读数表那一行，不拼算式；背靠背净距按名取直接分组，不过值域筛（手写读不出数的尺寸在 group 报 hand_text，架构线 12-08）。"""
    rd13 = next(n for n in M["norms"] if "（RD13）" in n)
    assert "countif" not in rd13 and ", 1, 0)" not in rd13 and "数量格留空" not in rd13
    assert "背靠背净距k处数 的值格分别引该组值、条数那一行" in rd13
    q = [b["query"] for b in M["model"]["branches"] if b["param"] == "背靠背净距"]
    assert q == ['u: units class="侧视图"\nd: dims name="背靠背净距" in=@u\ng: group of=@d']


PART_INFO = re.compile(r"BZ\d|Q235|C40\*29|φ25\*|YB120|10#角钢|445\*400|345\*252|110\*40\*4|100\*95\*1|60\*40\*1\.5|40\*40\*1\.5")


def test_package_holds_method_not_part_info():
    """0.9.0（80 号）：域包只放方法。条文与核对项里找不到 K 条和任何件的规格、图纸号、材质（取自旧 K5、K7 与共用 text 核对的那些常数）；
    件只留查库用的件型名，件型名都在所注 T 条文正文里原样有（79 号补）。"""
    text = "\n".join(M["norms"]) + "\n" + "\n".join(M["checks"][0]["expect"])
    assert not PART_INFO.search(text), PART_INFO.search(text)
    assert not any(re.match(r"K\d", TAG(n)) for n in M["norms"])
    assert not any(e.startswith("text 总清单/") for e in M["checks"][0]["expect"])
    old = "\n".join(n for n in B["norms"] if re.match(r"K\d", TAG(n)))
    assert PART_INFO.search(old)                                         # 检测式子在旧 K 条上确实认得出
    clause = {TAG(n): n.split("）", 1)[1] for n in M["norms"]}
    for r in gen_pack.rows_of(RR):
        if r.get("type"):
            assert r["type"] in clause[r["clause"]], (r["cell"], r["type"])
    types = {r.get("type") for r in gen_pack.rows_of(RR)}
    assert {"横梁A-C型", "横梁B-C型", "∅38拉杆A型", "背拉接地件A型", "∅25拉杆A型"} <= types
    # 0.9.1（81 号）：库里那张 ∅38 卡只标斜拉；水平拉杆、接地拉杆不注件型（不查卡，留空进问题表）
    typ = {r["cell"]: r.get("type") for r in gen_pack.rows_of(RR)}
    assert typ["总清单/背交叉斜拉杆/数量"] == "∅38拉杆A型"
    assert typ["总清单/背交叉水平拉杆/数量"] is None and typ["总清单/背交叉接地拉杆/数量"] is None
    t32 = clause["T3.2"]
    assert "（∅38 斜拉杆是 ∅38拉杆A型）" in t32 and "水平拉杆、接地拉杆都是" not in t32


def test_rd15_lookup_rules():
    """0.9.0 RD15（80 号、79 号）：两条路查卡；库号由任务给；只认“认定”“名称对上”；不一致、多张、空字段、定长与按图算冲突都留空进问题表；不加行；数量不引 count。"""
    rd15 = next(n for n in M["norms"] if TAG(n) == "RD15")
    for k in ("stdlib.parts", "stdlib.lookup", "names", "任务里给的规格库库号", "任务没给就问发起人", "认定", "名称对上",
              "#/matched/rows/<k>/card_drawing_no", "#/named/rows/<k>/card_drawing_no", "material", "spec_text",
              "两条路给的卡号不同", "对上不止一张卡", "写进问题表", "不加行", "不引件表的 count"):
        assert k in rd15, k
    assert "test" not in rd15 and not PART_INFO.search(rd15)


def test_093_columns_and_refs_one_name():
    """0.9.3（88 号）：列只写标题、一列一个名字。示例与算式里出现的列名都在定死的列名单里（R1.1 的 13 列、D13 的项名与值、读数表的 value）；
    排布事实没有“取数/算式”列；算式里引排布事实与总清单的格不写 $id。"""
    r11 = next(n for n in M["norms"] if TAG(n) == "R1.1")
    cols = r11.split("依次为：", 1)[1].split("。", 1)[0].split("、")
    assert len(cols) == 13
    d13 = next(n for n in M["norms"] if TAG(n) == "D13")
    assert "列为项名、值（值格直接写算式）" in d13 and "取数/算式" not in "\n".join(M["norms"])
    allowed = set(cols) | {"项名", "值", "value"}
    rd11 = next(n for n in M["norms"] if TAG(n) == "RD11")
    for c in re.findall(r'\{"title": "([^"]+)"\}', rd11):
        assert c in allowed, c
    for r in [json.loads(x) for x in re.findall(r"\{\"\$id\".*?\}\}", rd11)]:
        assert set(r) - {"$id"} <= allowed, r
    text = "\n".join(n for n in M["norms"] if TAG(n) in ("RD11", "RD12", "RD13")) + "\n" + "\n".join(M["checks"][0]["expect"])
    refs = re.findall(r"(?:排布事实|总清单|读数表)/[^/\s,()“”]+/([^\s,()“”、。；，（）\"]+)", text)
    assert refs and set(refs) <= allowed, set(refs) - allowed
    assert not re.search(r"(?:排布事实|总清单)/[pf]\d", text)
    assert '"key"' not in rd11 and "不写 key" in rd11


def test_094_hanger_one_reading_by_lane_direction():
    """0.9.4（drawq 1.6.0）：吊梁并回一条，方向按长线筛（rel=垂直）、按长度分组；RD13 不再写死方向对照。
    背靠背两量只留按名读法（值域后备撤掉，与 RD14 不再顶着：RD14 管的是同一量几条读法读数不一）。"""
    ids = [x["id"] for x in M["model"]["branches"] if x["param"] in ("背靠背净距", "背靠背合用处数", "平面图吊梁")]
    assert ids == ["背靠背合用处数.a", "背靠背净距.a", "平面图吊梁.a"]
    rd13 = next(n for n in M["norms"] if TAG(n) == "RD13")
    assert "读法已按 G9 只留与巷道方向垂直的" in rd13 and "都是竖直" not in rd13 and ".b" not in rd13
    assert "平面图吊梁没读出（巷道方向定不了或没有吊梁）时，天轨吊梁各行不写，写进问题表" in rd13


def test_093_length_rows_checked():
    """0.9.3（88 号补）：要算长度的规格，各生成一条“排布事实/件名长度/值”核对项，算式与 RD12 的长度算式同一条（同源 text_templates）。"""
    lc = gen_pack.length_checks(T)
    assert len(lc) == 8 and all(c in M["checks"][0]["expect"] for c in lc)
    rd12 = next(n for n in M["norms"] if TAG(n) == "RD12")
    for c in lc:
        name, expr = re.fullmatch(r"cell 排布事实/(.+)长度/值 = (.+)", c).groups()
        assert f"{name} 的长度 = {expr}" in rd12, name


def _table_pkg():
    import glob
    c = [os.environ["MENGOS_TABLE_PKG"]] if os.environ.get("MENGOS_TABLE_PKG") else sorted(glob.glob(os.path.expanduser("~/.mengos/packages/table/2.7.*")) + glob.glob("/home/user/stack/packages/table/2.7.*"))
    return next((p for p in reversed(c) if os.path.isfile(os.path.join(p, "table_tool.py"))), None)


def test_093_model_formulas_computed_by_table_tool():
    """0.9.3（架构线 04:13Z）：条文里让模型写的每一种表格公式，真交表格工具（table 2.7.x）算一遍，一格都不能算不出。
    排布事实的数全是虚构的；列只写标题（RD11）；引用照 RD11 写表名/行名/列名，读数表单个量按读法号、列表项按 $id。"""
    import subprocess, tempfile
    pkg = _table_pkg()
    if pkg is None:
        pytest.skip("没有装 table 2.7.x（设 MENGOS_TABLE_PKG）")
    norms = {TAG(n): n for n in M["norms"]}
    exprs = [f["formula"] for f in T["quantity_formulas"]]                                   # RD12 数量
    exprs += [c.split(" = ", 1)[1] for c in gen_pack.length_checks(T)]                       # RD12 长度
    exprs += re.findall(r"\$expr“([^”]+)”", norms["RD12"] + norms["RD13"])                   # RD12、RD13 里写给模型的式子
    exprs += [e.strip() for e in re.findall(r"= ((?:floor\(|\(排布事实|排布事实/)[^，；。、“”（]+)", norms["RD13"].split("② ")[0])]   # RD13 ① 的连接件算式
    exprs = [re.sub(r"<[^>]*\$id>", "k_000000000001", e).replace("天轨吊梁k", "天轨吊梁1").replace("背靠背净距k", "背靠背净距1") for e in exprs]
    names = sorted({n for e in exprs for n in re.findall(r"排布事实/([^/]+)/值", e)})
    fake = {n: 7 + 13 * i for i, n in enumerate(names)}
    fake.update({"托盘区二巷道数": 1, "立柱总高": 12000, "设背交叉的列数": 4, "合计巷道数": 4, "背靠背合用处数": 2})
    rows = [{"$id": f"f{i}", "项名": n, "值": fake[n]} for i, n in enumerate(names)]
    rows += [{"$id": f"x{i}", "项名": f"式{i}", "值": {"$expr": e}} for i, e in enumerate(exprs) if "总清单/" not in e]
    qty = [{"$id": f"p{i}", "产品名称": f["cell"].split("/")[1], "数量": {"$expr": f["formula"]}} for i, f in enumerate(T["quantity_formulas"])]
    rd = {"id": "readings", "name": "读数表", "columns": [{"key": "name", "title": "name"}, {"key": "how", "title": "how"}, {"key": "value", "title": "value", "type": "number"}],
          "rows": [{"$id": "k_000000000001", "name": "背靠背净距#1", "how": "背靠背净距.a", "value": 600}, {"$id": "k_000000000002", "name": "总长", "how": "总长.a", "value": 9000}]}
    sheets = [rd, {"name": "排布事实", "columns": [{"title": "项名"}, {"title": "值", "type": "number"}], "rows": rows},
              {"name": "总清单", "columns": [{"title": "产品名称"}, {"title": "数量", "type": "number"}], "rows": qty
               + [{"$id": "q_x", "产品名称": "引式", "数量": {"$expr": e}} for e in exprs if "总清单/" in e][:1]},
              {"name": "单格", "columns": [{"title": "项名"}, {"title": "值", "type": "number"}], "rows": [{"$id": "r1", "项名": "读法号", "值": {"$expr": "读数表/总长.a/value"}}]}]
    wd = tempfile.mkdtemp()
    env = {"tool": "table.build", "payload": {"table": {"title": "自测", "sheets": sheets}}, "workdir": wd}
    py = os.path.join(pkg, ".venv/bin/python")
    r = subprocess.run([py if os.path.exists(py) else sys.executable, os.path.join(pkg, "table_tool.py")],
                       input=json.dumps(env, ensure_ascii=False) + "\n", capture_output=True, text=True, cwd=pkg)
    out = json.loads(r.stdout)
    assert out.get("ok"), out
    assert out["output"].get("unfilled") == [], out["output"].get("unfilled")
    assert len(exprs) >= 40, len(exprs)
