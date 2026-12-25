"""派生视图：显示文字、产出台数据（view）、Markdown、CSV。全部由表模型确定性地派生。"""
from __future__ import annotations

import csv
import io
import json
from decimal import Decimal

from model import DATE_FORMATS, NO_SOURCE_NOTE, NUMERIC, Table, dec_str, hex_of, no_source_cells, quantize

FN_LABEL = {"zh-CN": {"sum": "合计", "avg": "平均", "min": "最小", "max": "最大", "count": "计数", "formula": "按公式", "none": "留空"},
            "en": {"sum": "Total", "avg": "Average", "min": "Min", "max": "Max", "count": "Count", "formula": "By formula", "none": "Blank"}}


def dumps(obj) -> bytes:
    """文件里的 JSON：键序固定、非 ASCII 原样、两格缩进、末尾换行。"""
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def _group(int_part: str) -> str:
    neg = int_part.startswith("-")
    s = int_part[1:] if neg else int_part
    out = []
    while len(s) > 3:
        out.insert(0, s[-3:])
        s = s[:-3]
    out.insert(0, s)
    return ("-" if neg else "") + ",".join(out)


def fmt_num(v: Decimal, decimals, thousands: bool) -> str:
    q = quantize(v, decimals)
    s = format(q, "f") if decimals is not None else dec_str(q)
    if s in ("-0", ) or (s.startswith("-") and Decimal(s) == 0):
        s = s[1:]
    if thousands:
        ip, _, fp = s.partition(".")
        s = _group(ip) + ("." + fp if fp else "")
    return s


def display(col, v, lang="zh-CN", is_count=False) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return ("是" if v else "否") if lang != "en" else ("Yes" if v else "No")
    if isinstance(v, str):
        if col.labels:
            return col.labels.get(v, v)        # 图的列：格里是图的 id，看到的是“图 N”
        if col.type == "date" and col.date_format:
            y, m, d = (int(x) for x in v.split("-"))
            return DATE_FORMATS[col.date_format][1].format(y=y, m=m, d=d)
        return v
    if is_count:
        return fmt_num(v, 0, True)
    t = col.type
    if t == "integer":
        return fmt_num(v, 0, col.grouped)
    if t == "money":
        return fmt_num(v, col.shown_decimals, col.grouped)
    if t == "percent":
        return fmt_num(v * 100, col.decimals, col.grouped) + "%"
    return fmt_num(v, col.decimals, col.grouped)


def header(col, lang="zh-CN") -> str:
    if not col.unit:
        return col.title
    return f"{col.title}（{col.unit}）" if lang != "en" else f"{col.title} ({col.unit})"


def sort_key(col, v):
    """产出台排序用：数值给数，日期与文字给串，空值给 null。"""
    if v is None:
        return None
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, Decimal):
        return float(v)
    return v


def totals_row(sh, lang):
    """→ [显示文字]，或 None（没有合计）。第一列没有合计时放标签。"""
    if not sh.totals:
        return None
    by = {k: (fn, v) for k, fn, v in sh.totals}
    labels = FN_LABEL["en" if lang == "en" else "zh-CN"]
    out = []
    for c in sh.columns:
        if c.key in by:
            fn, v = by[c.key]
            if fn == "avg" and c.type == "integer" and v is not None:
                out.append(fmt_num(v, None, c.grouped))      # 整数列的平均值照实显示小数，不按整数取整
            else:
                out.append(display(c, v, lang, fn == "count"))
        else:
            out.append("")
    first = sh.columns[0].key
    if first not in by:
        fns = []
        for _, fn, _ in sh.totals:
            lab = labels["sum"] if fn in ("formula", "none") else labels[fn]   # 按公式、留空不单列标签
            if lab not in fns:
                fns.append(lab)
        out[0] = " / ".join(fns)
    return out


def totals_fn(sh):
    """合计行每一格的算法（G3）：sum / avg / min / max / count / formula / none，没有合计的格为 None。"""
    by = {k: fn for k, fn, _ in sh.totals}
    return [by.get(c.key) for c in sh.columns]


def formula_text(sh, col) -> str:
    """公式里的列 key 换成列标题，给人看。"""
    return expr_text(sh, col.formula, col)


def expr_text(sh, src, col=None) -> str:
    import formula as F
    s = ""
    try:
        toks = F.tokenize(src)
    except F.FormulaError:
        return src                           # r19：写不通的格公式只让那一格算不出，原式照样显示
    for kind, val in toks:
        if kind == "id":
            c = sh.find(val)
            s += c.title if c is not None and c is not col else val
        elif kind == "op" and val in ("+", "-", "*", "/"):
            s += f" {({'*': '×', '/': '÷'}).get(val, val)} "
        elif kind == "cmp":
            s += f" {({'>=': '≥', '<=': '≤', '<>': '≠', '!=': '≠', '==': '='}).get(val, val)} "
        elif val == ",":
            s += ", "
        else:
            s += val
    return s


STYLE_WORDS = {"fill": "底", "color": "字"}


def style_text(st) -> str:
    parts = [f"{st[k]}{STYLE_WORDS[k]}" for k in ("fill", "color") if k in st]
    parts += [w for k, w in (("bold", "加粗"), ("italic", "斜体")) if st.get(k)]
    parts += [w for k, w in (("bold", "不加粗"), ("italic", "不斜体")) if st.get(k) is False]
    return "、".join(parts) or "无样式"


def rule_text(sh, r) -> str:
    """规则写成一句给人看的话（产出台说明区与 Excel 说明表共用）。"""
    title = {c.key: c.title for c in sh.columns}
    if r["kind"] == "scale":
        key, a, b = r["scale"]
        return f"{title[key]}：色阶，最小值{a} → 最大值{b}"
    where = "整行" if r["apply"] == "row" else "、".join(title[k] for k in r["apply"])
    return f"{expr_text(sh, r['src'])} → {where}{style_text(r['style'])}"


def view_style(st) -> dict:
    o = {}
    for k in ("fill", "color"):
        if k in st:
            o[k] = hex_of(st[k], "light", k)
            o[k + "_dark"] = hex_of(st[k], "dark", k)
    for k in ("bold", "italic", "editable"):   # 2.7.2 TB-4：editable false 交渲染器画成不可更改、不可选
        if k in st:
            o[k] = st[k]
    return o


def _view_styles(sh, s):
    ov = sh.styles()
    table, index = [], {}

    def idx(st):
        v = view_style(st)
        key = json.dumps(v, sort_keys=True)
        if key not in index:
            index[key] = len(table)
            table.append(v)
        return index[key]
    cells = [[ri, j, idx(st)] for (ri, j), st in sorted(ov["cells"].items())]
    tots = [[j, idx(st)] for j, st in sorted(ov["totals"].items())] if sh.totals else []
    head = idx(ov["header"]) if ov["header"] else None
    if cells:
        s["cell_styles"] = cells
    if tots:
        s["totals_styles"] = tots
    if head is not None:
        s["header_style"] = head
    ks = {}
    for kind in ("subtotal", "group"):
        if sh.row_styles.get(kind):
            ks[kind] = idx(sh.row_styles[kind])
    if ks:
        s["_kind_styles"] = ks
    if table:
        s["styles"] = table
    if sh.rules:
        s["rules"] = [{"n": i + 1, "text": rule_text(sh, r), **({"label": r["label"]} if r.get("label") else {})}
                      for i, r in enumerate(sh.rules)]


def col_ref(c, j):
    """2.7.2（架构线 17 第十节）：发给引擎的请求里这一列用的名字 = 工具入参里有的名字：作者写了 key 用 key（被丢掉的不合规 key 用别名），
    没写 key 用标题。工具给没写 key 的列编的 c<序号> 不进请求（引擎不加对照表）。视图只在它和 key 不同时写出 ref，渲染器发请求时用它。
    表模型重读后分不出 c<序号> 是不是作者写的，一律按工具编的处理、换成标题——标题照样认得出这一列（Sheet.find）。"""
    if getattr(c, "alias", None):
        return c.alias
    return c.title if c.key == f"c{j + 1}" else c.key


def to_view(t: Table) -> dict:
    lang = t.lang
    sheets = []
    for sh in t.sheets:
        cols = [{"key": c.key, **({"ref": ref} if (ref := col_ref(c, j)) != c.key else {}),
                 "title": c.title, "header": header(c, lang), "type": c.type, "align": c.align,
                 **({"unit": c.unit} if c.unit else {}), **({"formula": c.formula, "formula_display": formula_text(sh, c)} if c.formula else {}),
                 **({"numbering": c.numbering} if c.numbering else {})} for j, c in enumerate(sh.columns)]
        s = {"name": sh.name, "columns": cols,
             "rows": [[display(c, v, lang) for c, v in zip(sh.columns, r)] for r in sh.rows],
             "keys": [[sort_key(c, v) for c, v in zip(sh.columns, r)] for r in sh.rows]}
        tr = totals_row(sh, lang)
        if tr is not None:
            s["totals"] = tr
            fns = totals_fn(sh)
            if any(f not in (None, "sum") for f in fns) or any(fn != "sum" for _, fn, _ in sh.totals):
                s["totals_fn"] = fns
        _view_styles(sh, s)
        _view_structure(sh, s, lang)
        _view_local(t, sh, s, lang)
        if sh.caption:
            s["caption"] = sh.caption
        if sh.banner:
            s["banner"] = sh.banner
        if ns := no_source_cells(sh):
            s["no_source"] = {"cells": [list(x) for x in sorted(ns)], "note": NO_SOURCE_NOTE.format(n=len(ns))}
        if sh.open:
            s["open"] = True
        if sh.note:
            s["note"] = sh.note
        if sh.freeze_cols:
            s["freeze_cols"] = sh.freeze_cols
        sheets.append(s)
    v = {"schema": "mengos.table.view/1", "title": t.title, "lang": lang, "sheets": sheets, "stats": t.stats(),
         "table_sha256": t.sha}
    if t.subtitle:
        v["subtitle"] = t.subtitle
    if t.notice:
        v["notice"] = t.notice
    if t.meta:
        v["meta"] = dict(t.meta)
    if t.pictures:
        v["pictures"] = [{"label": p["label"], **{k: p[k] for k in ("caption", "path") if p.get(k)}} for p in t.pictures]
    if t.sources:
        v["sources"] = list(t.sources)
    if t.assumptions:
        v["assumptions"] = list(t.assumptions)
    return v


LAYOUT_KIND = {"data": "d", "group": "g", "subtotal": "s", "merged": "m"}


def _view_local(t, sh, s, lang):
    """2.3.0（mengosv2 局部追问 r10 §3.2、§四、§十一 §4.5）：只加产出台数据的输出字段，入参不动。
    宿主与渲染器只读这些，不解析公式；包不补 id——没写 id 的表、行，宿主按“#序号”定位（表在 sheets 里的序号、行在入参 rows 里的序号）。
      · id：表 id（入参写了才有）；ids：各行的 $id（没写的是 null；派生表不给）；src：各行对应的入参行序号（有分组或合并就给，原序也给；没有就不给）；
      · col_kinds：列一级的单元种类（input / formula / numbering）；deps：公式列引用的列、带式的格引用的格；
      · row_kind = derived 与 derived_keys：派生表的行不可选，键 = 来源行（表/行）的集合；
      · layout_keys：生成行（组头、小计、合并行）的键，与 layout 逐项对齐，数据行为 null。"""
    import formula as F
    loc = lambda o: o.id if o.id else f"#{t.book.index(o)}"
    if sh.id:
        s["id"] = sh.id
    if sh.derive:
        s["row_kind"] = "derived"
        keys = []
        for gi in range(len(sh.rows)):
            src = set()
            for mem in sh.derive_src.get(gi, {}).values():
                for o, ri, _ in mem:
                    src.add(f"{loc(o)}/{o.row_ids[ri] or '#' + str(o.src[ri] if o.src else ri)}")
            keys.append(sorted(src))
        s["derived_keys"] = keys
    else:
        if any(x is not None for x in sh.row_ids):
            s["ids"] = list(sh.row_ids)
        # 有分组或合并 (layout) 一律给 src, 原序也给: 缺 src 的分组表只可能是 2.3.0 之前做的 (立法者 2026-11-19 第十一件判据按缺什么写)
        if sh.src is not None and (sh.layout or sh.src != list(range(len(sh.src)))):
            s["src"] = list(sh.src)
    s["col_kinds"] = ["formula" if c.formula is not None else "numbering" if c.numbering is not None else "input" for c in sh.columns]
    deps = {}
    col_refs = {c.key: sorted(F.refs(c.node)) for c in sh.columns if c.formula is not None and c.node is not None}
    if col_refs:
        deps["columns"] = col_refs
    cells = []
    for (ri, j), node in sorted(sh.expr_nodes.items()):
        locs = sorted({(l[1], l[2], l[3]) for l in F.cell_refs(node)})
        refs = [[t.book[si].id, t.book[si].row_ids[r2], t.book[si].columns[j2].key] for si, r2, j2 in locs]
        cells.append([ri, j, refs, sorted(F.refs(node))])
    if cells:
        deps["cells"] = cells
    if deps:
        s["deps"] = deps
    if "layout" in s:
        keys = []
        for e in sh.layout:
            if e["kind"] in ("group", "subtotal"):
                keys.append(e.get("label"))
            elif e["kind"] == "merged":
                first = sh.merged[e["mi"]]["members"][0]
                keys.append([display(sh.col(b), sh.rows[first][next(k for k, c in enumerate(sh.columns) if c.key == b)], lang) for b in sh.merge_rows["by"]])
            else:
                keys.append(None)
        s["layout_keys"] = keys



def layout_label_col(sh):
    from model import _label_col
    return next(j for j, c in enumerate(sh.columns) if c.key == _label_col(sh))


def layout_cells(sh, e, lang):
    """生成的行（组头、小计、合并行）每格的显示文字。"""
    n = len(sh.columns)
    if e["kind"] == "group":
        out = [""] * n
        out[layout_label_col(sh)] = e["label"] or ""
        return out
    if e["kind"] == "merged":
        return [display(c, v, lang) for c, v in zip(sh.columns, e["values"])]
    fns = {x["column"]: x["fn"] for x in sh.subtotals}
    out = [display(c, v, lang, fns.get(c.key) == "count") for c, v in zip(sh.columns, e["values"])]
    j = layout_label_col(sh)
    if not out[j]:
        out[j] = ((e["label"] + " ") if e.get("label") else "") + ("小计" if lang != "en" else "Subtotal")
    return out


def _view_structure(sh, s, lang):
    """2.2.0：分组、小计、合并的显示次序（layout），格公式的原式（exprs），派生表的来历。只有用到时才出这些字段。"""
    kinds_style = s.pop("_kind_styles", {})
    if sh.exprs:
        s["exprs"] = [[ri, j, expr_text(sh, src)] for (ri, j), (src, _) in sorted(sh.exprs.items())]
    if sh.derive:
        s["derive"] = derive_text(sh)
    if not sh.has_layout():
        return
    out = []
    for e in sh.layout:
        o = {"k": LAYOUT_KIND[e["kind"]]}
        if e["kind"] == "group" and sh.group["by"] == "heads":
            o["wide"] = 1                     # 2.11.9：一段上方的一句话，横跨整行
        if e.get("group") is not None:
            o["g"] = e["group"]
        if e["kind"] == "data":
            o["r"] = e["ri"]
            if e.get("head"):
                o["h"] = True
            if "detail" in e:
                o["x"] = e["detail"]
        else:
            o["cells"] = layout_cells(sh, e, lang)
            if e["kind"] == "merged":
                o["members"] = list(sh.merged[e["mi"]]["members"])
            if e["kind"] in kinds_style:
                o["st"] = kinds_style[e["kind"]]
        out.append(o)
    s["layout"] = out
    if sh.merge_rows:
        s["merge"] = merge_text(sh)


def merge_text(sh):
    """合并的口径逐列写出（产出台说明区与 Excel 说明表共用）。"""
    title = {c.key: c.title for c in sh.columns}
    m = sh.merge_rows
    parts = [f"按{'、'.join(title[k] for k in m['by'])}合并同名同规格的行" + ("（只在组内）" if m["scope"] == "group" else "")]
    for c in sh.columns:
        how = m["agg"].get(c.key)
        if how == "sum":
            parts.append(f"{c.title} = 明细之和")
        elif how == "formula":
            parts.append(f"{c.title} = 合并后按本列公式重算")
    if m["join"]:
        parts.append("、".join(title[k] for k in m["join"]) + " 用“；”连起来")
    return "；".join(parts)


def derive_text(sh):
    title = {c.key: c.title for c in sh.columns}
    d = sh.derive
    s = f"由表 {'、'.join(d['from'])} 里" + (f"符合“{d['where']}”的" if d.get("where") else "") + \
        f"行按{'、'.join(title[k] for k in d['by'])}合并而成"
    if d["agg"]:
        s += "；" + "、".join(c.title for c in sh.columns if c.key in d["agg"]) + " 是各来源之和"
    return s


def eff_entries(sh):
    """看得见的数据行（CSV、Markdown 写这些）：没有分组合并时就是全部数据行。"""
    if not sh.has_layout():
        return [("row", r) for r in sh.rows]
    return [("row", sh.rows[e["ri"]]) if e["kind"] == "data" else ("merged", e["values"])
            for e in sh.layout if e["kind"] == "merged" or (e["kind"] == "data" and "detail" not in e)]


def _md_cell(s: str) -> str:
    return s.replace("\\", "\\\\").replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>")


def to_markdown(t: Table) -> str:
    lang = t.lang
    out = [f"# {_md_cell(t.title)}", ""]
    if t.notice:
        out += [f"> {_md_cell(t.notice)}", ""]
    if t.subtitle:
        out += [t.subtitle, ""]
    meta = [t.meta.get(k) for k in ("org", "author", "date", "version") if t.meta.get(k)]
    if meta:
        out += [" · ".join(meta), ""]
    many = len(t.sheets) > 1
    for sh in t.sheets:
        if many:
            out += [f"## {_md_cell(sh.name)}", ""]
        if sh.banner:
            out += [f"> {_md_cell(sh.banner)}", ""]
        if sh.caption:
            out += [f"**{_md_cell(sh.caption)}**", ""]
        out.append("| " + " | ".join(_md_cell(header(c, lang)) for c in sh.columns) + " |")
        out.append("|" + "|".join({"left": " --- ", "center": " :-: ", "right": " --: "}[c.align] for c in sh.columns) + "|")
        if sh.has_layout():
            for e in sh.layout:
                if e["kind"] == "data" and "detail" in e:
                    continue             # 合并掉的明细不写，写合并行
                cells = [display(c, v, lang) for c, v in zip(sh.columns, sh.rows[e["ri"]])] if e["kind"] == "data" \
                    else layout_cells(sh, e, lang)
                bold = e["kind"] in ("group", "subtotal")
                out.append("| " + " | ".join(f"**{_md_cell(x)}**" if bold and x else _md_cell(x) for x in cells) + " |")
        else:
            for r in sh.rows:
                out.append("| " + " | ".join(_md_cell(display(c, v, lang)) for c, v in zip(sh.columns, r)) + " |")
        tr = totals_row(sh, lang)
        if tr is not None:
            out.append("| " + " | ".join(f"**{_md_cell(x)}**" if x else "" for x in tr) + " |")
        out.append("")
        formulas = [c for c in sh.columns if c.formula]
        if formulas:
            label = "公式" if lang != "en" else "Formulas"
            out += [f"{label}：" + "；".join(f"{c.title} = {formula_text(sh, c)}" for c in formulas), ""]
        if sh.merge_rows:
            out += [merge_text(sh) + "。", ""]
        if sh.derive:
            out += [derive_text(sh) + "。", ""]
        if sh.note:
            out += [sh.note, ""]
    if t.sources:
        out += ["来源：" if lang != "en" else "Sources:", ""] + [f"- {s}" for s in t.sources] + [""]
    if t.assumptions:
        out += ["假设：" if lang != "en" else "Assumptions:", ""] + [f"- {s}" for s in t.assumptions] + [""]
    return "\n".join(out).rstrip("\n") + "\n"


def csv_value(col, v) -> str:
    """CSV 里放原值（不加千分位、不带百分号），便于程序读取；百分比列写百分数。"""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, str):
        if col.labels:
            v = col.labels.get(v, v)
        # 以 = + - @ 开头的文字在表格软件里会被当成公式执行，前面加一个单引号（CSV 注入防护）
        return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v
    if col.type == "percent":
        return dec_str(v * 100)
    if col.decimals is not None or col.type == "money":
        return fmt_num(v, col.shown_decimals, False)
    return dec_str(v)


def to_csv(sh, lang) -> bytes:
    """UTF-8 带 BOM（Excel 直接打开不乱码），CRLF 换行（RFC 4180）。不含合计行。"""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    w.writerow([header(c, lang) + ("（%）" if lang != "en" else " (%)") if c.type == "percent" and not c.unit else header(c, lang)
                for c in sh.columns])
    for _, r in eff_entries(sh):         # 有合并时写合并行、不写明细；生成的组头与小计不写（CSV 只放数据）
        w.writerow([csv_value(c, v) for c, v in zip(sh.columns, r)])
    return b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8")
