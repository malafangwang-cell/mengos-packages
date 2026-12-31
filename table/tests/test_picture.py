"""2.12.0：格里放图。图是引擎放进 workdir/input 的 PNG；页面拿到单独的图文件，Excel 插进格里，Markdown、CSV 写“图 N”。"""
import base64
import copy
import hashlib
import io
import json
import re
import struct
import zipfile
import zlib
from pathlib import Path

import jsonschema

import table_tool
from fill import fill
from filled import book_of


def run(tool, payload, workdir):
    return table_tool.run({"tool": tool, "payload": payload, "workdir": str(workdir)})


ROOT = Path(__file__).resolve().parent.parent


def png(w, h):
    def chunk(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    raw = b"".join(b"\0" + b"\xc8\x3c\x3c" * w for _ in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def staged(workdir, data, name="1.png"):
    (workdir / "input").mkdir(exist_ok=True)
    (workdir / "input" / name).write_bytes(data)
    return {"path": f"input/{name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "media_type": "image/png"}


def table(file, cell="p1"):
    return {"title": "问题", "pictures": [{"id": "p1", "file": file, "caption": "示意"}],
            "columns": [{"title": "问题"}, {"title": "图", "type": "picture"}], "rows": [["这一处认不出", cell], ["没有图", None]]}


def files(out, workdir):
    return {f["role"]: (workdir / f["path"]).read_bytes() for f in out["output"]["files"]}


def test_build_carries_the_picture(tmp_path):
    data = png(600, 400)
    out = run("table.build", {"table": table(staged(tmp_path, data))}, tmp_path)
    assert out["ok"], out
    got = files(out, tmp_path)
    assert got["table.picture"] == data
    view = json.loads(got["table.view"])
    assert view["sheets"][0]["rows"][0][1] == "图 1"
    assert view["pictures"] == [{"label": "图 1", "caption": "示意", "path": "问题.p1.png"}]
    assert "| 图 1 |" in got["table.text"].decode("utf-8")
    model = json.loads(got["table.model"])
    assert model["pictures"] == [{"id": "p1", "caption": "示意", "sha256": hashlib.sha256(data).hexdigest()}]
    with zipfile.ZipFile(io.BytesIO(got["table.excel"])) as z:
        assert z.read("xl/media/image1.png") == data
        assert "示意" in z.read("xl/sharedStrings.xml").decode("utf-8")      # 图注在格里看得见，不只在替代文字里


def test_grouped_sheet_gets_the_picture_too(tmp_path):
    t = table(staged(tmp_path, png(100, 80)))
    t["group"] = {"by": "问题"}
    out = run("table.build", {"table": t}, tmp_path)
    assert out["ok"], out
    with zipfile.ZipFile(io.BytesIO(files(out, tmp_path)["table.excel"])) as z:
        assert "xl/media/image1.png" in z.namelist()


def test_unknown_id_is_rejected(tmp_path):
    out = run("table.build", {"table": table(staged(tmp_path, png(10, 10)), cell="p9")}, tmp_path)
    assert not out["ok"] and "不是 pictures 里的图" in out["error"]["message"]


def test_file_must_be_staged_png_with_matching_hash(tmp_path):
    good = staged(tmp_path, png(10, 10))
    (tmp_path / "outside.png").write_bytes(png(10, 10))
    bad = [{**good, "sha256": "0" * 64}, {**good, "path": "outside.png"}, {**good, "path": "input/../outside.png"},
           staged(tmp_path, b"not a png at all, only text here", "2.png"), {"receipt": "r1"}]
    for f in bad:
        out = run("table.build", {"table": table(f)}, tmp_path)
        assert not out["ok"], f
        assert out["error"]["code"] == "BAD_INPUT", out


def test_table_without_pictures_is_unchanged(tmp_path):
    t = {"title": "问题", "columns": ["问题"], "rows": [["甲"]]}
    out = run("table.build", {"table": t}, tmp_path)
    got = files(out, tmp_path)
    assert "pictures" not in json.loads(got["table.model"]) and "pictures" not in json.loads(got["table.view"])


def test_fill_copies_the_reference_into_the_book():
    example = json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))
    plan = example["plan"]
    sources = {x["name"]: x["block"] for x in example["sources"]}
    given = {x["name"]: x["value"] for x in example["given"]}
    sha = "ab" * 32
    for r in sources["件表"]:
        r["picture"] = sha if r["name"] == "桌腿" else None
    listed = next(t for t in plan["tables"] if t["id"] == "list")
    listed["columns"].insert(-2, {"title": "图", "type": "picture", "fill": [{"picture": "件.picture", "caption": "{@name}"}]})
    out, _report = fill(plan, "desk", "1", sources, given)
    assert out["pictures"] == [{"id": "p1", "file": {"attachment": sha}, "caption": "桌腿"}]
    cells = [c for s in out["sheets"] if s["id"] == "list" for p in s["parts"] for r in p for c in r.values()]
    assert cells.count("p1") == 1
    assert book_of(out, sources)["pictures"] == out["pictures"]


def test_object_form_of_export_copes_without_the_file(tmp_path):
    for t in (table({"attachment": "ab" * 32}), table({"path": "input/gone.png", "sha256": "ab" * 32})):
        out = run("table.export", {"object": {"args": {"table": t}}, "format": "md"}, tmp_path)
        assert out["ok"], out
        got = files(out, tmp_path)
        assert "table.picture" not in got and "| 图 1 |" in got["table.text"].decode("utf-8")


def inlined(node, store):
    """照引擎 inlineObjectRefs：正好两键的 {object_ref, media_type} 换成 {media_type, base64}。"""
    if isinstance(node, dict):
        if set(node) == {"object_ref", "media_type"}:
            return {"media_type": node["media_type"], "base64": base64.b64encode(store[node["object_ref"]]).decode()}
        return {k: inlined(v, store) for k, v in node.items()}
    return [inlined(v, store) for v in node] if isinstance(node, list) else node


def test_export_from_the_delivery_record_keeps_the_picture(tmp_path):
    data = png(60, 40)
    (tmp_path / "b").mkdir()
    (tmp_path / "e").mkdir()
    t = table(staged(tmp_path / "b", data))
    built = run("table.build", {"table": t}, tmp_path / "b")
    assert built["output"]["pictures"] == [{"id": "p1", "data": {"object_ref": hashlib.sha256(data).hexdigest(), "media_type": "image/png"}}]
    store = {f["sha256"]: (tmp_path / "b" / f["path"]).read_bytes() for f in built["output"]["files"]}
    record = {"kind": "produce-record", "tool": "table.build", "args": {"table": t}, "output": built["output"]}
    out = run("table.export", {"object": inlined(record, store), "format": "xlsx"}, tmp_path / "e")
    assert out["ok"], out
    with zipfile.ZipFile(io.BytesIO(files(out, tmp_path / "e")["table.excel"])) as z:
        assert z.read("xl/media/image1.png") == data



def test_output_passes_the_registered_schema(tmp_path):
    reg = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
    schema = next(u for u in reg["units"] if u["tool_id"] == "table.build")["signature"]["output_schema"]
    out = run("table.build", {"table": table(staged(tmp_path, png(20, 20)))}, tmp_path)
    jsonschema.validate(out["output"], schema)


def test_fill_takes_pictures_from_a_given_list_and_says_why_when_there_is_none():
    example = json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))
    plan = example["plan"]
    sources = {x["name"]: x["block"] for x in example["sources"]}
    given = {x["name"]: x["value"] for x in example["given"]}
    sha = "cd" * 32
    plan["given"]["配图"] = {"about": "出过图的件，一件一条", "from": ["B6"], "each": {"name": "件名，照件表", "picture": "那张图的内容号"}}
    given["配图"] = [{"name": "桌腿", "picture": sha}, {"name": "没有这一种", "picture": "ef" * 32}]
    listed = next(t for t in plan["tables"] if t["id"] == "list")
    listed["links"]["图"] = {"in": "入参.配图", "called": ["name"], "by": [{"same": "{@name}"}]}
    listed["columns"].insert(-2, {"title": "图", "type": "picture", "fill": [{"picture": "图.picture", "caption": "图上这样画的地方"}, {"blank": "这一种没有出图"}]})
    out, _report = fill(plan, "desk", "1", sources, given)
    assert out["pictures"] == [{"id": "p1", "file": {"attachment": sha}, "caption": "图上这样画的地方"}]
    rows = {r["名称"]: r for s in out["sheets"] if s["id"] == "list" for p in s["parts"] for r in p}
    assert rows["桌腿"]["图"] == "p1" and rows["横档"].get("图") is None, rows["横档"]
    assert any("这一种没有出图" in str(v) for v in rows["横档"].values())
    assert {"source": "入参.配图", "items": ["/1"]} in out["unused"]                  # 件名对不上的那一条：退回不了整本，但说得出来


def test_picture_layout_is_one_rule_for_any_size(tmp_path):
    """不超过 480×300、按原比例缩、不放大；离左边和上边一样远；没有图的行不设行高。"""
    for n, (w, h, want) in enumerate([(1600, 160, (480, 48)), (220, 900, (73, 300)), (30, 20, (30, 20))]):
        d = tmp_path / str(n)
        d.mkdir()
        out = run("table.build", {"table": table(staged(d, png(w, h)))}, d)
        with zipfile.ZipFile(io.BytesIO(files(out, d)["table.excel"])) as z:
            drawing = z.read("xl/drawings/drawing1.xml").decode()
            sheet = z.read("xl/worksheets/sheet1.xml").decode()
        cx, cy = (int(x) / 9525 for x in re.search(r'<a:ext cx="(\d+)" cy="(\d+)"', drawing).groups())
        assert abs(cx - want[0]) <= 1 and abs(cy - want[1]) <= 1, (w, h, cx, cy)
        left, top = re.search(r"<xdr:from><xdr:col>1</xdr:col><xdr:colOff>(\d+)</xdr:colOff><xdr:row>\d+</xdr:row><xdr:rowOff>(\d+)</xdr:rowOff>", drawing).groups()
        assert int(left) == int(top) == 8 * 9525
        assert re.search(r'<row r="2"[^>]*customHeight="1"', sheet) and not re.search(r'<row r="3"[^>]*customHeight', sheet)


def test_picture_reaches_its_row_in_a_table_that_collects_issues():
    """收问题的表要并行：组里来的行照样要按行名配上图，名字不同的行不并。"""
    example = json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))
    plan = example["plan"]
    sources = {x["name"]: x["block"] for x in example["sources"]}
    given = {x["name"]: x["value"] for x in example["given"]}
    sha = "cd" * 32
    plan["given"]["配图"] = {"about": "出过图的件，一件一条", "from": ["B6"], "each": {"name": "件名，照件表", "picture": "那张图的内容号"}}
    given["配图"] = [{"name": "桌腿", "picture": sha}]
    issues = next(t for t in plan["tables"] if t["id"] == "issues")
    issues["rows"].append({"each": "件", "rows": [{"name": "{件.name}", "say": "这一种请看图", "where": "下料单", "source": "B5", "from": ["B5"]}]})
    issues["links"] = {"图": {"in": "入参.配图", "called": ["name"], "by": [{"same": "{@name}"}]}}
    issues["columns"].insert(1, {"title": "图", "type": "picture", "fill": [{"picture": "图.picture", "caption": "图上这样画的地方"}]})
    out, _report = fill(plan, "desk", "1", sources, given)
    assert out["pictures"] == [{"id": "p1", "file": {"attachment": sha}, "caption": "图上这样画的地方"}]
    rows = [r for s in out["sheets"] if s["id"] == "issues" for p in s["parts"] for r in p]
    looked = [r for r in rows if r["问题"] == "这一种请看图"]
    assert len(looked) > 1 and [r.get("图") for r in looked].count("p1") == 1
    assert [r.get("图") for r in rows].count("p1") == 1


def test_long_text_wraps_only_on_a_sheet_that_shows_a_picture(tmp_path):
    """带图的表：长句换行，行高照字和图里高的那个给；不带图的表不换行、不设行高。"""
    long = "这一句很长，" * 40
    for pictured in (True, False):
        d = tmp_path / str(pictured)
        d.mkdir()
        t = table(staged(d, png(1024, 460))) if pictured else {"title": "问题", "columns": [{"title": "问题"}], "rows": [[""], [""]]}
        t["rows"][0][0] = t["rows"][1][0] = long
        out = run("table.build", {"table": t}, d)
        with zipfile.ZipFile(io.BytesIO(files(out, d)["table.excel"])) as z:
            xml = z.read("xl/worksheets/sheet1.xml").decode()
        tall = [float(x) for x in re.findall(r'<row r="[23]"[^>]*? ht="([0-9.]+)"', xml)]
        if pictured:
            assert len(tall) == 2 and tall[0] > 100 and tall[1] > 100, tall      # 第一行照图，第二行没有图、照字
        else:
            assert not tall
