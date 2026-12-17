"""2.10.0 来源声明（工具契约 v3 回执面；04-v3工具设计方案 第 4.2 节、第七节 7.3）。

- 按引擎的读法解析：指针沿 output_schema 往下走，取路上最后一个 x-mengos-provenance（父节点管整棵子树，子节点覆盖）。
- 期望值照 7.3 对齐表逐条写在这里（不从生成器取），生成器改错会在这里红。
- 每件工具实跑一次，回执里每个叶子都能解析出六种来源之一；对齐表点到的字段真的出现在回执里。
"""
import json
from pathlib import Path

import pytest

from cad_tool import run

ROOT = Path(__file__).resolve().parents[1]
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
SOURCES = {"measured", "lookup", "human", "inferred", "echo", "missing"}
P = "x-mengos-provenance"
BY = "x-mengos-provenance-by"


def provenance(schema, pointer, instance=None):
    """引擎的读法：没写来源的按回显；写在父节点上管整棵子树，子节点可以覆盖。
    节点带 x-mengos-provenance-by 时按回执里这一层对象的 field 值查 map（给了 instance 才查得到，没给按 by 记下）。"""
    node, src, inst = schema, schema.get(P, "echo"), instance
    for seg in [s for s in pointer.split("/") if s]:
        if node is None:
            break
        if seg.isdigit() and "items" in node:
            node = node["items"]
        else:
            node = (node.get("properties") or {}).get(seg)
        if isinstance(inst, list) and seg.isdigit():
            inst = inst[int(seg)] if int(seg) < len(inst) else None
        elif isinstance(inst, dict):
            inst = inst.get(seg)
        else:
            inst = None
        if node is None:
            break
        if P in node:
            src = node[P]
        elif BY in node:
            by = node[BY]
            src = by["map"].get(inst.get(by["field"])) if isinstance(inst, dict) else ("by", by["field"])
    return src


EXPECTED = {
    "cad.build": {
        "/name": "echo", "/plan_sha256": "echo", "/warnings/0/message": "echo", "/lines/0/kind": "echo",
        "/measure/bbox/size/0": "measured", "/measure/volume_mm3": "measured", "/measure/area_mm2": "measured",
        "/measure/center_of_mass/2": "measured", "/measure/solids": "measured", "/measure/faces": "measured",
        "/measure/edges": "measured", "/measure/valid": "measured", "/measure/holes/0/d": "measured",
        "/measure/holes/0/through": "measured", "/measure/watertight": "measured", "/measure/triangles": "measured",
        "/measure/material": "echo", "/measure/density_g_cm3": "lookup", "/measure/mass_g": "lookup",
        "/features/0/faces": ("by", "attribution"), "/features/0/face_digest/0/1": ("by", "attribution"),
        "/features/0/uncertain_faces": "measured", "/features/0/attribution": "echo", "/features/0/refs/0": "echo",
        "/features/0/scope": "echo", "/features/0/group/kind": "echo",
        "/features/0/id": "echo", "/features/0/src": "echo", "/features/0/line": "echo",
        "/files/0/bytes": "measured", "/files/0/path": "echo",
        "/part/material": "echo", "/part/density": "lookup", "/part/mass": "lookup",
    },
    "cad.check": {
        "/verdict": "measured", "/checks/0/verdict": "measured", "/checks/0/actual": "measured",
        "/checks/0/actual/0": "measured",
        "/checks/0/src": "echo", "/checks/0/expected": "echo", "/checks/0/tol": "echo",
        "/checks/0/reason": "echo", "/plan_sha256": "echo", "/covered": "echo",
    },
    "cad.export": {
        "/files/0/bytes": "measured", "/files/0/sha256": "measured",
        "/files/0/path": "echo", "/name": "echo", "/plan_sha256": "echo",
    },
    "cad.compare": {
        "/changed/0": "measured", "/followed/0": "measured", "/trimmed/0": "measured", "/added/0": "measured",
        "/removed/0": "measured", "/part_changed/0": "measured",
        "/param_diffs/0/before": "echo", "/param_diffs/0/after": "echo", "/param_diffs/0/name": "echo",
    },
    "cad.assemble": {
        "/measure/bbox/size/0": "measured", "/measure/volume_mm3": "measured", "/measure/center_of_mass/0": "measured",
        "/measure/parts": "measured", "/measure/instances": "measured", "/measure/pieces": "measured",
        "/measure/mass_g": "lookup",
        "/bom/0/qty": "measured", "/bom/0/unit_mass_g": "lookup", "/bom/0/total_mass_g": "lookup",
        "/bom/0/material": "echo", "/bom/0/part": "echo",
        "/interference/count": "measured", "/interference/hits/0/volume_mm3": "measured",
        "/constraint_counts/unsatisfied": "measured",
        "/checks/total": "measured", "/checks/failed": "measured",
        "/parts/0/volume_mm3": "measured", "/parts/0/size/1": "measured", "/parts/0/mass_g": "lookup",
        "/parts/0/material": "echo", "/parts/0/plan_sha256": "echo",
        "/name": "echo", "/plan_sha256": "echo", "/warnings/0": "echo", "/instances/0/row": "echo",
    },
}


@pytest.mark.parametrize("tool", sorted(EXPECTED))
def test_alignment_table(tool):
    sch = UNITS[tool]["signature"]["output_schema"]
    assert sch[P] == ("measured" if tool == "cad.check" else "echo")
    for ptr, want in EXPECTED[tool].items():
        assert provenance(sch, ptr) == want, (tool, ptr)


def test_only_known_sources_and_derived_from():
    seen = []

    def walk(node, path):
        if isinstance(node, dict):
            if P in node:
                assert node[P] in SOURCES, (path, node[P])
            if BY in node:
                assert set(node[BY]["map"].values()) <= SOURCES, path
            if "x-mengos-derived-from" in node:
                seen.append((path, node["x-mengos-derived-from"], node.get(P)))
            for k, v in node.items():
                walk(v, f"{path}/{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}/{i}")

    for u in REG["units"]:
        walk(u["signature"]["output_schema"], u["tool_id"])
    # 只有装配的检查摘要带入参的数：派生自入参 checks（x-mengos-data）
    assert seen == [("cad.assemble/properties/checks", "/checks", "measured")]
    asm_in = UNITS["cad.assemble"]["signature"]["input_schema"]["properties"]
    assert asm_in["checks"].get("x-mengos-data") is True


def test_verify_pointer_has_no_provenance_keywords():
    """认证与发布门用 strict Ajv 编译 verify.predicate 指着的子 schema，那里不能有来源关键字（继承根上的量出）。"""
    for u in REG["units"]:
        if "verify" not in u:
            continue
        sub = provenance_node = u["signature"]["output_schema"]
        for seg in [s for s in u["verify"]["predicate"]["pointer"].split("/") if s]:
            sub = sub["properties"][seg]
        assert not any(k.startswith("x-mengos-") for k in _keys(sub)), u["tool_id"]
        assert provenance(provenance_node, u["verify"]["predicate"]["pointer"]) == "measured"


def _keys(v):
    if isinstance(v, dict):
        for k, x in v.items():
            yield k
            yield from _keys(x)
    elif isinstance(v, list):
        for x in v:
            yield from _keys(x)


def test_every_tool_declares():
    """写了一处声明就整件按声明判，不再退回 receipt-map；五件都要写。"""
    for u in REG["units"]:
        assert P in json.dumps(u["signature"]["output_schema"])


def _leaves(v, path=""):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _leaves(x, f"{path}/{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _leaves(x, f"{path}/{i}")
    else:
        yield path


def _run(tool, payload, tmp_path):
    res = run({"tool": tool, "payload": payload, "workdir": str(tmp_path)})
    assert res["ok"], res
    return res["output"]


def test_real_receipts(tmp_path):
    """实跑：回执每个叶子都解析出一种来源；对齐表点名的量出、查表、推断字段在回执里真的有。"""
    plan = "material 6061-T6\nbase: box 80 50 20\nh1: hole d=20 at=center from=top through\nc1: chamfer c=0.5 edges=h1"
    outs = {}
    (tmp_path / "b").mkdir()
    outs["cad.build"] = _run("cad.build", {"plan": plan, "name": "plate", "formats": ["step"]}, tmp_path / "b")
    outs["cad.check"] = _run("cad.check", {"plan": plan, "expect": "bbox 80 50 20\nmass 200 g rtol=0.01"}, tmp_path)
    (tmp_path / "e").mkdir()
    outs["cad.export"] = _run("cad.export", {"plan": plan, "formats": ["stl"]}, tmp_path / "e")
    outs["cad.compare"] = _run("cad.compare", UNITS["cad.compare"]["input_example"], tmp_path)
    for tool, out in outs.items():
        sch = UNITS[tool]["signature"]["output_schema"]
        for ptr in _leaves(out):
            assert provenance(sch, ptr, out) in SOURCES, (tool, ptr)
    b = UNITS["cad.build"]["signature"]["output_schema"]
    out = outs["cad.build"]
    assert out["measure"]["holes"][0]["d"] == 20 and provenance(b, "/measure/holes/0/d") == "measured"
    assert out["measure"]["mass_g"] and provenance(b, "/measure/mass_g") == "lookup"
    assert out["features"][0]["uncertain_faces"] >= 0 and provenance(b, "/features/0/uncertain_faces") == "measured"
    assert out["measure"]["material"] == "6061-T6" and provenance(b, "/measure/material") == "echo"
    assert out["files"][0]["bytes"] > 0 and provenance(b, "/files/0/bytes") == "measured"
    assert out["features"][0]["id"] == "base" and out["features"][0]["attribution"] == "certain"
    assert provenance(b, "/features/0/faces", out) == "measured"      # 盒子：全是平面、圆柱面
    c = UNITS["cad.check"]["signature"]["output_schema"]
    assert outs["cad.check"]["verdict"] == "pass" and provenance(c, "/verdict") == "measured"


def test_uncertain_rows_are_inferred(tmp_path):
    """名下有拿不准的面（非平面、非圆柱面）的行：faces、face_digest 记推断；uncertain_faces 照旧量出。"""
    plan = "base: box 40 40 10\nball: sphere d=20 at=(20,20,10)"
    out = _run("cad.build", {"plan": plan, "formats": []}, tmp_path)
    b = UNITS["cad.build"]["signature"]["output_schema"]
    rows = {f["id"]: (i, f) for i, f in enumerate(out["features"])}
    i, ball = rows["ball"]
    assert ball["uncertain_faces"] > 0 and ball["attribution"] == "uncertain"
    assert provenance(b, f"/features/{i}/faces", out) == "inferred"
    assert provenance(b, f"/features/{i}/face_digest/0/1", out) == "inferred"
    assert provenance(b, f"/features/{i}/uncertain_faces", out) == "measured"
    assert provenance(b, f"/features/{i}/src", out) == "echo"
    j, base = rows["base"]          # 同一份回执里认准的行：faces 量出；uncertain_faces 两种行都量出
    assert base["attribution"] == "certain"
    assert provenance(b, f"/features/{j}/faces", out) == "measured"
    assert provenance(b, f"/features/{j}/uncertain_faces", out) == "measured"
    for f in out["features"]:
        assert f["attribution"] == ("uncertain" if f["uncertain_faces"] else "certain")


def test_real_assembly_receipt(tmp_path):
    """装配（入参带 checks，formats 为空不出文件）：检查摘要含入参的数，记量出、派生自 /checks。"""
    payload = dict(UNITS["cad.assemble"]["input_example"], formats=[],
                   checks={"total": 3, "passed": 2, "failed": 1, "failures": [{"rule": "R1", "text": "示例"}]})
    out = _run("cad.assemble", payload, tmp_path)
    sch = UNITS["cad.assemble"]["signature"]["output_schema"]
    for ptr in _leaves(out):
        assert provenance(sch, ptr, out) in SOURCES, ptr
    assert out["checks"]["total"] > 3 and provenance(sch, "/checks/total") == "measured"
    assert out["bom"][1]["qty"] == 6 and provenance(sch, "/bom/1/qty") == "measured"
    assert out["measure"]["mass_g"] and provenance(sch, "/measure/mass_g") == "lookup"
    assert provenance(sch, "/interference/count") == "measured"
