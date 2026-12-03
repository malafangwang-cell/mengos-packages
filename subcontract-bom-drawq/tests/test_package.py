# 承: 立法草案《读图器2.2 S5至S8》S5-3 验收 4（共用条文与 0.6.0 逐字相同、同源生成）+ 契约 CT-M4、CT-T2 · 层: T 纯规范包·测试 + 读图器落地 D-2 · 版本: subcontract-bom-drawq/0.2.0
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
NB = len(B["norms"])
F1 = next(n for n in B["norms"] if "（F1）" in n)


def test_identity():
    assert (M["package"], M["version"], M["stage"], M["for"]) == (gen_pack.PACKAGE, "0.2.0", "beta", ["table"])
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}


def test_shared_norms_and_checks_identical_to_base():
    """S5-3：共用条文、核对项与 0.6.x 逐字相同；title、summary 也照原文（模型可见，不改写）。D-2 的专有条文只接在共用条文之后。"""
    for k in ("checks", "for", "title", "summary", "publisher", "scope", "uses_platform_types"):
        assert M[k] == B[k], k
    assert ("\n".join(M["norms"][:NB]) + "\n").encode() == ("\n".join(B["norms"]) + "\n").encode()
    assert M["norms"][NB:] == gen_pack.build_norms(RT)


def test_manifest_is_generated():
    """清单就是生成器的产物（改 tables.json、model.json 或 0.6.x 条文后没重跑生成器 ⟹ 红）。"""
    want = gen_pack.build_manifest(B, gen_pack.build_model(T, X), M["content_hash"], gen_pack.build_norms(RT))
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
    """S5-3 branches 清单（12-03 用户批 P12）：列数 3、层段数 2、下立柱高 2、上立柱高 2、合计排数 1；立柱根数不带读法。"""
    got = {}
    for b in M["model"]["branches"]:
        got[b["param"]] = got.get(b["param"], 0) + 1
    assert got == {"列数": 3, "层段数": 2, "下立柱高": 2, "上立柱高": 2, "合计排数": 1}
    assert "立柱根数" not in got


# ---------------------------------------------------------------- 读图器落地 D-2
# K-3 取数回执约定 第 4 稿 S3、S10：读数块、人补块每行的键（含 $id）。drawq.readings（LD-T2）照此出块。
READINGS_ROW_KEYS = ["$id", "name", "how", "state", "where", "value"]
HUMAN_ROW_KEYS = ["$id", "name", "action", "reason", "value"]
PENDING = "【逐字待定（K-4）】"
NORM_FORM = re.compile(r"^\[(定义|约束|形态)\] (\S[\s\S]*)$")   # mengosv2 engine/tools/installer/norms.ts 的条目体例
# K-4 定稿句（2026-12-03 用户回“照建议”），超级线句：K4-01、K4-07、K4-08
K4_01 = "读数表的数只许整块引用取数工具的回执，不得逐格填写，不得改写。"
K4_07 = "量清单里的量，只用取数回执的读数表；不得再用别的工具单独取同一个量。"
K4_08 = "量清单里没有的量，才用查询工具单独取。"


def _tpl(tid):
    return next(t for t in RT["templates"] if t["id"] == tid)


def test_reading_templates_columns_verbatim_receipt_blocks():
    """D-2 ①②：读数表的列 key 与 readings.rows 的键（去 $id）逐字相同、次序相同；人补表同 human.rows。value 读数表必填，人补表不必填。"""
    r, h = _tpl("readings"), _tpl("human")
    assert [c["key"] for c in r["columns"]] == READINGS_ROW_KEYS[1:] and r["block"] == "readings.rows"
    assert [c["key"] for c in h["columns"]] == HUMAN_ROW_KEYS[1:] and h["block"] == "human.rows"
    assert [c["key"] for c in r["columns"] if c.get("required")] == ["value"]
    assert [c["key"] for c in h["columns"] if c.get("required")] == []
    for t, n in ((r, M["norms"][NB]), (h, M["norms"][NB + 1])):
        assert n.startswith(f"[形态] （{t['clause']}）{PENDING}{t['table']}：表 id 写 {t['id']}，行为取数回执的 {t['block']}；")
        assert "key 依次为 " + "、".join(c["key"] for c in t["columns"]) + "，" in n


def test_own_norms_placeholders():
    """D-2 ③④：专有条文共 5 条，条文号 RD1–RD5 不与共用条文撞号；每条合条目体例；RD1、RD2 仍带“逐字待定（K-4）”，RD3–RD5 为 K-4 定稿句、不带占位。"""
    own = M["norms"][NB:]
    assert len(own) == 5
    shared_ids = set(re.findall(r"^\[[^\]]+\] （([^）]+)）", "\n".join(B["norms"]), re.M))
    for i, n in enumerate(own, 1):
        assert NORM_FORM.fullmatch(n) and (f"（RD{i}）{PENDING}" in n) == (i <= 2), n
        assert f"RD{i}" not in shared_ids
    assert own[2:] == [f"[约束] （RD3）{K4_01}", f"[约束] （RD4）{K4_07}", f"[约束] （RD5）{K4_08}"]


_TABLE = next((p for p in ([Path(os.environ["MENGOS_TABLE_SRC"])] if os.environ.get("MENGOS_TABLE_SRC") else [])
               + [ROOT.parent / "table"] if (p / "model.py").is_file()), None)


def _cols(t):
    return [{k: v for k, v in c.items() if k in ("key", "title", "type", "required")} for c in t["columns"]]


@pytest.mark.skipif(_TABLE is None, reason="没有表格包源码（MENGOS_TABLE_SRC 或 ../table）")
def test_templates_take_receipt_rows_as_is():
    """K-3 10.4 第 1、2、7 条的模板一侧：回执块原样作 rows（K-3 V2、V4 的形状，名字虚构），成表、无多余列告警；
    读数表未填项恰为 todo 那一格；人补表不报未填；空的人补表会报“没有数据行”（故 RD2 写“为空时不建这张表”）。"""
    sys.path.insert(0, str(_TABLE))
    import model
    v2 = [{"$id": "q1", "name": "甲长", "how": "甲长.a", "state": "read", "where": "h1>h2", "value": 2400},
          {"$id": "q2", "name": "丙高", "how": "丙高.a", "state": "todo", "where": "", "value": None}]
    v4 = [{"$id": "q3", "name": "庚长", "action": "human_value", "reason": "图上漏标", "value": 1200},
          {"$id": "q4", "name": "戊深", "action": "absent", "reason": "", "value": None}]
    assert all(list(x) == READINGS_ROW_KEYS for x in v2) and all(list(x) == HUMAN_ROW_KEYS for x in v4)
    r, h = _tpl("readings"), _tpl("human")
    t = model.normalize({"title": "读数", "sheets": [
        {"id": r["id"], "name": r["table"], "columns": _cols(r), "rows": v2},
        {"id": h["id"], "name": h["table"], "columns": _cols(h), "rows": v4}]}, build=True)
    assert len(t.sheets[0].rows) == 2 and len(t.sheets[1].rows) == 2
    assert model.unfilled(t) == ["读数表/丙高/读数 未填"]
    assert not [w for w in t.warnings if w.get("code") != "no_rows"]
    empty = model.normalize({"title": "读数", "sheets": [{"id": h["id"], "name": h["table"], "columns": _cols(h), "rows": []}]}, build=True)
    assert model.unfilled(empty) == ["表 human 没有数据行"]
