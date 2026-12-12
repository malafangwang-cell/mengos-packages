"""2.9.3 元件模式画三维：零件计划表示的件由 component_model 建出网页模型，渲染器固定件也画三维。
件名用中性的例子（底板）。"""
import json
import re
import struct
from pathlib import Path

import pytest

import component_model as CM

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
VIEW = PAGE[PAGE.index("/* ---------------- 元件模式"):PAGE.index("window.__mg.onRender = onRender")]

PLAN = ("plate: box 长 宽 厚 at=(-长/2,-宽/2,0)\n"
        "h1: hole d=孔径 at=(-长/2+18,0) from=top through\n"
        "h2: hole d=孔径 at=(长/2-18,0) from=top through\n")


def _decl(plan=PLAN, params=None, ranges=None):
    params = params if params is not None else {"长": 130, "宽": 110, "厚": 8, "孔径": 14}
    return {"format": "cadx-component/0.2", "identity": {"card_id": "例-底板", "name": "底板", "part_class": "例", "supplier": None, "version": "1"},
            "unit": "mm", "params": [{"name": k, "value": v, "unit": "mm"} for k, v in params.items()],
            "contract": {**({"params": ranges} if ranges else {}), "interfaces": [],
                         "representations": [{"kind": "零件计划", "plan": plan}]}}


def _glb_json(b: bytes) -> dict:
    assert b[:4] == b"glTF"
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n])


def test_plan_text_puts_card_values_first_as_let():
    t = CM.plan_text(_decl())
    head = t.splitlines()[:4]
    assert head == ["let 厚 = 8", "let 孔径 = 14", "let 宽 = 110", "let 长 = 130"]
    assert t.endswith(PLAN)


def test_contract_ranges_fill_missing_values_with_initial():
    d = _decl(params={"宽": 110, "厚": 8, "孔径": 14}, ranges={"长": {"variable": True, "min": 100, "max": 300}})
    assert "let 长 = 100" in CM.plan_text(d)
    d = _decl(params={"宽": 110, "厚": 8, "孔径": 14}, ranges={"长": {"variable": True, "series": [150, 200]}})
    assert "let 长 = 150" in CM.plan_text(d)


def test_names_that_are_not_plain_words_are_not_spliced_into_the_plan():
    d = _decl(params={"长": 130, "宽": 110, "厚": 8, "孔径": 14, "x\nplate2: box 1 1 1": 5})
    assert "plate2" not in CM.plan_text(d)


def test_section_only_parts_have_no_model():
    d = _decl()
    d["contract"]["representations"] = [{"kind": "截面", "profile": "body: prism (0,0) (1,0) (1,1) h=长", "extrude": "长"}]
    assert CM.plan_text(d) is None and CM.model_glb(d) is None


def test_model_is_built_in_part_coordinates_and_is_deterministic():
    glb, info = CM.model_glb(_decl())
    again, _ = CM.model_glb(_decl())
    assert glb == again
    assert info["bbox"]["min"] == [-65.0, -55.0, 0.0] and info["bbox"]["max"] == [65.0, 55.0, 8.0]
    g = _glb_json(glb)
    root = g["nodes"][0]
    assert root["extras"] == {"units": "mm", "up": "z"}       # 渲染器据此把根节点的缩放与转轴去掉


def test_bad_plan_reports_reason_and_gives_no_model():
    with pytest.raises(CM.ComponentModelError):
        CM.model_glb(_decl(plan="plate: box 长 宽\n"))


def test_cli_writes_model_and_summary(tmp_path):
    src = tmp_path / "d.json"
    src.write_text(json.dumps(_decl(), ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "m.glb"
    assert CM.main(["--in", str(src), "--out", str(out)]) == 0
    assert out.read_bytes()[:4] == b"glTF"


# ---------------------------------------------------------------- 渲染器
def test_renderer_draws_3d_for_fixed_parts_and_takes_a_model_file():
    assert "const show3d = !!sec || !!comp.model;" in VIEW
    assert 'f.role === "model.view"' in VIEW and "/\\.glb$/i" in VIEW
    # “没有可变尺寸”那句按有没有可变量出，不再因为不画三维才出
    assert '${!vars.length && W("fixed_part")' in VIEW


def test_renderer_undoes_the_model_root_transform():
    body = VIEW[VIEW.index("async function compLoadModel"):VIEW.index("function compDraw")]
    assert "o.scale.set(1, 1, 1)" in body and "o.quaternion.identity()" in body
    assert "fetch(" not in VIEW and "XMLHttpRequest" not in VIEW


def test_renderer_component_mode_still_has_no_own_words():
    code = re.sub(r"/\*.*?\*/", "", VIEW, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r'W\("[^"]*"', "W(", code)
    assert not re.findall(r"[一-鿿]", code.replace("、", ""))
