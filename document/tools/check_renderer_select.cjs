// 长文渲染器选区走查（2.4.2；照 table/tools/check_renderer_select.cjs）：真浏览器里点段落、Shift / Ctrl 连着加、点节标题、点图、点表、
// 再点取消，核对渲染器发出的 mengos.select / select_denied 与引擎局部修改入口的长文选区 {section, first?, last?} 对得上，
// 以及宿主回发 mengos.open / busy / close 后的描边与呼吸。
// 用法：uv run python tools/make_select_fixtures.py <夹具目录>，再 node tools/check_renderer_select.cjs <夹具目录>
//   需要 playwright（不在包的依赖里，只给施工方本机用）。
const { chromium } = require(process.env.PLAYWRIGHT || "playwright");
const fs = require("fs"), path = require("path");
const D = process.argv[2] || __dirname;
const results = []; const ok = (n, c) => results.push(`${c ? "过" : "败"} ${n}`);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 800 } });
  const errs = []; p.on("pageerror", (e) => errs.push(String(e)));
  async function load(name, edit = (o) => o, view = "full") {
    const out = edit(JSON.parse(fs.readFileSync(path.join(D, name, "out.json"), "utf8")));
    const vf = out.files.find((f) => f.role === "document.view");
    const bytes = [...fs.readFileSync(path.join(D, name, vf.path))];
    const html = fs.readFileSync(path.join(D, "renderer.html"), "utf8");
    await p.setContent(`<!doctype html><body style="margin:0"><iframe id="f" style="width:1180px;height:760px;border:0"></iframe><script>
      window.msgs = [];
      addEventListener("message", (e) => { const m = e.data; window.msgs.push(m); if (m.type === "mengos.ready") {
        const ab = new Uint8Array(${JSON.stringify(bytes)}).buffer;
        document.getElementById("f").contentWindow.postMessage({ type: "mengos.render", contract: "0.1", view: ${JSON.stringify(view)}, theme: "light", object: { output: ${JSON.stringify(out)} }, files: [{ path: ${JSON.stringify(vf.path)}, role: "document.view", bytes: ab }], formats: [] }, "*"); } });
      document.getElementById("f").srcdoc = ${JSON.stringify(html).replace(/<\//g, "<\\/")};
    </script></body>`);
    await p.waitForFunction((v) => { const d = document.getElementById("f").contentDocument; return v === "embed" ? d?.querySelector("#embed .t") : d?.querySelector("#doc .sec"); }, view, { timeout: 5000 });
    return p.frameLocator("#f");
  }
  const last = async (type) => { await p.waitForTimeout(120); return p.evaluate((t) => [...window.msgs].reverse().find((m) => m.type === t), type); };
  const clear = () => p.evaluate(() => { window.msgs = []; });
  const host = (m) => p.evaluate((m) => document.getElementById("f").contentWindow.postMessage({ contract: "0.1", ...m }, "*"), m);
  const part = (f, sec, i) => f.locator(`#doc .sec[data-sec="${sec}"] > :nth-child(${i + 1})`);   // i = 0 是节标题，i = n 是第 n 块
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

  let f = await load("bid_tech");
  // 单段
  await part(f, "overview", 1).click();
  let m = await last("mengos.select");
  ok("点一段：kind text，section/first 对上块清单，句柄 block:<id>", m && m.kind === "text" && m.section === "overview" && m.first === "overview.b1" && m.last === undefined
    && same(m.handles, ["block:overview.b1"]) && m.handle_id === "block:overview.b1" && /第 1 段/.test(m.label) && m.anchor && !m.additive);
  ok("点一段：那一段描边", await part(f, "overview", 1).evaluate((el) => el.classList.contains("pk")));
  // Shift 连着加到第 4 块（中间的列表算文字）
  await part(f, "overview", 4).click({ modifiers: ["Shift"] });
  m = await last("mengos.select");
  ok("Shift 连着加：first..last 连续 4 块，带 additive", m.additive === true && m.first === "overview.b1" && m.last === "overview.b4" && m.handles.length === 4 && /第 1–4 段/.test(m.label));
  // Ctrl 加别的节 ⟹ 拒
  await clear(); await part(f, "design", 1).click({ modifiers: ["Control"] });
  m = await last("mengos.select_denied");
  ok("Ctrl 加别的节：select_denied cross_section（引擎同句）", m && m.why_not === "cross_section" && m.message === "一次改一节以内。" && !(await last("mengos.select")));
  // 再点同一块 = 取消
  await part(f, "access", 1).click();
  await clear(); await part(f, "access", 1).click();
  m = await last("mengos.select");
  ok("再点同一块：取消，handles []", m && same(m.handles, []) && m.handle_id === null && m.section === undefined);
  ok("取消后不再描边", await f.locator("#doc .pk").count() === 0);
  // 节标题 = 整节
  await part(f, "access", 0).click();
  m = await last("mengos.select");
  ok("点节标题：整节，只带 section，不带 first", m.kind === "text" && m.section === "access" && m.first === undefined && same(m.handles, ["section:access"]) && /整节/.test(m.label));
  ok("整节：标题与各块都描边", await f.locator('#doc .sec[data-sec="access"] > .pk').count() === 3);
  // 有图的节不能整节选
  await clear(); await part(f, "design", 0).click();
  m = await last("mengos.select_denied");
  ok("有图的节点标题：select_denied has_figure", m && m.why_not === "has_figure" && m.message === "这一节里有图或表，选具体的段落再问。");
  // 图
  await part(f, "design", 2).click();
  m = await last("mengos.select");
  ok("点手写矢量图：kind figure，first 为图块", m && m.kind === "figure" && m.section === "design" && m.first === "design.b2" && same(m.handles, ["block:design.b2"]) && /^图/.test(m.label));
  await clear(); await part(f, "design", 1).click({ modifiers: ["Meta"] });
  m = await last("mengos.select_denied");
  ok("选着图再 ⌘ 加文字：select_denied mixed", m && m.why_not === "mixed");
  // 表格不可选
  await clear(); await part(f, "video", 2).click();
  m = await last("mengos.select_denied");
  ok("点表格：select_denied not_editable", m && m.why_not === "not_editable" && m.message === "这一处不能单独改。");
  // 连着加跨过表格 ⟹ 拒
  await part(f, "video", 1).click();
  await clear(); await part(f, "video", 3).click({ modifiers: ["Shift"] });
  m = await last("mengos.select_denied");
  ok("Shift 连着加跨过表格：拒", m && m.why_not === "not_editable");
  // 宿主回发 open / busy / close
  await host({ type: "mengos.open", handles: ["block:service.b3"] });
  await p.waitForTimeout(80);
  ok("mengos.open：聚光那一块", await part(f, "service", 3).evaluate((el) => el.classList.contains("pk")));
  await host({ type: "mengos.busy", handles: ["block:service.b3", "section:resident"] });
  await p.waitForTimeout(80);
  ok("mengos.busy：块与整节都呼吸", await part(f, "service", 3).evaluate((el) => el.classList.contains("bz")) && await f.locator('#doc .sec[data-sec="resident"] > .bz').count() === 2);
  await host({ type: "mengos.close" }); await host({ type: "mengos.busy", handles: [] });
  await p.waitForTimeout(80);
  ok("mengos.close 与空 busy：描边、呼吸都清掉", await f.locator("#doc .pk, #doc .bz").count() === 0);
  // 文内链接照旧跳转，不算选中
  const link = f.locator('#doc a[href^="#"]').first();
  if (await link.count()) { await clear(); await link.click(); ok("点文内链接：不发选中", !(await last("mengos.select")) && !(await last("mengos.select_denied"))); }
  // 数据图（source chart）不可选：把图块的来源改成 chart 再载
  f = await load("bid_tech", (o) => ({ ...o, blocks: o.blocks.map((x) => (x.id === "design.b2" ? { ...x, source: "chart" } : x)) }));
  await clear(); await part(f, "design", 2).click();
  m = await last("mengos.select_denied");
  ok("数据图：select_denied not_editable", m && m.why_not === "not_editable");
  // 块清单与正文对不上的节：段落不可选，整节照旧
  f = await load("bid_tech", (o) => ({ ...o, blocks: o.blocks.filter((x) => x.id !== "overview.b4") }));
  await clear(); await part(f, "overview", 1).click();
  ok("块数对不上的节：段落拒", (await last("mengos.select_denied"))?.why_not === "not_editable");
  await part(f, "overview", 0).click();
  ok("块数对不上的节：整节照旧", (await last("mengos.select"))?.section === "overview");
  // 没有块清单的旧产出：不发任何选中消息，也不显示可点
  f = await load("bid_tech", (o) => { const { blocks, ...rest } = o; return rest; });
  await clear(); await part(f, "overview", 1).click();
  ok("没有块清单：不发选中", !(await last("mengos.select")) && !(await last("mengos.select_denied")));
  ok("没有块清单：不显示可点", !(await f.locator("html.pickable").count()));
  // 相邻两张图
  f = await load("illustrated");
  await part(f, "s1", 2).click();
  await clear(); await part(f, "s1", 3).click({ modifiers: ["Shift"] });
  ok("两张图连着加：select_denied one_figure", (await last("mengos.select_denied"))?.why_not === "one_figure");
  // 嵌入视图不选
  f = await load("reading_corner", (o) => o, "embed");
  await clear(); await f.locator("#embed").click();
  ok("嵌入视图：不发选中", !(await last("mengos.select")) && !(await last("mengos.select_denied")));
  ok("页面无报错", errs.length === 0);
  console.log(results.join("\n")); if (errs.length) console.log(errs.join("\n"));
  await b.close();
  process.exit(results.some((r) => r.startsWith("败")) || errs.length ? 1 : 0);
})();
