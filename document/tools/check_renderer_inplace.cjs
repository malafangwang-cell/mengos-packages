// 长文渲染器 2.4.3 走查：段内拖选送区间、跨段吸附、跨节拒绝、划出的字高亮与处理中闪字、原地更新（只换变了的节、不动滚动、闪后留痕）。
// 夹具写在本文件里（两节、第 2 段带加粗与链接），不用跑样例。用法：node tools/check_renderer_inplace.cjs [renderer/index.html]
//   需要 playwright（不在包的依赖里，只给施工方本机用）。
// 手写夹具：两节；s1 三段（第 2 段带加粗与链接），s2 一段
function mk(p2) {
  const s1 = ["第一段说的是项目背景。", p2, "第三段是结尾。"];
  const body1 = s1.join("\n\n"), body2 = "第二节只有一段。" + "很长的文字。".repeat(400);
  const cp = (s) => Array.from(s).length;
  const blocks = []; let off = 0;
  s1.forEach((t, i) => { blocks.push({ id: "s1.b" + (i + 1), kind: "paragraph", section: "s1", start: off, end: off + cp(t), hash: "h" + t }); off += cp(t) + 2; });
  blocks.push({ id: "s2.b1", kind: "paragraph", section: "s2", start: 0, end: cp(body2), hash: "h" + body2 });
  const md = (t) => "<p>" + t.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2">$1</a>') + "</p>";
  const view = { title: "样例", toc: [{ level: 1, anchor: "a-s1", id: "s1", display: "一 背景" }, { level: 1, anchor: "a-s2", id: "s2", display: "二 结尾" }],
    sections: [{ id: "s1", anchor: "a-s1", level: 1, display: "一 背景", heading: "背景", html: s1.map(md).join("") }, { id: "s2", anchor: "a-s2", level: 1, display: "二 结尾", heading: "结尾", html: md(body2) }] };
  return { object: { kind: "produce-record", tool: "doc.build", args: { doc: { title: "样例", sections: [{ id: "s1", heading: "背景", body: body1 }, { id: "s2", heading: "结尾", body: body2 }] } }, output: { blocks, files: [{ role: "document.view", path: "v.json" }] } }, view };
}

const { chromium } = require(process.env.PLAYWRIGHT || "playwright"); const fs = require("fs"), path = require("path");
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, "..", "renderer", "index.html"), "utf8");
const res = []; const ok = (n, c, x) => res.push(`${c ? "过" : "败"} ${n}${c ? "" : " " + JSON.stringify(x)}`);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1100, height: 500 } });
  const errs = []; p.on("pageerror", (e) => errs.push(String(e)));
  await p.setContent(`<iframe id="f" style="width:1080px;height:480px;border:0"></iframe><script>window.msgs=[];addEventListener("message",e=>window.msgs.push(e.data));
    window.send=(fx)=>{const ab=new TextEncoder().encode(JSON.stringify(fx.view)).buffer;document.getElementById("f").contentWindow.postMessage({type:"mengos.render",contract:"0.1",view:"full",theme:"light",chrome:"host",object:fx.object,files:[{path:"v.json",role:"document.view",bytes:ab}],formats:[]},"*",[ab]);};
    document.getElementById("f").srcdoc=${JSON.stringify(html).replace(/<\//g, "<\\/")};</script>`);
  await p.waitForFunction(() => window.msgs.some((m) => m.type === "mengos.ready"));
  const ready = await p.evaluate(() => window.msgs.find((m) => m.type === "mengos.ready"));
  ok("ready 声明 rerender in_place", ready.rerender === "in_place", ready);
  const fx1 = mk("第二段有**统一接入**和[链接](http://x.y)两处记号。");
  await p.evaluate((fx) => window.send(fx), fx1);
  const f = p.frame({ url: /about:srcdoc/ }) || p.frames()[1];
  await f.waitForSelector("#doc .sec");
  const last = async (t) => { await p.waitForTimeout(150); return p.evaluate((t) => [...window.msgs].reverse().find((m) => m.type === t), t); };
  const clear = () => p.evaluate(() => { window.msgs = []; });
  // 在第 2 段里拖选“统一接入和链接”（跨 strong 与 a）
  async function dragText(sel, from, to) {
    await f.evaluate(([sel, from, to]) => {
      const el = document.querySelector(sel); const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); const ns = []; for (let n = w.nextNode(); n; n = w.nextNode()) ns.push(n);
      const at = (k) => { for (const n of ns) { if (k <= n.length) return [n, k]; k -= n.length; } };
      const t = el.textContent; const a = at(t.indexOf(from)), z = at(t.indexOf(to) + to.length);
      const r = document.createRange(); r.setStart(...a); r.setEnd(...z); getSelection().removeAllRanges(); getSelection().addRange(r);
      el.dispatchEvent(new MouseEvent("mouseup", { bubbles: true, button: 0 })); el.dispatchEvent(new MouseEvent("click", { bubbles: true, button: 0 }));
    }, [sel, from, to]);
  }
  await clear(); await dragText('#doc .sec[data-sec="s1"] > :nth-child(3)', "统一", "链接");
  let m = await last("mengos.select");
  const body1 = fx1.object.args.doc.sections[0].body, b2 = fx1.object.output.blocks[1];
  const cut = m && m.range ? Array.from(body1).slice(b2.start, b2.end).slice(m.range[0], m.range[1]).join("") : null;
  ok("段内拖选：first=s1.b2、带 range，按 range 切原文得“统一接入**和[链接”", m && m.first === "s1.b2" && !m.last && cut === "统一接入**和[链接", { m, cut });
  ok("回显「前 12 字…」", m && /第 2 段「统一接入和链接」$/.test(m.label), m && m.label);
  ok("只画划出的字，不描整段", await f.evaluate(() => CSS.highlights.has("doc-pick") && !document.querySelector("#doc .pk")));
  ok("松手后那一下点击没把它改成整段", (await p.evaluate(() => window.msgs.filter((m) => m.type === "mengos.select").length)) === 1);
  // 划出的字超过 12 个：回显截断成「前 12 字…」，区间照旧按全部划出的字
  await clear(); await dragText('#doc .sec[data-sec="s1"] > :nth-child(3)', "第二段", "两处记号");
  m = await last("mengos.select");
  ok("划出超过 12 字：回显「前 12 字…」", m && /第 2 段「第二段有统一接入和链接两…」$/.test(m.label) && m.range && m.range[0] === 0, m);
  // 跨段拖选 = 整段吸附
  await clear(); await dragText('#doc .sec[data-sec="s1"]', "背景。", "第三");
  m = await last("mengos.select");
  ok("跨段拖选吸附成第 1–3 段，不带 range", m && m.first === "s1.b1" && m.last === "s1.b3" && !m.range, m);
  // 跨节
  await clear(); await dragText("#doc", "第三段", "第二节只");
  m = await last("mengos.select_denied");
  ok("跨节拖选拒绝 cross_section", m && m.why_not === "cross_section", m);
  // 划满整段 = 整段
  await clear(); await dragText('#doc .sec[data-sec="s1"] > :nth-child(2)', "第一段", "背景。");
  m = await last("mengos.select");
  ok("划满整段 = 整段，不带 range", m && m.first === "s1.b1" && !m.range, m);
  // 处理中闪字
  await clear(); await dragText('#doc .sec[data-sec="s1"] > :nth-child(3)', "统一", "接入");
  await p.evaluate(() => document.getElementById("f").contentWindow.postMessage({ contract: "0.1", type: "mengos.busy", handles: ["block:s1.b2"] }, "*"));
  await p.waitForTimeout(200);
  ok("处理中：划出的字逐个闪，整段不呼吸", await f.evaluate(() => CSS.highlights.has("doc-flick") && !document.querySelector("#doc .bz")));
  await p.evaluate(() => document.getElementById("f").contentWindow.postMessage({ contract: "0.1", type: "mengos.busy", handles: [] }, "*"));
  // 原地更新：滚到底，发新一步（第 2 段改了）
  await f.evaluate(() => { const m = document.querySelector("#main"); m.scrollTop = 200; window.__mark = document.querySelector('#doc .sec[data-sec="s2"]'); });
  await p.waitForTimeout(800); const top0 = await f.evaluate(() => document.querySelector("#main").scrollTop);
  await p.evaluate((fx) => window.send(fx), mk("第二段改短了。"));
  await p.waitForTimeout(300);
  const st = await f.evaluate(() => ({ top: document.querySelector("#main").scrollTop, s2same: document.querySelector('#doc .sec[data-sec="s2"]') === window.__mark,
    p2: document.querySelector('#doc .sec[data-sec="s1"] > :nth-child(3)').textContent, tr: [...document.querySelectorAll("#doc .tr")].map((e) => e.textContent), chg: document.querySelectorAll("#doc .chg").length }));
  ok("原地更新：没改的节是原来那个元素、滚动不动", st.s2same && st.top === top0, { st, top0 });
  ok("原地更新：第 2 段换成新文字，且只有它闪并留痕", st.p2 === "第二段改短了。" && st.tr.length === 1 && st.tr[0] === "第二段改短了。" && st.chg === 1, st);
  // 节结构变了 ⟹ 整篇重排
  const fx3 = mk("x"); fx3.view.sections.pop(); fx3.view.toc.pop(); fx3.object.output.blocks.pop(); fx3.object.args.doc.sections.pop();
  await p.evaluate((fx) => window.send(fx), fx3); await p.waitForTimeout(300);
  ok("节变了照旧整篇重排、无痕迹", await f.evaluate(() => !document.querySelector('#doc .sec[data-sec="s2"]') && !document.querySelector("#doc .tr")));
  ok("无页面报错", errs.length === 0, errs);
  console.log(res.join("\n")); await b.close(); process.exit(res.some((x) => x.startsWith("败")) ? 1 : 0);
})();
