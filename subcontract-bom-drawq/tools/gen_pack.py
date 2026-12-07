# 承: 立法草案《读图器2.2 S5至S8》S5-3（2.2 专用规范包的 model 节）+ S5-2 ⑫（17 TL-31 ⑫ 稿）· 层: T 纯规范包·生成器 + 读图器落地 D-2（读数表、人补表模板与规范句，逐字待 K-4） · 版本: subcontract-bom-drawq/0.4.0
"""生成本包清单 mengos-package.json（0.5.0 起读法由 design/读法模板.json 生成，见 build_branches）：条文、核对项与 for 原样取自 subcontract-bom 的清单（它们由那个包的 tools/gen_pack.py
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
# impl: S5-3, 承立法草案 S5-3 版本；D-2 加专有条文 ⟹ 0.2.0；E11 加 tool_inputs ⟹ 0.3.0；S-C1 加 console ⟹ 0.4.0
VERSION = "0.7.4"   # 0.7.4：RD11 示例去掉占位、改虚构数，截面整段照抄；RD12 横撑斜撑各抄各的、合用处数读不出不填 0；0.7.3：RD12 规格格只写算好的数（不写 {=…}）、架深按 G5 写 $expr（托盘较大边 − 100）；RD5 列出条文已定、不问的事；0.7.2：背交叉面数关系挂 RD12（正文写明 * 2；挂 G7 时安装器拒：数 2 不在 G7 正文）；0.7.1：RD5 改为图上能读、条文写明的不问发起人（实验：德智佳被问 5–11 题时过检 17–34，1–2 题时 66–74，10 题那次输入超限整次失败）；0.7.0：drawq 1.5.0 读法：设水平交叉拉杆的层数、列数（bands 分带），背靠背合用处数（G7 侧视图值域计数）→ 背交叉面数 = 2 × 合计巷道数 − 合用处数（关系 G7、核对 2 条）；RD12 加规格长度算式行；0.6.4：生成 RD12（总清单 22 个数量格的算式照写、横梁 1–4 的型号与深位、规格长度按条文取整、读不出的读出量留空）；0.6.3：口径待定的 10 个数量行（P14/P15/P19）在本包生成核对项（会签图答案逐项复算相符），RD11 加规格里不写厚度 t、直径写 φ；0.6.2：去掉标准件表、问题表 min=0（GATE 误拒），RD11 加规格写法；0.6.1：总清单判据（22 行、13 列次序）、去掉 readings 行数判据、加出表示例 RD11；0.6.0：架构评审 G5、G6 与 ingest 不进任务（RD3 改写、加 RD9、RD10）；0.5.0：model.branches 换成通用读法

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "subcontract-bom"          # 同源：0.6.x 的清单与 tables.json，只读
CELL = re.compile(r"排布事实/([^/\s(),]+)/值")   # 与 subcontract-bom/tools/gen_pack.py 的 short() 同一写法：格地址 → 项名


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


# impl: 工作流 E（并行工作流 v2），承工程设计 §3.6：读法 = 模板闭集 × 量词典，按视图类与角色写，不写图名、块名、数、$参数
def build_branches(rt: dict) -> list:
    """读法模板 → model.branches 的 [{param, query}]（编号由 build_model 编）。只收 since 不高于 rt["drawq"] 的模板；
    模板里的 {槽} 由量词典那一条的同名键填，缺槽或多给都报错（闭集：量词典不能带模板以外的写法）。"""
    level, out = _ver(rt["drawq"]), []
    for q in rt["quantities"]:
        for r in q["读"]:
            t = rt["templates"][r["模板"]]
            if _ver(t["since"]) > level:
                continue
            slots = set(re.findall(r"\{(\w+)\}", t["query"].replace("{n}", "").replace("{d}", "")))
            args = {k: v for k, v in r.items() if k != "模板"}
            assert set(args) == slots, (q["量"], r["模板"], sorted(slots), sorted(args))
            query = t["query"]
            for k, v in args.items():
                assert "\"" not in v and "\n" not in v, (q["量"], k)
                query = query.replace("{" + k + "}", v)
            out.append({"param": q["量"], "query": query})
    return out


# impl: S5-3, 承立法草案 S5-2 ⑫（params、relations 两层 id、branches、settings）
def build_model(tables: dict, extra: dict, branch_src: list) -> dict:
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
    for b in branch_src:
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


# impl: 架构评审 G6（负责人 12-06 认可）：主件数量来源（由排布推算 / 图上逐件）由 tables.json 的主件名单与量词典的“件类数量来源”生成
def source_norm(tables: dict, reads: dict, clause: str = "RD10") -> str:
    parts = [f["cell"].split("/")[1] for f in tables["quantity_formulas"]]
    drawn = list(reads["件类数量来源"]["图上逐件"])
    assert set(drawn) <= set(parts) and len(set(parts)) == len(parts), drawn
    derived = [p for p in parts if p not in drawn]
    head = f"[定义] （{clause}）主件的数量来源：由排布推算的是" + "、".join(derived) + "，数量按 T 开头的推算规则（R6.4）由排布事实算出；"
    if not drawn:
        return head + "没有图上逐件的主件，认件回执里的件数不作主件数量。"
    return (head + "图上逐件的是" + "、".join(drawn) + "，数量取认件回执里该卡的图上件数。同一件只按一种来源计，认件回执的件数不与推算的数量相加，也不互相顶替。")


# impl: 0.6.4，e2e-0.6.3 会签图：横梁四行模型自编算式且 X=65/X=10 对调、拉杆长度丢 .5、背交叉面数读不出时填 1
def quantity_norm(tables: dict, clause: str = "RD12") -> str:
    rows = "；".join(f"{q['cell'].split('/')[1]} = {q['formula']}" for q in tables["quantity_formulas"])
    lens = "；".join(f"{t['cell'].split('/')[1]} 的长度 = {re.search(r'\{=(.+?)\}', t['template']).group(1)}"
                     for t in tables["text_templates"] if t["cell"].endswith("/规格") and "{=" in t["template"])
    return (f"[约束] （{clause}）总清单各主件的数量格照下列算式写 $expr，算式里的名字原样照写，不另拆分、不另编：{rows}。"
            "横梁1、横梁2、横梁3、横梁4 依次是 A-C 型第 1 深位（X=65）、A-C 型第 2 深位（X=10）、B-C 型第 1 深位（X=65）、B-C 型第 2 深位（X=10）。"
            f"规格里要算的长度不心算：先在排布事实表加一行（项名写“件名长度”，如“托盘区一立柱拉杆斜撑长度”），值格照下列算式写 $expr，再把算出的数照写进规格：{lens}。"
            "条文写四舍五入到 0.5 的（T2.2、T3.2 的拉杆长度）算到 0.5，例如 2742.49 写 2742.5，不得取整到个位。"
            "规格格里只写字和算好的数（照那一行算出的值原样抄，带 .5 的照写 .5），不写 {=…}、不写算式；同一件的横撑、斜撑各抄各的那一行，不互相顶替。"
            "长度算式里的架深用排布事实的托盘区架深：托盘区一架深、托盘区二架深的值格写 $expr“max(排布事实/托盘区一托盘平面尺寸甲/值, 排布事实/托盘区一托盘平面尺寸乙/值) - 100”（托盘区二同样），"
            "再在侧视图上找这个值的尺寸核对（G5），找不到就写进问题表；不拿托盘尺寸本身当架深。"
            "背交叉面数不直接读：排布事实加一行背靠背合用处数，值格引读数表里背靠背合用处数那一行；背交叉面数的值格写 $expr“排布事实/合计巷道数/值 * 2 - 排布事实/背靠背合用处数/值”（G7、T3.1）；"
            "背靠背合用处数读不出（读数表那一行没有值），排布事实里这一行也留空，不填 0；读不出或大于合计巷道数 − 1（G7 对不上），背交叉面数留空，写进问题表。"
            "排布事实里别的读不出的读出量也一样：值格留空，写进问题表，不得填 1 或估一个数。")


G7_CHECKS = [
    "cell 排布事实/背交叉面数/值 = 排布事实/合计巷道数/值 * 2 - 排布事实/背靠背合用处数/值",
    "cell 排布事实/背靠背合用处数/值 = min(排布事实/背靠背合用处数/值, 排布事实/合计巷道数/值 - 1) # 提示：背靠背净距共 合计巷道数 − 1 处（G7），其中不大于 1000 的是合用处数，不会更多；更多是读到了别的尺寸，背交叉面数留空进问题表。",
]


def build_norms(extra: dict, tables: dict | None = None, reads: dict | None = None) -> list:
    out = [template_norm(t, extra["pending"]) for t in extra["templates"]]
    for n in extra["norms"]:
        if n["clause"] == "RD11" and tables is not None and reads is not None and "件类数量来源" in reads:
            out.append(source_norm(tables, reads))    # RD10 由生成器写，排在 RD9 与 RD11 之间
        out.append(f"[{n['kind']}] （{n['clause']}）{'' if n.get('final') else extra['pending']}{n['text']}")   # K-4 定稿的不加占位标记
    if tables is not None and reads is not None and "件类数量来源" in reads and not any(n["clause"] == "RD11" for n in extra["norms"]):
        out.append(source_norm(tables, reads))
    if tables is not None:
        out.append(quantity_norm(tables))
    return out


# impl: S5-3, 承立法草案 S5-3（norms、checks 同源；subcontract-bom 0.6.x 一字不改）；D-2：专有条文接在共用条文之后
def pending_quantity_checks(tables: dict) -> list:
    """0.6.3：共用包 tables.json 里口径待客户定（pending）的数量行，共用包不生成核对项；本包照 subcontract-bom 生成器的写法补上。
    依据：会签图测试版的排布事实代入这 10 条算式，与分解清单答案逐项相符（横梁 6480/1440、水平交叉 2304/1152、背交叉 1344/768/192/192）。"""
    return [f"cell {q['cell']} = {q['formula']}" for q in tables["quantity_formulas"] if q.get("pending")]


def build_manifest(base: dict, model: dict, content_hash: str, own_norms: list, ref_only: list | None = None,
                   own_checks: list | None = None, tool_inputs: list | None = None, console: dict | None = None,
                   head_checks: list | None = None) -> dict:
    out = {}
    for k, v in base.items():
        out[k] = {"package": PACKAGE, "version": VERSION, "content_hash": content_hash}.get(k, v)
        if k == "norms":
            out[k] = list(v) + list(own_norms)
        if k == "checks":
            if own_checks or head_checks:             # E-2 E2-6：本包的核对项接在共用核对项末尾；44 号第八节二：缺表、可空列放最前面
                out[k] = [{**v[0], "expect": list(head_checks or []) + list(v[0]["expect"]) + list(own_checks or [])}] + list(v[1:])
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
    reads = json.loads((ROOT / "design" / "读法模板.json").read_text(encoding="utf-8"))
    m = build_manifest(apply_shared_edits(base, own), build_model(tables, extra, build_branches(reads)), old.get("content_hash", ""), build_norms(own, tables, reads), own.get("ref_only"), list(own.get("checks") or []) + pending_quantity_checks(tables) + G7_CHECKS, own.get("tool_inputs"), own.get("console"), own.get("checks_head"))
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("norms", len(m["norms"]), "checks", len(m["checks"][0]["expect"]), "params", len(m["model"]["params"]),
          "relations", len(m["model"]["relations"]), "branches", len(m["model"]["branches"]))
