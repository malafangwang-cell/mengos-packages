"""2.11.10：页面上折很多行的格先只显示两行，点开看这一行的全文；字一个不少，短的一处不动。真的开浏览器看；没有浏览器的机器跳过。"""
import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from model import normalize
from render import dumps, to_view

ROOT = Path(__file__).resolve().parents[1]
LONG = "这一句很长要折好多行" * 30
SCRIPT = r"""
const { chromium } = require("playwright"); const fs = require("fs");
(async () => {
  const [page, ...views] = JSON.parse(fs.readFileSync(0, "utf8")), b = await chromium.launch(), out = [];
  for (const v of views) {
    const p = await b.newPage({ viewport: { width: 1200, height: 800 } }), errs = []; p.on("pageerror", (e) => errs.push(String(e)));
    await p.setContent(`<iframe id="f" style="width:1180px;height:780px"></iframe><script>addEventListener("message", (e) => { if (e.data.type !== "mengos.ready") return;
      const bytes = Uint8Array.from(atob("${v}"), (c) => c.charCodeAt(0)).buffer;
      document.getElementById("f").contentWindow.postMessage({ type: "mengos.render", contract: "0.3", view: "full", theme: "light", direct_edit: true, object: { output: { files: [{ path: "v", role: "table.view", format: "view" }] } },
        files: [{ path: "v", role: "table.view", media_type: "application/vnd.mengos.table.view+json", bytes }] }, "*"); });
      document.getElementById("f").srcdoc = ${JSON.stringify(page).replace(/<\//g, "<\\/")};</script>`);
    const f = p.frames()[1]; await f.waitForSelector("#grid td[data-r]");
    const look = () => f.evaluate(() => ({ h: [...document.querySelectorAll("#grid tbody tr:not(.fill)")].map((r) => r.offsetHeight), full: document.querySelectorAll("button.full").length,
      whole: document.querySelectorAll("tr.whole").length, label: document.querySelector("button.full")?.textContent, text: document.querySelector('td[data-r="0"][data-c="1"]').textContent }));
    const got = [await look()];
    if (got[0].full) {
      await f.locator("button.full").first().click(); got.push(await look());
      await f.locator("[data-sort]").first().click(); got.push(await look());               // 重画以后还开着
      await f.locator("button.full").first().click(); got.push(await look());
      await f.locator("button.full").first().dblclick(); got.push({ ...(await look()), editing: await f.locator("#cellin").count() });      // 2.11.11：连点两下不进修改
      await f.locator('td[data-r="0"][data-c="0"]').dblclick(); got.push({ editing: await f.locator("#cellin").count() });
      await p.keyboard.press("Escape");
      await f.locator("#q").fill("折好"); await f.waitForSelector("mark"); got.push(await look());      // 搜到了字的不收
    }
    out.push({ got, errs }); await p.close();
  }
  console.log(JSON.stringify(out)); await b.close();
})();
"""


def browser():
    return shutil.which("node") and subprocess.run(["node", "-e", 'require("fs").accessSync(require("playwright").chromium.executablePath())'], capture_output=True).returncode == 0


@pytest.mark.skipif(not browser(), reason="这台机器没有 playwright 浏览器")
def test_long_cells_are_folded_and_open_again():
    view = lambda text: base64.b64encode(dumps(to_view(normalize({"title": "单", "columns": [{"title": "名"}, {"title": "说明"}], "rows": [["甲", text], ["乙", "短"]]})))).decode()      # noqa: E731
    r = subprocess.run(["node", "-e", SCRIPT], input=json.dumps([(ROOT / "renderer/index.html").read_text(encoding="utf-8"), view(LONG), view("短句" * 25)]), capture_output=True, text=True, timeout=100)
    assert r.returncode == 0, r.stderr
    long, short = json.loads(r.stdout)
    assert long["errs"] == short["errs"] == []
    shut, opened, again, closed, twice, edit, found = long["got"]
    assert shut["full"] == 1 and shut["h"][0] < 90 and shut["text"] == LONG + "展开"
    assert opened["whole"] == again["whole"] == 1 and opened["h"][0] > 120 and opened["label"] == "收起"
    assert closed["h"] == shut["h"] and closed["whole"] == 0
    assert twice["editing"] == 0 and edit["editing"] == 1
    assert found["full"] == 0 and found["text"] == LONG
    assert short["got"][0]["full"] == 0
