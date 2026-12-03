# 承: 立法草案《读图器2.2 S5至S8》S5-3（2.2 专用规范包的 model 节）+ S5-2 ⑫（17 TL-31 ⑫ 稿）· 层: T 纯规范包·生成器 · 版本: subcontract-bom-drawq/0.1.0
"""生成本包清单 mengos-package.json：条文、核对项与 for 原样取自 subcontract-bom 的清单（它们由那个包的 tools/gen_pack.py
从 design/tables.json 生成），model 的参数名与 F1 的关系从同一份 tables.json 生成；tables.json 里没有的 model 数据在 design/model.json。
本包不存条文源、不拷 tables.json，subcontract-bom 一字不改。

用法（mengos-packages 仓库根目录）：
  python3 -I subcontract-bom-drawq/tools/gen_pack.py
之后 content_hash 照安装器口径（mengosv2 engine/tools/package-hash.ts）重算写回，见本包 README。
"""
import json
import re
from pathlib import Path

# impl: S5-3, 承立法草案 S5-3 包名（待裁 L 已裁：subcontract-bom-drawq）——包名只在这里定义一次
PACKAGE = "subcontract-bom-drawq"
# impl: S5-3, 承立法草案 S5-3 版本
VERSION = "0.1.0"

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


# impl: S5-3, 承立法草案 S5-3（norms、checks 同源；subcontract-bom 0.6.x 一字不改）
def build_manifest(base: dict, model: dict, content_hash: str) -> dict:
    out = {}
    for k, v in base.items():
        out[k] = {"package": PACKAGE, "version": VERSION, "content_hash": content_hash}.get(k, v)
        if k == "checks":
            out["model"] = model
    return out


if __name__ == "__main__":
    mp = ROOT / "mengos-package.json"
    old = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
    base = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
    tables = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
    extra = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
    m = build_manifest(base, build_model(tables, extra), old.get("content_hash", ""))
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("norms", len(m["norms"]), "checks", len(m["checks"][0]["expect"]), "params", len(m["model"]["params"]),
          "relations", len(m["model"]["relations"]), "branches", len(m["model"]["branches"]))
