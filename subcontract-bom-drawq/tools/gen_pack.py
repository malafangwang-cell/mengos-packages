# 承: 立法草案《读图器2.2 S5至S8》S5-3（2.2 专用规范包的 model 节）+ S5-2 ⑫（17 TL-31 ⑫ 稿）· 层: T 纯规范包·生成器 + 读图器落地 D-2（读数表、人补表模板与规范句，逐字待 K-4） · 版本: subcontract-bom-drawq/0.2.0
"""生成本包清单 mengos-package.json：条文、核对项与 for 原样取自 subcontract-bom 的清单（它们由那个包的 tools/gen_pack.py
从 design/tables.json 生成），model 的参数名与 F1 的关系从同一份 tables.json 生成；tables.json 里没有的 model 数据在 design/model.json。
本包专有的条文（读数表、人补表模板与三句规范句，D-2）在 design/reading_tables.json，接在共用条文之后；共用条文一字不动。
本包不存共用条文源、不拷 tables.json，subcontract-bom 一字不改。

用法（mengos-packages 仓库根目录）：
  python3 -I subcontract-bom-drawq/tools/gen_pack.py
之后 content_hash 照安装器口径（mengosv2 engine/tools/package-hash.ts）重算写回，见本包 README。
"""
import json
import re
from pathlib import Path

# impl: S5-3, 承立法草案 S5-3 包名（待裁 L 已裁：subcontract-bom-drawq）——包名只在这里定义一次
PACKAGE = "subcontract-bom-drawq"
# impl: S5-3, 承立法草案 S5-3 版本；D-2 加专有条文 ⟹ 0.2.0
VERSION = "0.2.0"

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "subcontract-bom"          # 同源：0.6.x 的清单与 tables.json，只读
CELL = re.compile(r"排布事实/([^/\s(),]+)/值")   # 与 subcontract-bom/tools/gen_pack.py 的 short() 同一写法：格地址 → 项名


# impl: S5-3, 承立法草案 S5-2 ⑫（params、relations 两层 id、branches、settings）
def build_model(tables: dict, extra: dict) -> dict:
    names = list(tables["facts_read"]) + list(tables["facts_derived"]) + list(extra["extra_params"])
    lengths = set(extra["lengths"])
    params = [{"name": n, "unit": "mm" if n in lengths else "", "kind": "number" if n in lengths else "integer"} for n in names]
    relations, seq = [], {}

    def add(clause, lhs, rhs):
        seq[clause] = seq.get(clause, 0) + 1
        relations.append({"id": f"{clause}#{seq[clause]}", "clause": clause, "lhs": lhs, "rhs": rhs})
    for f in tables["facts_formulas"]:                 # F1 就是这些式子按此次序连成的（subcontract-bom 的生成器）
        add("F1", CELL.fullmatch(f["cell"]).group(1), CELL.sub(r"\1", f["formula"]))
    for r in extra["extra_relations"]:
        add(r["clause"], r["lhs"], r["rhs"])
    branches, letter = [], {}
    for b in extra["branches"]:
        letter[b["param"]] = letter.get(b["param"], 0) + 1
        branches.append({"param": b["param"], "id": f"{b['param']}.{'abcdefghijklmnopqrstuvwxyz'[letter[b['param']] - 1]}", "query": b["query"]})
    settings = {"tol": extra["settings"]["tol"], "integers": [p["name"] for p in params if p["kind"] == "integer"]}
    return {"params": params, "relations": relations, "branches": branches, "settings": settings}


# impl: D-2, 承《送审稿-读图器落地-2026-12-03》D-2 行与 A1、A7、A8、A16；K-3 第 4 稿 4.1、5.2（模板列与回执块逐字相同）
def template_norm(t: dict, pending: str) -> str:
    cols = t["columns"]
    num = [c["key"] for c in cols if c["type"] == "number"]
    req = [c["key"] for c in cols if c.get("required") is True]
    assert req in ([], num), t["clause"]          # 本版只有“数列全必填”或“都不必填”两种，句子按此写
    text = [c["key"] for c in cols if c["type"] == "text"]
    body = (f"{t['table']}：表 id 写 {t['id']}，行为取数回执的 {t['block']}；"
            f"列固定为 {len(cols)} 列，从左到右的 key 依次为 {'、'.join(c['key'] for c in cols)}，"
            f"标题依次为 {'、'.join(c['title'] for c in cols)}；"
            f"{'、'.join(num)} 列 type 为 number，" + ("必填（required: true）" if req == num else "不设必填")
            + f"；{'、'.join(text)} 列 type 为 text{t['tail']}")
    return f"[形态] （{t['clause']}）{pending}{body}"


# impl: D-2, 12-03 用户裁定：共用条文 D13 与 subcontract-bom 0.7.0 同改一处（old 逐字替换，找不到或不止一处就报错）
def apply_shared_edits(base: dict, extra: dict) -> dict:
    norms = list(base["norms"])
    for e in extra.get("shared_edits", []):
        hit = [i for i, n in enumerate(norms) if f"（{e['clause']}）" in n]
        assert len(hit) == 1 and norms[hit[0]].count(e["old"]) == 1, e["clause"]
        norms[hit[0]] = norms[hit[0]].replace(e["old"], e["new"])
    return {**base, "norms": norms}


def build_norms(extra: dict) -> list:
    out = [template_norm(t, extra["pending"]) for t in extra["templates"]]
    out += [f"[{n['kind']}] （{n['clause']}）{'' if n.get('final') else extra['pending']}{n['text']}" for n in extra["norms"]]   # K-4 定稿的不加占位标记
    return out


# impl: S5-3, 承立法草案 S5-3（norms、checks 同源；subcontract-bom 0.6.x 一字不改）；D-2：专有条文接在共用条文之后
def build_manifest(base: dict, model: dict, content_hash: str, own_norms: list) -> dict:
    out = {}
    for k, v in base.items():
        out[k] = {"package": PACKAGE, "version": VERSION, "content_hash": content_hash}.get(k, v)
        if k == "norms":
            out[k] = list(v) + list(own_norms)
        if k == "checks":
            out["model"] = model
    return out


if __name__ == "__main__":
    mp = ROOT / "mengos-package.json"
    old = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
    base = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
    tables = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
    extra = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
    own = json.loads((ROOT / "design" / "reading_tables.json").read_text(encoding="utf-8"))
    m = build_manifest(apply_shared_edits(base, own), build_model(tables, extra), old.get("content_hash", ""), build_norms(own))
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("norms", len(m["norms"]), "checks", len(m["checks"][0]["expect"]), "params", len(m["model"]["params"]),
          "relations", len(m["model"]["relations"]), "branches", len(m["model"]["branches"]))
