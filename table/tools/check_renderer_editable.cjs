// 2.7.2 TB-4 走查：样式 editable: false 的格在真浏览器里画成不可更改（td.lk、鼠标 not-allowed）、点了发 select_denied why_not:"locked" 带通用提示、
//   双击不进直接改；格上写 editable: true 解开的那一格照常可选；没写的列照常。与读图器无关的报价表（合同单价列不可更改）。
// 用法：node tools/check_renderer_editable.cjs <夹具目录>     夹具目录由 tools/make_editable_fixture.py 生成（out.json、视图文件、renderer.html）。需要 playwright（只给施工方本机与云端走查用）。
const { chromium } = require(process.env.PLAYWRIGHT || "playwright");
const fs = require("fs"), path = require("path");
const D = process.argv[2];
const results = []; const ok = (n, c) => results.push(`${c ? "过" : "败"} ${n}`);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  const errs = []; p.on("pageerror", (e) => errs.push(String(e)));
  const out = JSON.parse(fs.readFileSync(path.join(D, "out.json"), "utf8"));
  const vf = out.files.find((f) => f.format === "view");
  const bytes = [...fs.readFileSync(path.join(D, vf.path))];
  const html = fs.readFileSync(path.join(D, "renderer.html"), "utf8");
  await p.setContent(`<!doctype html><body style="margin:0"><iframe id="f" style="width:1180px;height:760px;border:0"></iframe><script>
    window.msgs = [];
    addEventListener("message", (e) => { const m = e.data; window.msgs.push(m); if (m.type === "mengos.ready") {
      const ab = new Uint8Array(${JSON.stringify(bytes)}).buffer;
      document.getElementById("f").contentWindow.postMessage({ type: "mengos.render", contract: "0.3", view: "full", theme: "light", direct_edit: true, object: { output: ${JSON.stringify(out)} }, files: [{ path: ${JSON.stringify(vf.path)}, role: "table.view", bytes: ab }], formats: [] }, "*"); } });
    document.getElementById("f").srcdoc = ${JSON.stringify(html).replace(/<\//g, "<\\/")};
  </script></body>`);
  await p.waitForFunction(() => document.getElementById("f").contentDocument?.querySelector("#grid table"), null, { timeout: 5000 });
  const f = p.frameLocator("#f");
  const last = async (type) => { await p.waitForTimeout(200); return p.evaluate((t) => [...window.msgs].reverse().find((m) => m.type === t), type); };
  const clear = () => p.evaluate(() => { window.msgs = []; });
  const td = (r, c) => f.locator(`#grid td[data-r="${r}"][data-c="${c}"]`);
  ok("不可更改的格带 lk", (await td(0, 1).getAttribute("class")).split(" ").includes("lk"));
  ok("解开的格不带 lk", !(await td(1, 1).getAttribute("class")).split(" ").includes("lk"));
  ok("没写的列不带 lk", !(await td(0, 2).getAttribute("class")).split(" ").includes("lk"));
  ok("鼠标 not-allowed", (await td(0, 1).evaluate((e) => getComputedStyle(e).cursor)) === "not-allowed");
  ok("底色不是白", (await td(0, 1).evaluate((e) => getComputedStyle(e).backgroundColor)) !== "rgb(255, 255, 255)");
  await clear(); await td(0, 1).click();
  const d = await last("mengos.select_denied");
  ok("点不可更改的格 ⟹ select_denied locked + 通用提示", d && d.why_not === "locked" && d.message === "这一格设为不可更改，不能选，也不能直接改。");
  ok("点不可更改的格不发 select", !(await last("mengos.select")));
  await clear(); await td(0, 1).dblclick(); await p.waitForTimeout(200);
  ok("双击不可更改的格不进编辑", (await f.locator("#grid td.ed").count()) === 0 && !(await last("mengos.edit")));
  await clear(); await td(1, 1).click();
  ok("解开的格照常可选", !!(await last("mengos.select")));
  await clear(); await td(0, 2).click();
  ok("没写的列照常可选", !!(await last("mengos.select")));
  // 人填（mengos.marks，单张表写法表 id 记作 _sa；栏键是列的 key，这张表中文标题由工具编成 c1…c3）：只画 upto 那一步的 human
  await p.evaluate(() => { const f = document.getElementById("f").contentWindow;
    f.postMessage({ type: "mengos.marks", upto: 2, steps: [{ step: 1, human: [{ at: "_sa/r1/c3", kind: "human", value: 9 }] }, { step: 2, human: [{ at: "_sa/r2/c3", kind: "human", value: 3, who: "u", when: "2026-12-03" }] }] }, "*"); });
  await p.waitForTimeout(200);
  ok("人填的格带 hm 与“人填”", (await td(1, 2).getAttribute("class")).split(" ").includes("hm") && (await td(1, 2).locator(".hmt").textContent()) === "人填");
  ok("只画 upto 那一步", !(await td(0, 2).getAttribute("class")).split(" ").includes("hm"));
  ok("人填的格左边一道线", (await td(1, 2).evaluate((e) => getComputedStyle(e).boxShadow)).includes("inset"));
  ok("无页面错误", errs.length === 0);
  await b.close();
  console.log(results.join("\n")); console.log(errs.join("\n"));
  process.exit(results.every((x) => x.startsWith("过")) ? 0 : 1);
})();
