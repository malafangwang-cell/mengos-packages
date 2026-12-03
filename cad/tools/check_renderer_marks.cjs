// CAD 渲染器走查：mengos.marks 与 mengos.render 同一毫秒到（宿主一收到 mengos.ready 就连发两条，渲染器主脚本还没就绪），标注不能丢。
// 施工方 12-03 第二轮：原先早到的那段脚本只存 render、不存 marks，8 次里 8 次标不出来。用法：node tools/check_renderer_marks.cjs [renderer/index.html]
//   需要 playwright（不在包的依赖里，只给施工方本机用）。这里不载零件，只看标注有没有收下；三维里的着色与闪一下在真零件上看。
const { chromium } = require(process.env.PLAYWRIGHT || "playwright"); const fs = require("fs"), path = require("path");
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, "..", "renderer", "index.html"), "utf8");
const res = []; const ok = (n, c, x) => res.push(`${c ? "过" : "败"} ${n}${c ? "" : " " + JSON.stringify(x)}`);
const MARKS = { type: "mengos.marks", contract: "0.1", steps: [{ step: 1, changed: ["boss"], followed: ["fl"], param_diffs: [{ name: "boss", param: "d", before: "60", after: "70" }] }], upto: 1 };
(async () => {
  const b = await chromium.launch();
  for (let round = 1; round <= 3; round++) {
    const p = await b.newPage();
    // 宿主照主站 RendererFrame 的做法：收到 ready 就在同一个回调里连发 render 与 marks
    await p.setContent(`<iframe id="f" style="width:900px;height:600px;border:0"></iframe><script>window.sent=0;
      addEventListener("message",(e)=>{ if(e.data&&e.data.type==="mengos.ready"){ const w=document.getElementById("f").contentWindow;
        w.postMessage({type:"mengos.render",contract:"0.1",view:"full",theme:"light",chrome:"host",object:{},files:[],formats:[]},"*");
        w.postMessage(${JSON.stringify(MARKS)},"*"); window.sent=performance.now(); } });
      document.getElementById("f").srcdoc=${JSON.stringify(html).replace(/<\//g, "<\\/")};</script>`);
    await p.waitForFunction(() => window.sent > 0);
    const f = p.frames()[1];
    await f.waitForFunction(() => typeof window.__mg.marksNow === "function", null, { timeout: 15000 });
    const got = await f.evaluate(() => window.__mg.marksNow());
    ok(`第 ${round} 次：与 render 同一毫秒到的 marks 收下了（upto 1、boss 改了）`, got && got.upto === 1 && got.steps[0].changed[0] === "boss", got);
    await p.close();
  }
  await b.close();
  console.log(res.join("\n"));
  process.exit(res.every((r) => r.startsWith("过")) ? 0 : 1);
})();
