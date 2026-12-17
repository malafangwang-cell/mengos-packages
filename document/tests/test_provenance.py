"""2.6.0：回执来源声明与核验接入声明（工具契约 v3，04-v3工具设计方案 4.2 节、第七节 7.1 表；17 TL-21a）。

金样：三件工具各跑一份带要求、图表的文档，逐个指针按引擎的读法（mengosv2 engine/projection/evidence/provenance.ts
declarationAt：写在哪个节点上管整棵子树，子节点覆盖；数组走 items；整件写了声明，没写到的按回显）取来源，
与 7.1 表对照。document 的回执里有量出、回显、推断三种；查表、人补、缺项本包不产生。
"""
import copy
import json
from pathlib import Path

import jsonschema
import pytest

import doc_tool

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
M = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
OUT = {tid: u["signature"]["output_schema"] for tid, u in UNITS.items()}
KEY = "x-mengos-provenance"
SOURCES = {"measured", "lookup", "human", "inferred", "echo", "missing"}
# 引擎认证（certify.ts verifyAjv）与 MF-21（mf21Ajv）在 strict 模式下登记了的键；编译 /verdict 处子 schema 时只认这些
STRICT_KNOWN = {"x-mengos-ref", "x-mengos-unfilled", "x-mengos-unfilled-at-source", "x-mengos-view-class", "x-mengos-ref-only"}


def provenance_at(schema, output, pointer):
    """照引擎 declarationAt 的走法（本包不用 provenance-by、$ref，只照写在节点上的声明）。"""
    node, inst = schema, output
    found = node.get(KEY)
    for k in [t for t in pointer.split("/")[1:]]:
        k = k.replace("~1", "/").replace("~0", "~")
        array_node = isinstance(inst, list) or ((node.get("type") == "array" or isinstance(node.get("items"), dict))
                                                and not isinstance(node.get("properties"), dict))
        if array_node:
            nxt = node.get("items") if isinstance(node.get("items"), dict) else None
        else:
            props = node.get("properties")
            nxt = props[k] if isinstance(props, dict) and k in props else (
                node["additionalProperties"] if isinstance(node.get("additionalProperties"), dict) else None)
        inst = inst[int(k)] if isinstance(inst, list) else inst.get(k) if isinstance(inst, dict) else None
        if nxt is None:
            break
        node = nxt
        found = node.get(KEY, found)
    return found or "echo"


DOC = {
    "title": "老旧小区加装电梯可行性报告",
    "meta": {"date": "2026-12-17", "numbering": "chapter"},
    "requirements": [{"id": "r1", "text": "给出投资估算", "priority": "must"},
                     {"id": "r2", "text": "说明施工期间的通行安排", "priority": "should"}],
    "sections": [
        {"id": "bg", "heading": "项目背景", "body": "小区建于 1995 年，共 6 栋 7 层住宅，老年住户占比较高。"},
        {"id": "inv", "heading": "投资估算", "responds_to": ["r1"],
         "body": "单台电梯投资约 65 万元，构成见[[fig:f1]]。\n\n[[fig:f1]]\n\n分项见[[tab:t1]]。\n\n[[tab:t1]]"},
    ],
    "figures": [{"id": "f1", "caption": "投资构成", "source": {"chart": {
        "type": "pie", "categories": ["设备", "土建", "其他"], "series": [{"name": "投资", "values": [40, 18, 7]}], "unit": "万元"}}}],
    "tables": [{"id": "t1", "caption": "投资分项", "columns": ["项目", "金额（万元）"], "rows": [["设备", "40"], ["土建", "18"], ["其他", "7"]]}],
}


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    out = {}
    for tid, payload in [("doc.build", {"doc": DOC, "formats": ["docx"]}),
                         ("doc.check", {"doc": DOC, "expect": "has 投资估算\nlength total min=20\ncovered"}),
                         ("doc.export", {"doc": DOC, "formats": ["md", "json"]})]:
        r = doc_tool.run({"tool": tid, "payload": payload, "workdir": str(tmp_path_factory.mktemp(tid))})
        assert r["ok"], r
        jsonschema.validate(r["output"], OUT[tid])
        out[tid] = r["output"]
    return out


# 7.1 表逐项：(工具, 指针, 来源)
GOLDEN = [
    # doc.build：stats 全部、outline 下 words、trace 下 covered、文件字节与哈希量出；其余回显
    ("doc.build", "/stats/words", "measured"), ("doc.build", "/stats/chapters", "measured"),
    ("doc.build", "/stats/figures", "measured"), ("doc.build", "/stats/must_covered", "measured"),
    ("doc.build", "/outline/1/words", "measured"), ("doc.build", "/outline/1/words_total", "measured"),
    ("doc.build", "/trace/0/covered", "measured"),
    ("doc.build", "/files/0/bytes", "measured"), ("doc.build", "/files/0/sha256", "measured"),
    ("doc.build", "/title", "echo"), ("doc.build", "/name", "echo"), ("doc.build", "/doc_sha256", "echo"),
    ("doc.build", "/outline/1/heading", "echo"), ("doc.build", "/trace/0/sections/0", "echo"),
    ("doc.build", "/trace/0/req", "echo"), ("doc.build", "/blocks/0/hash", "echo"),
    ("doc.build", "/files/0/path", "echo"), ("doc.build", "/warnings", "echo"),
    # doc.check：verdict、covered、checks 下 verdict、actual、where 量出；src、expected、原因回显；assumptions 推断
    ("doc.check", "/verdict", "measured"), ("doc.check", "/covered", "measured"),
    ("doc.check", "/checks/0/verdict", "measured"), ("doc.check", "/checks/0/actual", "measured"),
    ("doc.check", "/checks/0/src", "echo"), ("doc.check", "/checks/0/kind", "echo"), ("doc.check", "/checks/0/line", "echo"),
    ("doc.check", "/doc_sha256", "echo"), ("doc.check", "/assumptions/0", "inferred"),
    # doc.export：文件字节与哈希量出；名字、来处哈希、提醒回显
    ("doc.export", "/files/0/bytes", "measured"), ("doc.export", "/files/1/sha256", "measured"),
    ("doc.export", "/files/0/format", "echo"), ("doc.export", "/name", "echo"),
    ("doc.export", "/doc_sha256", "echo"), ("doc.export", "/warnings", "echo"),
]


@pytest.mark.parametrize("tid,pointer,want", GOLDEN, ids=[f"{t}{p}" for t, p, _ in GOLDEN])
def test_golden_provenance(outputs, tid, pointer, want):
    out = outputs[tid]
    cur = out
    for k in pointer.split("/")[1:]:      # 指针在真实回执里取得到
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    assert provenance_at(OUT[tid], out, pointer) == want


def test_check_leaves_where_and_expected(outputs):
    """核对项里带 where（失败项）与 expected（期望清单项）的位置按 7.1 分流。"""
    out = outputs["doc.check"]
    with_expected = next(i for i, c in enumerate(out["checks"]) if "expected" in c)
    assert provenance_at(OUT["doc.check"], out, f"/checks/{with_expected}/expected") == "echo"
    bad = doc_tool.run({"tool": "doc.check", "payload": {"doc": {"title": "t", "sections": [{"heading": "a", "body": "TODO"}]}}})
    i = next(i for i, c in enumerate(bad["output"]["checks"]) if "where" in c)
    assert provenance_at(OUT["doc.check"], bad["output"], f"/checks/{i}/where/0") == "measured"
    assert provenance_at(OUT["doc.check"], bad["output"], f"/checks/{i}/reason") == "echo"


def _decls(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == KEY:
                yield path, v
            yield from _decls(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _decls(v, f"{path}/{i}")


def test_every_tool_declares_and_values_are_sources():
    for tid in UNITS:
        decls = list(_decls(OUT[tid]))
        assert decls, f"{tid} 没写来源声明（整件会退回引擎的旧契约兜底）"
        assert {v for _, v in decls} <= SOURCES
    assert not any(KEY in json.dumps(u["signature"]["input_schema"]) for u in UNITS.values()), "来源声明只写在 output_schema 上"


def test_verdict_subschema_has_only_strict_known_keys():
    """认证与 MF-21 在 strict 模式下编译 predicate 指针处的子 schema：那一层不能出现引擎没登记的 x- 键。"""
    sub = OUT["doc.check"]["properties"]["verdict"]

    def xkeys(n):
        if isinstance(n, dict):
            return {k for k in n if k.startswith("x-")} | {x for v in n.values() for x in xkeys(v)}
        return {x for v in n for x in xkeys(v)} if isinstance(n, list) else set()
    assert xkeys(sub) <= STRICT_KNOWN


# ── 核验接入声明（17 TL-21a），照 cad 2.7.1 的 tests/test_verify.py ──
V = UNITS["doc.check"]["verify"]


def test_verify_declared_on_check_only():
    assert [tid for tid, u in UNITS.items() if "verify" in u] == ["doc.check"]
    assert V == {"for": ["document"], "input": {"doc": {"$best": "/doc"}},
                 "predicate": {"pointer": "/verdict", "op": "equals", "value": "pass"}}


def test_verify_certifier_checks():
    assert set(V["for"]) <= {t["name"] for t in M["types"]}
    jsonschema.validate(V["predicate"]["value"], OUT["doc.check"]["properties"]["verdict"])
    inp = UNITS["doc.check"]["signature"]["input_schema"]
    assert set(V["input"]) <= set(inp["properties"]) and set(inp["required"]) <= set(V["input"])
    # $best 指向 doc.build 那次调用入参里的 /doc
    assert "doc" in UNITS["doc.build"]["signature"]["input_schema"]["properties"]


def test_verify_template_runs():
    ok = copy.deepcopy(V["input"]); ok["doc"] = DOC
    r = doc_tool.run({"tool": "doc.check", "payload": ok})
    assert r["ok"] and r["output"]["verdict"] == V["predicate"]["value"], r
    bad = copy.deepcopy(V["input"]); bad["doc"] = {**DOC, "sections": DOC["sections"][:1]}   # 必须项 r1 没有章节响应
    r = doc_tool.run({"tool": "doc.check", "payload": bad})
    assert r["ok"] and r["output"]["verdict"] == "fail", r
