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
import spec_norms  # noqa: E402

M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
B = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
T = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
X = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
RT = json.loads((ROOT / "design" / "reading_tables.json").read_text(encoding="utf-8"))
NB = len(B["norms"])
F1 = next(n for n in B["norms"] if "（F1）" in n)


def test_identity():
    assert (M["package"], M["version"], M["stage"], M["for"]) == (gen_pack.PACKAGE, "0.4.19-step3", "beta", ["table"])
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}


def test_shared_norms_and_checks_identical_to_base():
    """S5-3：共用条文、核对项与 0.6.x 逐字相同；title、summary 也照原文（模型可见，不改写）。D-2 的专有条文只接在共用条文之后。
    12-03 用户裁定：共用条文只 D13 改一处，与 subcontract-bom 0.7.0 同一句（读出量的值格用出表式子引用读数表的格）。"""
    # E-2 E2-6：末尾加读数表那条；44 号第八节二：最前面加缺表核对（七张分部表 min=1，标准件表、问题表 min=0）与可整列为空的列
    # 0.4.6-step1（分步做第一步）：共用核对项只留核排布事实表的
    # 0.4.18-step3（47 号第二十节）：第三步核对放回全部共用核对项（不再按表筛），optional 去“产品编号”
    keep = list(B["checks"][0]["expect"])
    assert "checks_sheets" not in RT and len(keep) == 25 + 54
    assert RT["checks_head"][0] == "optional 颜色1 备注 单重/面积 总重 单重kg 总重kg sheet=*"
    assert M["checks"] == [{**B["checks"][0], "expect": RT["checks_head"] + keep}]
    for k in ("for", "title", "summary", "publisher", "scope", "uses_platform_types"):
        assert M[k] == B[k], k
    diff = [i for i, (a, b) in enumerate(zip(M["norms"][:NB], B["norms"])) if a != b]
    # 48 号第 1、2 条（实验句）：D13、G1 各改一处
    assert ["（R6.4）" in B["norms"][diff[0]], "（D13）" in B["norms"][diff[1]], "（G1）" in B["norms"][diff[2]], len(diff)] == [True, True, True, 3]   # 48 号第 1、2、14 条
    assert "列为项名、值，项名照下面的写法；值格写格公式或回执引用。" in M["norms"][diff[1]]
    assert "每项事实写明出处视图" not in M["norms"][diff[2]]
    assert M["norms"][diff[0]].endswith('如立柱片总数 × 2 写 {"$expr": "排布事实/立柱片总数/值 * 2"}')
    assert M["norms"][NB:] == gen_pack.build_norms(RT) + spec_norms.load(ROOT)


def test_manifest_is_generated():
    """清单就是生成器的产物（改 tables.json、model.json 或 0.6.x 条文后没重跑生成器 ⟹ 红）。"""
    want = gen_pack.build_manifest(gen_pack.mark_rows(gen_pack.apply_shared_edits(B, RT), RT, gen_pack.build_model(T, X)), gen_pack.build_model(T, X), M["content_hash"], gen_pack.build_norms(RT) + spec_norms.load(ROOT), RT.get("ref_only"), RT.get("checks"), RT.get("tool_inputs"), RT.get("console"), RT.get("checks_head"), RT.get("checks_sheets"))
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
    """S5-3：F1 之外只加 T1.1 的立柱根数 = 立柱片总数 × 2（式里的 2 在 T1.1 正文里）。"""
    rest = [r for r in M["model"]["relations"] if r["clause"] != "F1"]
    assert rest == [{"id": "T1.1#1", "clause": "T1.1", "lhs": "立柱根数", "rhs": "立柱片总数 * 2"}]
    assert "× 2" in next(n for n in M["norms"] if "（T1.1）" in n)


def test_params_are_d13_names():
    """参数名照 D13（tables.json 的名册）加立柱根数；关系里的名字都已声明；integers 即 kind 为 integer 的参数。"""
    names = [p["name"] for p in M["model"]["params"]]
    assert names == list(T["facts_read"]) + list(T["facts_derived"]) + ["立柱根数"]
    declared = set(names)
    for r in M["model"]["relations"]:
        for side in (r["lhs"], r["rhs"]):
            used = set(re.findall(r"[A-Za-z_一-鿿][A-Za-z0-9_一-鿿]*", side)) - {"floor", "min", "max"}
            assert used <= declared, (r["id"], used - declared)
    assert M["model"]["settings"]["integers"] == [p["name"] for p in M["model"]["params"] if p["kind"] == "integer"]


def test_branches_no_numbers_no_constants():
    """S5-2：读法不含数、不用常量入参与参数入参；编号形如 量名.a；没有 when。"""
    ids = [b["id"] for b in M["model"]["branches"]]
    assert len(set(ids)) == len(ids)
    for b in M["model"]["branches"]:
        assert re.fullmatch(re.escape(b["param"]) + r"\.[a-z]", b["id"]) and set(b) == {"param", "id", "query"}
        assert not re.search(r"\d|%|\$", b["query"]), b["id"]


def test_branches_no_block_names():
    """S5-3 验收 4（12-03 用户批 P12）：包内 query 不用 `blocks` 的 `name=`、`like=`（块名不进包）。
    按行拆步，只看原语为 blocks 的步；`dims name=` 是按名取尺寸，合法。"""
    for b in M["model"]["branches"]:
        for line in b["query"].split("\n"):
            step = line.split(":", 1)[1].split() if ":" in line else line.split()
            if step and step[0] == "blocks":
                keys = {t.split("=", 1)[0] for t in step[1:] if "=" in t}
                assert not keys & {"name", "like"}, (b["id"], line)


def test_branches_param_distribution():
    """S5-3 branches 清单（12-03 用户批 P12）：列数 3、层段数 2、下立柱高 2、上立柱高 2、合计排数 1；立柱根数不带读法。
    0.4.2 加总长、列距、层间距各 1（真图校准改法第 1 条，架构线 40 号第七节审过）。"""
    got = {}
    for b in M["model"]["branches"]:
        got[b["param"]] = got.get(b["param"], 0) + 1
    assert got == {"列数": 3, "层段数": 2, "下立柱高": 2, "上立柱高": 2, "合计排数": 1, "总长": 1, "列距": 1, "层间距": 1,
                   "横梁净长CE": 1, "设水平交叉拉杆的列数": 1, "设水平交叉拉杆的层数": 1, "设背交叉的列数": 1}   # 0.4.7-step1 补 4 条（47 号第七节甲）
    assert "立柱根数" not in got


# ---------------------------------------------------------------- 读图器落地 D-2
# K-3 取数回执约定 第 4 稿 S3、S10：读数块、人补块每行的键（含 $id）。drawq.readings（LD-T2）照此出块。
READINGS_ROW_KEYS = ["$id", "name", "how", "state", "where", "value"]
PENDING = "【逐字待定（K-4）】"
NORM_FORM = re.compile(r"^\[(定义|约束|形态)\] (\S[\s\S]*)$")   # mengosv2 engine/tools/installer/norms.ts 的条目体例
# K-4 定稿句（2026-12-03 用户回“照建议”），超级线句：K4-01、02、04、05、06、07、08（K4-03 人补只放 2.1 线）
RD1 = ("[形态] （RD1）读数表：表 id 写 readings，表名“读数表”，列依次为 name（量名）、how（读法）、state（来历）、where（出处）、value（读数），"
       "列的 key 照这五个英文名写；value 列必填。行是取数回执里 readings.rows 那一整块")   # 12-03 用户定稿；0.4.10-step1 撤回 48 号第 6 条   # 12-03 用户定稿，与 subcontract-bom 0.7.0 Q1 同句
K4 = [
    "[约束] （RD2）读数表的数只许整块引用取数工具的回执，不得逐格填写，不得改写。",
    "[约束] （RD3）出表的数量只许引用取数回执的读数，或用式子引用读数表的格。",   # 48 号第 12 条（实验句）
    "[定义] （RD4）读数表有待办：取数回执的未填项清单不为空。",
    "[约束] （RD5）读数表有待办时，缺的量不得自行估算或从别处抄；问发起人，或留空并写进问题表。",
    "[定义] （RD6）读数表过期：导出的读数表所对的图纸与本任务的图纸不是同一份。过期的读数表不用，告知发起人重新导出。",
    "[约束] （RD7）量清单里的量，只用取数回执的读数表；不得再用别的工具单独取同一个量。",
    "[约束] （RD8）量清单里没有的量，才用查询工具单独取。",
]


def _tpl(tid):
    return next(t for t in RT["templates"] if t["id"] == tid)


@pytest.mark.skip(reason="0.4.17-step2：第二步起不交读数表（47 号第十八节），读数表模板与 ref_only 已删")
def test_reading_template_columns_verbatim_receipt_block():
    """D-2 ①：读数表的列 key 与 readings.rows 的键（去 $id）逐字相同、次序相同；value 必填。超级线没有人补表模板（12-03 裁定）。"""
    assert [t["id"] for t in RT["templates"]] == ["readings"]
    r = _tpl("readings")
    assert [c["key"] for c in r["columns"]] == READINGS_ROW_KEYS[1:] and r["block"] == "readings.rows"
    assert [c["key"] for c in r["columns"] if c.get("required")] == ["value"]
    assert M["norms"][NB] == RD1
    assert "人补" not in "".join(M["norms"][NB:])


def test_own_norms():
    """D-2 ③④：专有条文共 8 条，条文号 RD1–RD8 不与共用条文撞号；每条合条目体例；RD1 模板句（12-03 定稿）与 RD2–RD8（K-4 定稿句）都不带占位。"""
    own = M["norms"][NB:-30]   # 0.4.19-step3：末尾 30 条是规格库 S 条文（另测）
    assert len(own) == 6   # 0.4.17-step2：第二步起不交读数表，RD1、RD2 删去（47 号第十八节）
    shared_ids = set(re.findall(r"^\[[^\]]+\] （([^）]+)）", "\n".join(B["norms"]), re.M))
    for i, n in enumerate(own, 1):
        assert NORM_FORM.fullmatch(n) and PENDING not in n, n
        assert f"RD{i}" not in shared_ids
    assert own[0] == "[约束] （RD3）出表的数量只许引用取数回执的读数。" and own[1:] == K4[2:]   # 0.4.17-step2：RD1、RD2 删，RD3 截短


_TABLE = next((p for p in ([Path(os.environ["MENGOS_TABLE_SRC"])] if os.environ.get("MENGOS_TABLE_SRC") else [])
               + [ROOT.parent / "table"] if (p / "model.py").is_file()), None)


def _cols(t):
    return [{k: v for k, v in c.items() if k in ("key", "title", "type", "required")} for c in t["columns"]]


@pytest.mark.skipif(_TABLE is None, reason="没有表格包源码（MENGOS_TABLE_SRC 或 ../table）")
@pytest.mark.skip(reason="0.4.17-step2：第二步起不交读数表（47 号第十八节），读数表模板与 ref_only 已删")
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


@pytest.mark.skip(reason="0.4.17-step2：第二步起不交读数表（47 号第十八节），读数表模板与 ref_only 已删")
def test_e2_ref_only_readings_rows():
    """E-2（E2-7，12-03 立法者签）：只声明读数表 rows 只收引用（超级线没有人补表）；at 的表 id 段与模板、RD1 的表 id 一致。"""
    assert M["ref_only"] == [{"tool": "table.build", "at": "/table/sheets/readings/rows"}]
    assert _tpl("readings")["id"] == "readings" and "表 id 写 readings，" in M["norms"][NB]


def test_e11_tool_inputs_reads_from_branches():
    """E11（17 TL-31 tool_inputs）：只这一段；from 指得到 model.branches，fields 三个包字段每条读法都有。"""
    assert M["tool_inputs"] == [{"tool": "drawq.readings", "at": "/reads", "from": "/model/branches",
                                 "fields": {"key": "id", "name": "param", "query": "query"}}]
    assert list(M)[-2] == "tool_inputs" and list(M)[-3] == "model"   # 0.4.17-step2 不带 ref_only
    for b in M["model"]["branches"]:
        assert all(k in b for k in ("id", "param", "query")) and "$" not in b["query"]


def test_sc1_console_is_drawq_console():
    """S-C1（EG-5，17 TL-31 console）：只这一段，排在最后；drawq.readings 对应超级线控制台 drawq-console。"""
    assert M["console"] == {"id": "drawq-console", "tools": ["drawq.readings"]}
    assert list(M)[-1] == "console"


def test_head_checks_only_optional():
    """架构线 47 号第六节：七张分部表缺表那七行撤掉，optional 那行留；分步做第一步不核标准件表、问题表。"""
    e = M["checks"][0]["expect"]
    assert e[0].startswith("optional ") and e[0].endswith(" sheet=*")
    assert not any(x.startswith("rows sheet=") and "readings" not in x for x in e)
    assert e[1] == "unique 项名 sheet=*"           # 架构线 47 号第十节：项名重复用现成 unique 报
    assert all(x.split()[1].split("/")[0] in ("排布事实", "总清单") for x in e[2:-1])


def test_d13_row_marks_equal_receipt_row_index():
    """48 号第 11 条（丙）：D13 读出量清单里每个“量名（行 N）”的 N = 该量第一条读法在 model.branches 里的下标；
    drawq.readings 按 reads 次序出 readings.rows（读不出的也占一行），E11 tool_inputs 按 model.branches 次序填 reads，所以 N 就是回执 rows 下标。"""
    import re
    d13 = next(n for n in M["norms"] if "（D13）" in n)
    br = M["model"]["branches"]
    lst = d13[d13.index("见 G3）：") + len("见 G3）："):d13.index("。推算量")]
    marks = re.findall(r"([^、（）]+)（行 (\d+)）", lst)
    assert len(marks) >= 10
    for name, n in marks:
        n = int(n)
        assert br[n]["param"] == name, (name, n)
        assert all(b["param"] != name for b in br[:n]), name          # 只标第一条
    ex = re.search(r'如(\S+?)（行 (\d+)）写 \{"\$ref": "#/readings/rows/(\d+)/value"\}', d13)
    assert ex and ex.group(2) == ex.group(3) and br[int(ex.group(2))]["param"] == ex.group(1)
    assert "从 0" not in d13 and "从0" not in d13
    assert M["tool_inputs"] == [{"tool": "drawq.readings", "at": "/reads", "from": "/model/branches", "fields": {"key": "id", "name": "param", "query": "query"}}]


def test_0417_step2_no_readings_sheet():
    """0.4.17-step2（47 号第十八节、48 号第 18、19 条，实验）：不交读数表——没有模板、RD1、RD2、ref_only、读数表核对；RD3 截短。"""
    assert RT["templates"] == [] and "ref_only" not in M
    assert not any("（RD1）" in n or "（RD2）" in n for n in M["norms"])
    assert "[约束] （RD3）出表的数量只许引用取数回执的读数。" in M["norms"]
    assert not any("readings" in x for x in M["checks"][0]["expect"])


def test_spec_rows_each_exactly_once():
    """47 号第二十一节第 2 条：规格库 md 的每一行（各表数据行）恰好出现在一条 S 条文里，字逐字相同；列名行出现在每条开头；条数 30。"""
    md = (ROOT / "design" / "规格库.md").read_text(encoding="utf-8")
    S = [n for n in M["norms"] if re.match(r"\[定义\] （S\d+）", n)]
    assert S == spec_norms.load(ROOT) == M["norms"][-30:] and len(S) == 30 and S[0] == spec_norms.S0
    assert all(NORM_FORM.fullmatch(n) for n in S)
    assert [int(re.match(r"\[定义\] （S(\d+)）", n).group(1)) for n in S] == list(range(30))
    bodies = [n.split("\n")[1:] for n in S[1:]]
    for name, head, rows in spec_norms.parse(md):
        for r in rows:
            hits = [i for i, b in enumerate(bodies) if b[0] == head and r in b[1:]]
            assert len(hits) == 1 and bodies[hits[0]].count(r) == 1, r
    src = [r for _, _, rows in spec_norms.parse(md) for r in rows]
    got = [r for b in bodies for r in b[1:]]
    assert sorted(got) == sorted(src)
    assert sorted(re.findall(r"\d+(?:\.\d+)?", "\n".join(got))) == sorted(re.findall(r"\d+(?:\.\d+)?", "\n".join(src)))
    assert any(r.startswith("(未收)") for r in got)


def test_spec_md_matches_source_counts():
    """md 各表行数与说明表所记一致（图纸目录 635、型材约重 4、部件组成 8、网片加强筋数量 4）。"""
    md = (ROOT / "design" / "规格库.md").read_text(encoding="utf-8")
    t = {name: rows for name, _, rows in spec_norms.parse(md)}
    for r in t["说明"]:
        name, n = r.split("｜")[:2]
        if name in t:
            assert len(t[name]) == int(n), name
