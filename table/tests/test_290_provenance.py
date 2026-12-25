"""2.9.0 回执来源声明（工具契约 v3，04-v3工具设计方案 4.2、7.2）。

照引擎 provenance.ts 的读法在 output_schema 上解析：x-mengos-provenance 写在父节点上管整棵子树，子节点覆盖；
写了任何声明的工具，没写到的字段按回显。用真实回执逐叶子核对：每一处的来源与 7.2 对齐表一致。
"""
import json
from pathlib import Path

import pytest

import table_tool

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
SIX = {"measured", "lookup", "human", "inferred", "echo", "missing"}
PROV = "x-mengos-provenance"


def provenance_at(schema, path):
    """path 是回执里的键与下标序列；返回 (来源, 该叶子所在节点)。没写的按 echo。"""
    src = schema.get(PROV, "echo")
    node = schema
    for step in path:
        if isinstance(step, int):
            node = node.get("items", {})
        else:
            node = node.get("properties", {}).get(step, {})
        src = node.get(PROV, src)
    return src, node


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


# 7.2 对齐表：按指针（下标写 *）列出非回显的位置；前缀命中即算（管整棵子树）
EXPECT = {
    "table.build": {
        "/sheets/*/rows": "measured", "/sheets/*/columns": "measured", "/sheets/*/totals/*/value": "measured",
        "/stats": "measured", "/files/*/bytes": "measured", "/files/*/sha256": "measured",
        "/assumptions": "inferred", "/unfilled": "missing", "/blanks": "missing",
    },
    "table.check": {
        "/verdict": "measured", "/checks/*/verdict": "measured", "/checks/*/na": "measured", "/checks/*/where": "measured",
        "/failed": "measured", "/files/*/bytes": "measured", "/files/*/sha256": "measured", "/assumptions": "inferred",
    },
    "table.export": {"/files/*/bytes": "measured", "/files/*/sha256": "measured"},
    "table.fill": {                                                              # 2.10.0
        "/sheets/*/rows": "measured", "/sheets/*/parts": "measured", "/book/sheets/*/parts": "measured", "/stats": "measured", "/tally": "measured", "/unused": "measured",
        "/blanks": "missing", "/roots_why": "missing", "/files/*/bytes": "measured", "/files/*/sha256": "measured",
    },
}
# 7.2 表里点名为回显的，单列出来钉住（防止日后被父节点的声明带走）
ECHO_NAMED = {
    "table.build": ["/notices", "/title", "/name", "/table_sha256", "/sheets/*/name", "/sheets/*/totals/*/column", "/sheets/*/totals/*/fn"],
    "table.check": ["/table_sha256", "/checks/*/src", "/checks/*/hint", "/summary"],
    "table.export": ["/name", "/table_sha256"],
    "table.fill": ["/title", "/plan/package", "/sheets/*/id", "/sheets/*/name", "/witness", "/not_applied"],
}


def expected(tid, p):
    for k, v in EXPECT[tid].items():
        if p == k or p.startswith(k + "/"):
            return v
    return "echo"


def _walk_schema(s):
    yield s
    for sub in (s.get("properties") or {}).values():
        yield from _walk_schema(sub)
    if isinstance(s.get("items"), dict):
        yield from _walk_schema(s["items"])


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_declared_at_root_and_only_six(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    # 成型、导出写 echo 打底；核验工具根上写 measured，回显字段逐个覆盖（verdict 那一层不能写，见下）
    assert out.get(PROV) == ("measured" if tid == "table.check" else "echo")
    used = {n[PROV] for n in _walk_schema(out) if PROV in n}
    assert used <= SIX, used
    # 本包没有查表、人补
    assert not used & {"lookup", "human"}


def test_totals_value_derived_from_input_table():
    out = UNITS["table.build"]["signature"]["output_schema"]
    _, node = provenance_at(out, ("sheets", 0, "totals", 0, "value"))
    assert node[PROV] == "measured" and node["x-mengos-derived-from"] == "/table"
    # 入参 table 下面确有标了 x-mengos-data 的行（证件账查得到）
    inp = UNITS["table.build"]["signature"]["input_schema"]["properties"]["table"]
    assert "x-mengos-data" in json.dumps(inp)
    # 只有合计写 derived-from
    n = sum(1 for x in _walk_schema(out) if "x-mengos-derived-from" in x)
    assert n == 1


@pytest.mark.parametrize("tid", sorted(UNITS))
def test_named_echo(tid):
    out = UNITS[tid]["signature"]["output_schema"]
    for ptr in ECHO_NAMED[tid]:
        path = tuple(0 if p == "*" else p for p in ptr.strip("/").split("/"))
        assert provenance_at(out, path)[0] == "echo", ptr


BOOK = {"title": "分部汇总", "sheets": [
    {"id": "a", "name": "甲", "columns": [{"key": "n", "title": "名"}, {"key": "q", "title": "数量", "type": "integer"},
                                         {"key": "p", "title": "单价", "type": "number"}],
     "rows": [["x", 2, 1.5], ["y", 3, None]], "totals": ["数量"]},
    {"id": "b", "name": "乙", "columns": ["名", "备注"], "rows": [["z", "TODO"]]}],
    "assumptions": ["单价按含税价"]}


def _runs(tmp_path):
    t = json.loads((ROOT / "samples" / "bom.json").read_text(encoding="utf-8"))
    cases = [
        ("table.build", {"table": t, "formats": ["xlsx", "csv"]}),
        ("table.build", {"table": BOOK}),
        ("table.check", {"table": t, "expect": "rows min=1\nnonempty *"}),
        ("table.check", {"table": BOOK, "expect": "nonempty * sheet=*\nrows min=5 sheet=乙"}),
        ("table.export", {"table": t, "formats": ["xlsx", "csv", "md", "json"]}),
        ("table.fill", json.loads((ROOT / "samples" / "fill" / "example.json").read_text(encoding="utf-8"))),
    ]
    for i, (tid, payload) in enumerate(cases):
        w = tmp_path / f"{i}"
        w.mkdir()
        r = table_tool.run({"tool": tid, "payload": payload, "workdir": str(w)})
        assert r["ok"], r
        yield tid, r["output"]


def test_every_leaf_of_real_receipts(tmp_path):
    seen = {tid: set() for tid in UNITS}
    for tid, out in _runs(tmp_path):
        schema = UNITS[tid]["signature"]["output_schema"]
        for path, _ in leaves(out):
            got, _ = provenance_at(schema, path)
            assert got == expected(tid, norm(path)), (tid, norm(path), got)
            seen[tid].add(got)
    # 真实回执里每件工具出现过的来源（每种来源至少一条用例）
    assert seen["table.build"] >= {"measured", "echo", "inferred", "missing"}, seen
    assert seen["table.check"] >= {"measured", "echo"}, seen
    assert seen["table.export"] == {"measured", "echo"}, seen
    assert seen["table.fill"] == {"measured", "echo", "missing"}, seen


def test_failed_check_where_and_failed_are_measured(tmp_path):
    outs = [o for tid, o in _runs(tmp_path) if tid == "table.check"]
    bad = outs[-1]
    assert bad["verdict"] == "fail" and bad["failed"]
    schema = UNITS["table.check"]["signature"]["output_schema"]
    assert provenance_at(schema, ("failed", 0))[0] == "measured"
    i = next(i for i, c in enumerate(bad["checks"]) if c["verdict"] == "fail")
    assert provenance_at(schema, ("checks", i, "verdict"))[0] == "measured"
    assert provenance_at(schema, ("checks", i, "src"))[0] == "echo"


def test_verify_predicate_node_has_no_provenance_keywords():
    """引擎认证 certify.ts 与发布门 MF-21 用 strict Ajv 编译 verify.predicate 指针处的子 schema，
    还没登记来源关键字；那一层（/verdict）不能写任何 x-mengos-provenance*、x-mengos-derived-from。"""
    u = UNITS["table.check"]
    ptr = u["verify"]["predicate"]["pointer"]
    node = u["signature"]["output_schema"]
    for step in ptr.strip("/").split("/"):
        node = node["properties"][step]
    assert not [k for k in node if k.startswith("x-mengos-")], node
    assert provenance_at(u["signature"]["output_schema"], ("verdict",))[0] == "measured"
