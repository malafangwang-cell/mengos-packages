# 承: 立法草案《读图器2.2 S5至S8》S5-3 验收 4（共用条文与 0.6.0 逐字相同、同源生成）+ 契约 CT-M4、CT-T2 · 层: T 纯规范包·测试 · 版本: subcontract-bom-drawq/0.1.0
"""本包清单自检。subcontract-bom 在包仓里与本包同级（生成器读它的清单与 tables.json）。
content_hash 照安装器口径算（mengosv2 engine/tools/package-hash.ts），由安装器的上传核对复核，不在这里另写一份。"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "subcontract-bom"
sys.path.insert(0, str(ROOT / "tools"))
import gen_pack  # noqa: E402

M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
B = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
T = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
X = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
F1 = next(n for n in B["norms"] if "（F1）" in n)


def test_identity():
    assert (M["package"], M["version"], M["stage"], M["for"]) == (gen_pack.PACKAGE, "0.1.0", "beta", ["table"])
    assert M["tools"] == [] and M["types"] == [] and M["tools_lock"] == {"covers": []}


def test_shared_norms_and_checks_identical_to_base():
    """S5-3：本步条文、核对项与 0.6.x 逐字相同；title、summary 也照原文（模型可见，不改写）。"""
    for k in ("norms", "checks", "for", "title", "summary", "publisher", "scope", "uses_platform_types"):
        assert M[k] == B[k], k
    assert ("\n".join(M["norms"]) + "\n").encode() == ("\n".join(B["norms"]) + "\n").encode()


def test_manifest_is_generated():
    """清单就是生成器的产物（改 tables.json、model.json 或 0.6.x 条文后没重跑生成器 ⟹ 红）。"""
    want = gen_pack.build_manifest(B, gen_pack.build_model(T, X), M["content_hash"])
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
