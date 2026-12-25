"""2.11.14：表格上方只说这张表里真有的几种底色；页面上列名不被排序箭头挡住。"""
import base64
import copy
import json
import subprocess
from pathlib import Path

import pytest

from fill_plan import check
from model import normalize
from render import dumps, to_view
from test_2119_marks import EXAMPLE, HALF, T, WHOLE, filled, one_sentence, plan, sheet, spot
from test_21110_clip import browser

ROOT = Path(__file__).resolve().parents[1]
COLORS = {"say": "\n{各色}。", "sep": "，", "fills": {"浅黄": "浅黄是推的", "浅红": "浅红是猜的", "lightgray": "浅灰是照人答的"}}
FILLS = ("浅黄", "pink", "浅灰")


def colored(p):
    one_sentence(p)
    t = T(p, "list")
    for m, c in zip(t["marks"], FILLS):
        m["style"] = {"fill": c}
    t["banner"]["colors"] = copy.deepcopy(COLORS)


@pytest.mark.parametrize("basis, todraw, said, colors", [
    (("推断", "推断"), [spot("inferred", "p1、p2")], "2 行是照规范推的", "浅黄是推的"),
    (("猜的", "看到"), [spot("guessed", "p1")], "1 行里有程序猜的", "浅红是猜的"),
    (("人答", "推断"), [spot("answered", "p1"), spot("inferred", "p2")], "1 行是照规范推的，1 行用了人答的话", "浅黄是推的，浅灰是照人答的"),
])
def test_only_colors_in_the_table_are_told(basis, todraw, said, colors):
    out, _ = filled(basis, todraw=todraw, change=colored)
    assert sheet(out, "list")["banner"] == WHOLE["say"].replace("{各句}", said) + f"\n{colors}。"


def test_no_mark_no_words():
    assert "banner" not in sheet(filled(("看到", "看到"), todraw=[spot("blank", "")], change=colored)[0], "list")


def test_marks_without_a_color_tell_no_color():
    def bare(p):
        colored(p)
        for m in T(p, "list")["marks"]:
            del m["style"]
    out, _ = filled(("推断", "看到"), todraw=[spot("inferred", "p1")], change=bare)
    assert sheet(out, "list")["banner"] == WHOLE["say"].replace("{各句}", "1 行是照规范推的")


@pytest.mark.parametrize("change, said", [
    (lambda c: c.update(say="颜色。"), "正好有一处 {各色}"),
    (lambda c: c.update(say="{各色}{件.x}"), "正好有一处 {各色}"),
    (lambda c: c.pop("sep"), "少写了 sep"),
    (lambda c: c.update(fills={}), "fills 要写成"),
    (lambda c: c["fills"].update({"没有的色": "x"}), "没有“没有的色”这种颜色"),
    (lambda c: c["fills"].update({"lightyellow": "x"}), "同一种颜色写了两次"),
    (lambda c: c["fills"].pop("浅红"), "marks 上了“pink”，没有写它是什么意思"),
])
def test_a_bad_colors_is_told(change, said):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    colored(p)
    assert check(p) == []
    change(T(p, "list")["banner"]["colors"])
    assert any(said in x for x in check(p)), check(p)


SCRIPT = r"""
const { chromium } = require("playwright"); const fs = require("fs");
(async () => {
  const [page, view, shot] = JSON.parse(fs.readFileSync(0, "utf8")), b = await chromium.launch(), out = [];
  for (const width of [1200, 500]) {
    const p = await b.newPage({ viewport: { width, height: 600 }, deviceScaleFactor: 2 });
    await p.setContent(`<iframe id="f" style="border:0;width:${width - 20}px;height:580px"></iframe><script>addEventListener("message", (e) => { if (e.data.type !== "mengos.ready") return;
      const bytes = Uint8Array.from(atob("${view}"), (c) => c.charCodeAt(0)).buffer;
      document.getElementById("f").contentWindow.postMessage({ type: "mengos.render", contract: "0.3", view: "full", theme: "light", object: { output: { files: [{ path: "v", role: "table.view", format: "view" }] } },
        files: [{ path: "v", role: "table.view", media_type: "application/vnd.mengos.table.view+json", bytes }] }, "*"); });
      document.getElementById("f").srcdoc = ${JSON.stringify(page).replace(/<\//g, "<\\/")};</script>`);
    const f = p.frames()[1]; await f.waitForSelector("#grid td[data-r]");
    const look = () => f.evaluate(() => [...document.querySelectorAll("#grid thead th[data-th]")].map((th) => { const [n, a] = th.querySelectorAll("button"), r = document.createRange(); r.selectNodeContents(n);
      const t = r.getBoundingClientRect(), x = a.getBoundingClientRect(), box = n.getBoundingClientRect(), h = th.getBoundingClientRect();
      return { name: n.textContent, whole: t.left >= box.left - 0.5 && t.right <= box.right + 0.5, apart: x.left >= box.right - 0.5 && x.right <= h.right, tall: h.height }; }));
    const before = await look(); if (shot) await p.screenshot({ path: shot + width + ".png" });
    await f.click('[data-sort="2"]'); out.push([before, await look(), await f.evaluate(() => document.querySelector('th[data-th="2"]').getAttribute("aria-sort"))]); await p.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""
NAMES = [("序号", "number", None), ("产品名称", "text", None), ("数量", "number", None), ("单位", "text", "center"), ("颜色1", "text", None), ("产品角色", "text", None), ("长", "number", "right"), ("很长的列名" * 12, "text", None)]


@pytest.mark.skipif(not browser(), reason="这台机器没有 playwright 浏览器")
def test_column_names_are_not_cut_by_the_sort_button():
    cols = [{"title": t, "type": k, **({"align": a} if a else {})} for t, k, a in NAMES]
    view = base64.b64encode(dumps(to_view(normalize({"title": "单", "columns": cols, "rows": [[1, "柱", 2, "件", "", "", 5, "短"], [2, "梁", 1, "件", "", "", 7, "短"]]})))).decode()
    r = subprocess.run(["node", "-e", SCRIPT], input=json.dumps([(ROOT / "renderer/index.html").read_text(encoding="utf-8"), view, None]), capture_output=True, text=True, timeout=100)
    assert r.returncode == 0, r.stderr
    for before, after, order in json.loads(r.stdout):
        for look in (before, after):
            assert all(x["apart"] for x in look), look
            assert [x["whole"] for x in look[:-1]] == [True] * 7, look           # 最后一个长过一列最宽的，照旧收起来
        assert order == "ascending"
