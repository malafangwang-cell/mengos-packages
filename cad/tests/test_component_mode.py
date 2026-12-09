"""渲染器元件模式（2.9.0 起）：页内把截面文字拉伸出来，外框与体积要和 cad.build 按同一段文字建出来的一致。
几何那一段（component-geom:begin … end）是纯函数，用 node 单独跑；没有 node 时跳过。件名用中性的例子。"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
GEOM = PAGE[PAGE.index("/* component-geom:begin"):PAGE.index("/* component-geom:end */")]
VIEW = PAGE[PAGE.index("/* ---------------- 元件模式"):PAGE.index("window.__mg.compNow")]
NODE = shutil.which("node")


def _js(expr: str, decl: dict, values: dict):
    code = GEOM + f"\nconst decl = {json.dumps(decl, ensure_ascii=False)}, values = {json.dumps(values, ensure_ascii=False)};\nconsole.log(JSON.stringify({expr}));"
    p = subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def _decl(params, ranges, profile, interfaces=()):
    return {"format": "cadx-component/0.2", "identity": {"card_id": "例", "name": "例", "part_class": "例", "supplier": None, "version": "1"},
            "unit": "mm", "params": [{"name": k, "value": v, "unit": "mm", "origin": "图上"} for k, v in params.items()],
            "contract": {"params": ranges, "interfaces": list(interfaces), "representations": [{"kind": "截面", "profile": profile, "extrude": "长度"}]}}


TUBE = _decl({"边长": 40, "壁厚": 2}, {"长度": {"variable": True, "min": 200, "max": 1200, "step": 50}},
             "outer: prism (-边长/2,-边长/2) (边长/2,-边长/2) (边长/2,边长/2) (-边长/2,边长/2) h=长度\n"
             "inner: cut prism (-边长/2+壁厚,-边长/2+壁厚) (边长/2-壁厚,-边长/2+壁厚) (边长/2-壁厚,边长/2-壁厚) (-边长/2+壁厚,边长/2-壁厚) h=长度+2 off=-1\n",
             [{"name": "孔列", "kind": "孔距", "at": {"origin": [0, "边长/2", 0], "dir": [0, 0, 1]}, "along": "长度", "pitch": 100, "first": 50},
              {"name": "顶面", "kind": "面", "at": {"origin": [0, 0, "长度"], "dir": [0, 0, 1]}}])
CHANNEL = _decl({"高": 60, "腿": 30, "厚": 3}, {"长度": {"variable": True, "series": [300, 600, 900]}},
                "body: prism (0,0) (腿,0) (腿,厚) (厚,厚) (厚,高-厚) (腿,高-厚) (腿,高) (0,高) h=长度\n")
PLATE = _decl({"厚": 5}, {"宽": {"variable": True, "min": 50, "max": 150, "step": 10}, "长度": {"variable": True, "min": 100, "max": 300}},
              "body: prism (0,0) (宽,0) (宽,厚) (0,厚) h=长度\n")


def _plan(decl, values):
    vals = {**{p["name"]: p["value"] for p in decl["params"]}, **values}
    text = decl["contract"]["representations"][0]["profile"]
    for k in sorted(vals, key=len, reverse=True):
        text = text.replace(k, repr(float(vals[k])))
    ev = lambda e: repr(float(eval(e, {"__builtins__": {}}, {})))
    text = re.sub(r"\(([^()]*),([^()]*)\)", lambda m: f"({ev(m.group(1))},{ev(m.group(2))})", text)
    text = re.sub(r"(\b(?:h|off)=)(\S+)", lambda m: m.group(1) + ev(m.group(2)), text)
    return "material Q235\n" + text


@pytest.mark.skipif(not NODE, reason="没有 node")
@pytest.mark.parametrize("decl,values", [(TUBE, {"长度": 200}), (TUBE, {"长度": 1150}), (CHANNEL, {"长度": 300}), (CHANNEL, {"长度": 900}),
                                         (PLATE, {"宽": 50, "长度": 100}), (PLATE, {"宽": 150, "长度": 287.5})])
def test_page_solid_matches_cad_build(decl, values):
    import cad_tool
    got = _js("compGeom.solid(decl, values)", decl, values)
    m = cad_tool.cad_build({"name": "c", "plan": _plan(decl, values), "formats": []}, tempfile.mkdtemp())["measure"]
    assert got["bbox"]["size"] == pytest.approx(m["bbox"]["size"], rel=1e-6, abs=1e-6)
    assert got["volume"] == pytest.approx(m["volume_mm3"], rel=1e-6)


@pytest.mark.skipif(not NODE, reason="没有 node")
def test_legal_values_initial_drivers_rows():
    assert _js("compGeom.legal(decl.contract.params['长度'])", TUBE, {})[:3] == [200, 250, 300]
    assert _js("compGeom.legal(decl.contract.params['长度'])", CHANNEL, {}) == [300, 600, 900]
    assert _js("compGeom.initial(decl)", PLATE, {}) == {"宽": 50, "长度": 100}           # 范围取最小值
    seen = json.loads(json.dumps(PLATE)); seen["params"].append({"name": "宽", "value": 80, "unit": "mm", "origin": "图上"})
    assert _js("compGeom.initial(decl)", seen, {}) == {"宽": 80, "长度": 100}            # 卡上有图上量得的值时用它
    assert _js("compGeom.drivers(decl, values)", PLATE, {"宽": 50, "长度": 100}) == {"宽": [0], "长度": [2]}
    rows = _js("compGeom.interfaces(decl, values)", TUBE, {"长度": 1000})
    assert rows[0]["n"] == 10 and rows[0]["points"][0] == [0, 20, 50] and rows[0]["points"][-1] == [0, 20, 950]
    assert rows[1]["origin"] == [0, 0, 1000] and rows[1]["points"] is None
    assert _js("compGeom.interfaces(decl, values)[0].n", TUBE, {"长度": 1050}) == 10        # 孔心离另一端不少于 first


def test_component_view_takes_all_words_from_host():
    """元件模式界面上的字全从宿主给的 words 取（负责人逐字批），页面不自带用字；缺键那处就不显示。"""
    code = re.sub(r"/\*.*?\*/", "", VIEW, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r'W\("[^"]*"', "W(", code)                  # 用字表的键名不是界面上的字
    assert not re.findall(r"[一-鿿]", code.replace("、", ""))
    for key in ("entry", "legend.variable", "legend.fixed", "current", "reset", "row_count", "origin", "range.step", "range.plain",
                "range.series", "range.unknown", "unit.mm", "fixed_part", "if_head", "if_origin", "origins.未声明", "origins.契约"):
        assert f'"{key}"' in VIEW or f"`origins.${{" in VIEW, key


def test_component_mode_is_entered_by_type_and_posts_values():
    assert 'msg.artifact?.type === "cad_component"' in PAGE
    assert 'type: "mengos.component_values"' in VIEW
    assert "fetch(" not in VIEW and "XMLHttpRequest" not in VIEW
