"""长文渲染器页面自检（2.4.2：选区）。只读页面文本，不起浏览器；浏览器走查见 tools/check_renderer_select.cjs
（夹具由 tools/make_select_fixtures.py 用 doc.build 跑样例得到）。照 table/tests/test_renderer.py。"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
ENGINE_SAYS = {   # 与引擎局部修改入口（mengosv2 engine/server/local-edits/entry.ts resolveSelection）的回显同字
    "not_editable": "这一处不能单独改。",
    "has_figure": "这一节里有图或表，选具体的段落再问。",
    "cross_section": "一次改一节以内。",
    "mixed": "选中的有文字也有图，一次只能改一种。",
    "one_figure": "一次只能重新生成一张图。",
}


def test_selection_messages_carry_the_engine_selection():
    assert 'type: "mengos.select", handle_id' in PAGE and 'type: "mengos.select_denied", why_not' in PAGE
    # 长文选区 {section, first?, last?}：不带 first 为整节；last 只在多块时带
    assert "kind: next.kind, section: next.section, label: next.label" in PAGE
    assert "...(next.first ? { first: next.first } : {})" in PAGE
    assert "...(next.last && next.last !== next.first ? { last: next.last } : {})" in PAGE
    for h in ('"block:" + b.id', '"section:" + sid'):
        assert h in PAGE, h


def test_denied_sentences_match_the_engine():
    for k, say in ENGINE_SAYS.items():
        assert f'{k}: "{say}",' in PAGE, k


def test_text_kinds_and_figure_rules():
    assert 'const TEXT_KINDS = new Set(["paragraph", "heading", "list", "quote", "code"]);' in PAGE
    assert 'b.kind === "figure" && b.source === "chart"' in PAGE          # 数据图不单独改，与长文里的表同口径
    assert 'kind: "figure", section: sid, first: b.id' in PAGE


def test_blocks_are_matched_to_elements_by_order_and_kind():
    assert "ps.length === list.length && ps.every((el, i) => fits(list[i], el))" in PAGE
    assert 'case "figure": return t === "FIGURE" && el.id === "fig-" + b.figure;' in PAGE


def test_modifiers_add_and_host_messages():
    assert "const additive = e.ctrlKey || e.metaKey || e.shiftKey;" in PAGE
    assert "additive: true" in PAGE
    assert 'm.type === "mengos.open" || m.type === "mengos.close" || m.type === "mengos.busy"' in PAGE


def test_only_full_view_with_blocks_is_pickable():
    assert 'if (Array.isArray(bl) && m.view !== "embed")' in PAGE
    assert 'document.documentElement.classList.toggle("pickable", !!pick.blocks);' in PAGE


def test_samples_blocks_line_up_with_the_view_html():
    """块清单与产出台数据：每节标题之后的顶层元素与该节的块按次序一一对应（渲染器据此把点中的元素对回块 id）。"""
    from html.parser import HTMLParser

    from doc_tool import doc_build

    class Top(HTMLParser):
        VOID = {"hr", "br", "img", "meta", "input", "col", "wbr"}

        def __init__(self):
            super().__init__()
            self.depth, self.tags = 0, []

        def handle_starttag(self, tag, attrs):
            if self.depth == 0:
                self.tags.append((tag, dict(attrs)))
            if tag not in self.VOID:
                self.depth += 1

        def handle_endtag(self, tag):
            if tag not in self.VOID:
                self.depth -= 1

    want = {"paragraph": {"p"}, "list": {"ul", "ol"}, "quote": {"blockquote"}, "code": {"pre"},
            "figure": {"figure"}, "table": {"div"}, "md_table": {"table", "div"}, "hr": {"hr"}}
    import tempfile
    for sample in ("bid_tech", "illustrated", "reading_corner", "brief_en"):
        doc = json.loads((ROOT / "samples" / f"{sample}.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as wd:
            out = doc_build({"doc": doc, "formats": []}, workdir=wd)
            vf = next(f for f in out["files"] if f.get("role") == "document.view")
            view = json.loads((Path(wd) / Path(vf["path"]).name).read_text(encoding="utf-8"))
        for sec in view["sections"]:
            p = Top()
            p.feed(sec["html"])
            blocks = [b for b in out["blocks"] if b["section"] == sec["id"]]
            assert len(p.tags) == len(blocks), (sample, sec["id"])
            for (tag, attrs), b in zip(p.tags, blocks):
                if b["kind"] == "heading":
                    assert re.fullmatch(r"h[1-6]", tag), (sample, b["id"])
                elif b["kind"] in want:
                    assert tag in want[b["kind"]], (sample, b["id"], tag)
                if b["kind"] == "figure":
                    assert attrs.get("id") == f"fig-{b['figure']}", (sample, b["id"])


def test_drag_inside_one_block_sends_a_range_not_the_words():
    """2.4.3：一段里拖选 = 这一段 + 区间（码点，起含止不含）；消息只带区间，划出的字由引擎按区间从原文切。"""
    assert '$("#doc").addEventListener("mouseup", drag);' in PAGE
    assert "...(next.range ? { range: next.range } : {})" in PAGE
    assert "range: got.range, dom: r.cloneRange()" in PAGE
    assert "words:" not in PAGE.split("function emit(")[1].split("function choose(")[0]   # emit 不发划出的字
    assert 'pick.src.set(s.id, Array.from(s.body.replace(' in PAGE                      # 原文按码点，与引擎 sliceCodePoints 同口径


def test_drag_snapping_rules():
    assert 'if (a.sec !== z.sec) { ts.removeAllRanges(); return deny("cross_section", z.part); }' in PAGE
    assert "return emit(span(sid, list, i0, i1), z.part, false);" in PAGE                # 跨段 = 那几段
    assert "划满整段 = 整段" in PAGE


def test_words_are_drawn_and_flicker_while_busy():
    assert "::highlight(doc-pick)" in PAGE and "::highlight(doc-flick)" in PAGE
    assert 'matchMedia("(prefers-reduced-motion: reduce)")' in PAGE


def test_in_place_rerender_is_declared_and_keeps_unchanged_sections():
    assert 'post({ type: "mengos.ready", views: ["full", "embed"], rerender: "in_place" });' in PAGE
    assert "headOf(old) !== headOf(v) || secIds(old) !== secIds(v)) return false;" in PAGE
    assert "if (was) { state.view = v; paint(); return; }" in PAGE
    assert ".doc .sec > .tr::before" in PAGE and '.doc .sec > .chg' in PAGE


def test_change_marks_come_from_the_host_not_computed_here():
    # 改动标注照宿主转来的 mengos.marks 画（渲染器契约可选消息；引擎按内容对齐算好），本渲染器不按块哈希自己比
    assert 'if (m.type === "mengos.marks") onMarks(m);' in PAGE
    assert "markChanged" not in PAGE and "b.hash" not in PAGE
    assert "const st = steps.find((x) => x && x.step === m.upto);" in PAGE      # 只画 upto 那一步
    assert '.doc .sec > .tr.add::before { content: "加"; }' in PAGE and 'content: "删"' in PAGE and ".doc .sec > .rel::after" in PAGE
