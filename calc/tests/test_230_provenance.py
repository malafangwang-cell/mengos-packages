"""2.3.0 回执来源声明与担保范围（工具契约 v3，04-v3工具设计方案 4.2；17 TL-30h）。

照引擎 provenance.ts 的读法在 output_schema 上解析：x-mengos-provenance 写在父节点上管整棵子树，子节点覆盖；
写了任何声明的工具，没写到的字段按回显；担保范围取声明所在那一节点上的 x-mengos-warrants，没写的量出、查表担保 value，其余不担保。
用真实回执逐叶子核对来源与担保，并把“按声明判的级别”与“现兜底（receipt-map 族规则）判的级别”逐处对照。
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from calc_tool import run  # noqa: E402

REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
SIX = {"measured", "lookup", "human", "inferred", "echo", "missing"}
CODES = {"value", "quote", "calc", "compare", "searched", "none_all", "comply", "derive"}
P, D, W = "x-mengos-provenance", "x-mengos-derived-from", "x-mengos-warrants"


def decl_at(schema, path):
    """回执里 path（键与下标序列）处的声明节点：返回 (来源, 声明所在节点)。没写的按 echo（节点为 None）。"""
    hit = (schema[P], schema) if P in schema else ("echo", None)
    node = schema
    for step in path:
        node = node.get("items", {}) if isinstance(step, int) else node.get("properties", {}).get(step, {})
        if not isinstance(node, dict):
            break
        if P in node:
            hit = (node[P], node)
    return hit


def warrants_at(schema, path):
    src, node = decl_at(schema, path)
    if node is not None and W in node:
        return list(node[W])
    return ["value"] if src in ("measured", "lookup") else []


def cap(src):
    return "proved" if src in ("measured", "lookup", "human") else "unmet" if src == "missing" else "inferred"


def leaves(v, path=()):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from leaves(x, path + (k,))
    elif isinstance(v, list) and v:
        for i, x in enumerate(v):
            yield from leaves(x, path + (i,))
    else:
        yield path, v


def norm(path):
    return "/" + "/".join("*" if isinstance(p, int) else p for p in path)


# 每件工具非回显的位置（前缀命中即算）：(来源, 担保, 派生来处)
EXPECT = {
    "calc.evaluate": {
        "/value": ("measured", ["calc", "value"], "/expr"), "/approx": ("measured", ["calc", "value"], "/expr"),
        "/exact": ("measured", ["value"], "/expr"), "/kind": ("measured", ["value"], "/expr"),
    },
    "calc.algebra": {
        **{k: ("measured", ["calc", "value"], "") for k in ("/value", "/approx", "/values", "/solutions", "/count")},
        **{k: ("measured", ["value"], "") for k in ("/exact", "/kind", "/evaluated", "/complete")},
        "/assumptions": ("inferred", [], None),
    },
    "calc.check_equal": {
        "/equal": ("measured", ["compare"], None), "/covered": ("measured", ["value"], None),
        "/assumptions": ("inferred", [], None),
    },
}
ECHO_NAMED = {
    "calc.evaluate": ["/path"],
    "calc.algebra": ["/op", "/domain", "/vars"],
    "calc.check_equal": ["/left", "/right", "/method"],
}


def expected(tid, p):
    for k, v in EXPECT[tid].items():
        if p == k or p.startswith(k + "/"):
            return v
    return ("echo", [], None)


def _walk(s):
    yield s
    for sub in (s.get("properties") or {}).values():
        yield from _walk(sub)
    if isinstance(s.get("items"), dict):
        yield from _walk(s["items"])


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_root_echo_six_sources_and_warrant_codes(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    assert out.get(P) == "echo"
    assert W not in out and "x-mengos-search" not in out          # TL-30h：担保范围不能写在根上；calc 不是查法工具
    nodes = list(_walk(out))
    assert {n[P] for n in nodes if P in n} <= SIX
    ws = [n[W] for n in nodes if W in n]
    assert ws, "每件工具至少显式写一处担保范围（证据门据此认新契约）"
    assert all(set(w) <= CODES for w in ws)
    # 担保范围只与来源声明并排写（引擎在声明所在节点上读担保）
    assert all(P in n for n in nodes if W in n)
    assert not {n[P] for n in nodes if P in n} & {"lookup", "human", "missing"}


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_named_echo(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    for ptr in ECHO_NAMED[tid]:
        path = tuple(ptr.strip("/").split("/"))
        assert decl_at(out, path)[0] == "echo", ptr
        assert warrants_at(out, path) == []


def test_derived_from_and_no_input_data_marks():
    """派生来处指入参算式位置：evaluate 指 /expr；algebra 的算式在 expr 或 exprs，指入参整体 ""。
    2.3.0 修订（设计线 2026-12-17 13:48，依负责人 10:26“限制模型只会限制其能力”）：入参一处都不标 x-mengos-data——
    标了会让纯数算式（不在原文里的）在执行前被证件审拒掉；降级只在证据门里发生，不在执行前拒。"""
    for tid, u in UNITS.items():
        assert "x-mengos-data" not in json.dumps(u["signature"]["input_schema"]), tid
    eq = UNITS["calc.check_equal"]["signature"]
    assert D not in json.dumps(eq["output_schema"])
    for tid, df in (("calc.evaluate", "/expr"), ("calc.algebra", "")):
        out = UNITS[tid]["signature"]["output_schema"]
        assert {n[D] for n in _walk(out) if D in n} == {df}
        assert all(n.get(P) == "measured" for n in _walk(out) if D in n)


def test_input_data_marks_only_where_declared():
    for tid, u in UNITS.items():
        assert "x-mengos-data" not in json.dumps(u["signature"]["output_schema"]), tid


CASES = [
    ("calc.evaluate", {"expr": "2^n + n^2", "bindings": {"n": 7}}),
    ("calc.evaluate", {"expr": "sqrt(8) + sin(30°)"}),
    ("calc.algebra", {"op": "solve", "expr": "x^2 - 5x + 6 = 0"}),
    ("calc.algebra", {"op": "solve", "exprs": ["x + y = 3", "x - y = 1"]}),
    ("calc.algebra", {"op": "solve", "expr": "sin(x) = 1/2"}),
    ("calc.algebra", {"op": "integrate", "expr": "x^2", "var": "x", "lower": 0, "upper": 3}),
    ("calc.algebra", {"op": "factor", "expr": "x^2 - 4"}),
    ("calc.check_equal", {"left": "2^7 + 7^2", "right": "177"}),
    ("calc.check_equal", {"left": "sqrt(8)", "right": "2*sqrt(2)"}),
    ("calc.check_equal", {"left": "x + 1", "right": "x + 2"}),
]


def _runs():
    for tid, payload in CASES:
        r = run({"tool": tid, "payload": payload})
        assert r["ok"], (tid, r)
        yield tid, r["output"]


def test_every_leaf_of_real_receipts():
    seen = {tid: set() for tid in UNITS}
    for tid, out in _runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        for path, _ in leaves(out):
            src, node = decl_at(schema, path)
            want_src, want_w, want_df = expected(tid, norm(path))
            assert src == want_src, (tid, norm(path), src)
            assert warrants_at(schema, path) == want_w, (tid, norm(path))
            assert (node or {}).get(D) == want_df, (tid, norm(path))
            seen[tid].add(src)
    # 每种用到的来源在真实回执里至少一条
    assert seen["calc.evaluate"] == {"measured", "echo"}, seen
    assert seen["calc.algebra"] == {"measured", "echo", "inferred"}, seen
    assert seen["calc.check_equal"] >= {"measured", "echo"}, seen


# ---- 与现兜底的对照 ----
# 现兜底（receipt-map.ts mapReceipt）：calc 不是成型工具、不在族规则里，落到末一条“成功回执里被引用的值” ⟹ 一律有证。
# 按声明：量出（无派生来处）⟹ 有证；量出带派生来处 ⟹ 入参算式每一格都引自有证回执才有证，否则推断；回显、推断 ⟹ 推断。
FALLBACK = "proved"
# 与现兜底不同的地方（逐条，送签）：(工具, 位置, 按声明的级别)
CHANGED = {
    ("calc.evaluate", "/value"): "inferred*", ("calc.evaluate", "/approx"): "inferred*",
    ("calc.evaluate", "/exact"): "inferred*", ("calc.evaluate", "/kind"): "inferred*",
    ("calc.evaluate", "/path"): "inferred",
    **{("calc.algebra", k): "inferred*" for k in ("/value", "/approx", "/exact", "/kind", "/values", "/solutions", "/count", "/evaluated", "/complete")},
    ("calc.algebra", "/op"): "inferred", ("calc.algebra", "/domain"): "inferred", ("calc.algebra", "/vars"): "inferred",
    ("calc.algebra", "/assumptions"): "inferred",
    ("calc.check_equal", "/left"): "inferred", ("calc.check_equal", "/right"): "inferred",
    ("calc.check_equal", "/method"): "inferred", ("calc.check_equal", "/assumptions"): "inferred",
}   # * = 量出带派生来处：门查入参算式的证件账。入参不标数据（修订）⟹ 手写的算式、纯数一律照执行，门判“入参里没有数据格”⟹ 推断；
#     引文（{"$ref"}、{"$calc","refs"}）引擎现只在标了数据的位置代入记账，未标的位置不代入（工具收到对象、签名校验不过），
#     所以这一版这些位置实际总是推断；引擎若在未标数据的位置也代入引文并记账，整串引自有证回执 ⟹ 有证（与兜底同）


def test_level_diff_against_fallback_is_exactly_the_listed_set():
    diff = {}
    for tid, out in _runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        for path, _ in leaves(out):
            src, node = decl_at(schema, path)
            key = (tid, "/" + str(path[0]))
            if node is not None and D in node:
                diff[key] = "inferred*"            # 手写算式时降推断
            elif cap(src) != FALLBACK:
                diff[key] = cap(src)
    assert diff == {k: v for k, v in CHANGED.items() if k in diff}
    # 没出现在本组回执里的位置（如 integrate 才有的 evaluated）也在名单里
    assert set(CHANGED) >= set(diff)
    # 不降的只有 check_equal 的 equal、covered
    for tid, out in _runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        for path, _ in leaves(out):
            if (tid, "/" + str(path[0])) not in CHANGED:
                assert tid == "calc.check_equal" and path[0] in ("equal", "covered"), (tid, path)


# ---- 派生降级对 calc 的实际效果（provenance.ts derivedOk 的读法，证件账按 credentials.ts） ----
def data_leaves(args_schema, args):
    """provenance.ts dataLeaves：有 args_schema 时只算标了 x-mengos-data、x-mengos-count 的那几层之下的数与串。"""
    out = []

    def walk(sch, v, ptr, data):
        sch = sch if isinstance(sch, dict) else {}
        data = data or sch.get("x-mengos-data") is True or sch.get("x-mengos-count") is True
        if isinstance(v, (int, float, str)) and not isinstance(v, bool):
            if data:
                out.append(ptr)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(sch.get("items"), x, f"{ptr}/{i}", data)
        elif isinstance(v, dict):
            for k, x in v.items():
                walk((sch.get("properties") or {}).get(k), x, f"{ptr}/{k}", data)
    walk(args_schema, args, "", False)
    return out


def under(p, base):
    return base == "" or p == base or p.startswith(base + "/")


def derived_ok(args_schema, args, creds, df):
    """provenance.ts derivedOk。creds: 证件账 {入参指针: True(引自有证回执) | False(直接写的数、所引不到有证)}。
    那一块里既没有数据格、证件账上也没有一笔 ⟹ 不到有证（“入参里没有数据格”）。"""
    leaves_ = [l for l in data_leaves(args_schema, args) if under(l, df)]
    cs = {k: v for k, v in creds.items() if under(k, df)}
    if not leaves_ and not cs:
        return False
    return all(l in cs for l in leaves_) and all(cs.values())


def test_derived_effect_on_calc():
    ev = UNITS["calc.evaluate"]["signature"]["input_schema"]
    al = UNITS["calc.algebra"]["signature"]["input_schema"]
    # 入参不标数据：数据格一处没有；证件审（credentials.ts）不进未标数据的位置，手写的算式、纯数都不记账、不拒，照执行
    for args in ({"expr": "2^n + n^2", "bindings": {"n": 7}}, {"expr": "177"}, {"expr": "0.75"}):
        assert data_leaves(ev, args) == []
        assert not derived_ok(ev, args, {}, "/expr")                       # 门：“入参 /expr 里没有数据格” ⟹ 推断
    assert not derived_ok(al, {"op": "solve", "exprs": ["x + y = 3", "x - y = 1"]}, {}, "")
    assert not derived_ok(al, {"op": "integrate", "expr": "x^2", "var": "x", "lower": 0, "upper": 3}, {}, "")
    # 证件账上若有 /expr 的引文（引擎在这一位置代入了 {"$ref"}）⟹ 有证；现引擎只在标了数据的位置代入，这一支这一版走不到
    assert derived_ok(ev, {"expr": "177"}, {"/expr": True}, "/expr")
    assert not derived_ok(ev, {"expr": "177"}, {"/expr": False}, "/expr")
    assert derived_ok(al, {"op": "factor", "expr": "177"}, {"/expr": True}, "")
    assert not derived_ok(al, {"op": "solve", "exprs": ["x + y = 3", "x - y = 1"]}, {"/exprs/0": True, "/exprs/1": False}, "")
