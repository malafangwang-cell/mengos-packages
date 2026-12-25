"""填好的整本表（2.11.15；2.11.16 起核对、导出也收）。table.fill 的回执里多一份 book，出表、核对、导出的 table 里写 filled 收它，展开成平常的几张表。
填好的行不能改；另加的行、另加的表，清单写了 closed 的不收，没写的照收。不认表名。没写 filled 的表一步也不走这里。"""
from model import DISPLAY_KEY, ID_KEY, BadInput, normalize

BOOK = "mengos.table.filled/1"
TOP = ("schema", "title", "subtitle", "notice", "lang", "meta", "sources", "assumptions", "filled", "sheets")      # 和 filled 写在一起的最上一层只收这些；图随整本走（book.pictures）
AT = "table.filled"


def book_of(out, sources, closed=False):
    """回执 → 整本。位置和 /sheets 一一对应：/book/sheets/n/parts/i/j 就是 /sheets/n/parts/i/j；整块放材料的表，行也搬进来，只留表上有的列。
    最上一层几个键每次都写全：改一版时按键合并，少写一个会留下旧的。closed：真的，这一本不收另加的表；写在一张表上的，那张表不收另写的行。"""
    sheets = []
    for s in out["sheets"]:
        parts = s["parts"] if "parts" in s else [[lean(y, s["columns"]) for y in sources[s["source"]]]] if sources[s["source"]] else []
        sheets.append({**{k: s[k] for k in ("id", "name", "columns", "caption", "banner", "closed") if k in s}, **s.get("extra", {}), "parts": parts})
    return {"schema": BOOK, "title": out["title"], "notice": out["notice"], "closed": closed, "sheets": sheets,
            **({"pictures": out["pictures"]} if out.get("pictures") else {})}


def lean(y, columns):
    """整块搬来的一行只留表上有的列和行自己的保留键：材料里别的栏表格放不下。"""
    if not isinstance(y, dict):
        return y
    has = {c[k] for c in columns for k in ("title", "key") if k in c} | {ID_KEY, DISPLAY_KEY}
    return {k: v for k, v in y.items() if k in has}


def well_formed(b):
    return (isinstance(b, dict) and b.get("schema") == BOOK and isinstance(b.get("title"), str) and isinstance(b.get("sheets"), list) and b["sheets"]
            and all(isinstance(s, dict) and isinstance(s.get("id"), str) and isinstance(s.get("name"), str) and isinstance(s.get("columns"), list)
                    and isinstance(s.get("parts"), list) and all(isinstance(p, list) for p in s["parts"]) for s in b["sheets"]))


def expand(raw):
    """带 filled 的 table → (平常的 table, 各张表各行在入参里的位置, 只有填好的那几张的 table)。"""
    b = raw["filled"]
    if not well_formed(b):
        raise BadInput("filled 只收填表回执里的整本：写成一条引用 {\"$ref\": \"回执id#/book\"}，回执是 table.fill 的", AT)
    more = sorted(k for k in raw if k not in TOP)
    if more:
        raise BadInput(f"写了 filled，最上一层就不写 {'、'.join(more)}：填好的各张表照填表结果；另加的行、另加的表写进 sheets", f"table.{more[0]}")
    if raw.get("notice") not in (None, b["notice"]):
        raise BadInput("notice 照填表结果，不用写", "table.notice")
    sheets, way = [], []
    for i, s in enumerate(b["sheets"]):
        sheets.append({**{k: v for k, v in s.items() if k not in ("parts", "closed")}, "rows": [y for p in s["parts"] for y in p]})
        way.append((f"{AT}.sheets[{i}]", [f"{AT}.sheets[{i}].parts[{j}][{k}]" for j, p in enumerate(s["parts"]) for k in range(len(p))]))
    pics = {"pictures": b["pictures"]} if b.get("pictures") else {}
    alone = {"title": b["title"], "sheets": [dict(s) for s in sheets], **pics}
    place, names, seen = {s["id"]: i for i, s in enumerate(sheets)}, {s["name"].strip().lower() for s in sheets}, set()
    mine = raw.get("sheets", [])
    if not isinstance(mine, list):
        raise BadInput("sheets 是几张表的数组", "table.sheets")
    for i, s in enumerate(mine):
        at = f"table.sheets[{i}]"
        if not isinstance(s, dict):
            raise BadInput("每张表写成对象", at)
        n = place.get(s.get("id")) if isinstance(s.get("id"), str) else None
        if n is None:
            if b.get("closed") is True:
                raise BadInput("这一本只照填表结果出，不收另加的表", at)
            if isinstance(s.get("name"), str) and s["name"].strip().lower() in names:
                raise BadInput(f"“{s['name']}”和填好的表重名：换一个名字；要在那张表里加行，id 照那张表写", f"{at}.name")
            sheets.append(s)
            way.append((at, None))
            continue
        to, whole = sheets[n], b["sheets"][n]
        if s["id"] in seen:
            raise BadInput(f"“{to['name']}”写了两次，要加的行写在一处", at)
        seen.add(s["id"])
        off = sorted(k for k, v in s.items() if k not in ("id", "rows") and (k in ("parts", "closed") or k not in whole or whole[k] != v))
        if off:
            raise BadInput(f"“{to['name']}”是填好的表，{'、'.join(off)} 照填表结果，不能改；" + ("也不收另写的行" if whole.get("closed") is True else "要加行，只写 id 和 rows"), f"{at}.{off[0]}")
        rows = s.get("rows", [])
        if not isinstance(rows, list):
            raise BadInput("rows 是行的数组", f"{at}.rows")
        if not rows:
            continue
        if whole.get("closed") is True:
            raise BadInput(f"“{to['name']}”只照填表结果出，不收另写的行", f"{at}.rows")
        have = {y.get(ID_KEY) for y in to["rows"] if isinstance(y, dict)} - {None}
        for j, y in enumerate(rows):
            if isinstance(y, dict) and isinstance(y.get(ID_KEY), str) and y[ID_KEY] in have:
                raise BadInput(f"“{to['name']}”里 {ID_KEY} 是 {y[ID_KEY]} 的那一行已经填好，不能改；另加的行换一个 {ID_KEY}", f"{at}.rows[{j}]")
        way[n][1].extend(f"{at}.rows[{j}]" for j in range(len(rows)))
        to["rows"] = to["rows"] + rows
    out = {k: v for k, v in raw.items() if k not in ("filled", "sheets", "schema")}
    return {"title": b["title"], **out, **pics, "notice": b["notice"], "sheets": sheets}, way, alone if len(sheets) > len(place) or any(len(s["rows"]) > len(a["rows"]) for s, a in zip(sheets, alone["sheets"])) else None


def back(where, way):
    """展开以后的位置换回入参里的位置：table.sheets[2].rows[5].cells[1] ⟹ table.filled.sheets[2].parts[0][5].cells[1]。"""
    head = "table.sheets["
    if not isinstance(where, str) or not where.startswith(head):
        return where
    n, _, rest = where[len(head):].partition("]")
    if not n.isdigit() or int(n) >= len(way):
        return where
    at, rows = way[int(n)]
    if rows is not None and rest.startswith(".rows["):
        j, _, tail = rest[len(".rows["):].partition("]")
        if j.isdigit() and int(j) < len(rows):
            return rows[int(j)] + tail
    return at + rest


def normalized(raw, build):
    """带 filled 的 table → 规范化的表。另加的行、另加的表不许让填好的格变数：分别算一遍，逐格比。"""
    table, way, alone = expand(raw)
    try:
        t = normalize(table, build)
    except BadInput as e:
        e.where = back(e.where, way)
        for x in e.errors or ():
            if "where" in x:
                x["where"] = back(x["where"], way)
        raise
    if alone:
        for a, b in zip(normalize(alone, build).book, t.book):
            now = {k: r for r, k in zip(b.rows, src_of(b))}
            for r, k in zip(a.rows, src_of(a)):
                if k is not None and now.get(k) != r:
                    j = next((j for j, (x, y) in enumerate(zip(r, now.get(k) or ())) if x != y), 0)
                    raise BadInput(f"另加的行让填好的“{a.name}/{'/'.join(str(x) for x in r[:1])}/{a.columns[j].title}”变了数，不收：另加的行、另加的表不要和填好的行重名", "table.sheets")
    t.way = way                 # 核对回执里说到哪一行，要用入参里的位置
    return t


def src_of(sh):
    """各行是入参里的第几行；派生、小计这些不是入参里的行，写 None。"""
    return sh.src if sh.src is not None else range(len(sh.rows))
