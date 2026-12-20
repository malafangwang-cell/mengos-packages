"""1.3.0 回执来源声明与担保范围（工具契约 v3，04-v3工具设计方案 4.2；17 TL-30h；设计线 2026-12-17 13:05“mathdisc 按自标等级”）。

照引擎 provenance.ts 的读法在 output_schema 上解析（declarationAt、warrantsAt）：节点上先按这一行分流（x-mengos-provenance-by），
再看直接写的来源，子节点覆盖父节点；担保范围读声明所在那个节点上的 x-mengos-warrants，没写的量出、查表担保 value，其余不担保。
分流字段以 "/" 开头的按行内 JSON 指针取，以 "#/" 开头的从回执根取（mengosv2 引擎 provenance v1.7.0 两样都支持）。
1.3.0 修订（设计线 2026-12-17 13:48）：verdict、method_complete 叶子上写按根取值的分流并显式写担保（verdict ["compare","value"]，
method_complete ["value"]）；根上的分流保留，判级与修订前逐处相同。
用金样里每一条真实回执逐叶子核对，并把“按声明判的级别”与“现兜底（receipt-map.ts mathLevel）判的级别”逐处对照。
"""
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import md_tool  # noqa: E402

M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
REG = json.loads((ROOT / M["tools"]).read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
CASES = json.loads((ROOT / "golden_cases.json").read_text(encoding="utf-8"))
SIX = {"measured", "lookup", "human", "inferred", "echo", "missing"}
CODES = {"value", "quote", "calc", "compare", "searched", "none_all", "comply", "derive"}
P, BY, W = "x-mengos-provenance", "x-mengos-provenance-by", "x-mengos-warrants"


def _ptr(cur, ptr):
    for k in ptr[1:].split("/"):
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur


def _field(inst, field, pointer_support, root=None):
    if field.startswith("#/"):
        return _ptr(root, field[1:]) if pointer_support else None
    if not isinstance(inst, dict):
        return None
    if field.startswith("/"):
        if not pointer_support:
            return inst.get(field)          # 现引擎：按键名取，取不到
        cur = inst
        for k in field[1:].split("/"):
            cur = cur.get(k) if isinstance(cur, dict) else None
        return cur
    return inst.get(field)


def _decl(node, inst, ps, root=None):
    if not isinstance(node, dict):
        return None
    by = node.get(BY)
    if isinstance(by, dict):
        src = by["map"].get(str(_field(inst, by["field"], ps, root)))
        if src in SIX:
            return src, node
    return (node[P], node) if node.get(P) in SIX else None


def decl_at(schema, out, path, ps=True):
    """(来源, 声明所在节点)；没写的按 echo（节点 None）。ps：引擎支持行内指针。"""
    found = _decl(schema, out, ps, out)
    node, inst = schema, out
    for step in path:
        if isinstance(step, int):
            node = node.get("items") if isinstance(node.get("items"), dict) else None
        else:
            node = (node.get("properties") or {}).get(step)
        inst = inst[step] if isinstance(inst, (dict, list)) else None
        if not isinstance(node, dict):
            break
        found = _decl(node, inst, ps, out) or found
    return found or ("echo", None)


def warrants_at(schema, out, path, ps=True):
    src, node = decl_at(schema, out, path, ps)
    if node is not None and W in node:
        return list(node[W])
    return ["value"] if src in ("measured", "lookup") else []


def cap(src):
    return "proved" if src in ("measured", "lookup", "human") else "unmet" if src == "missing" else "inferred"


def fallback_cap(out):
    """receipt-map.ts mathLevel：evidence.grade 是串 ⟹ /^proven/ 才有证；不是串 ⟹ refuted 且带 factors、witness、failed_at 才有证。整件一个级别。"""
    ev = out.get("evidence") if isinstance(out.get("evidence"), dict) else {}
    g = ev.get("grade")
    if isinstance(g, str):
        return "proved" if g.lower().startswith("proven") else "inferred"
    if out.get("verdict") == "refuted" and any(k in ev for k in ("factors", "witness", "failed_at")):
        return "proved"
    return "inferred"


def leaves(v, path=()):
    if isinstance(v, dict) and v:
        for k, x in v.items():
            yield from leaves(x, path + (k,))
    elif isinstance(v, list) and v:
        for i, x in enumerate(v):
            yield from leaves(x, path + (i,))
    else:
        yield path, v


def norm(path):
    return "/" + "/".join("*" if isinstance(p, int) else str(p) for p in path)


# ---------------------------------------------------------------- 声明本身
def _walk(s):
    if isinstance(s, dict):
        yield s
        for v in s.values():
            yield from _walk(v)
    elif isinstance(s, list):
        for v in s:
            yield from _walk(v)


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_declarations_well_formed(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    assert out.get(P) == "inferred"                       # 根上打底推断
    assert W not in out                                    # TL-30h：不能写在根上
    nodes = list(_walk(out))
    assert {n[P] for n in nodes if P in n} <= {"measured", "inferred", "echo"}
    assert all(set(n[BY]["map"].values()) <= SIX for n in nodes if BY in n)
    ws = [n[W] for n in nodes if W in n]
    assert ws, "每件工具至少显式写一处担保范围"
    assert all(set(w) <= CODES for w in ws)
    # 担保范围只写在有来源声明（直接或分流）的节点上，引擎在那里读
    assert all(P in n or BY in n for n in nodes if W in n)
    assert "x-mengos-derived-from" not in json.dumps(out) and "x-mengos-search" not in out


ROOT_BY = {
    "mathdisc.identity": {"field": "/evidence/grade", "map": {"proven_symbolic": "measured"}},
    "mathdisc.reach": {"field": "/evidence/grade", "map": {"exact": "measured"}},
    "mathdisc.recurrence": {"field": "/evidence/grade", "map": {"exact": "measured"}},
    "mathdisc.counterexample": {"field": "verdict", "map": {"refuted": "measured"}},
}


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_root_split_by_self_grade(tid):
    assert UNITS[tid]["signature"]["output_schema"].get(BY) == ROOT_BY.get(tid)


# 1.3.0 修订：叶子上的分流（从回执根取值，map 同根上的）与显式担保
LEAF_BY = {
    "mathdisc.identity": {"field": "#/evidence/grade", "map": {"proven_symbolic": "measured"}},
    "mathdisc.reach": {"field": "#/evidence/grade", "map": {"exact": "measured"}},
    "mathdisc.recurrence": {"field": "#/evidence/grade", "map": {"exact": "measured"}},
    "mathdisc.counterexample": {"field": "#/verdict", "map": {"refuted": "measured"}},
}
LEAF_WARRANTS = {"verdict": ["compare", "value"], "method_complete": ["value"]}


@pytest.mark.parametrize("tid", sorted(LEAF_BY))
def test_leaf_split_from_root_with_warrants(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    for leaf, w in LEAF_WARRANTS.items():
        node = out["properties"][leaf]
        assert node.get(BY) == LEAF_BY[tid], (tid, leaf)
        assert node.get(W) == w, (tid, leaf)
        assert P not in node                                  # 没对上 ⟹ 落到根上（根上的分流，再根上的推断）
        assert LEAF_BY[tid]["field"][1:] == ROOT_BY[tid]["field"] or ROOT_BY[tid]["field"] == LEAF_BY[tid]["field"][2:]
        assert LEAF_BY[tid]["map"] == ROOT_BY[tid]["map"]


def _strip_leaf_by(schema):
    s = json.loads(json.dumps(schema))
    for leaf in LEAF_WARRANTS:
        for k in (BY, W):
            s["properties"][leaf].pop(k, None)
    return s


# ---------------------------------------------------------------- 真实回执逐叶子
ECHO_LEAVES = ("/versions", "/evidence/reason", "/validity/outside", "/validity/note", "/proof", "/cost")
INFERRED_ALWAYS = ("/assumptions",)


def _gold_runs():
    for c in CASES:
        r = md_tool.run({"tool": c["tool"], "payload": c["payload"]})
        if r.get("ok"):
            yield c["id"], c["tool"], r["output"]


def _discover_runs():
    from mathdisc import discover as d   # noqa: F401
    kx = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4]
    ky = [0.354, 1.002, 1.844, 2.842, 3.972, 5.218, 6.566, 8.007]
    script = [["c1*x**c2"]]
    with mock.patch("mathdisc.discover.make_rho_from_env", lambda: (lambda *a: script.pop(0) if script else [])):
        r = md_tool.run({"tool": "mathdisc.discover", "payload": {"f_task": "formula", "data": {"x": kx, "y": ky}, "budget": 2}})
    assert r["ok"], r
    yield "discover-replay", "mathdisc.discover", r["output"]


def _expected_src(tid, out, p):
    if any(p == k or p.startswith(k + "/") for k in ECHO_LEAVES):
        return "echo"
    if any(p == k or p.startswith(k + "/") for k in INFERRED_ALWAYS):
        return "inferred"
    g = (out.get("evidence") or {}).get("grade") if isinstance(out.get("evidence"), dict) else None
    if tid == "mathdisc.identity":
        return "measured" if g == "proven_symbolic" else "inferred"
    if tid in ("mathdisc.reach", "mathdisc.recurrence"):
        return "measured" if g == "exact" else "inferred"
    if tid == "mathdisc.counterexample":
        return "measured" if out.get("verdict") == "refuted" else "inferred"
    return "inferred"


def _expected_warrants(tid, out, p, src):
    if src != "measured":
        return []
    if p in ("/verdict", "/method_complete"):
        return LEAF_WARRANTS[p[1:]]   # 修订：叶子上显式写
    return ["value"]       # evidence 节点显式写 value；其余量出处走缺省（量出 ⟹ value）


def _all_runs():
    yield from _gold_runs()
    yield from _discover_runs()


def test_every_leaf_of_real_receipts():
    seen = {tid: set() for tid in UNITS}
    for cid, tid, out in _all_runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        for path, _ in leaves(out):
            p = norm(path)
            src, _ = decl_at(schema, out, path)
            want = _expected_src(tid, out, p)
            assert src == want, (cid, p, src, want)
            assert warrants_at(schema, out, path) == _expected_warrants(tid, out, p, src), (cid, p)
            seen[tid].add(src)
    for tid in ("mathdisc.identity", "mathdisc.reach", "mathdisc.recurrence", "mathdisc.counterexample"):
        assert {"measured", "echo"} <= seen[tid], (tid, seen[tid])
    assert {"inferred", "echo"} <= seen["mathdisc.identity"]         # verified@N 一路
    assert {"inferred", "echo"} <= seen["mathdisc.counterexample"]   # rejected 一路
    assert "measured" not in seen["mathdisc.formula"] | seen["mathdisc.solve_closed"] | seen["mathdisc.discover"]
    assert {"inferred", "echo"} <= seen["mathdisc.formula"] and {"inferred", "echo"} <= seen["mathdisc.solve_closed"]
    assert {"inferred", "echo"} <= seen["mathdisc.discover"]


def test_counterexample_grade_tracks_verdict():
    """counterexample 的 evidence 节点按 grade 分流，与根上按 verdict 分流同一条件：refuted ⟺ verified_on_data。"""
    for cid, tid, out in _gold_runs():
        if tid == "mathdisc.counterexample":
            assert (out["verdict"] == "refuted") == (out["evidence"]["grade"] == "verified_on_data"), cid


def test_leaf_split_keeps_every_level():
    """修订前后判级逐处相同：去掉叶子上的分流与担保，每条真实回执每个叶子的来源不变；变的只有 verdict、method_complete 的担保
    （量出时由缺省 value 变为显式 compare、value 与 value）。"""
    changed_w = set()
    for cid, tid, out in _all_runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        before = _strip_leaf_by(schema) if tid in LEAF_BY else schema
        for path, _ in leaves(out):
            assert decl_at(schema, out, path)[0] == decl_at(before, out, path)[0], (cid, path)
            if warrants_at(schema, out, path) != warrants_at(before, out, path):
                changed_w.add((tid, norm(path), tuple(warrants_at(before, out, path)), tuple(warrants_at(schema, out, path))))
    assert {(t, p) for t, p, _, _ in changed_w} == {(t, "/verdict") for t in LEAF_BY}
    assert all(b == ("value",) and a == ("compare", "value") for _, _, b, a in changed_w)


# ---------------------------------------------------------------- 与现兜底的对照
# 键 (工具, 位置, 本条回执的情形)；值 (现兜底, 按声明)。情形：grade 或 verdict 的取值。逐条送签。
CHANGED = {
    # 抬级：reach、recurrence 的 exact（现兜底 grade 不以 proven 开头 ⟹ 推断）
    ("mathdisc.reach", "/verdict", "exact"): ("inferred", "proved"),
    ("mathdisc.reach", "/method_complete", "exact"): ("inferred", "proved"),
    ("mathdisc.reach", "/evidence/grade", "exact"): ("inferred", "proved"),
    ("mathdisc.reach", "/evidence/value", "exact"): ("inferred", "proved"),
    ("mathdisc.reach", "/evidence/target", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/verdict", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/method_complete", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/evidence/grade", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/evidence/lookback", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/evidence/failed_at", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/evidence/got", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/evidence/expected", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/validity/basis", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/validity/core/from", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/validity/core/to", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/validity/checked/from", "exact"): ("inferred", "proved"),
    ("mathdisc.recurrence", "/validity/checked/to", "exact"): ("inferred", "proved"),
    # 抬级：counterexample 的 refuted（现兜底 grade 是串 verified_on_data ⟹ 推断；“refuted 带见证”那一支因 grade 总是串而走不到）
    ("mathdisc.counterexample", "/verdict", "refuted"): ("inferred", "proved"),
    ("mathdisc.counterexample", "/method_complete", "refuted"): ("inferred", "proved"),
    ("mathdisc.counterexample", "/evidence/grade", "refuted"): ("inferred", "proved"),
    ("mathdisc.counterexample", "/evidence/subject", "refuted"): ("inferred", "proved"),
    ("mathdisc.counterexample", "/evidence/factors/*", "refuted"): ("inferred", "proved"),
    # 降级：identity proven_symbolic 一路里的诊断与运行库版本（现兜底整件有证）
    ("mathdisc.identity", "/evidence/reason", "proven_symbolic"): ("proved", "inferred"),
    ("mathdisc.identity", "/versions/*", "proven_symbolic"): ("proved", "inferred"),
    ("mathdisc.identity", "/assumptions", "proven_symbolic"): ("proved", "inferred"),   # 空数组这一位置
}


def _case(tid, out):
    if tid == "mathdisc.counterexample":
        return out.get("verdict")
    ev = out.get("evidence")
    return ev.get("grade") if isinstance(ev, dict) else None


def test_level_diff_against_fallback_is_exactly_the_listed_set():
    diff = {}
    for cid, tid, out in _all_runs():
        if tid == "mathdisc.discover":
            continue   # discover 回执没有顶层 evidence、verdict ⟹ 现兜底推断；按声明也是推断或回显，没有差别
        schema = UNITS[tid]["signature"]["output_schema"]
        fb = fallback_cap(out)
        for path, _ in leaves(out):
            src, _ = decl_at(schema, out, path)
            now = cap(src)
            if now != fb:
                p = norm(path)
                if p.startswith("/versions/"):
                    p = "/versions/*"
                diff[(tid, p, _case(tid, out))] = (fb, now)
    assert set(diff) <= set(CHANGED), sorted(set(diff) - set(CHANGED))
    assert all(diff[k] == CHANGED[k] for k in diff)
    # 名单里的每一类在金样回执里至少出现一次（failed_at、got 等只在 refuted 一路出现，金样里有）
    missing = {k for k in CHANGED if k not in diff}
    assert missing == set(), sorted(missing)


def test_discover_has_no_measured_and_no_diff():
    for cid, tid, out in _discover_runs():
        schema = UNITS[tid]["signature"]["output_schema"]
        assert fallback_cap(out) == "inferred"
        for path, _ in leaves(out):
            assert cap(decl_at(schema, out, path)[0]) == "inferred", path
