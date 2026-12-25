"""2.11.9：行上的依据合条件的行，给那几格上色、数有几行、把一句话写在表格上方（banner）；编号换成“表名/行名”（rows_of）；记录里一层套一层的栏。
没有合条件的行的表和从前逐字节一样，由旧样本和这里的一对一比较看住。"""
import copy
import io
import json
import subprocess

import openpyxl
import pytest

import fill as M
from fill_plan import check
from model import BadInput, normalize
from outer_layer import cells
from render import to_markdown, to_view
from table_tool import run
from test_2116_blank_branch import OFFICE, needs_office
from test_fill import EXAMPLE, T
from xlsx_writer import to_xlsx

SAY, TOLD, FIX = "这张表有 {n} 行是照规范推的，没有保障。", "这张表有 {n} 行用了人答的话。", "下面几处图上没画，程序推了数。"
YELLOW, BLUE = {"fill": "浅黄"}, {"fill": "浅灰"}
MARKS = [{"if": {"件.basis.count": ["推断"]}, "columns": ["数量"], "say": SAY, "style": YELLOW, "from": ["B4"]},
         {"if": {"件.basis.count": ["人答"]}, "columns": ["数量"], "say": TOLD, "style": BLUE, "from": ["B4"]}]


def plan(p):
    """书桌的清单，下料单标出推的行，另加一张“图上要补的地方”。"""
    T(p, "list")["marks"] = copy.deepcopy(MARKS)
    next(t for t in p["tables"] if t["id"] == "box{k}")["marks"] = "take"
    p["sources"]["要补"] = {"as": "图上缺的", "tool": "drawq.x", "at": "/to_draw"}
    p["groups"]["补"] = {"in": "要补"}
    cell = lambda f: {"title": f[0], "fill": [f[1]], "from": ["B5"]}      # noqa: E731
    p["tables"].insert(-1, {"id": "todraw", "name": "图上要补的地方", "row_id": "g", "when": {"组.补": "有"}, "from": ["B5"], "caption": FIX,
                            "columns": [cell(("件", {"pick": "补.part"})), cell(("哪张视图上没画", {"pick": "补.view"})), cell(("怎么补", {"pick": "补.fix"})),
                                        cell(("带出的行", {"rows_of": {"ids": "补.rows", "by": "件.$id", "in": ["list"]}}))],
                            "rows": [{"each": "补", "rows": [{"name": "{补.part}/{k}", "from": ["B5"]}]}]})
    return p


def filled(basis=("推断", "看到"), todraw=(), boxes=None, change=None):
    e = copy.deepcopy(EXAMPLE)
    plan(e["plan"])
    if change:
        change(e["plan"])
    parts = next(x for x in e["sources"] if x["name"] == "件表")["block"]
    for y, b in zip(parts, basis):
        y["basis"] = {"name": "看到", "count": b}
    e["sources"].append({"name": "要补", "block": [dict(x) for x in todraw]})
    if boxes:
        next(x for x in e["given"] if x["name"] == "装箱")["value"] = boxes
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"], r
    return r["output"], e


def table_of(out, e):
    src = {x["name"]: x["block"] for x in e["sources"]}
    return {"title": out["title"], "notice": out["notice"], "sheets": [
        {**{k: s[k] for k in ("id", "name", "columns", "caption", "banner") if k in s}, "rows": src[s["source"]] if "source" in s else [y for p in s["parts"] for y in p]} for s in out["sheets"]]}


def sheet(out, i):
    return next(s for s in out["sheets"] if s["id"] == i)


def test_rows_are_counted_and_coloured_together():
    out, _ = filled(("推断", "推断"))
    s = sheet(out, "list")
    assert s["banner"] == SAY.format(n=2)
    assert [y.get("$style") for p in s["parts"] for y in p] == [{"cells": {"数量": YELLOW}}] * 2 + [None]
    assert {w["item"]: w["at"] for w in out["witness"] if w["item"].startswith("list/marks/")} == {"list/marks/1": ["/sheets/2/parts/0/0", "/sheets/2/parts/0/1"]}
    assert [n["item"] for n in out["not_applied"] if n["item"].startswith("list/marks/")] == ["list/marks/2"]


def test_two_kinds_two_sentences():
    out, _ = filled(("推断", "人答"))
    s = sheet(out, "list")
    assert s["banner"] == SAY.format(n=1) + "\n" + TOLD.format(n=1)
    assert [y.get("$style", {}).get("cells") for p in s["parts"] for y in p] == [{"数量": YELLOW}, {"数量": BLUE}, None]


def test_the_colour_says_which_record_it_comes_from():
    out, _ = filled()
    o = [x for x in out["origins"] if any(a.endswith("/$style") for a in x["at"])]
    assert o and all(any(f.startswith("/sources/2/block/0/") for f in x["from"]) and "/sources/2/block/0" not in x["from"] for x in o)      # 2.11.12：记到看了哪一栏


def test_a_blank_cell_is_neither_counted_nor_coloured():
    def no_number(p):
        next(e for e in T(p, "list")["rows"] if "each" in e)["rows"][0]["count"] = [{"if": {"件.name": ["桌腿"]}, "blank": "数不清"}, {"pick": "件.count"}]
    out, _ = filled(("推断", "推断"), change=no_number)
    s = sheet(out, "list")
    assert s["banner"] == SAY.format(n=1) and "$style" not in s["parts"][0][0]


def test_nothing_marked_is_byte_for_byte_the_old_table():
    out, e = filled(("看到", "看到"))
    old = copy.deepcopy(e)
    for t in old["plan"]["tables"]:
        t.pop("marks", None)
    r = run({"tool": "table.fill", "payload": old})["output"]
    assert out["sheets"] == r["sheets"] and out["origins"] == r["origins"]
    a, b = (normalize(table_of(x, e), True) for x in (out, r))
    assert to_xlsx(a) == to_xlsx(b) and to_markdown(a) == to_markdown(b) and to_view(a) == to_view(b)
    assert "todraw" not in [s["id"] for s in out["sheets"]]                       # 没有要补的，这张表不出


def test_a_table_that_takes_rows_takes_the_marks_too():
    out, _ = filled(("推断", "看到"), boxes=[{"箱": "甲", "装": ["桌腿", "横档"]}, {"箱": "乙", "装": ["脚垫"]}])
    assert sheet(out, "box1")["banner"] == SAY.format(n=1) and "banner" not in sheet(out, "box2")
    assert [y.get("$style") for p in sheet(out, "box1")["parts"] for y in p] == [{"cells": {"数量": YELLOW}}, None]


BACK = {"part": "横档", "kind": "推了", "view": "侧视图", "fix": "画在侧视图上", "rows": ["p1", "p2"]}
LEG = {"part": "桌腿", "kind": "推了", "view": "俯视图", "fix": "补图名", "rows": ["p1"]}
NOT = {"part": "抽屉", "kind": "没算", "view": "主视图", "fix": "把图名写上", "rows": []}
HEAD1, HEAD2 = "下面几处图上没画，程序照规范推了数。", "下面几处图上没写清，程序没有算，数空着。"


def two_parts(p):
    """分两段：推了数的、没有算的；带出的行写上件名和图号，图号空着的只写件名。"""
    p["groups"].update({"推了的": {"in": "要补", "only": {"推了的.kind": ["推了"]}}, "没算的": {"in": "要补", "only": {"没算的.kind": ["没算"]}}})
    say = [{"say": "{件.name}"}, {"if": {"件.drawing_no": "有"}, "say": " {件.drawing_no}"}, {"say": "（{表}/{行}）"}]
    t = T(p, "todraw")
    t.pop("caption")
    for c, f in zip(t["columns"], ("@part", "@view", "@fix", "@out")):
        c["fill"] = f
    part = lambda g, out: {"each": g, "rows": [{"name": "{%s.part}/{k}" % g, "from": ["B5"], "out": out, **{x: [{"pick": f"{g}.{x}"}] for x in ("part", "view", "fix")}}]}      # noqa: E731
    t["rows"] = [{**part("推了的", [{"rows_of": {"ids": "推了的.rows", "by": "件.$id", "in": ["list"], "filled": "数量", "say": say}}]), "head": HEAD1},
                 {**part("没算的", [{"const": ""}]), "head": HEAD2}]


def listed(p):
    two_parts(p)
    T(p, "list")["marks"][0]["listed"] = {"ids": "推了的.rows", "by": "件.$id"}


def refused(basis, todraw, change=listed):
    with pytest.raises(AssertionError) as e:
        filled(basis, todraw=todraw, change=change)
    return str(e.value)


def test_what_to_draw_is_one_row_each_and_names_the_rows():
    out, _ = filled(("推断", "推断"), todraw=[BACK, LEG])
    s = sheet(out, "todraw")
    rows = [y for p in s["parts"] for y in p]
    assert s["caption"] == FIX and [y["带出的行"] for y in rows] == ["下料单/桌腿、下料单/横档", "下料单/桌腿"]
    assert [y["件"] for y in rows] == ["横档", "桌腿"]
    out, _ = filled(todraw=[{**BACK, "rows": ["p1", "没有这条"]}])            # 有一条找不到就不写半句，这一格空着
    assert "带出的行" not in sheet(out, "todraw")["parts"][0][0] and any("带出的行" in str(b) for b in out["blanks"])


def test_two_parts_each_under_its_own_sentence():
    out, e = filled(("推断", "推断"), todraw=[NOT, BACK, LEG], change=two_parts)
    s = sheet(out, "todraw")
    rows = [y for p in s["parts"] for y in p]
    assert [y["件"] for y in rows] == ["横档", "桌腿", "抽屉"]
    assert [y["带出的行"] for y in rows] == ["桌腿 SZ-01（下料单/桌腿）、横档（下料单/横档）", "桌腿 SZ-01（下料单/桌腿）", ""]
    assert s["extra"]["group"] == {"by": "heads", "heads": [{"row": rows[0]["$id"], "label": HEAD1}, {"row": rows[2]["$id"], "label": HEAD2}]}
    book = table_of(out, e)
    for x, y in zip(book["sheets"], out["sheets"]):
        x.update(y.get("extra", {}))
    t = normalize(book, True)
    ws = openpyxl.load_workbook(io.BytesIO(to_xlsx(t)))["图上要补的地方"]
    assert [ws.cell(i, 1).value for i in range(1, 7)] == ["件", HEAD1, "横档", "桌腿", HEAD2, "抽屉"]
    v = next(x for x in to_view(t)["sheets"] if x["name"] == "图上要补的地方")
    assert [x["k"] for x in v["layout"]] == ["g", "d", "d", "g", "d"] and v["layout"][0]["wide"] == 1
    assert normalize(t.to_json(), True).sha == t.sha                                    # 表模型读回来还是它
    assert f"| **{HEAD2}** |" in to_markdown(t)


@pytest.mark.parametrize("todraw, heads", [([BACK], [HEAD1]), ([NOT], [HEAD2])])
def test_a_part_with_nothing_is_not_there(todraw, heads):
    out, _ = filled(("推断", "推断"), todraw=todraw, change=two_parts)
    assert [h["label"] for h in sheet(out, "todraw")["extra"]["group"]["heads"]] == heads


def test_the_rows_marked_must_be_the_rows_listed():
    out, _ = filled(("推断", "推断"), todraw=[BACK, LEG, NOT], change=listed)
    assert sheet(out, "list")["banner"] == SAY.format(n=2)                              # 点了两处、带出的行有重复的，不重复算
    assert "标了、没有点名的行：横档" in refused(("推断", "推断"), [LEG])
    assert "点了名、没有标的行：横档" in refused(("推断", "看到"), [BACK])
    assert "点了名、表里没有的编号：p9" in refused(("推断", "看到"), [LEG, {**LEG, "rows": ["p9"]}])
    assert "没有点名的行：桌腿" in refused(("推断", "看到"), [])
    filled(("看到", "看到"), change=listed)                                              # 都没有，照出


def test_a_row_left_blank_is_on_neither_side():
    def blank(p):
        listed(p)
        next(e for e in T(p, "list")["rows"] if "each" in e)["rows"][0]["count"] = [{"if": {"件.name": ["桌腿"]}, "blank": "两边不一样"}, {"pick": "件.count"}]
    out, _ = filled(("推断", "推断"), todraw=[BACK], change=blank)
    assert sheet(out, "list")["banner"] == SAY.format(n=1)
    assert sheet(out, "todraw")["parts"][0][0]["带出的行"] == "横档（下料单/横档）"


@pytest.mark.parametrize("group", [
    {"by": "heads"}, {"by": "名", "heads": [{"row": "a", "label": "x"}]}, {"by": "heads", "heads": []}, {"by": "heads", "heads": [{"row": "没有", "label": "x"}]},
    {"by": "heads", "heads": [{"row": "a", "label": "x"}] * 2}, {"by": "heads", "heads": [{"row": "a", "label": ""}]},
])
def test_bad_heads_are_refused(group):
    with pytest.raises(BadInput):
        normalize({"title": "x", "columns": [{"title": "名"}], "rows": [{"$id": "a", "名": "1"}], "group": group}, True)


@pytest.mark.parametrize("change, said", [
    (lambda t: t["marks"][0].update(columns=["没有的列"]), "没有“没有的列”这一列"),
    (lambda t: t["marks"][0].update(style={"fill": "荧光粉紫"}), "style 写得不对"),
    (lambda t: t["marks"][0].pop("from"), "少写了 from"),
    (lambda t: (t["marks"][0].pop("say"), t["marks"][0].pop("style")), "say、style 至少写一样"),
    (lambda t: t["marks"][0].update({"if": {"没有的组.x": "有"}}), "不认识"),
    (lambda t: t.update(marks="take"), "take 只能写在"),
    (lambda t: t["marks"][0].update(listed={"ids": "没有.rows", "by": "件.$id"}), "listed 的 ids"),
    (lambda t: t["rows"][0].update(head="一段"), "head 不能和 order"),
])
def test_a_bad_mark_is_told(change, said):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    assert check(p) == []
    change(T(p, "list"))
    assert any(said in x for x in check(p)), check(p)


def test_a_sentence_too_long_is_refused():
    e = copy.deepcopy(EXAMPLE["plan"])
    plan(e)["tables"][2]["marks"][0]["say"] = "长" * 501
    src = {x["name"]: copy.deepcopy(x["block"]) for x in EXAMPLE["sources"]}
    src["件表"][0]["basis"] = {"count": "推断"}
    with pytest.raises(BadInput, match="上限"):
        M.fill(e, "desk", "1", {**src, "要补": []}, {x["name"]: x["value"] for x in EXAMPLE["given"]})


# ---------------------------------------------------------------- 几条各给半句，合成一句
HALF = [("推断", "inferred", "{n} 行是照规范推的"), ("猜的", "guessed", "{n} 行里有程序猜的"), ("人答", "answered", "{n} 行用了人答的话")]
WHOLE = {"say": "这张表有 {各句}，都不是图上读到的，没有保障。", "sep": "，"}


def one_sentence(p):
    t = T(p, "list")
    p["groups"].update({k: {"in": "要补", "only": {f"{k}.kind": [k]}} for _b, k, _s in HALF})
    t["marks"] = [{"if": {"件.basis.count": [b]}, "columns": ["数量"], "say": s, "style": YELLOW, "from": ["B4"],
                   "listed": {"ids": f"{k}.rows", "by": "件.$id", "split": "、"}} for b, k, s in HALF]
    t["banner"] = copy.deepcopy(WHOLE)
    T(p, "todraw")["columns"][3]["fill"][0]["rows_of"]["split"] = "、"


def spot(kind, rows):
    return {"part": "件", "kind": kind, "view": "侧视图", "fix": "补画", "rows": rows}


@pytest.mark.parametrize("basis, todraw, said", [
    (("推断", "推断"), [spot("inferred", "p1、p2")], "2 行是照规范推的"),
    (("猜的", "看到"), [spot("guessed", "p1")], "1 行里有程序猜的"),
    (("人答", "推断"), [spot("answered", "p1"), spot("inferred", "p2"), spot("blank", "")], "1 行是照规范推的，1 行用了人答的话"),
    (("看到", "看到"), [spot("blank", "")], None),
])
def test_halves_make_one_sentence(basis, todraw, said):
    out, _ = filled(basis, todraw=todraw, change=one_sentence)
    assert sheet(out, "list").get("banner") == (said and WHOLE["say"].replace("{各句}", said))
    rows = [y for p in sheet(out, "todraw")["parts"] for y in p]
    assert [y.get("带出的行") for y in rows] == ["、".join({"p1": "下料单/桌腿", "p2": "下料单/横档"}[i] for i in x["rows"].split("、")) if x["rows"] else None for x in todraw]


def test_a_table_that_takes_rows_makes_its_own_sentence():
    out, _ = filled(("推断", "人答"), todraw=[spot("inferred", "p1"), spot("answered", "p2")], change=one_sentence,
                    boxes=[{"箱": "甲", "装": ["桌腿"]}, {"箱": "乙", "装": ["横档", "脚垫"]}])
    one = lambda x: WHOLE["say"].replace("{各句}", x)      # noqa: E731
    assert [sheet(out, i)["banner"] for i in ("list", "box1", "box2")] == [one("1 行是照规范推的，1 行用了人答的话"), one("1 行是照规范推的"), one("1 行用了人答的话")]


@pytest.mark.parametrize("basis, todraw", [
    (("推断", "推断"), [spot("inferred", "p1"), spot("guessed", "p2")]), (("猜的", "看到"), []), (("人答", "看到"), [spot("answered", "p1、p2")]),
    (("人答", "看到"), [spot("answered", "p1、p9")]),
])
def test_each_kind_is_held_to_its_own_list(basis, todraw):
    assert "对不上，不出" in refused(basis, todraw, one_sentence)


def test_a_row_the_plan_leaves_out_is_not_a_mismatch():
    """点了名的记录在，那一行照清单的 unless 这一次不出：两边都不算，记进回执；记录根本没有的才不出。"""
    def left_out(p):
        one_sentence(p)
        next(e for e in T(p, "list")["rows"] if "each" in e)["rows"][0]["unless"] = {"件.name": ["横档"]}
        T(p, "todraw")["columns"][3]["fill"].append({"const": "照清单没有出"})
    out, _ = filled(("推断", "推断"), todraw=[spot("inferred", "p1、p2"), spot("inferred", "p2")], change=left_out)
    assert sheet(out, "list")["banner"] == WHOLE["say"].replace("{各句}", "1 行是照规范推的")
    assert [y["带出的行"] for p in sheet(out, "todraw")["parts"] for y in p] == ["下料单/桌腿", "照清单没有出"]      # 在的照写；一行都不在的走下一步
    todraw = [f"图上要补的地方/{x}" for x in ("件/1", "件/2")]
    assert sorted((x["at"], x["id"], x["row"], x["why"]) for x in out["rows_away"]) == sorted((w, "p2", "下料单/横档", "when") for w in ["list/marks/1", *todraw])
    assert "点了名、表里没有的编号：p9" in refused(("推断", "推断"), [spot("inferred", "p1、p2、p9")], left_out)
    def no_next(p):
        left_out(p)
        T(p, "todraw")["columns"][3]["fill"].pop()
    out, _ = filled(("推断", "推断"), todraw=[spot("inferred", "p1、p2"), spot("inferred", "p2")], change=no_next)
    assert [b["why"] for b in out["blanks"] if "图上要补的地方/件/2/带出的行" in b["cells"]] == ["这一处带出的行这次表上没有：下料单/横档"]      # 2.11.10
    assert "标了、没有点名的行：桌腿" in refused(("推断", "推断"), [spot("inferred", "p2")], left_out)
    assert "rows_away" not in filled(("推断", "推断"), todraw=[spot("inferred", "p1、p2")], change=one_sentence)[0]


def in_parts(p):
    one_sentence(p)
    T(p, "list")["banner"]["say"] = ["这张表有 {各句}，没有保障。", {"if": {"组.补": "有"}, "say": "图上要补的地方另列一张。"}, "\n浅黄是推的。"]


@pytest.mark.parametrize("basis, todraw, said", [
    (("推断", "看到"), [spot("inferred", "p1")], "这张表有 1 行是照规范推的，没有保障。图上要补的地方另列一张。\n浅黄是推的。"),
    (("约定", "看到"), [], "这张表有 1 行是照约定算的，没有保障。\n浅黄是推的。"),
    (("看到", "看到"), [spot("blank", "")], None),
])
def test_the_sentence_may_have_parts_with_conditions(basis, todraw, said):
    def change(p):
        in_parts(p)
        T(p, "list")["marks"].append({"if": {"件.basis.count": ["约定"]}, "columns": ["数量"], "say": "{n} 行是照约定算的", "from": ["B4"]})
    out, _ = filled(basis, todraw=todraw, change=change, boxes=[{"箱": "甲", "装": ["桌腿"]}])
    assert sheet(out, "list").get("banner") == sheet(out, "box1").get("banner") == said


def four(p):
    """第四个半句：来处那一列写着“推断：”、前三条都没有标的行；四条合起来正好是写“推断：”的行。"""
    one_sentence(p)
    t = T(p, "list")
    t["columns"].append({"title": "来处", "fill": [{"if": {"件.how": "有"}, "text": "{件.how}"}, {"const": "推断：照约定算"}], "from": ["B4"]})
    t["marks"].append({"starts": {"来处": "推断："}, "rest": True, "columns": ["数量"], "say": "{n} 行是照约定算的", "from": ["B4"]})
    t["banner"]["cover"] = {"starts": {"来处": "推断："}, "filled": "数量"}


def fill_four(basis, how, todraw):
    e = copy.deepcopy(EXAMPLE)
    four(plan(e["plan"]))
    for y, b, h in zip(next(x for x in e["sources"] if x["name"] == "件表")["block"], basis, how):
        y.update(basis={"count": b}, how=h)
    e["sources"].append({"name": "要补", "block": todraw})
    return run({"tool": "table.fill", "payload": e})


def test_the_rest_are_counted_and_all_kinds_together_cover_the_column():
    r = fill_four(("推断", "看到"), ("推断：图上没画", "读出：图上数的"), [spot("inferred", "p1")])
    assert r["ok"], r
    assert sheet(r["output"], "list")["banner"] == WHOLE["say"].replace("{各句}", "1 行是照规范推的，1 行是照约定算的")      # 脚垫没有配件，来处写着推断
    r = fill_four(("推断", "看到"), ("读出：图上数的", "读出：图上数的"), [spot("inferred", "p1")])                     # 标成推的，来处却写读出
    assert not r["ok"] and "标了、没有这样写的行：桌腿" in r["error"]["message"]


def test_a_row_of_two_kinds_is_one_row_when_covering():
    e_basis, how = ("推断", "看到"), ("推断：图上没画", "读出：图上数的")
    e = copy.deepcopy(EXAMPLE)
    four(plan(e["plan"]))
    m = T(e["plan"], "list")["marks"]
    m[1]["if"] = {"件.guessed": ["是"]}
    for y, b, h, g in zip(next(x for x in e["sources"] if x["name"] == "件表")["block"], e_basis, how, ("是", "否")):
        y.update(basis={"count": b}, how=h, guessed=g)
    e["sources"].append({"name": "要补", "block": [spot("inferred", "p1"), spot("guessed", "p1")]})
    r = run({"tool": "table.fill", "payload": e})
    assert r["ok"], r
    assert sheet(r["output"], "list")["banner"] == WHOLE["say"].replace("{各句}", "1 行是照规范推的，1 行里有程序猜的，1 行是照约定算的")


@pytest.mark.parametrize("change, said", [
    (lambda t: t["banner"].update(say="没有放的地方"), "正好有一处"),
    (lambda t: t["banner"].update(say="{各句}{没有的}"), "没有的"),
    (lambda t: t["banner"].pop("sep"), "少写了 sep"),
    (lambda t: t.pop("marks"), "写在同一张表里"),
    (lambda t: t["marks"][0]["listed"].update(split=""), "split 要写"),
    (lambda t: t["marks"][0].update(starts={"没有的列": "推断："}), "没有“没有的列”这一列"),
    (lambda t: t["marks"][0].update(rest=1), "rest 只能写 true"),
    (lambda t: t["banner"].update(say=["{各句}", {"say": "{各句}"}]), "正好有一处"),
    (lambda t: t["banner"].update(say=[{"if": {"组.补": "有"}, "say": "{各句}"}, "x"]), "不能带 if"),
    (lambda t: t["banner"].update(say=["{各句}", {"if": {"组.没有的": "有"}, "say": "x"}]), "没有的"),
    (lambda t: t["banner"].update(say=[]), "正好有一处"),
    (lambda t: t["marks"][0].pop("if"), "if、starts 至少写一样"),
    (lambda t: t["banner"].update(cover={"starts": {"数量": "推断："}}), "少写了 filled"),
])
def test_a_bad_whole_sentence_is_told(change, said):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    one_sentence(p)
    assert check(p) == []
    change(T(p, "list"))
    assert any(said in x for x in check(p)), check(p)


# ---------------------------------------------------------------- 三种导出
BOOK = {"title": "总表", "sheets": [
    {"id": "a", "name": "甲", "columns": [{"title": "名"}, {"title": "数", "key": "n", "type": "number"}], "rows": [["x", 1]]},
    {"id": "b", "name": "乙", "banner": "有 1 行是推的", "columns": [{"title": "名"}, {"title": "数", "key": "n", "type": "number"}, {"title": "倍", "type": "number", "formula": "n * 2"},
                                                                    {"title": "占", "type": "number", "formula": "n / total(n)"}, {"title": "累", "type": "number", "formula": "cumsum(n)"}],
     "rows": [["p", 3], {"名": "q", "n": 5, "$style": {"cells": {"n": YELLOW}}}], "totals": ["n"], "rules": [{"when": "n > 4", "style": {"color": "红"}}]},
    {"id": "c", "name": "丙", "columns": [{"title": "名"}, {"title": "数", "type": "number"}], "rows": [["引", {"$expr": "乙/q/数 * 2 + 乙/p/数"}]]}]}


def test_the_sentence_is_above_the_table_everywhere():
    t = normalize(BOOK, True)
    assert to_view(t)["sheets"][1]["banner"] == "有 1 行是推的" and "banner" not in to_view(t)["sheets"][0]
    md = to_markdown(t).split("\n")
    assert md[md.index("## 乙") + 2] == "> 有 1 行是推的"
    wb = openpyxl.load_workbook(io.BytesIO(to_xlsx(t)))
    ws = wb["乙"]
    assert wb.active.title == "乙"                                               # 打开就停在它
    assert ws["A1"].value == "有 1 行是推的" and ws["A2"].value == "名" and ws["A3"].value == "p"
    assert ws.freeze_panes == "A3" and ws.auto_filter.ref == "A2:E4" and str(next(iter(ws.conditional_formatting)).sqref) == "B3:B4"
    assert ws["B4"].fill.start_color.rgb != ws["B3"].fill.start_color.rgb
    assert wb["甲"]["A1"].value == "名"


@needs_office
def test_formulas_still_point_at_the_right_cells(tmp_path):
    wb = openpyxl.load_workbook(io.BytesIO(to_xlsx(normalize(BOOK, True))))
    assert cells(wb["丙"]["B2"].value) == {"'乙'!B4", "'乙'!B3"}
    wb.save(tmp_path / "x.xlsx")                                                 # 不带存着的数，只能重算
    subprocess.run([OFFICE, f"-env:UserInstallation=file://{tmp_path}/lo", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "o"), str(tmp_path / "x.xlsx")],
                   check=True, capture_output=True, timeout=110)
    ws = openpyxl.load_workbook(tmp_path / "o" / "x.xlsx", data_only=True)
    assert [[c.value for c in r] for r in ws["乙"]["B3:E5"]] == [[3, 6, 0.375, 3], [5, 10, 0.625, 8], [8, None, None, None]]
    assert ws["丙"]["B2"].value == 13


def test_csv_says_it_cannot_hold_it(tmp_path):
    from model import BANNER_NOT_IN_CSV
    r = run({"tool": "table.export", "payload": {"table": BOOK, "formats": ["csv"], "name": "x"}, "workdir": str(tmp_path)})
    assert r["output"]["notices"] == [BANNER_NOT_IN_CSV]
    assert not any("推的" in p.read_text(encoding="utf-8-sig") for p in tmp_path.glob("*.csv"))


def test_a_single_table_may_have_it_too():
    t = normalize({"title": "单", "banner": "上方\n两行", "columns": [{"title": "名"}], "rows": [["x"]]})
    ws = openpyxl.load_workbook(io.BytesIO(to_xlsx(t)))["单"]
    assert ws["A1"].value == "上方\n两行" and ws["A3"].value == "x" and json.loads(json.dumps(t.to_json()))["sheets"][0]["banner"] == "上方\n两行"
