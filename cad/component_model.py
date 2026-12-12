"""元件声明的网页模型（2.9.3）：契约里“零件计划”表示的件，用本包的建模器建出来，出一份 GLB 给渲染器元件模式画三维。

给规格库入库时用（mengosv2 stdlib）：同一个包件、同一个建模器，预览和 cad.assemble 装配用的是同一份几何。
不是工具，不进登记，不在 tools_lock.covers 里；四件工具与给模型看的文字一字未改。

  输入：元件声明（cadx-component/0.2）。contract.representations 里第一条 kind 为“零件计划”、plan 为文字的那一条。
  代入：卡上的量（params 里取值为数的）与契约量的初始值（series 取第一个、有 min 取 min），都写成计划开头的 let；
        计划正文原样跟在后面（契约里的计划用量名写式子，审-11 第八节）。
  输出：(GLB 字节, 摘要 {plan_sha256, n_tri, bbox})。同一份声明逐字节相同。
  没有零件计划表示 ⟹ None（截面表示的件由渲染器在页内拉伸，不用这里）。

命令行（规格库服务以子进程调用，带超时）：
  python component_model.py --in 声明.json --out 模型.glb      成功打印摘要 JSON、退出码 0；计划建不出来打印原因、退出码 2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

PLAN_KIND = "零件计划"
MAX_PLAN_CHARS = 20000
_NAME = re.compile(r"^[A-Za-z_一-鿿][A-Za-z0-9_一-鿿]*$")


class ComponentModelError(ValueError):
    pass


def _num(v) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ComponentModelError(f"不是数：{v!r}")
    v = float(v)
    return str(int(v)) if v.is_integer() else repr(v)


def plan_rep(decl: dict) -> dict | None:
    reps = ((decl.get("contract") or {}).get("representations")) or []
    return next((r for r in reps if isinstance(r, dict) and r.get("kind") == PLAN_KIND and isinstance(r.get("plan"), str)), None)


def values_of(decl: dict) -> dict:
    """量名 → 数：卡上的量先取，契约里可变量没有卡值的取初始值。名字不合规的跳过（不拼进计划）。"""
    vals: dict = {}
    for p in decl.get("params") or []:
        if isinstance(p, dict) and isinstance(p.get("name"), str) and _NAME.match(p["name"]) \
                and isinstance(p.get("value"), (int, float)) and not isinstance(p.get("value"), bool):
            vals.setdefault(p["name"], p["value"])
    for n, r in (((decl.get("contract") or {}).get("params")) or {}).items():
        if n in vals or not isinstance(n, str) or not _NAME.match(n) or not isinstance(r, dict):
            continue
        if isinstance(r.get("series"), list) and r["series"] and isinstance(r["series"][0], (int, float)):
            vals[n] = r["series"][0]
        elif isinstance(r.get("min"), (int, float)):
            vals[n] = r["min"]
    return vals


def plan_text(decl: dict) -> str | None:
    rep = plan_rep(decl)
    if rep is None:
        return None
    body = rep["plan"]
    if len(body) > MAX_PLAN_CHARS:
        raise ComponentModelError(f"零件计划超过 {MAX_PLAN_CHARS} 字")
    vals = values_of(decl)
    head = "".join(f"let {n} = {_num(v)}\n" for n, v in sorted(vals.items()))
    return head + body.rstrip("\n") + "\n"


def model_glb(decl: dict) -> tuple[bytes, dict] | None:
    plan = plan_text(decl)
    if plan is None:
        return None
    import builder
    import geometry
    from cad_dsl import DslError, parse
    try:
        res = builder.build(parse(plan))
    except DslError as e:
        raise ComponentModelError(e.message) from None
    except Exception as e:          # 建模器内部报错：如实转述，不带病出模型
        raise ComponentModelError(f"建不出来：{e}") from None
    mesh = geometry.tessellate(res)
    sha = hashlib.sha256(plan.encode("utf-8")).hexdigest()
    idn = decl.get("identity") or {}
    glb = geometry.export(res, "glb", mesh, {"name": str(idn.get("card_id") or "component"), "plan_sha": sha})
    meas = geometry.measure(res, mesh)
    return glb, {"plan_sha256": sha, "n_tri": mesh["n_tri"], "bbox": meas.get("bbox")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.inp, encoding="utf-8") as f:
        decl = json.load(f)
    try:
        r = model_glb(decl)
    except ComponentModelError as e:
        print(str(e), file=sys.stderr)
        return 2
    if r is None:
        print(json.dumps({"model": None}, ensure_ascii=False))
        return 0
    glb, info = r
    with open(a.out, "wb") as f:
        f.write(glb)
    print(json.dumps({"model": a.out, **info}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
