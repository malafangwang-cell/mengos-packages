# 承: 立法草案《读图器2.2 S5至S8》S5-3（2.2 专用规范包的 model 节）+ S5-2 ⑫（17 TL-31 ⑫ 稿）· 层: T 纯规范包·生成器 + 读图器落地 D-2（读数表、人补表模板与规范句，逐字待 K-4） · 版本: subcontract-bom-drawq/0.4.0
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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_norms  # noqa: E402

# impl: S5-3, 承立法草案 S5-3 包名（待裁 L 已裁：subcontract-bom-drawq）——包名只在这里定义一次
PACKAGE = "subcontract-bom-drawq"
# impl: S5-3, 承立法草案 S5-3 版本；D-2 加专有条文 ⟹ 0.2.0；E11 加 tool_inputs ⟹ 0.3.0；S-C1 加 console ⟹ 0.4.0
VERSION = "0.4.19-step3"   # 实验版：0.4.19-step3 = 0.4.18-step3 + 规格库整份进包（47 号第二十一节、48 号第 20 条：design/规格库.md → S0…S29 条文，接在专有条文之后）；0.4.18-step3 = 0.4.17-step2 + 第三步出完整分解单（47 号第二十节：核对放回全部、optional 去产品编号）；0.4.17-step2 = 0.4.16-step2 + 第二步起不交读数表（47 号第十八节、48 号第 18、19 条：删 RD1、RD2、ref_only、读数表核对，RD3 截短）；0.4.16-step2 = 0.4.15-step2 + optional 加“产品编号”（架构线 47 号第十六节第 3 样；收成单一现行包时拿掉）；0.4.15-step2 = 0.4.14-step2 + 48 号第 14 条 R6.4 句末；0.4.14-step2 = 分步第二步（47 号第十三节），0.4.13-step1 + 核对加回总清单 54 条；0.4.13-step1 = 0.4.12-step1，unique 改 sheet=*（48 号）；0.4.12-step1 = 0.4.11-step1 + 核对加 unique 项名 sheet=排布事实（48 号）；0.4.11-step1 = 0.4.10-step1 + 48 号第 12 条 RD3；0.4.10-step1 = 0.4.9-step1 + 48 号第 11 条（丙：D13 读出量标行号、值格按位置引用回执），RD1 末句撤回；0.4.9-step1 = 0.4.8-step1 + 48 号第 8 条 D13 开头半句；0.4.8-step1 = 0.4.7-step1 + 48 号第 7 条 D13 括号段；0.4.7-step1 = 0.4.6-step1 + 量清单补 4 条读法（横梁净长CE、水平交叉列数与层数、背交叉列数）+ 48 号第 6 条 RD1 末句；分步做第一步（架构线 47 号第六节）；0.4.2 + 48 号 D13、G1；头只留 optional 一行；共用核对项只留排布事实表的（checks_sheets）；不入册不推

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
    """模板句与 subcontract-bom 0.7.0 的 Q1 同一写法（12-03 用户逐字定稿，编号换成本包的）。"""
    cols = t["columns"]
    num = {1: "一", 2: "两", 3: "三", 4: "四", 5: "五", 6: "六"}[len(cols)]
    req = [c["key"] for c in cols if c.get("required") is True]
    assert len(req) <= 1, t["clause"]
    body = (f"{t['table']}：表 id 写 {t['id']}，表名“{t['table']}”，列依次为 "
            + "、".join(f"{c['key']}（{c['title']}）" for c in cols)
            + f"，列的 key 照这{num}个英文名写；" + (f"{req[0]} 列必填。" if req else "各列都不必填。")
            + f"行是取数回执里 {t['block']} 那一整块")
    return f"[形态] （{t['clause']}）{'' if t.get('final') else pending}{body}"


# impl: D-2, 12-03 用户裁定：共用条文 D13 与 subcontract-bom 0.7.0 同改一处（old 逐字替换，找不到或不止一处就报错）
def apply_shared_edits(base: dict, extra: dict) -> dict:
    norms = list(base["norms"])
    for e in extra.get("shared_edits", []):
        hit = [i for i, n in enumerate(norms) if f"（{e['clause']}）" in n]
        assert len(hit) == 1 and norms[hit[0]].count(e["old"]) == 1, e["clause"]
        norms[hit[0]] = norms[hit[0]].replace(e["old"], e["new"])
    return {**base, "norms": norms}


# 48 号第 11 条（丙，实验）：读出量清单里量清单管得到的项名后加“（行 N）”，N 按 model.branches 次序算（= 取数回执 readings.rows 下标）
def row_of(model: dict) -> dict:
    out = {}
    for i, b in enumerate(model["branches"]):
        out.setdefault(b["param"], i)              # 一个量有几条读法的只标第一条
    return out


def mark_rows(base: dict, extra: dict, model: dict) -> dict:
    rm = extra.get("row_marks")
    if not rm:
        return base
    rows = row_of(model)
    norms = list(base["norms"])
    hit = [i for i, n in enumerate(norms) if f"（{rm['clause']}）" in n]
    assert len(hit) == 1, rm["clause"]
    n = norms[hit[0]]
    a = n.index(rm["list_from"])
    b = n.index(rm["list_after"], a) + len(rm["list_after"])
    c = n.index(rm["list_end"], b)
    items = n[b:c].split("、")
    items = [f"{x}（行 {rows[x]}）" if x in rows else x for x in items]
    ex = rm["example"]
    assert n.count(rm["placeholder"]) == 1 and ex in rows
    head = n[:b].replace(rm["placeholder"], f'{ex}（行 {rows[ex]}）写 {{"$ref": "#/readings/rows/{rows[ex]}/value"}}')
    norms[hit[0]] = head + "、".join(items) + n[c:]
    return {**base, "norms": norms}


def build_norms(extra: dict) -> list:
    out = [template_norm(t, extra["pending"]) for t in extra["templates"]]
    out += [f"[{n['kind']}] （{n['clause']}）{'' if n.get('final') else extra['pending']}{n['text']}" for n in extra["norms"]]   # K-4 定稿的不加占位标记
    return out


# impl: S5-3, 承立法草案 S5-3（norms、checks 同源；subcontract-bom 0.6.x 一字不改）；D-2：专有条文接在共用条文之后
def build_manifest(base: dict, model: dict, content_hash: str, own_norms: list, ref_only: list | None = None,
                   own_checks: list | None = None, tool_inputs: list | None = None, console: dict | None = None,
                   head_checks: list | None = None, only_sheets: list | None = None) -> dict:
    out = {}
    for k, v in base.items():
        out[k] = {"package": PACKAGE, "version": VERSION, "content_hash": content_hash}.get(k, v)
        if k == "norms":
            out[k] = list(v) + list(own_norms)
        if k == "checks":
            shared = list(v[0]["expect"])
            if only_sheets:                           # 分步做：共用核对项只留核这几张表的（cell 表/行/列 = …）
                shared = [x for x in shared if x.split()[1].split("/")[0] in only_sheets]
            if own_checks or head_checks or only_sheets:  # E-2 E2-6：本包的核对项接在共用核对项末尾；44 号第八节二：可空列放最前面
                out[k] = [{**v[0], "expect": list(head_checks or []) + shared + list(own_checks or [])}] + list(v[1:])
            out["model"] = model
    if ref_only:                                      # E-2（E2-7）：本包的只收引用声明，接在 model 之后
        out["ref_only"] = list(ref_only)
    if tool_inputs:                                   # E11（EG-12，17 TL-31 tool_inputs）：调 drawq.readings 时 reads 由引擎照 model.branches 填，接在 ref_only 之后
        out["tool_inputs"] = list(tool_inputs)
    if console:                                       # S-C1（EG-5，17 TL-31 console）：本包所用的 drawq.readings 对应超级线控制台，接在 tool_inputs 之后
        out["console"] = dict(console)
    return out


if __name__ == "__main__":
    mp = ROOT / "mengos-package.json"
    old = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
    base = json.loads((BASE / "mengos-package.json").read_text(encoding="utf-8"))
    tables = json.loads((BASE / "design" / "tables.json").read_text(encoding="utf-8"))
    extra = json.loads((ROOT / "design" / "model.json").read_text(encoding="utf-8"))
    own = json.loads((ROOT / "design" / "reading_tables.json").read_text(encoding="utf-8"))
    model = build_model(tables, extra)
    m = build_manifest(mark_rows(apply_shared_edits(base, own), own, model), model, old.get("content_hash", ""), build_norms(own) + spec_norms.load(ROOT), own.get("ref_only"), own.get("checks"), own.get("tool_inputs"), own.get("console"), own.get("checks_head"), own.get("checks_sheets"))
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("norms", len(m["norms"]), "checks", len(m["checks"][0]["expect"]), "params", len(m["model"]["params"]),
          "relations", len(m["model"]["relations"]), "branches", len(m["model"]["branches"]))
