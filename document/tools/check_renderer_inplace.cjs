// 长文渲染器 2.4.3 走查：段内拖选送区间、跨段吸附、跨节拒绝、划出的字高亮与处理中闪字、原地更新（只换变了的块、按视口顶上那块补偿不跳）、改动标注照 mengos.marks 画（A、B、C、E1、E2 各组）。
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

// 通用夹具：secs = [{ id, level, heading, paras: [文字…] }]
function mkN(secs) {
  const cp = (s) => Array.from(s).length;
  const md = (t) => "<p>" + t + "</p>";
  const blocks = [];
  for (const s of secs) { let off = 0; s.paras.forEach((t, i) => { blocks.push({ id: `${s.id}.b${i + 1}`, kind: "paragraph", section: s.id, start: off, end: off + cp(t), hash: "h" + t }); off += cp(t) + 2; }); }
  const view = { title: "样例", toc: secs.map((s) => ({ level: s.level, anchor: "a-" + s.id, id: s.id, display: s.heading })),
    sections: secs.map((s) => ({ id: s.id, anchor: "a-" + s.id, level: s.level, display: s.heading, heading: s.heading, html: s.paras.map(md).join("") })) };
  return { object: { kind: "produce-record", tool: "doc.build", args: { doc: { title: "样例", sections: secs.map((s) => ({ id: s.id, heading: s.heading, body: s.paras.join("\n\n") })) } }, output: { blocks, files: [{ role: "document.view", path: "v.json" }] } }, view };
}
// B 组（施工方 12-03 走查）：上一级节在屏幕外、标题带累计字数；下一级节里不相邻的 4 段改了，字数跟着变
function mkB(edited) {
  const para = (i) => `第 ${i + 1} 段。` + "这一段写现场条件与施工安排，".repeat(6 + (i % 3) * 4);
  const child = Array.from({ length: 16 }, (_, i) => para(i));
  if (edited) for (const i of [2, 6, 11, 14]) child[i] = child[i] + "补一句：按甲方要求调整。".repeat(5);
  const count = child.join("").length;
  return mkN([
    { id: "p", level: 1, heading: `总述（共 ${count} 字）`, paras: Array.from({ length: 8 }, (_, i) => `总述第 ${i + 1} 段。` + "概述项目范围与目标，".repeat(12)) },
    { id: "c", level: 2, heading: "现场条件", paras: child },
    { id: "z", level: 1, heading: "附", paras: ["结尾。".repeat(300)] },
  ]);
}

const { chromium } = require(process.env.PLAYWRIGHT || "playwright"); const fs = require("fs"), path = require("path");
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, "..", "renderer", "index.html"), "utf8");
const res = []; const ok = (n, c, x) => res.push(`${c ? "过" : "败"} ${n}${c ? "" : " " + JSON.stringify(x)}`);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1100, height: 500 } });
  const errs = []; p.on("pageerror", (e) => errs.push(String(e)));
  await p.setContent(`<iframe id="f" style="width:1080px;height:480px;border:0"></iframe><script>window.msgs=[];addEventListener("message",e=>window.msgs.push(e.data));
    window.send=(fx)=>{const ab=new TextEncoder().encode(JSON.stringify(fx.view)).buffer;document.getElementById("f").contentWindow.postMessage({type:"mengos.render",contract:"0.1",view:"full",theme:"light",chrome:"host",object:fx.object,files:[{path:"v.json",role:"document.view",bytes:ab}],formats:[]},"*",[ab]);};
    window.marks=(steps,upto)=>document.getElementById("f").contentWindow.postMessage({type:"mengos.marks",contract:"0.1",steps,upto},"*");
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
  ok("标注不自己算：只发 render、没发 mengos.marks ⟹ 不留痕", await f.evaluate(() => !document.querySelector("#doc .tr")));
  await p.evaluate(() => window.marks([{ step: 2, changed: ["s1.b2"], added: [], removed: [], related: [] }], 2)); await p.waitForTimeout(100);
  const st = await f.evaluate(() => ({ top: document.querySelector("#main").scrollTop, s2same: document.querySelector('#doc .sec[data-sec="s2"]') === window.__mark,
    p2: document.querySelector('#doc .sec[data-sec="s1"] > :nth-child(3)').textContent, tr: [...document.querySelectorAll("#doc .tr")].map((e) => e.textContent), chg: document.querySelectorAll("#doc .chg").length }));
  ok("原地更新：没改的节是原来那个元素、滚动不动", st.s2same && st.top === top0, { st, top0 });
  ok("原地更新：第 2 段换成新文字，且只有它闪并留痕", st.p2 === "第二段改短了。" && st.tr.length === 1 && st.tr[0] === "第二段改短了。" && st.chg === 1, st);
  // 节结构变了 ⟹ 整篇重排
  const fx3 = mk("x"); fx3.view.sections.pop(); fx3.view.toc.pop(); fx3.object.output.blocks.pop(); fx3.object.args.doc.sections.pop();
  await p.evaluate((fx) => window.send(fx), fx3); await p.waitForTimeout(300);
  ok("节变了照旧整篇重排、无痕迹", await f.evaluate(() => !document.querySelector('#doc .sec[data-sec="s2"]') && !document.querySelector("#doc .tr")));
  // B 组：画面跳动用元素位置测（视口顶上那段＝改了的第 7 段、它下面没改的第 9 段相对视口的 top），不看滚动数值。
  //   视口顶上那段原地不动；第 9 段只随第 7 段自己变长而下移（下移量 = 第 7 段增高量），上面屏外的变化一概不顶动画面
  await p.evaluate((fx) => window.send(fx), mkB(false)); await p.waitForTimeout(300);
  const tops = () => f.evaluate(() => { const m = document.querySelector("#main").getBoundingClientRect().top; const q = (n) => document.querySelector(`#doc .sec[data-sec="c"] > :nth-child(${n + 1})`);
    return { keep: Math.round(q(9).getBoundingClientRect().top - m), chg: Math.round(q(7).getBoundingClientRect().top - m), h7: Math.round(q(7).getBoundingClientRect().height), scroll: document.querySelector("#main").scrollTop,
      pIn: (() => { const r = document.querySelector('#doc .sec[data-sec="p"]').getBoundingClientRect(); return r.bottom > m; })() }; });
  await f.evaluate(() => { const t = document.querySelector('#doc .sec[data-sec="c"] > :nth-child(8)'); const m = document.querySelector("#main"); m.scrollTop += t.getBoundingClientRect().top - m.getBoundingClientRect().top - 40; });
  await p.waitForTimeout(800);
  const t0 = await tops();
  await p.evaluate((fx) => window.send(fx), mkB(true));
  await p.evaluate(() => window.marks([{ step: 3, changed: ["c.b3", "c.b7", "c.b12", "c.b15"], added: [], removed: [], related: [] }], 3)); await p.waitForTimeout(800);
  const t1 = await tops();
  const bTr = await f.evaluate(() => [...document.querySelectorAll("#doc .tr")].length);
  ok("B 组：上一级节在屏外", !t0.pIn, t0);
  ok("B 组：上一级节标题字数变了、下一级 4 段改了，视口里的段不跳（元素位置差 ≤ 1px）", Math.abs(t1.chg - t0.chg) <= 1 && Math.abs((t1.keep - t0.keep) - (t1.h7 - t0.h7)) <= 1, { t0, t1 });
  ok("B 组：4 段都留痕", bTr === 4, bTr);
  // 多次修改的标注（施工方 12-03 走查 A、C、E1、E2；引擎按内容对齐算好、宿主转来，渲染器只画）
  const P = ["甲段：项目背景与范围。", "乙段：工期安排共九十天。", "丙段：质量与验收标准。", "丁段：安全文明施工要求。", "戊段：质保期两年。"];
  const one = (paras) => mkN([{ id: "e", level: 1, heading: "总则", paras }]);
  const look = () => f.evaluate(() => { const ks = [...document.querySelectorAll('#doc .sec[data-sec="e"] > *')];
    return ks.map((el) => [el.textContent.slice(0, 2), ["tr", "add", "rm", "rel", "chg"].filter((c) => el.classList.contains(c)).join("+"), el.title || ""]); });
  async function step(paras, marks, upto) { await p.evaluate((fx) => window.send(fx), one(paras)); await p.evaluate(([m, u]) => window.marks(m, u), [marks, upto]); await p.waitForTimeout(250); return look(); }
  await p.evaluate((fx) => window.send(fx), one(P)); await p.waitForTimeout(300);
  let L = await step([P[0], "乙段：工期安排共九十天，其中雨季顺延十天。", ...P.slice(2)], [{ step: 2, changed: ["e.b2"], added: [], removed: [], related: [] }], 2);
  ok("A：同段改了 ⟹ 只这一段“改”", JSON.stringify(L.map((x) => x[1].replace("+chg", ""))) === JSON.stringify(["", "", "tr", "", "", ""]), L);
  L = await step([P[0], "乙1", "乙2", "乙3", ...P.slice(2)], [{ step: 3, changed: ["e.b2"], added: ["e.b3", "e.b4"], removed: [], related: [] }], 3);
  ok("C：一段改成三段 ⟹ 1 段“改”、2 段“加”，后面的不标", JSON.stringify(L.map((x) => x[1].replace("+chg", ""))) === JSON.stringify(["", "", "tr", "tr+add", "tr+add", "", "", ""]), L);
  await p.evaluate((fx) => window.send(fx), one(P)); await p.waitForTimeout(200);
  L = await step([P[0], "新段：增加环保措施。", P[1], P[2], P[3]], [{ step: 4, changed: [], added: ["e.b2"], removed: [{ section: "e", after: "e.b5", n: 1 }], related: ["e.b4"] }], 4);
  ok("E1：中间加一段 ⟹ 只它“加”；末尾删一段 ⟹ 末块下沿“删”；挪了编号的段不标", JSON.stringify(L.map((x) => x[1].replace("+chg", ""))) === JSON.stringify(["", "", "tr+add", "", "rel", "rm"]), L);
  ok("E1：悬停句（删、引用了）", L[5][2] === "这里删了 1 段" && L[4][2] === "第 4 次修改引用了这一段", L);
  // 带标注的节不按 content-visibility 裁切，段前的字和细线才看得见（施工方 12-03 走查：原先被裁掉）
  const cv = await p.evaluate(() => { const f = document.getElementById("f").contentDocument; return [...f.querySelectorAll("#doc .sec")].map((s) => [s.dataset.sec, s.classList.contains("mk-sec"), getComputedStyle(s).contentVisibility]); });
  ok("带标注的节不裁切，别的节照旧 auto", cv.some(([id, m, v]) => id === "e" && m && v === "visible") && cv.filter(([id]) => id !== "e").every(([, m, v]) => !m && v === "auto"), cv);
  await p.evaluate((fx) => window.send(fx), one(P)); await p.waitForTimeout(200);
  L = await step([P[0], P[2], P[3], P[4], "新段：附质保承诺书。"], [{ step: 5, changed: [], added: ["e.b5"], removed: [{ section: "e", after: "e.b1", n: 1 }], related: [] }], 5);
  ok("E2：中间删一段 ⟹ 前一块下沿“删”；末尾加一段 ⟹ 只它“加”", JSON.stringify(L.map((x) => x[1].replace("+chg", ""))) === JSON.stringify(["", "rm", "", "", "", "tr+add"]), L);
  await p.evaluate((fx) => window.send(fx), one(P)); await p.waitForTimeout(200);
  L = await step(P.slice(2), [{ step: 6, changed: [], added: [], removed: [{ section: "e", after: null, n: 2 }], related: [] }], 6);
  ok("节首删两段 ⟹ 节标题下沿“删”", L[0][1] === "rm" && L[0][2] === "这里删了 2 段" && L.slice(1).every((x) => !x[1]), L);
  // 闪：新一步到了闪一次；同一步重发（记录后到）只重画、不再闪
  L = await step([P[0], "乙段改。", ...P.slice(2)], [{ step: 7, changed: ["e.b2"], added: [], removed: [], related: [] }], 7);
  const flash1 = L[2][1].includes("chg");
  await p.waitForTimeout(1700);
  await p.evaluate(() => window.marks([{ step: 7, changed: ["e.b2"], added: [], removed: [], related: [] }], 7)); await p.waitForTimeout(100);
  L = await look();
  ok("新一步闪一次；同一步重发不再闪", flash1 && L[2][1] === "tr", { flash1, L });
  // 只画 upto 那一步；空的 steps ⟹ 清掉
  await p.evaluate(() => window.marks([{ step: 6, changed: ["e.b1"], added: [], removed: [], related: [] }, { step: 7, changed: ["e.b3"], added: [], removed: [], related: [] }], 7)); await p.waitForTimeout(100);
  L = await look();
  ok("只画 upto 那一步", L[1][1] === "" && L[3][1] === "tr", L);
  await p.evaluate(() => window.marks([], undefined)); await p.waitForTimeout(100);
  ok("空的 steps ⟹ 标注清掉", (await look()).every((x) => !x[1]));
  ok("空的 steps ⟹ 节恢复 content-visibility:auto", await p.evaluate(() => [...document.getElementById("f").contentDocument.querySelectorAll("#doc .sec")].every((s) => !s.classList.contains("mk-sec") && getComputedStyle(s).contentVisibility === "auto")));
  ok("无页面报错", errs.length === 0, errs);
  console.log(res.join("\n")); await b.close(); process.exit(res.some((x) => x.startsWith("败")) ? 1 : 0);
})();
