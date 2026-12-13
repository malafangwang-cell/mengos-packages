"""渲染器页面自检（2.6.2：按需绘制、上下文丢失可恢复、不取外网资源；2.6.3：Ctrl / ⌘ 加选）。只读页面文本，不起浏览器。"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
BEGIN, END = "<!-- vendor:begin -->", "<!-- vendor:end -->"


def _own_code() -> str:
    """页面里除内联库以外的部分。"""
    b, e = PAGE.index(BEGIN), PAGE.index(END)
    return PAGE[:b] + PAGE[e:]


def test_no_external_resources():
    # 字体、样式表、脚本都不从外网取：连不上时外链样式表会挡住发 mengos.ready 的脚本，外链脚本会让三维区空白
    own = _own_code()
    assert not re.search(r"<link\b", own, re.I)
    assert not re.search(r"""\b(?:src|href)\s*=\s*["']?(?:https?:)?//""", own, re.I)
    assert not re.search(r"@import|url\(\s*[\"']?(?:https?:)?//", own, re.I)
    assert 'type="importmap"' not in own
    for host in ("googleapis", "gstatic", "jsdelivr", "cdnjs", "unpkg"):
        assert host not in own, host


def test_ready_is_posted_before_any_other_script():
    first_script = PAGE.index("<script")
    assert PAGE.index('type: "mengos.ready"') < PAGE.index("</script>", first_script)


def test_render_on_demand():
    own = _own_code()
    assert "function loop()" not in own and "requestAnimationFrame(loop)" not in own
    # 只有 requestRender（合并同帧请求）、悬停拾取、改动标注闪一下（起、续各一处，闪完即停）、
    # 漫游（2.9.0：只在方向键或视口方向键按着时逐帧走，起、续各一处，松手即停）用 requestAnimationFrame
    assert own.count("requestAnimationFrame(") == 6
    assert "if (!state.walk || !walk.keys.size) return;" in own
    assert 'controls.addEventListener("change", requestRender)' in own
    assert "preserveDrawingBuffer: true" not in own


def test_context_loss_is_handled():
    own = _own_code()
    assert 'addEventListener("webglcontextlost", onContextLost)' in own
    assert 'addEventListener("webglcontextrestored", onContextRestored)' in own
    assert re.search(r"function onContextLost\(e\) \{\s*e\.preventDefault\(\);", own)


def test_vendor_block_matches_its_recorded_hashes():
    b, e = PAGE.index(BEGIN), PAGE.index(END)
    block = PAGE[b:e]
    scripts = re.findall(r"<script>(.*?)</script>", block, re.S)
    assert len(scripts) == 2
    jszip, three = scripts
    assert f"jszip {hashlib.sha256(jszip.encode()).hexdigest()}" in block
    assert f"three {hashlib.sha256(three.encode()).hexdigest()}" in block
    assert "three@0.170.0" in three and "JSZip v3.10.1" in jszip


# ---- 2.6.3：Ctrl / ⌘ 加选（mengosv2 立法者 11-18：多处选区修饰键为 Ctrl / ⌘，计划面板 Shift 照旧；三维也能加选） ----

def test_view_click_passes_ctrl_or_meta():
    own = _own_code()
    assert "{ x: Math.round(e.clientX), y: Math.round(e.clientY) }, e.ctrlKey || e.metaKey);" in own


def test_view_pick_adds_up_to_max_with_modifier():
    own = _own_code()
    body = own[own.index("async function pickFromView(fid, face, anchor, add = false)"):own.index("async function pickFromPlan(")]
    assert "if (add && fid)" in body
    assert "state.sels.length < MAX_SELS" in body
    assert "additive: true" in body


def test_plan_click_treats_ctrl_meta_like_shift():
    own = _own_code()
    assert "pickFromPlan(pl, e.shiftKey, e.ctrlKey || e.metaKey)" in own
    body = own[own.index("async function pickFromPlan(row, shift, mod = false)"):own.index("async function select(")]
    assert "const multi = shift || mod;" in body
    assert "sendSelect({ anchor, ...(multi ? { additive: true } : {}) });" in body


def test_hint_names_ctrl_and_cmd():
    assert "按住 Ctrl（Mac 上 ⌘）点模型或点行可以加选" in _own_code()


def test_marks_kept_until_the_part_loads_and_only_current_step_flashes():
    # 施工方 12-03 走查：mengos.marks 紧跟 mengos.render 到，零件还没载完就被丢掉。现先记下，载完着色时照用
    own = _own_code()
    hook = own[own.index("window.__mg.onHost = (m) =>"):]
    hook = hook[:hook.index("\n};")]
    assert 'if (m.type === "mengos.marks") state.marks =' in hook
    assert hook.index("state.marks =") < hook.index("if (state.part) onHost(m)")
    # Richard 2026-12-03：只显示当前一步，闪烁而已——不按步分色、不累计
    assert "PAL" not in own and "--early" not in own
    assert 'function stepColor() { return css("--zhu"); }' in own
    assert "steps.find((x) => x.step === upto)" in own
    # 同一步只闪一次；减少动效时不闪
    flash = own[own.index("function flashMarks()"):]
    flash = flash[:flash.index("\nfunction ")]
    assert "state.flashed === key" in flash and "reducedMotion()" in flash


def test_marks_arriving_before_the_module_script_are_buffered():
    # 施工方 12-03 第二轮：主脚本是 module，文档解析完才跑；宿主收到 ready 就同一毫秒发 render 与 marks。
    # 早到的那段脚本须像 render 一样把 marks 存下，主脚本就绪时补交（运行走查见 tools/check_renderer_marks.cjs）
    early = PAGE[PAGE.index("<script>"):PAGE.index("</script>")]
    assert 'if (m.type === "mengos.marks") window.__mg.marks = m;' in early
    own = _own_code()
    assert "if (window.__mg.marks) window.__mg.onHost(window.__mg.marks);" in own
    assert own.index("window.__mg.onHost = (m) =>") < own.index("if (window.__mg.marks) window.__mg.onHost(window.__mg.marks);")


# ---- 2.8.1：选中后页面不跳（负责人 12-07：选中以后停在原地，先显示这个位置叫什么、有哪些参数） ----

def _pick_from_view() -> str:
    own = _own_code()
    return own[own.index("async function pickFromView(fid, face, anchor, add = false)"):own.index("async function pickFromPlan(")]


def test_view_pick_does_not_scroll_the_page_or_switch_tab():
    body = _pick_from_view()
    assert "scrollIntoView" not in body
    assert 'setTab("plan")' not in body
    assert "revealInPane(" in body


def test_no_scroll_into_view_anywhere_in_selection():
    own = _own_code()
    assert "scrollIntoView" not in own


def test_reveal_only_scrolls_the_pane_itself():
    own = _own_code()
    body = own[own.index("function revealInPane(el)"):own.index("async function pickFromView(")]
    assert "pane.scrollHeight <= pane.clientHeight) return;" in body
    assert "pane.scrollTop" in body
    assert "window.scroll" not in body and "scrollIntoView" not in body


def test_pick_card_shows_name_and_params_also_in_host():
    own = _own_code()
    assert ':root[data-chrome="host"] .hud .pick { display: none; }' not in own
    assert '<span class="args">${esc(argsOf(g))}</span>' in own
    body = own[own.index("function argsOf(g)"):own.index("function revealInPane(el)")]
    assert 'split("#")[0]' in body


# ---------------- 2.9.0：零件与装配体共用一页，契约 0.4，分享视图（架构组 2026-12-08 21:04 定） ----------------
import json

MANIFEST = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
TYPES = {t["name"]: t for t in MANIFEST["types"]}


def test_ready_declares_04_and_accepts_01_to_04():
    assert 'type: "mengos.ready", contract: "0.4"' in PAGE
    assert '["0.1", "0.2", "0.3", "0.4"].includes(m.contract)' in PAGE
    assert 'contract: window.__mg.contract || "0.4"' in PAGE     # 回发带协商定的版本


def test_one_renderer_for_parts_and_assemblies():
    assert "renderer" in TYPES["cad_model"] and "renderer" not in TYPES["cad_part"] and "renderer" not in TYPES["cad_assembly"]
    assert not (ROOT / "renderer" / "assembly").exists()


def test_share_declarations_list_only_delivery_roles():
    engineering = {"model.view.work", "assembly.instances", "assembly.checks", "assembly.params.derived", "assembly.plan", "assembly.contracts"}
    for name in ("cad_part", "cad_assembly"):
        sh = TYPES[name]["share"]
        assert set(sh) == {"view_roles"}, name                           # 分享只看不下载（21:55 重签）：STEP、DXF 等产品文件不进分享
        for k, items in sh.items():
            assert items and all(set(x) <= {"role", "media_type"} and x["role"] not in engineering for x in items), (name, k)


def test_share_view_sends_no_select_and_no_actions():
    own = _own_code()
    assert 'const obj = !share && msg.object' in own                  # 分享页 object 为 null，只靠文件画
    assert "if (state.share) return;" in own                          # 点三维不发选中
    assert "if (!state.share && msg.contract !== \"0.1\") post({ type: \"mengos.actions\"" in own
    assert 'partShare: [["drawing", "三视图"]]' in own and '"files"' not in own.split("asmShare:")[1].split("]],")[0]


def test_assembly_side_panel_reads_only_delivery_files():
    own = _own_code()
    for role in ("table.bom", "assembly.checks.summary", "assembly.params"):
        assert f'byRole("{role}")' in own
    assert "pf.params" in own and "source" not in own.split("function adoptAsm")[1].split("function adopt(")[0].replace("来历", "").replace("{params, source?}", "")
    assert "<details class=\"params\">" in own and "<details class=\"params\" open" not in own   # 方案参数默认折叠


def test_walk_and_effects():
    own = _own_code()
    assert '"ArrowUp": "f"' in own.replace("ArrowUp:", '"ArrowUp":') and "function blocked(" in own   # 方向键漫游，碰到零件停下
    # 2.9.6：装配体样式下 controls 管的就是 pcam，漫游时不能再调 controls.update（会把视线拉回环视中心，左右键、拖动都无效）
    assert "if (!state.walk) controls.update();" in own.split("function draw()")[1].split("\n}")[0]
    assert "walk.yaw += (e.clientX - look[0])" in own and "walk.pitch + (e.clientY - look[1])" in own   # 拖动画面跟手指走，与环视同向
    assert "THREE.ACESFilmicToneMapping" in own and "THREE.PCFSoftShadowMap" in own and "new RoomEnvironment()" in own
    assert 'id="sidebtn"' in own and ".main.wide .inspect { display: none; }" in own      # 侧栏可收起
