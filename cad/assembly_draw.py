"""装配三视图（分图层、带视图标题与尺寸链）：cad.assemble 在给了 views、dims，或摆位行写了 layer=、group= 时用。

做法：每种零件按实例的转动各做一次正投影消隐（同一零件同一转动只算一次），按实例的位置平移到视图里；
件与件之间不互相遮挡（每个件只消自己的隐藏线）。每个件在 DXF 里是一个图块插入，图层取摆位行的 layer=（不写为“0”）；
所以读图能按图块数出每种件的根数。SVG 与 DXF 出自同一份图面数据，内容相同。

视图种类：front（从前往后看，横 x 竖 z）、top（从上往下看，横 x 竖 y）、side（从左往右看，横 -y 竖 z），第一角画法。
排布：front、top 视图从上到下排在第一列（同一列横向对齐，主视与俯视长对正）；side 视图排在第二列，与第一幅对齐（高平齐）。
尺寸链：dims 每行一条，位置按坐标从小到大排，标相邻两个之间的距离；位置三个或更多时再标一道总长。
确定性：坐标取到 0.001 mm，图块按（零件、转动、视图）首次出现的先后编号；DXF 用 ezdxf 的固定元数据并把 CLASSES 段按类名排序。
"""
from __future__ import annotations

import io
import math
import re

KIND_SPEC = {"front": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
             "top": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
             "side": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0))}
KIND_AXES = {"front": ("x", "z"), "top": ("x", "y"), "side": ("y", "z")}
KIND_WORD = {"front": "主视", "top": "俯视", "side": "侧视"}
DEFAULT_VIEWS = [("主视图", "front", None), ("俯视图", "top", None), ("侧视图", "side", None)]
AXIS_IX = {"x": 0, "y": 1, "z": 2}
TITLE_RE = re.compile(r"[^\s|]{1,32}")
LABEL_MAX = 16
FONT = "Noto Sans CJK SC, Source Han Sans SC, PingFang SC, Microsoft YaHei, sans-serif"


class DrawError(Exception):
    pass


def r3(x):
    v = round(float(x), 3) + 0.0
    return 0.0 if v == 0 else v


# ---------------------------------------------------------------- 入参：views、dims
def parse_views(text, groups_in_layout):
    """→ [(标题, 视图种类, 组名列表或 None)]；text 为 None 时给缺省三幅。"""
    if text is None:
        return list(DEFAULT_VIEWS)
    out, titles = [], set()
    lines = [(k, ln) for k, ln in enumerate(text.split("\n"), 1) if ln.split("#", 1)[0].strip()]
    if len(lines) > 12:
        raise DrawError("views 至多 12 幅")
    if not lines:
        raise DrawError("views 第 1 行：视图写 front、top 或 side")
    for k, ln in lines:
        toks = ln.split("#", 1)[0].split()
        if len(toks) < 2 or toks[1] not in KIND_SPEC:
            raise DrawError(f"views 第 {k} 行：视图写 front、top 或 side")
        title = toks[0]
        if not TITLE_RE.fullmatch(title):
            raise DrawError(f"views 第 {k} 行：标题“{title}”中间不能有空格，至多 32 个字")
        if title in titles:
            raise DrawError(f"views 第 {k} 行：标题“{title}”已经用过")
        titles.add(title)
        gs = toks[2:]
        for g in gs:
            if g not in groups_in_layout:
                raise DrawError(f"views 第 {k} 行：组“{g}”在摆位表里没有")
        out.append((title, toks[1], gs or None))
    return out


def parse_dims(text, views, rows):
    """→ [(视图下标, 轴, [(位置名, 世界坐标)], 标签或 None, 条号)]。rows: 行名 → [实例…]（一行摆了多处的，每处各算）。"""
    if not text:
        return []
    by_title = {v[0]: i for i, v in enumerate(views)}
    by_kind = {}
    for i, v in enumerate(views):
        by_kind.setdefault(v[1], i)
    out = []
    lines = [ln for ln in text.split("\n") if ln.split("#", 1)[0].strip()]
    if len(lines) > 20:
        raise DrawError("dims 至多 20 条")
    for n, ln in enumerate(lines, 1):
        toks = ln.split("#", 1)[0].split()
        label = None
        if toks and toks[-1].startswith("label="):
            label = toks.pop()[6:]
            if not label or len(label) > LABEL_MAX:
                raise DrawError(f"dims 第 {n} 条：label= 后面要有文字，中间没有空格，至多 {LABEL_MAX} 个字")
        if not toks:
            raise DrawError(f"dims 第 {n} 条：视图写 front、top、side，或 views 里的一幅标题")
        vname = toks[0]
        if vname in by_title:
            vi = by_title[vname]
        elif vname in KIND_SPEC and vname in by_kind and not any(v[0] == vname for v in views):
            vi = by_kind[vname]
        else:
            raise DrawError(f"dims 第 {n} 条：视图写 front、top、side，或 views 里的一幅标题")
        kind = views[vi][1]
        if len(toks) < 2 or toks[1] not in KIND_AXES[kind]:
            a, b = KIND_AXES[kind]
            raise DrawError(f"dims 第 {n} 条：{vname} 这一幅只能写 {a} 或 {b}")
        axis = toks[1]
        pos = []
        for ref in toks[2:]:
            base, end = ref, None
            if ref.endswith(".min") or ref.endswith(".max"):
                base, end = ref[:-4], ref[-3:]
            insts = rows.get(base)
            if insts is None:
                raise DrawError(f"dims 第 {n} 条：“{base}”不是摆位表里的行名")
            groups = views[vi][2]
            for inst in insts:
                if groups is not None and inst.group not in groups:
                    raise DrawError(f"dims 第 {n} 条：行“{base}”不在“{views[vi][0]}”这一幅所画的组里")
                ix = AXIS_IX[axis]
                if end is None:
                    c = inst.pose.t[ix]
                else:
                    lo, hi = inst.bbox
                    c = lo[ix] if end == "min" else hi[ix]
                pos.append((ref, r3(c)))
        if len(pos) < 2:
            raise DrawError(f"dims 第 {n} 条：至少要有两个位置")
        out.append((vi, axis, pos, label, n))
    return out


# ---------------------------------------------------------------- 投影
def _poly_of_edge(e, step):
    from build123d import GeomType
    if e.geom_type == GeomType.LINE:
        a, b = e.start_point(), e.end_point()
        return [(a.X, a.Y), (b.X, b.Y)]
    n = max(8, min(96, int(math.ceil(e.length / step)) if step > 0 else 16))
    pts = []
    for i in range(n + 1):
        p = e.position_at(i / n)
        pts.append((p.X, p.Y))
    return pts


class _Proj:
    def __init__(self):
        self.cache = {}

    def frame(self, kind):
        import geometry
        from build123d import Box
        _, _, proj, _ = geometry._hlr(Box(1, 1, 1), tuple(v * 1000 for v in KIND_SPEC[kind][0]), KIND_SPEC[kind][1], (0, 0, 0))
        o = proj((0, 0, 0))
        return [tuple(proj(e)[j] - o[j] for j in range(2)) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

    def polylines(self, part, R, kind, step):
        """零件按转动 R（无平移）投影后的可见线，局部 2D 坐标。"""
        key = (part.id, R, kind)
        if key not in self.cache:
            import geometry
            from build123d import Compound
            from assembly import Pose, _occ_loc
            shape = Compound(part.res.part.wrapped.Moved(_occ_loc(Pose(R))))
            D = 1e6
            vis, _, _, _ = geometry._hlr(shape, tuple(v * D for v in KIND_SPEC[kind][0]), KIND_SPEC[kind][1], (0, 0, 0))
            lines = []
            for e in vis:
                pl = [(r3(x), r3(y)) for x, y in _poly_of_edge(e, step)]
                if len(pl) >= 2 and any(p != pl[0] for p in pl):
                    lines.append(tuple(pl))
            self.cache[key] = sorted(set(lines))
        return self.cache[key]


# ---------------------------------------------------------------- 图面
def build(L, views, dims_text):
    """→ 图面数据 {views: [...], blocks: {...}, text_h, line_w, extent}。"""
    rows = {}
    for inst in L.insts:
        rows.setdefault(inst.source or inst.row, []).append(inst)
        if inst.source:
            rows.setdefault(inst.row, []).append(inst)
    dims = parse_dims(dims_text, views, rows)
    P = _Proj()
    frames = {k: P.frame(k) for k in {v[1] for v in views}}
    lo = [min(i.bbox[0][j] for i in L.insts) for j in range(3)]
    hi = [max(i.bbox[1][j] for i in L.insts) for j in range(3)]
    extent = max(hi[j] - lo[j] for j in range(3)) or 1.0
    step = extent / 400
    H = max(2.5, extent / 90)                 # 字高随图幅定
    blocks, order = {}, []
    out_views = []
    for vi, (title, kind, groups) in enumerate(views):
        F = frames[kind]
        items = []
        for inst in L.insts:
            if groups is not None and inst.group not in groups:
                continue
            key = (inst.part.id, inst.pose.R, kind)
            if key not in blocks:
                n = sum(1 for k in order if k[0] == inst.part.id and k[2] == kind) + 1
                blocks[key] = {"name": f"{inst.part.id}-{KIND_WORD[kind]}-{n}", "lines": P.polylines(inst.part, inst.pose.R, kind, step)}
                order.append(key)
            t = inst.pose.t
            ox = r3(sum(F[j][0] * t[j] for j in range(3)))
            oy = r3(sum(F[j][1] * t[j] for j in range(3)))
            items.append({"block": blocks[key]["name"], "at": (ox, oy), "layer": inst.layer or "0", "row": inst.row})
        ext = {}
        for b in blocks.values():
            if b["name"] not in ext:
                pts = [p for ln in b["lines"] for p in ln] or [(0.0, 0.0)]
                ext[b["name"]] = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        bx = [(ext[it["block"]][0] + it["at"][0], ext[it["block"]][1] + it["at"][1], ext[it["block"]][2] + it["at"][0],
               ext[it["block"]][3] + it["at"][1]) for it in items]
        box = (min(b[0] for b in bx), min(b[1] for b in bx), max(b[2] for b in bx), max(b[3] for b in bx)) if bx else (0.0, 0.0, 1.0, 1.0)
        out_views.append({"title": title, "kind": kind, "items": items, "box": box, "dims": [], "F": F})
    for vi, axis, pos, label, n in dims:
        V = out_views[vi]
        F = V["F"]
        j = AXIS_IX[axis]
        horiz = abs(F[j][0]) > 0.5
        sign = (F[j][0] if horiz else F[j][1])
        pos = sorted(pos, key=lambda p: p[1])
        cs = [c for _, c in pos]
        segs = [(cs[k], cs[k + 1]) for k in range(len(cs) - 1) if cs[k + 1] - cs[k] > 1e-6]
        total = (cs[0], cs[-1]) if len(segs) >= 2 else None
        V["dims"].append({"horiz": horiz, "sign": sign, "segs": segs, "total": total, "label": label, "n": n})
    # 排布：第一列 front、top；第二列 side
    gap = extent * 0.12 + 8 * H

    def dims_margin(V, horiz):
        k = sum(1 + (1 if d["total"] else 0) for d in V["dims"] if d["horiz"] == horiz)
        return k * 3.2 * H
    col1 = [V for V in out_views if V["kind"] != "side"]
    col2 = [V for V in out_views if V["kind"] == "side"]
    y = 0.0
    u1 = -min([V["box"][0] for V in col1], default=0.0) + max([dims_margin(V, False) for V in col1], default=0.0)
    first_v = None
    for V in col1:
        top = V["box"][3] + 3 * H
        V["off"] = (r3(u1), r3(y - top))
        if first_v is None:
            first_v = V["off"][1]
        y = V["off"][1] + V["box"][1] - dims_margin(V, True) - gap
    x2 = max([u1 + V["box"][2] for V in col1], default=0.0) + gap
    u2 = x2 - min([V["box"][0] for V in col2], default=0.0) + max([dims_margin(V, False) for V in col2], default=0.0)
    y = first_v if first_v is not None else 0.0
    for k, V in enumerate(col2):
        V["off"] = (r3(u2), r3(y if k == 0 and col1 else y - V["box"][3] - 3 * H))
        y = V["off"][1] + V["box"][1] - dims_margin(V, True) - gap
    return {"views": out_views, "blocks": {b["name"]: b["lines"] for b in (blocks[k] for k in order)}, "text_h": r3(H),
            "line_w": r3(max(0.25, extent / 2500)), "extent": extent}


def _fmt(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _dim_lines(V, H):
    """尺寸链在图面上的位置（已加视图偏移）：[(p1, p2, 尺寸线所在坐标, 横/竖, 文字)]。"""
    ox, oy = V["off"]
    x0, y0, x1, y1 = V["box"]
    out = []
    kh = kv = 0
    for d in V["dims"]:
        rows = [d["segs"]] + ([[d["total"]]] if d["total"] else [])
        for segs in rows:
            if d["horiz"]:
                kh += 1
                base = oy + y0 - kh * 3.2 * H
                for a, b in segs:
                    ua, ub = sorted((a * d["sign"] + ox, b * d["sign"] + ox))
                    out.append(((ua, oy + y0), (ub, oy + y0), base, "h", d["label"], abs(b - a)))
            else:
                kv += 1
                base = ox + x0 - kv * 3.2 * H
                for a, b in segs:
                    va, vb = sorted((a * d["sign"] + oy, b * d["sign"] + oy))
                    out.append(((ox + x0, va), (ox + x0, vb), base, "v", d["label"], abs(b - a)))
    return out


# ---------------------------------------------------------------- DXF
def to_dxf(D, backref=None):
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    prev = ezdxf.options.write_fixed_meta_data_for_testing
    ezdxf.options.write_fixed_meta_data_for_testing = True
    try:
        doc = ezdxf.new("R2010", setup=True)
        H = D["text_h"]
        layers = sorted({it["layer"] for V in D["views"] for it in V["items"]} - {"0"})
        for name in layers + ["标注", "视图标题", "图框"]:
            if name not in doc.layers:
                doc.layers.add(name)
        for name, lines in D["blocks"].items():
            blk = doc.blocks.new(name)
            for ln in lines:
                blk.add_lwpolyline(list(ln), dxfattribs={"layer": "0"})
        msp = doc.modelspace()
        for V in D["views"]:
            ox, oy = V["off"]
            x0, y0, x1, y1 = V["box"]
            for it in V["items"]:
                msp.add_blockref(it["block"], (r3(it["at"][0] + ox), r3(it["at"][1] + oy)), dxfattribs={"layer": it["layer"]})
            m = 2 * H
            msp.add_lwpolyline([(r3(ox + x0 - m), r3(oy + y0 - m)), (r3(ox + x1 + m), r3(oy + y0 - m)),
                                (r3(ox + x1 + m), r3(oy + y1 + m)), (r3(ox + x0 - m), r3(oy + y1 + m))],
                               close=True, dxfattribs={"layer": "图框"})
            t = msp.add_text(V["title"], height=H * 1.4, dxfattribs={"layer": "视图标题"})
            t.set_placement((r3(ox + (x0 + x1) / 2), r3(oy + y1 + 3 * H)), align=TextEntityAlignment.BOTTOM_CENTER)
            for p1, p2, base, hv, label, _ in _dim_lines(V, H):
                bp = (r3(p1[0]), r3(base)) if hv == "h" else (r3(base), r3(p1[1]))
                dim = msp.add_linear_dim(base=bp, p1=(r3(p1[0]), r3(p1[1])), p2=(r3(p2[0]), r3(p2[1])), angle=0 if hv == "h" else 90,
                                         text=(label or "") + "<>", dxfattribs={"layer": "标注"},
                                         override={"dimtxt": H, "dimasz": H * 0.7, "dimexe": H * 0.4, "dimexo": H * 0.4,
                                                   "dimlfac": 1, "dimdec": 3, "dimzin": 8})
                dim.render()
        if backref:
            doc.header.custom_vars.append("CADX", backref)
        buf = io.StringIO()
        doc.write(buf)
        return sort_dxf_classes(buf.getvalue()).encode("utf-8")
    finally:
        ezdxf.options.write_fixed_meta_data_for_testing = prev


def sort_dxf_classes(text):
    """ezdxf 写 CLASSES 段时各项的先后随进程变（内容相同、字节不同），按类名排序使输出逐字节确定。"""
    lines = text.split("\n")
    try:
        i0 = next(i for i in range(len(lines) - 1) if lines[i].strip() == "2" and lines[i + 1].strip() == "CLASSES")
        i1 = next(i for i in range(i0, len(lines)) if lines[i].strip() == "ENDSEC")
    except StopIteration:
        return text
    body = lines[i0 + 2:i1 - 1]
    blocks, cur = [], []
    for j in range(0, len(body), 2):
        pair = body[j:j + 2]
        if pair[0].strip() == "0" and pair[1].strip() == "CLASS" and cur:
            blocks.append(cur)
            cur = []
        cur += pair
    if cur:
        blocks.append(cur)
    blocks.sort(key=lambda b: b[3].strip() if len(b) > 3 else "")
    return "\n".join(lines[:i0 + 2] + [x for b in blocks for x in b] + lines[i1 - 1:])


# ---------------------------------------------------------------- SVG
def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def to_svg(D, title_lines=()):
    H, lw = D["text_h"], D["line_w"]
    pieces, texts, dims = [], [], []
    xs, ys = [], []
    for V in D["views"]:
        ox, oy = V["off"]
        x0, y0, x1, y1 = V["box"]
        g = []
        for it in V["items"]:
            ax, ay = it["at"][0] + ox, it["at"][1] + oy
            for ln in D["blocks"][it["block"]]:
                g.append("M" + " L".join(f"{_fmt(x + ax)} {_fmt(-(y + ay))}" for x, y in ln))
        pieces.append(f'<g data-view="{_esc(V["title"])}"><path d="{" ".join(g)}"/></g>')
        xs += [ox + x0, ox + x1]
        ys += [oy + y0, oy + y1 + 5 * H]
        texts.append(f'<text x="{_fmt(ox + (x0 + x1) / 2)}" y="{_fmt(-(oy + y1 + 3 * H))}" font-size="{_fmt(H * 1.4)}" '
                     f'text-anchor="middle">{_esc(V["title"])}</text>')
        for p1, p2, base, hv, label, val in _dim_lines(V, H):
            txt = _esc((label or "") + _fmt(val))
            if hv == "h":
                (a, _), (b, _) = p1, p2
                yb = -base
                dims.append(f"M{_fmt(a)} {_fmt(-p1[1])} L{_fmt(a)} {_fmt(yb + H * 0.4)} M{_fmt(b)} {_fmt(-p2[1])} L{_fmt(b)} {_fmt(yb + H * 0.4)} "
                            f"M{_fmt(a)} {_fmt(yb)} L{_fmt(b)} {_fmt(yb)}")
                dims.append(_ticks(a, yb, b, yb, H))
                texts.append(f'<text x="{_fmt((a + b) / 2)}" y="{_fmt(yb - H * 0.3)}" font-size="{_fmt(H)}" text-anchor="middle">{txt}</text>')
                ys.append(base - H)
            else:
                (_, a), (_, b) = p1, p2
                xb = base
                dims.append(f"M{_fmt(p1[0])} {_fmt(-a)} L{_fmt(xb - H * 0.4)} {_fmt(-a)} M{_fmt(p2[0])} {_fmt(-b)} L{_fmt(xb - H * 0.4)} {_fmt(-b)} "
                            f"M{_fmt(xb)} {_fmt(-a)} L{_fmt(xb)} {_fmt(-b)}")
                dims.append(_ticks(xb, -a, xb, -b, H))
                cy = -(a + b) / 2
                texts.append(f'<text x="{_fmt(xb - H * 0.3)}" y="{_fmt(cy)}" font-size="{_fmt(H)}" text-anchor="middle" '
                             f'transform="rotate(-90 {_fmt(xb - H * 0.3)} {_fmt(cy)})">{txt}</text>')
                xs.append(base - 2 * H)
    m = 4 * H
    X0, X1 = min(xs) - m, max(xs) + m
    Y0, Y1 = -max(ys) - m, -min(ys) + m + len(title_lines) * 1.6 * H
    for i, t in enumerate(title_lines):
        texts.append(f'<text x="{_fmt(X0 + m)}" y="{_fmt(-min(ys) + m * 0.5 + (i + 1) * 1.5 * H)}" font-size="{_fmt(H)}">{_esc(t)}</text>')
    w, h = X1 - X0, Y1 - Y0
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(w)}mm" height="{_fmt(h)}mm" '
           f'viewBox="{_fmt(X0)} {_fmt(Y0)} {_fmt(w)} {_fmt(h)}">\n'
           f'<g id="visible" fill="none" stroke="rgb(0,0,0)" stroke-width="{_fmt(lw)}" stroke-linecap="round" stroke-linejoin="round">'
           + "".join(pieces) + '</g>\n'
           f'<g id="dims" fill="none" stroke="rgb(60,60,60)" stroke-width="{_fmt(lw * 0.5)}"><path d="{" ".join(dims)}"/></g>\n'
           f'<g font-family="{FONT}" fill="rgb(0,0,0)">' + "".join(texts) + "</g>\n</svg>\n")
    return svg.encode("utf-8")


def _ticks(x1, y1, x2, y2, H):
    """尺寸线两端的 45° 短斜线。"""
    s = H * 0.35
    return f"M{_fmt(x1 - s)} {_fmt(y1 + s)} L{_fmt(x1 + s)} {_fmt(y1 - s)} M{_fmt(x2 - s)} {_fmt(y2 + s)} L{_fmt(x2 + s)} {_fmt(y2 - s)}"
