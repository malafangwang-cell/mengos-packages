"""cad.assemble 2.9.0 新入参与产出（S2 第一节、r4 的 W1 改动；登记文字见 registration.json）：
复制件名 行名.2 可引用、图层与分组、场景件、给定明细表、方案参数与来历、检查摘要、视图表与尺寸链、来历记进方案参数文件。"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from assembly import run  # noqa: E402

POST = "body: box 60 40 1500"
BEAM = "body: box 1000 30 80"
COL = "body: box 300 300 1800"


def frame_payload(**kw):
    """两块侧板、两层隔板（各一行阵列）、一段场景墙。侧板 u1 在原点，u2 在 x=1060。"""
    p = {"name": "frame",
         "parts": [{"id": "侧板", "plan": POST}, {"id": "隔板", "plan": BEAM}, {"id": "墙体", "plan": COL, "scene": True}],
         "layout": ("u1: fix 侧板 layer=件-侧板 group=A\n"
                    "u2: put 侧板 at=(1060,0,0) layer=件-侧板 group=A\n"
                    "b1: put 隔板 at=(60,5,400) layer=件-隔板 group=A\n"
                    "pattern b1 linear n=2 dz=600\n"
                    "c: put 墙体 at=(3000,0,0) layer=场景 group=S\n"),
         "formats": []}
    p.update(kw)
    return p


def call(payload, workdir=None):
    env = {"tool": "cad.assemble", "payload": payload}
    if workdir:
        env["workdir"] = str(workdir)
    return run(env)


def err(payload):
    r = call(payload)
    assert not r["ok"], r
    return r["error"]["message"]


# ---------------------------------------------------------------- 复制件名
def test_copies_are_named_and_referable(tmp_path):
    p = frame_payload(layout=frame_payload()["layout"] + "b3: put 隔板 face=bottom to=b1.2.top face2=left to2=b1.2.left flush2 face3=front to3=b1.2.front flush3\n",
                      formats=["csv"])
    r = call(p, tmp_path)
    assert r["ok"], r
    rows = [i["row"] for i in r["output"]["instances"]]
    assert rows == ["u1", "u2", "b1", "b1.2", "c", "b3"]
    csv = (tmp_path / "frame.instances.csv").read_bytes().decode("utf-8-sig").split("\r\n")
    b3 = next(ln.split(",") for ln in csv if ln.startswith("b3,"))
    assert b3[7] == "60;5;1080"          # 外框最小：贴在第二层隔板顶面上，400 + 600 + 80


def test_copy_one_and_copy_of_copy_are_errors():
    m = err(frame_payload(layout=frame_payload()["layout"] + "x: put 隔板 face=bottom to=b1.1.top\n"))
    assert "b1.1 就是 b1 本身，原来那处就写 b1" in m
    m = err(frame_payload(layout=frame_payload()["layout"] + "pattern b1.2 linear n=2 dz=100\n"))
    assert "复制出来的 b1.2 不能再作阵列的来源；对原来那处 b1 阵列，n 写总件数" in m


# ---------------------------------------------------------------- 图层、分组
def test_bad_layer_and_group_names():
    m = err(frame_payload(layout="u1: fix 侧板 layer=a/b\n"))
    assert "第 1 行：图层名“a/b”只能用字母、数字、下划线、连字符或汉字，1 至 64 个字符" in m
    m = err(frame_payload(layout="u1: fix 侧板 group=\n"))
    assert "第 1 行：组名“”只能用字母、数字、下划线、连字符或汉字" in m


# ---------------------------------------------------------------- 场景件
def test_scene_part_not_in_bom_nor_pieces_but_counted_as_instance():
    r = call(frame_payload())
    o = r["output"]
    assert [b["part"] for b in o["bom"]] == ["侧板", "隔板"]
    assert o["measure"]["instances"] == 5 and o["measure"]["pieces"] == 4
    assert next(i for i in o["instances"] if i["row"] == "c")["item"] is None


# ---------------------------------------------------------------- 明细表
BOM = "零件|件名|数量\n侧板|侧板|2\n隔板|隔板|2\n螺钉M6|木螺钉|8\n"


def test_given_bom_is_written_as_is(tmp_path):
    r = call(frame_payload(bom=BOM, formats=["csv"]), tmp_path)
    assert r["ok"], r
    assert r["output"]["bom_table"] == {"rows": 3, "unmodeled_rows": 1}
    csv = (tmp_path / "frame.bom.csv").read_bytes().decode("utf-8-sig")
    assert csv == "零件,件名,数量\r\n侧板,侧板,2\r\n隔板,隔板,2\r\n螺钉M6,木螺钉,8\r\n"


@pytest.mark.parametrize("bom,frag", [
    ("数量\n侧板\n", "bom 第一行要是表头，至少两列，第一列是零件名、最后一列是数量"),
    ("零件|数量\n侧板|2|x\n隔板|2\n", "bom 第 2 行：列数与表头不同"),
    ("零件|数量\n侧板|两\n隔板|2\n", "bom 第 2 行：数量应当是正整数"),
    ("零件|数量\n侧板|1\n侧板|1\n隔板|2\n", "零件“侧板”在 bom 里有 2 行，应当恰好一行"),
    ("零件|数量\n侧板|3\n隔板|2\n", "零件“侧板”在 bom 里数量是 3，模型里摆了 2 处"),
    ("零件|数量\n侧板|2\n隔板|2\n墙体|1\n", "零件“墙体”是场景件，不进 bom，请删去这一行"),
])
def test_bom_errors(bom, frag):
    assert frag in err(frame_payload(bom=bom))


# ---------------------------------------------------------------- 参数、来历、检查
@pytest.mark.parametrize("kw,frag", [
    ({"params": [1]}, "params 应当是对象"),
    ({"params": {f"k{i}": i for i in range(101)}}, "params 超过 100 项"),
    ({"source": "x"}, "source 应当是文字的列表，至多 10 条"),
    ({"source": ["a"] * 11}, "source 应当是文字的列表，至多 10 条"),
    ({"checks": {"total": 3, "passed": 1, "failed": 1}}, "checks 应当有 total、passed、failed 三个整数，且 passed + failed = total"),
    ({"checks": {"total": 1, "passed": 0, "failed": 1, "failures": [{"rule": "F1"}]}}, "checks.failures 至多 20 条，每条有 rule 和 text 两项"),
])
def test_params_source_checks_errors(kw, frag):
    assert frag in err(frame_payload(**kw))


def test_checks_summary_adds_own_checks(tmp_path):
    checks = {"total": 30, "passed": 29, "failed": 1, "failures": [{"rule": "F7", "text": "F7 未过：隔板 b1，长 1000，应当 ≤ 900。"}]}
    r = call(frame_payload(checks=checks, bom=BOM, params={"层数": 2}, formats=["glb"]), tmp_path)
    assert r["ok"], r
    assert r["output"]["checks"] == {"total": 33, "passed": 32, "failed": 1}      # 干涉、实例对表、明细表对数
    s = json.loads((tmp_path / "frame.checks.summary.json").read_bytes())
    assert s == {"total": 33, "passed": 32, "failed": 1, "failures": [checks["failures"][0]]}
    assert json.loads((tmp_path / "frame.params.json").read_bytes()) == {"params": {"层数": 2}}
    roles = {f["role"]: f["tier"] for f in r["output"]["files"]}
    assert roles == {"model.view": "delivery", "model.view.work": "engineering", "assembly.params": "delivery",
                     "assembly.checks.summary": "delivery", "assembly.instances": "engineering"}


def test_delivery_glb_has_no_extras(tmp_path):
    r = call(frame_payload(formats=["glb"]), tmp_path)
    data = (tmp_path / "frame.glb").read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + n])
    # 2.9.1：交付档只留实例节点上的 layer、scene（渲染器按图层上固定样式），别的 extras 一律去掉
    assert all(set(o.get("extras", {})) <= {"layer", "scene"} for k in ("nodes", "meshes", "materials") for o in j.get(k, []))
    assert "extras" not in j and all("extras" not in o for o in j.get("scenes", []))
    work = (tmp_path / "frame.work.glb").read_bytes()
    assert b"extras" in work[20:20 + struct.unpack("<I", work[12:16])[0]]
    assert r["ok"]


# ---------------------------------------------------------------- 视图表、尺寸链
VIEWS = "A排主视图 front A\n侧视图 side A S\n平面图 top\n"
DIMS = ("A排主视图 x u1 u2 label=列距\n"
        "A排主视图 x u1.min u2.max label=总长\n"
        "A排主视图 z u1.min b1.max label=层高\n"
        "侧视图 y u1.min u1.max label=架深\n")


@pytest.mark.parametrize("kw,frag", [
    ({"views": "主视 left A\n"}, "views 第 1 行：视图写 front、top 或 side"),
    ({"views": "主视 front A\n主视 top\n"}, "views 第 2 行：标题“主视”已经用过"),
    ({"views": "主视 front Q\n"}, "views 第 1 行：组“Q”在摆位表里没有"),
    ({"views": VIEWS, "dims": "后视图 x u1 u2\n"}, "dims 第 1 条：视图写 front、top、side，或 views 里的一幅标题"),
    ({"views": VIEWS, "dims": "A排主视图 x u1 u2 label=\n"}, "dims 第 1 条：label= 后面要有文字，中间没有空格，至多 16 个字"),
    ({"views": VIEWS, "dims": "A排主视图 x u1 c\n"}, "dims 第 1 条：行“c”不在“A排主视图”这一幅所画的组里"),
])
def test_views_dims_errors(kw, frag):
    assert frag in err(frame_payload(**kw))


def test_layered_views_with_titles_and_dims(tmp_path):
    import ezdxf
    r = call(frame_payload(views=VIEWS, dims=DIMS, formats=["svg", "dxf"]), tmp_path)
    assert r["ok"], r
    doc = ezdxf.readfile(str(tmp_path / "frame.dxf"))
    msp = doc.modelspace()
    ins = list(msp.query("INSERT"))
    # A 排主视图 4 件（场景墙不在 A 组）、侧视图 5 件、平面图 5 件
    assert len(ins) == 14
    assert {i.dxf.layer for i in ins} == {"件-侧板", "件-隔板", "场景"}
    assert sorted(t.dxf.text for t in msp.query("TEXT") if t.dxf.layer == "视图标题") == ["A排主视图", "侧视图", "平面图"]
    dims = list(msp.query("DIMENSION"))
    by = {}
    for d in dims:
        by.setdefault(d.dxf.text, []).append(round(d.get_measurement(), 3))
    # b1 一行摆了两处（阵列），每处各算一个位置：层高链 0 → 480 → 1080，三个位置再标一道总长
    assert by == {"列距<>": [1060.0], "总长<>": [1120.0], "层高<>": [480.0, 600.0, 1080.0], "架深<>": [40.0]}
    svg = (tmp_path / "frame.svg").read_text(encoding="utf-8")
    for s in ("A排主视图", "侧视图", "平面图", "列距1060", "总长1120", "层高480", "层高600", "层高1080", "架深40", 'id="visible"'):
        assert s in svg, s


# ---------------------------------------------------------------- 来历与确定性
def _full(tmp):
    return frame_payload(views=VIEWS, dims=DIMS, bom=BOM, params={"层数": 2, "板厚": 18},
                         source=["计划 ab12", "规格库 lib1 v1 1f2e3d4c", "规则册 书-01 r2 9a8b7c6d"],
                         checks={"total": 30, "passed": 30, "failed": 0}, formats=["step", "glb", "csv", "svg", "dxf"])


def test_source_goes_into_params_file_in_its_own_column(tmp_path):
    """2.9.0（架构组 2026-12-08 20:52）：不打交付包；source 记进方案参数文件单独一栏，参数区只显示 params。"""
    r = call(_full(tmp_path), tmp_path)
    assert r["ok"], r
    pf = json.loads((tmp_path / "frame.params.json").read_bytes())
    assert pf == {"params": {"层数": 2, "板厚": 18}, "source": ["计划 ab12", "规格库 lib1 v1 1f2e3d4c", "规则册 书-01 r2 9a8b7c6d"]}
    o = r["output"]
    assert "source_id" not in o and not any(f["format"] == "cadx" for f in o["files"])
    assert b"cadx" not in (tmp_path / "frame.step").read_bytes() and b"CADX" not in (tmp_path / "frame.dxf").read_bytes()
    r = call(frame_payload(source=["计划 ab12"], formats=["glb"]), tmp_path)
    assert json.loads((tmp_path / "frame.params.json").read_bytes()) == {"params": {}, "source": ["计划 ab12"]}


def test_cadx_is_not_a_format(tmp_path):
    m = err(frame_payload(formats=["cadx"]))
    assert m == "不支持的格式 cadx（可用：step, glb, csv, svg, dxf）"


def test_files_bytes_equal_across_processes(tmp_path):
    outs = []
    for k in range(2):
        d = tmp_path / f"r{k}"
        d.mkdir()
        env = json.dumps({"tool": "cad.assemble", "payload": _full(d), "workdir": str(d)}, ensure_ascii=False)
        p = subprocess.run([sys.executable, os.path.join(HERE, "assembly.py")], input=env, capture_output=True, text=True, check=True)
        outs.append((p.stdout, {f: (d / f).read_bytes() for f in sorted(os.listdir(d))}))
    assert outs[0][0] == outs[1][0]
    assert outs[0][1].keys() == outs[1][1].keys()
    for f in outs[0][1]:
        assert outs[0][1][f] == outs[1][1][f], f
