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
NB = len(B["norms"])
F1 = next(n for n in B["norms"] if "（F1）" in n)


def test_identity():
    assert (M["package"], M["version"], M["stage"], M["for"]) == (gen_pack.PACKAGE, "0.7.4", "beta", ["table"])
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}


def test_shared_norms_and_checks_identical_to_base():
    """S5-3：共用条文、核对项与 0.6.x 逐字相同；title、summary 也照原文（模型可见，不改写）。D-2 的专有条文只接在共用条文之后。
    12-03 用户裁定：共用条文只 D13 改一处，与 subcontract-bom 0.7.0 同一句（读出量的值格用出表式子引用读数表的格）。"""
    # 44 号第八节二：最前面加缺表核对（七张分部表 min=1，标准件表、问题表 min=0）与可整列为空的列；
    # 0.6.1：再往前加总清单 22 行与 13 列次序；末尾的“rows sheet=readings min=0”去掉（第一轮就过、后面丢了会让 GATE 拒掉更好的版本）
    # 0.6.3：末尾接口径待定（pending）的 10 个数量行核对项（共用包不生成；会签图答案逐项复算相符）
    assert M["checks"] == [{**B["checks"][0], "expect": RT["checks_head"] + B["checks"][0]["expect"] + gen_pack.pending_quantity_checks(T) + gen_pack.G7_CHECKS}]
    assert "rows sheet=readings min=0" not in M["checks"][0]["expect"]
    for k in ("for", "title", "summary", "publisher", "scope", "uses_platform_types"):
        assert M[k] == B[k], k
    diff = [i for i, (a, b) in enumerate(zip(M["norms"][:NB], B["norms"])) if a != b]
    assert len(diff) == 1 and "（D13）" in B["norms"][diff[0]]
    assert M["norms"][diff[0]] == B["norms"][diff[0]].replace("值取自取值、计数的回执", "值格用出表式子引用读数表的格")
    assert "读出量（按 G 开头的读图规则读，值格用出表式子引用读数表的格；" in M["norms"][diff[0]]
    assert M["norms"][NB:] == gen_pack.build_norms(RT, T, RM)


def test_manifest_is_generated():
    """清单就是生成器的产物（改 tables.json、model.json 或 0.6.x 条文后没重跑生成器 ⟹ 红）。"""
    want = gen_pack.build_manifest(gen_pack.apply_shared_edits(B, RT), gen_pack.build_model(T, X, gen_pack.build_branches(RM)), M["content_hash"], gen_pack.build_norms(RT, T, RM), RT.get("ref_only"), list(RT.get("checks") or []) + gen_pack.pending_quantity_checks(T) + gen_pack.G7_CHECKS, RT.get("tool_inputs"), RT.get("console"), RT.get("checks_head"))
    assert json.dumps(want, ensure_ascii=False, indent=2) == json.dumps(M, ensure_ascii=False, indent=2)


def test_relations_same_source_as_f1():
    """CT-M4：F1#1…F1#n 与 0.6.x 条文 F1 的等式一一对应、次序相同（同由 tables.json 生成）。"""
    eqs = F1.split("：", 1)[1].split("；")
    rel = [r for r in M["model"]["relations"] if r["clause"] == "F1"]
    assert len(rel) == len(eqs) == len(T["facts_formulas"])
    for i, (r, e) in enumerate(zip(rel, eqs), 1):
        assert r["id"] == f"F1#{i}"
        assert f"{r['lhs']} = {r['rhs']}".replace(" * ", " × ").replace(" / ", " ÷ ") == e


def test_relations_extra_only_t11():
    """S5-3：F1 之外只加 T1.1 的立柱根数 = 立柱片总数 × 2（式里的 2 在 T1.1 正文里）；
    0.7.0 加 G7：背交叉面数 = 2 × 合计巷道数 − 背靠背合用处数（T3.1 化简：背靠背净距共 合计巷道数 − 1 处，合用的每处 1 面，其余每处 2 面，最外两侧各 1 面）。"""
    rest = [r for r in M["model"]["relations"] if r["clause"] != "F1"]
    assert rest == [{"id": "T1.1#1", "clause": "T1.1", "lhs": "立柱根数", "rhs": "立柱片总数 * 2"},
                    {"id": "RD12#1", "clause": "RD12", "lhs": "背交叉面数", "rhs": "2 * 合计巷道数 - 背靠背合用处数"}]
    assert "× 2" in next(n for n in M["norms"] if "（T1.1）" in n)
    assert "* 2" in next(n for n in M["norms"] if "（RD12）" in n)          # 0.7.2：关系里的数要在所挂条文正文里写明（17 TL-31 ⑫，安装器核）
    for aisles in range(1, 9):                     # 化简与 T3.1 原式逐一相等：合用 s 处、单独 g − s 处（g = 巷道数 − 1）
        for s_ in range(aisles):
            assert 2 * aisles - s_ == s_ + 2 * (aisles - 1 - s_) + 2


def test_params_are_d13_names():
    """参数名照 D13（tables.json 的名册）加立柱根数；关系里的名字都已声明；integers 即 kind 为 integer 的参数。"""
    names = [p["name"] for p in M["model"]["params"]]
    assert names == list(T["facts_read"]) + list(T["facts_derived"]) + ["立柱根数", "背靠背合用处数"]
    declared = set(names)
    for r in M["model"]["relations"]:
        for side in (r["lhs"], r["rhs"]):
            used = set(re.findall(r"[A-Za-z_一-鿿][A-Za-z0-9_一-鿿]*", side)) - {"floor", "min", "max"}
            assert used <= declared, (r["id"], used - declared)
    assert M["model"]["settings"]["integers"] == [p["name"] for p in M["model"]["params"] if p["kind"] == "integer"]


def test_branches_no_numbers_no_constants():
    """S5-2：读法不用常量入参与参数入参；编号形如 量名.a；没有 when。0.7.0（drawq 1.5.0）：读法里的数只许是条文定值（G7、T3.1 正文里写着的数），不写图上的数。"""
    ids = [b["id"] for b in M["model"]["branches"]]
    assert len(set(ids)) == len(ids)
    for b in M["model"]["branches"]:
        assert re.fullmatch(re.escape(b["param"]) + r"\.[a-z]", b["id"]) and set(b) == {"param", "id", "query"}
        assert not re.search(r"%|\$", b["query"]), b["id"]
        law = next(n for n in M["norms"] if "（G7）" in n) + next(n for n in M["norms"] if "（T3.1）" in n)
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
    """工作流 E（并行工作流 v2）：读法按视图类与角色写——范围只用 units class=（类名取 SPEC §2a 闭集），
    不用 title=、unit=、region、entity（视图名、单元名、坐标、句柄都是某一张图的）。"""
    for b in M["model"]["branches"]:
        for line in b["query"].split("\n"):
            op = line.split(":", 1)[1].split()
            assert op[0] not in ("region", "entity"), (b["id"], line)
            if op[0] == "units":
                keys = {t.split("=", 1)[0] for t in op[1:]}
                assert keys == {"class"}, (b["id"], line)
                cls = re.search(r'class="([^"]+)"', line).group(1)
                assert cls in VIEW_CLASSES, (b["id"], cls)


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
    """生成器只收 since 不高于 drawq 的模板：认 1.3.1 时没有 1.4.0 的原语（dims all、mode、group、filter）。"""
    old = gen_pack.build_branches({**RM, "drawq": "1.3.1"})
    assert old and len(old) < len(M["model"]["branches"])
    for b in old:
        assert not re.search(r"dims all|: mode |: group |: filter |texts match", b["query"]), b


def test_branches_param_distribution():
    """0.5.0 读法分布（量词典次序）；立柱根数、背交叉面数不带读法（块名不进包；G7 要别的量的值，包读法给不了参数）；
    托盘的六个量不读；在德智佳3 上读错的列距众数、列数众数计数、交叉层标记三条不带（负责人 12-06：不确定的不读）。"""
    got = {}
    for b in M["model"]["branches"]:
        got[b["param"]] = got.get(b["param"], 0) + 1
    assert got == {"总长": 2, "列距": 1, "横梁净长CE": 2, "层段数": 2, "层间距": 2, "下立柱高": 1, "上立柱高": 1, "巷道宽": 2,
                   "托盘区一架深": 1, "托盘区二架深": 1,
                   "列数": 3, "合计排数": 1, "设水平交叉拉杆的层数": 1, "设水平交叉拉杆的列数": 1, "背靠背合用处数": 1}
    assert "立柱根数" not in got and "背交叉面数" not in got
    assert not any(q.startswith("托盘区") and "托盘" in q[3:] for q in got)
    assert {"背交叉面数", "立柱根数"} <= set(RM["未带读法"])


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
    "[约束] （RD5）读数表有待办时，缺的量不得自行估算或从别处抄，留空并写进问题表。图上能读的量（尺寸、文字、图层、视图里画的东西）和条文已写明算法、定值的，不问发起人，自己读、照条文算；只有图上和条文都没有、必须由发起人定的事（如客户口径）才问，一次问齐。条文已定、不要问的：T9 的定值、K5 与 K7 的规格与图纸号、横梁 X 值与深位次序、斜撑节距与扣减、背靠背净距与背交叉面的算法、交付哪些表（总清单、排布事实与各分部表）。",
    "[定义] （RD6）读数表过期：导出的读数表所对的图纸与本任务的图纸不是同一份。过期的读数表不用，告知发起人重新导出。",
    "[约束] （RD7）量清单里的量，只用取数回执的读数表；不得再用别的工具单独取同一个量。",
    "[约束] （RD8）量清单里没有的量，才用查询工具单独取。",
    "[约束] （RD9）标准库入库不在任务里做：任务的工具清单不选入库工具 stdlib.ingest；构件卡随认件工具带，任务不附卡文件，认件只用 stdlib.match（只交图纸）。",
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
    """D-2 ③④：专有条文 RD1–RD10，条文号不与共用条文撞号；每条合条目体例、不带占位。RD1 模板句（12-03 定稿）；RD2–RD8 K-4 定稿句，
    其中 RD3 0.6.0 按架构评审 G5 改写；RD9 ingest 不进任务；RD10 由生成器按主件名单与件类数量来源写。"""
    own = M["norms"][NB:]
    assert len(own) == 12
    shared_ids = set(re.findall(r"^\[[^\]]+\] （([^）]+)）", "\n".join(B["norms"]), re.M))
    for i, n in enumerate(own, 1):
        assert NORM_FORM.fullmatch(n) and PENDING not in n, n
        assert f"（RD{i}）" in n and f"RD{i}" not in shared_ids
    assert own[1:9] == K4
    assert own[9] == gen_pack.source_norm(T, RM)
    assert own[10].startswith("[形态] （RD11）")
    assert own[11] == gen_pack.quantity_norm(T)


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


def test_rd9_ingest_not_in_task():
    """架构评审 第三节第 1 条：入库工具不进任务的工具清单。"""
    rd9 = next(n for n in M["norms"] if "（RD9）" in n)
    assert "stdlib.ingest" in rd9 and "stdlib.match" in rd9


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
    assert list(M)[-2] == "tool_inputs" and list(M)[-3] == "ref_only"
    for b in M["model"]["branches"]:
        assert all(k in b for k in ("id", "param", "query")) and "$" not in b["query"]


def test_sc1_console_is_drawq_console():
    """S-C1（EG-5，17 TL-31 console）：只这一段，排在最后；drawq.readings 与 stdlib.match（0.6.0：认件、非标件人工命名存卡在任务页右侧交互，负责人 12-07）对应超级线控制台 drawq-console。"""
    assert M["console"] == {"id": "drawq-console", "tools": ["drawq.readings", "stdlib.match"]}
    assert list(M)[-1] == "console"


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
    assert not any(h.endswith("min=0") for h in head)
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
    rd12 = next(n for n in M["norms"] if "（RD12）" in n)
    assert len(T["quantity_formulas"]) == 22
    for q in T["quantity_formulas"]:
        assert f"{q['cell'].split('/')[1]} = {q['formula']}" in rd12
        assert f"cell {q['cell']} = {q['formula']}" in M["checks"][0]["expect"]
    dwg = {t["cell"].split("/")[1]: t["template"] for t in T["text_templates"] if t["cell"].endswith("/图纸号") and "横梁" in t["cell"]}
    assert [("AC" if "AC" in dwg[f"横梁{i}"] else "BC") for i in range(1, 5)] == ["AC", "AC", "BC", "BC"]
    assert "横梁1、横梁2、横梁3、横梁4 依次是 A-C 型第 1 深位（X=65）、A-C 型第 2 深位（X=10）、B-C 型第 1 深位（X=65）、B-C 型第 2 深位（X=10）" in rd12


def test_g7_checks_reproduce_hq_back_faces():
    """0.7.0：会签图 合计巷道数 6、背靠背合用处数 4 ⟹ 背交叉面数 8（44 项答案）；合用处数大于 巷道数 − 1 时自检不过。"""
    import math, re
    face, cap = gen_pack.G7_CHECKS
    ev = lambda rhs, f: eval(re.sub(r"排布事实/([^/ ]+)/值", lambda m: str(f[m.group(1)]), rhs.split(" # ")[0]), {"min": min})
    f = {"合计巷道数": 6, "背靠背合用处数": 4}
    assert ev(face.split(" = ", 1)[1], f) == 8 and ev(cap.split(" = ", 1)[1], f) == 4
    assert ev(cap.split(" = ", 1)[1], {"合计巷道数": 1, "背靠背合用处数": 5}) == 0      # 德智佳3 那样读多了 ⟹ 自检不过
    rd12 = next(n for n in M["norms"] if "（RD12）" in n)
    assert "托盘区一立柱拉杆斜撑 的长度 = round(sqrt(" in rd12 and "排布事实/合计巷道数/值 * 2 - 排布事实/背靠背合用处数/值" in rd12


def test_relation_numbers_stated_in_clause_like_installer():
    """0.7.2：照安装器（engine/tools/installer/norms.ts packageModelProblem，17 TL-31 ⑫）：关系两边的数都要在所挂条文正文里写明。"""
    num = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?")
    for r in M["model"]["relations"]:
        text = next(n for n in M["norms"] if f"（{r['clause']}）" in n)
        stated = {float(x) for x in num.findall(text.split("）", 1)[1])}
        for side in (r["lhs"], r["rhs"]):
            for x in re.findall(r"(?<![A-Za-z0-9_.一-鿿])\d+(?:\.\d+)?", side):
                assert float(x) in stated, (r["id"], x)
