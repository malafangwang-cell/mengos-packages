"""本地模拟宿主（自测用，不进 lock）：照渲染器契约 §3 装进 sandbox iframe（srcdoc 前注入 CSP），等 mengos.ready 后发 mengos.render。

用法：host_sim.py WORKDIR RECEIPT.json OUT.html TYPE [full|embed] [light|dark] [share]
- RECEIPT.json 是 {args, output}（工具入参与回执），文件在 WORKDIR 里；TYPE 是 cad_part 或 cad_assembly。
- 产出台：object 为整份回执，发全部文件；share：照契约 §4.6，object 为 null，只发包清单里该类型 share.view_roles 选出的、
  不是工程档的文件，formats 为空。
宿主发来与渲染器回发的消息都记在页面的 #log 里。"""
import base64
import json
import os
import sys

od, receipt, out, typ = sys.argv[1:5]
view = sys.argv[5] if len(sys.argv) > 5 else "full"
theme = sys.argv[6] if len(sys.argv) > 6 else "light"
share = "share" in sys.argv[7:]
H = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(H, "..", "mengos-package.json"), encoding="utf-8"))
T = {t["name"]: t for t in M["types"]}
rec = json.load(open(receipt, encoding="utf-8"))
items = rec["output"]["files"]
if share:
    t = T[typ]
    while "share" not in t:
        t = T[t["parent"]]
    vr = t["share"]["view_roles"]
    items = [f for f in items if f.get("tier") != "engineering"
             and any(r["role"] == f["role"] and r.get("media_type", f["media_type"]) == f["media_type"] for r in vr)]
files = [{"role": r["role"], "path": r["path"], "media_type": r["media_type"], "hash": r["sha256"],
          "b64": base64.b64encode(open(os.path.join(od, r["path"]), "rb").read()).decode()} for r in items]
csp = ("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://unpkg.com; "
       "style-src 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; font-src https://fonts.gstatic.com data:; "
       "img-src data: blob:; media-src data: blob:; connect-src data: blob: https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com; worker-src blob:;")
doc = f'<meta http-equiv="Content-Security-Policy" content="{csp}">' + open(os.path.join(H, "index.html"), encoding="utf-8").read()
obj = None if share else rec
artifact = {"type": typ, "title": rec["output"]["name"]} if share else {"type": typ, "target": rec["output"]["name"], "artifact_id": "a1", "run_id": "r1"}
page = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;height:100%}iframe{border:0;width:100%;height:100%}</style></head><body>
<button id="act" hidden style="position:fixed;right:8px;bottom:8px;z-index:9">效果图（模拟宿主菜单）</button>
<iframe id="f" sandbox="allow-scripts allow-downloads"></iframe><pre id="log" style="display:none"></pre>
<script>
const F = __FILES__, VIEW = "__VIEW__", THEME = "__THEME__", SHARE = __SHARE__, OBJ = __OBJ__, ART = __ART__;
const f = document.getElementById('f'), log = document.getElementById('log');
f.srcdoc = __DOC__;
addEventListener('message', e => {
  if (e.source !== f.contentWindow) return; const m = e.data; log.textContent += JSON.stringify(m) + "\\n";
  if (m.type === 'mengos.actions') { const b = document.getElementById('act'); b.hidden = !m.actions.length;
    b.onclick = () => f.contentWindow.postMessage({type: 'mengos.action', id: m.actions[0].id, contract: m.contract}, '*'); }
  if (m.type === 'mengos.ready') {
    const files = F.map(x => { const b = atob(x.b64), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
      return {role: x.role, path: x.path, media_type: x.media_type, hash: x.hash, bytes: u.buffer}; });
    const msg = {type: 'mengos.render', contract: m.contract, view: VIEW, theme: THEME, locale: 'zh-CN', artifact: ART, object: OBJ, files,
                 formats: SHARE ? [] : ['stl', '3mf'], chrome: 'host'};
    if (SHARE) msg.audience = 'share';
    f.contentWindow.postMessage(msg, '*', files.map(x => x.bytes));
    log.textContent += "SENT " + files.map(x => x.role).join(",") + "\\n";
  }
});
</script></body></html>"""
page = (page.replace("__FILES__", json.dumps(files)).replace("__VIEW__", view).replace("__THEME__", theme)
        .replace("__SHARE__", "true" if share else "false").replace("__OBJ__", json.dumps(obj, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__ART__", json.dumps(artifact, ensure_ascii=False)).replace("__DOC__", json.dumps(doc).replace("</", "<\\/")))
open(out, "w", encoding="utf-8").write(page)
print(out, len(page))
