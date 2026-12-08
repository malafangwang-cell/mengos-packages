"""本地模拟宿主（自测用，不进 lock）：照渲染器契约 §3 装进 sandbox iframe（srcdoc 前注入 CSP），等 mengos.ready 后发 mengos.render。
只给看用的五个文件（同类型 share 声明的 view_roles）。用法：
  host_sim.py WORKDIR RECEIPT.json OUT.html [full|embed] [light|dark] [share]
RECEIPT.json 是 cad.assemble 的回执（{ok, output}），文件在 WORKDIR 里。"""
import base64, json, os, sys
od, receipt, out = sys.argv[1:4]
view = sys.argv[4] if len(sys.argv) > 4 else "full"
theme = sys.argv[5] if len(sys.argv) > 5 else "light"
share = "share" in sys.argv[6:]
H = os.path.dirname(os.path.abspath(__file__))
roles = json.load(open(receipt, encoding="utf-8"))["output"]["files"]
VIEW = {("model.view", None), ("drawing", "image/svg+xml"), ("table.bom", None), ("assembly.params", None), ("assembly.checks.summary", None)}
files = [{"role": r["role"], "path": r["path"], "media_type": r["media_type"], "hash": r["sha256"],
          "b64": base64.b64encode(open(os.path.join(od, r["path"]), "rb").read()).decode()}
         for r in roles if ((r["role"], None) in VIEW or (r["role"], r["media_type"]) in VIEW) and r["tier"] == "delivery"]
csp = ("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://unpkg.com; "
       "style-src 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; font-src https://fonts.gstatic.com data:; "
       "img-src data: blob:; media-src data: blob:; connect-src data: blob: https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com; worker-src blob:;")
r = open(os.path.join(H, "index.html"), encoding="utf-8").read()
doc = f'<meta http-equiv="Content-Security-Policy" content="{csp}">' + r
page = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;height:100%}iframe{border:0;width:100%;height:100%}</style></head><body>
<iframe id="f" sandbox="allow-scripts allow-downloads"></iframe><pre id="log" style="display:none"></pre>
<script>
const F = __FILES__, VIEW = "__VIEW__", THEME = "__THEME__", SHARE = __SHARE__;
const f = document.getElementById('f'), log = document.getElementById('log');
f.srcdoc = __DOC__;
let contract = null;
addEventListener('message', e => {
  if (e.source !== f.contentWindow) return; const m = e.data; log.textContent += JSON.stringify(m) + "\\n";
  if (m.type === 'mengos.ready'){ contract = m.contract; try {
    const files = F.map(x => { const b = atob(x.b64), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
      return {role: x.role, path: x.path, media_type: x.media_type, hash: x.hash, bytes: u.buffer}; });
    const msg = {type: 'mengos.render', contract, view: VIEW, theme: THEME, locale: 'zh-CN', artifact: SHARE ? {type: 'cad_assembly', title: 'share'} : {type: 'cad_assembly'}, object: SHARE ? null : {}, files, formats: [], chrome: 'host'};
    if (SHARE) msg.audience = 'share';
    f.contentWindow.postMessage(msg, '*', files.map(x => x.bytes)); log.textContent += "sent|"; } catch(err){ log.textContent += "HOSTERR " + err + "|"; } }
});
</script></body></html>"""
page = (page.replace("__FILES__", json.dumps(files)).replace("__VIEW__", view).replace("__THEME__", theme)
        .replace("__SHARE__", "true" if share else "false").replace("__DOC__", json.dumps(doc).replace("</", "<\\/")))
open(out, "w", encoding="utf-8").write(page)
print(out, len(page))
