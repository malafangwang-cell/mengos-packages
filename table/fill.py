"""照一份出表清单把整本表的各行填出来（table.fill，2.10.0）。

清单（plan，format 2）由域包带来：有哪几张表、每张表哪几行哪几列、每一格怎么填、什么时候没有这一行、空着写什么原因、出自哪一条。
本件只认写法，不认内容：没有行业的词，没有件名，不认识别的工具的栏名和状态，也没有自己写给人看的句子——都在清单里。
换一份清单就出另一种表。写法见域包线《出表清单格式》，自查在 fill_plan.py。

交出的是填好的各行，不是成品；成品照旧由 table.build 出。各行按项数切成几段，每段能被引擎一条整块引用搬走。

一格的填法是一串步子，从前往后取第一个填得出来的：
  index 序号、const 定值、expr 算式、read 读数、pick 从记录里按键取、text 拼字、copy 照抄另一张表同一行的一列、
  rows_of 几条记录的编号各出在哪一行（表名/行名）、blank 留空（写原因）。每一步可带 if。
算式与格公式（$expr）是同一个求值器（formula.py），清单只多方括号的简写：
  [X] 主表里 X 那一行的数，[别名.X] 另一张表里 X 那一行的数（[X/列] 指明哪一列），[定.X] constants 里的数；
  成组的行里 [格] 是这一组自己的格、[配.格] 是配上的那一组的格；@字段 换成清单这一行写的那个字段；{k} 换成组号。

次序：一格用到别的格时先算那一格，算过的记住；几格互相引用就报错并列出是哪几格。
"""
from __future__ import annotations

import contextlib
import functools
import hashlib
import itertools
import json
import re
import sys
from decimal import Decimal

import formula as F
from model import COLOR_ALIAS, DISPLAY_KEY, EXPR_KEY, ID_KEY, MAX_BANNER, BadInput, normalize, step

DEEPER = "."                                        # 记录里一层套一层的栏：{件.basis.count}
BLOCK_MAX = 100                                     # 一段至多几项（引擎一条整块引用的上限）
DEEP = 20000                                        # 递归上限
NAME = re.compile(r"\[([^\[\]]+)\]")                # 算式里的 [X]
FIELD = re.compile(r"@([^\W\d]\w*)")                # 清单这一行写的那个字段
SLOT = re.compile(r"\{([^{}]+)\}")                  # 一段字里要填的地方
SHA256 = re.compile(r"[0-9a-f]{64}")
VERBS = ("index", "const", "expr", "read", "pick", "text", "copy", "rows_of", "blank", "picture")
CONST, GIVEN = "定.", "入参."
HAS, EMPTY, NONE, UNUSABLE, MANY = STATES = "有", "空", "没有", "不能用", "不止一条"
NOTICE = "总标题、副标题、来源、假定是模型写的，程序没有核对。数以表里的为准。"      # 2.11.8：引擎把它放进出表的 table.notice，标在总标题旁边
TABLE_KEYS = ("id", "name", "as", "value", "row_id", "when", "from", "links", "columns", "rows", "each", "order", "caption", "notes", "issues", "marks", "banner", "closed", "@home", "@item", "@at")
COLUMN_KEYS = ("fill", "collect", "always", "from", "if_blank", "row_free", "tells", "grade")
RESERVED = ("name", "when", "unless", "agree", "why", "notes", "from", "basis", "each", "rows", "collect", "head")   # 行里程序自己用的键，别的都是字段
ISSUE_KEYS = ("say", "where", "source", "detail")
# 一格的来历；读数、记录的来历照清单给那份料写的 as
HOW_FIXED, HOW_COMPUTED, HOW_INDEX, HOW_GIVEN, HOW_PLAN, HOW_COPY, HOW_GATHER = "清单定值", "算出来的", "按次序编", "任务给的", "清单写的字", "引另一格", "收上来的几句"
NO_VALUE = "空着"


# ---------------------------------------------------------------- 分段
def block_items(block) -> int:
    """一块有几项，与引擎同一数法：数组的每个元素、对象的每个成员各一项，往下各层合计；数组元素本身是对象的，它的成员不另计。"""
    def walk(v, element):
        if isinstance(v, list):
            return len(v) + sum(walk(x, True) for x in v)
        if isinstance(v, dict):
            return (0 if element else len(v)) + sum(walk(x, False) for x in v.values())
        return 0
    return walk(block, False)


def segments(rows, top=BLOCK_MAX):
    """按次序切成几段，每段不超过 top 项；没有空段；一行都没有 ⟹ 没有段。"""
    out, size = [], 0
    for r in rows:
        n = block_items([r])
        if n > top:
            raise BadInput(f"一行有 {n} 项，超过一段 {top} 项的上限，切不开", "plan")
        if not out or size + n > top:
            out.append([])
            size = 0
        out[-1].append(r)
        size += n
    return out


# ---------------------------------------------------------------- 数与算式
def dec(v):
    if v is None or isinstance(v, Decimal):
        return v
    return Decimal(repr(v)) if isinstance(v, float) else Decimal(str(v))


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def show(v) -> str:
    """数怎么写成字：整数不带小数点，小数不留尾零。"""
    if isinstance(v, bool) or not isinstance(v, (int, float, Decimal)):
        return str(v)
    v = dec(v)
    return str(int(v)) if v == v.to_integral_value() else format(v.normalize(), "f")


@functools.lru_cache(4096)
def tree(src):
    """算式 → (语法树, 用到的名字，按出现先后)。"""
    names = list(dict.fromkeys(NAME.findall(src)))
    return F.parse(NAME.sub(lambda m: f"v{names.index(m[1])}", src), lambda n: n), names


def calc(src, look):
    """用格公式的求值器算；引到空格的照它的规矩得空，除以零也得空。"""
    t, names = tree(src)
    try:
        return F.evaluate(t, {f"v{i}": look(n) for i, n in enumerate(names)})
    except F.DivZero:
        return None


PLUS = F.parse("a + b", lambda n: n)


def plus(parts, look):
    """一项一项算，再用同一个求值器加起来：有一项空着就得空。要加多少行事先不知道，不受一格公式长度的限制。"""
    return functools.reduce(lambda a, b: F.evaluate(PLUS, {"a": a, "b": b}), [calc(p, look) for p in parts])


def as_list(x):
    return [] if x is None else list(x) if isinstance(x, (list, tuple)) else [x]


def ids_of(x, how):
    """一串编号：本来就是数组的照用；写成一句字的，照 how 里写的 split 分开。空的不算。"""
    sep = how.get("split")
    return [z for y in as_list(x) for z in (y.split(sep) if sep and isinstance(y, str) else [y]) if z not in (None, "")]


def field_of(y, b):
    """记录里的一栏；没有正好叫这个名字的，照点往里走一层一层找（2.11.9）。"""
    if b in y or DEEPER not in b:
        return y.get(b)
    for x in b.split(DEEPER):
        y = y.get(x) if isinstance(y, dict) else None
    return y


class Line(dict):
    """一条就是一段字的记录：“字”这一栏是这里套上去的，入参里没有这个位置。"""


def way_to(y, b):
    """记录里的一栏在这条记录里的位置（JSON 指针，走法同 field_of）；没有这一栏的是空的，写了、值是空的也算有。"""
    way = [b] if b in y or DEEPER not in b else b.split(DEEPER)
    for x in way:
        if isinstance(y, Line) or not isinstance(y, dict) or x not in y:
            return ""
        y = y[x]
    return "".join("/" + x.replace("~", "~0").replace("/", "~1") for x in way)


def uniq(xs):
    return list(dict.fromkeys(xs))


def walk(o, path):
    """'/a/0/b' 一路走下去；走不到的是 None。"""
    for p in path.split("/")[1:]:
        if isinstance(o, list):
            o = o[int(p)] if p.isdigit() and int(p) < len(o) else None
        else:
            o = o.get(p) if isinstance(o, dict) else None
    return o


def inside(o):
    """一块里的逐条：[(键或第几条, 那一条)]。"""
    return list(o.items()) if isinstance(o, dict) else list(enumerate(o)) if isinstance(o, list) else []


def shaped(v, each):
    """入参的一串记录：键正好是清单写的那几个；清单写成一串的，值也是一串字。"""
    word = lambda x: isinstance(x, str) and x != ""                          # noqa: E731
    return isinstance(v, list) and all(isinstance(y, dict) and set(y) == set(each) and all(
        word(y[k]) if isinstance(w, str) else isinstance(y[k], list) and all(map(word, y[k])) for k, w in each.items()) for y in v)


def put_group(x, k):
    """{k} 换成组号。"""
    if isinstance(x, str):
        return x.replace("{k}", str(k))
    if isinstance(x, list):
        return [put_group(y, k) for y in x]
    if isinstance(x, dict):
        return {put_group(a, k): put_group(b, k) for a, b in x.items()}
    return x


@functools.lru_cache(256)
def pattern(p):
    """读数名字的样子 → 正则；{k} 组号，{cell} 格名，{n} 随便哪个数。"""
    how = {"{k}": "(?P<k>.+?)", "{cell}": "(?P<cell>.+)", "{n}": r"\d+"}
    return re.compile("".join(how.get(x) or re.escape(x) for x in re.split(r"(\{\w+\})", p)))


IDLE = "-"                   # 入参位置前面加上它：看过、没读到、没用上（换了另一条路算）
DONE = "="                   # 只在“给空”的步子的条件里看过、读到了的（2.11.13）：核对做成了，通过、拦下都算；那一步只会让格空着，不会换一个数
SPARE = "?"                  # 同 IDLE，不过是只在“给空”的步子的条件里看过的：那一步的核对没做成，读到了也只会让格空着，不会换一个数


class Missing(Exception):
    """一段字里有一处没有东西可填：这一步不算，看下一步。"""


class NoRow(Exception):
    """引到的那一行这一次没有出；open 是它有没有还定不了（条件用到的格空着）。"""

    def __init__(self, name, open=False):
        super().__init__(name)
        self.open = open


class Said(str):
    """已经拼好的字，不再当写法看。"""


class Row:
    """要出的一行：清单里的那一条，加上它属于哪一组。

    item 是清单里的哪一条（见证按它记，成组的几行是同一条）；own 是这一组自己的格（格名 → 那一行读数）；
    recs 是这一组就是的那条记录（连同这张表是哪一条记录出的）；base 是照着抄的那一行；clauses 是 [(清单里的哪一条, 条文号)…]。
    via 是它从另一张表的哪一行来；at 是它在清单里的位置；deps 是它已经拼好的字（行名、收来的问题）出自哪几处入参。"""

    def __init__(self, table, entry, item="", own=None, recs=None, joins=(), clauses=None, base=None):
        self.table, self.entry, self.item, self.own, self.joins, self.base, self.no = table, entry, item, own or {}, joins, base, None
        self.recs = {**table.get("@home", {}), **(recs or {})}
        self.at, self.deps, self.via = table.get("@at", ""), (), None
        self.name = entry.get("name")
        self.clauses = [(item, f) for f in entry.get("from", [])] if clauses is None else clauses

    @property
    def label(self):
        return self.name if self.name is not None else f"{self.table['row_id']}{self.no:03d}"


class Cell:
    def __init__(self):
        self.put = self.value = self.why = self.same = None      # 写进表里的、算出来的数或字、空着的原因、照抄的是哪一格
        self.src, self.clauses, self.notes, self.issues, self.uses, self.gathered = {}, [], [], [], [], False
        self.sourced = False                                 # 给出来的东西用到了料里、任务里有的东西
        self.lack = []                                       # 定不了、所以这一格也空着的：[(哪一处, 原因)…]


class Filler:
    def __init__(self, plan, sources, given, where=None):
        self.plan, self.src, self.given, self.words = plan, sources, given, plan["words"]
        self.where = where or {**{n: [(f"/sources/{i}/block", None)] for i, n in enumerate(sources)}, **{GIVEN + n: [(f"/given/{i}/value", None)] for i, n in enumerate(given)}}
        self.blank_at = None
        self.frames, self.deps = [], {}                                       # 正在算的几样各用到了哪几处入参；算完的记住
        self.free, self.left_out = None, set()                                # 正在算写明 row_free 的一格时，是 (它那一行, 列名)；这样的格里，哪几格引了自己这一行
        for what, need, got in (("sources", plan["sources"], sources), ("given", plan.get("given", {}), given)):
            if set(need) != set(got):
                tell = {n: f"（{o['tool']} 的 {o['at']}）" if what == "sources" else "" for n, o in need.items()}
                raise BadInput(f"{what} 要正好给这几样：{'、'.join(n + tell[n] for n in need) or '（没有）'}；给了：{'、'.join(got) or '（没有）'}。"
                               + ("这次没有的那几份，名字写进 without" if what == "sources" else "任务没有说的，value 写 null"), what)
        self.kept_alive = []
        self.R, self.how = plan["sources"][plan["readings"]], {n: o["as"] for n, o in plan["sources"].items()}
        for n, o in plan.get("given", {}).items():
            if "each" in o and given[n] is not None and not shaped(given[n], o["each"]):
                raise BadInput(f"given 的“{n}”要给一串记录，每条正好有这几栏：{json.dumps(o['each'], ensure_ascii=False)}；任务没有说的，value 写 null", "given")
        self.const = {c["name"]: c for c in plan.get("constants", [])}
        self.bare = []
        self.tables = [x for i, t in enumerate(plan["tables"]) for x in self.copies({**t, "@at": f"/plan/tables/{i}"})]
        for k in ("id", "name"):
            got = [t[k] for t in self.tables]
            twice = [x for x in got if got.count(x) > 1]
            if twice:
                raise BadInput(f"有两张表的 {k} 都是“{twice[0]}”", "given")
        self.alias = {t["as"]: t for t in self.tables if "as" in t}
        self.memo, self.busy, self.alive, self.asking, self.linked, self.done = {}, [], {}, [], {}, {}
        self.one, self.asked, self.clash, self.lack = {}, set(), set(), {}
        self.line_of = {}                                                     # 一行读数 → 它是第几行
        for i, w in enumerate(self.checked_readings(sources[plan["readings"]])):
            self.one.setdefault(w[self.R["name"]], []).append(w)
            self.line_of[id(w)] = i
        self.books = next((t["name"] for t in self.tables if isinstance(t["rows"], dict) and t["rows"]["ref"] == plan["readings"]), None)
        groups = plan.get("groups", {})
        self.late = {n for n, g in groups.items() if g.get("unused") or "table" in g}      # 别的表出完才定得了的组
        self.groups, self.index, self.placed, self.early = {}, {}, {}, True
        self.place(lambda e: "each" not in e)                                 # 先摆不成组的行：分组的条件要用它们的数
        for n in groups:
            if n not in self.late:
                self.group(n)
        self.early = False
        self.place(lambda e: "each" in e and e["each"] not in self.late)

    def checked_readings(self, rows):
        """读数那一块：每行有名字、有行号，数是数或者空。"""
        name = self.plan["readings"]
        if not isinstance(rows, list):
            raise BadInput(f"“{name}”要引到一个数组，每行一个读数", "sources")
        for i, w in enumerate(rows):
            if not isinstance(w, dict) or not all(isinstance(w.get(self.R[k]), str) and w[self.R[k]] for k in ("name", "id")):
                raise BadInput(f"“{name}”第 {i + 1} 行没有名字或行号（{self.R['name']}、{self.R['id']}）", "sources")
            if w.get(self.R["value"]) is not None and not is_number(w[self.R["value"]]):
                raise BadInput(f"“{name}”第 {i + 1} 行的 {self.R['value']} 不是数", "sources")
        return rows

    # ── 用到了哪几处入参（2.11.0，回执的 origins）──
    def touch(self, *ptrs):
        if self.frames:
            self.frames[-1].update(dict.fromkeys(ptrs))

    @contextlib.contextmanager
    def frame(self, into=None, firm=False):
        """里头用到的入参位置记进 into，不给就记到外面那一样头上；半路抛出来的也记。firm：看结果来选路、挑记录的，用到的格里的核对，
        没做成的、做成了的，都算用到——那一处读到了、换一个数，那一格可能空着，选的就可能是另一条路。"""
        self.frames.append({})
        try:
            yield
        finally:
            seen = [p[1:] if firm and p[0] in (SPARE, DONE) else p for p in self.frames.pop()]
            if into is None:
                self.touch(*seen)
            else:
                into.update(dict.fromkeys(seen))

    def traced(self, key, f, firm=False):
        """算一样东西，记下它用到的入参位置；算过的直接拿，用到它的一方照样记上。"""
        seen, free, self.free = {}, self.free, None                           # 里头算的是别的东西，row_free 只管写明的那一格自己
        try:
            with self.frame(seen, firm):
                got = f()
        finally:
            self.free = free
        self.deps[key] = tuple(seen)
        return got

    def used(self, key):
        self.touch(*self.deps.get(key, ()))

    def place_of(self, source, at=""):
        """一份料（一个入参）里的一个位置 → 它在本件入参里的位置。一份料分几条引进来的，换成那一条里的第几项。"""
        for ptr, size in self.where.get(source, ()):
            head, slash, rest = at[1:].partition("/")
            if size is None:
                return ptr + at
            if int(head or 0) < size:
                return f"{ptr}/{head}{slash}{rest}" if at else ptr
            at = f"/{int(head) - size}{slash}{rest}"
        return None

    def touch_at(self, source, at=""):
        ptr = self.place_of(source, at)
        if ptr is not None:
            self.touch(ptr)

    def at_reading(self, w):
        ptr = self.place_of(self.plan["readings"], f"/{self.line_of[id(w)]}" if id(w) in self.line_of else "")
        return [] if ptr is None else [ptr]

    def touch_reading(self, w):
        self.touch(*self.at_reading(w))

    # ── 先找过、没读到，换另一条路算的（2.11.0，回执 origins 的 absent）──
    def missing(self):
        """没读到的那几行读数：位置 → 名字。"""
        if self.blank_at is None:
            self.blank_at = {p: w[self.R["name"]] for n, ws in self.one.items() for w in ws if self.value(w) is None for p in self.at_reading(w)}
        return self.blank_at

    def operands(self, x, r):
        """这一步拿哪几样来算：读数和算式里引的名字；别的动作、填不出来的是空的。"""
        try:
            return {self.field(x["read"], r)} if "read" in x else set(NAME.findall(self.field(x["expr"], r))) if "expr" in x else set()
        except Missing:
            return set()

    def basis(self, n, r):
        """名字 → 它用到的入参位置；还没算过的是空的。"""
        if n in r.own:
            return self.at_reading(r.own[n])
        if n.startswith(CONST):
            return ["/plan/constants"]
        t, x, col = self.split(n)
        return self.deps.get((self.index.get((t["id"], x)), col)) or [p for w in self.one.get(n, []) for p in self.at_reading(w)]

    def detour(self, x, r, col, before):
        """走到了这一步，before 是前面几步和条件看过的入参：里头哪几处是“先找过、没读到，换了另一条路”→ 位置。
        分不清是换路还是拿定值、拿 0 顶替的，一律不算（仍记作用到了，等级不会因此变高）：这一步里有数字或定值，
        引的格里有一格不是全从料里、任务里来，或者和没走成的那一步用到同一样东西（追到底下的读数来比），都不算。"""
        mine = self.operands(x, r)
        if not mine or x.get("add") or "expr" in x and re.search(r"\d", NAME.sub("", self.field(x["expr"], r))):
            return []
        lost = self.missing()
        for n in mine:
            real = [p for p in self.basis(n, r) if p[0] == "/"]
            if not real or any(p.startswith("/plan/") for p in real) or all(p in lost for p in real):
                return []
        others = [self.operands(y, r) for y in self.steps(col, r) if y is not x]
        theirs = [self.basis(n, r) for o in others for n in o]
        if any(o & mine for o in others) or not all(theirs):                  # 还没算过的，看不出用到了什么
            return []
        sought = {p for b in theirs for p in b}
        if any(p in sought and p not in lost for n in mine for p in self.basis(n, r)):    # 比底下的读数，换个名字引的也认得
            return []
        return [p for p in before if p in lost and p in sought and not any(p in self.basis(n, r) for n in mine)]

    # ── 表、读数和分组 ──
    def copies(self, t):
        """这张表要出几张：没写 each 的一张；写了的，那种组有几条记录就出几张，{k} 是第几张。"""
        if "each" not in t:
            return [t]
        g, out = self.plan["groups"][t["each"]], []
        for i, (at, y) in enumerate(self.records(g["in"], g.get("at", "")), 1):
            x = {**t, "@home": {t["each"]: (g["in"], at, y)}, "@item": t["id"]}
            r = Row(x, {})
            try:
                out.append({**x, **{k: self.fmt(put_group(t[k], i), r) for k in ("id", "name", "row_id")}})
            except Missing as e:
                raise BadInput(f"“{t['name']}”第 {i} 张的编号、名字或行号填不出来：没有“{e}”", "plan") from None
        if not out:
            self.bare.append(t)
        return out

    def value(self, w):
        return w.get(self.R["value"])

    def reading(self, n):
        """→ (那一行, 没读出的原因)。同名的几行，读出的数都相同才引；都没有的，原因照抄没读出的里头排在最前、写了原因的那一行（读出了的，那一栏写的是在哪儿读的，不是原因）。"""
        self.asked.add(n)
        rows = self.one.get(n, [])
        got = [w for w in rows if self.value(w) is not None]
        sure = bool(got) and len({self.value(w) for w in got}) == 1
        for w in rows:                                                        # 同一样有几条读法，这一条没读到、别的读到了：看过，没用上
            self.touch(*(IDLE + p if sure and self.value(w) is None else p for p in self.at_reading(w)))
        if sure:
            return got[0], None
        return None, next((w[self.R["why"]] for w in rows if self.value(w) is None and w.get(self.R["why"])), None)

    def pick(self, n):
        """这个名字的那一行；同名的几行数不同，当没读出（和 reading 一样）。"""
        rows = self.one[n]
        w, why = self.reading(n) if len(rows) > 1 else (rows[0], None)
        if len(rows) > 1:
            self.asked.discard(n)                                             # 看一眼有没有，不算用到
        if w is None:
            w = {**rows[0], self.R["value"]: None, self.R["why"]: why}
            self.line_of[id(w)] = self.line_of[id(rows[0])]
            self.kept_alive.append(w)                                         # 按 id 记的，不能让它被收走
            if any(self.value(x) is not None for x in rows):
                self.clash.add(n)
        return w

    def gap(self, w):
        return w[self.R["name"]], w.get(self.R["why"])

    def group(self, n):
        """这种组有哪几组。"""
        if n not in self.groups:
            if n in self.late:
                raise BadInput(f"“{n}”这种组要等别的表都出完才定得了，只能用在收问题的那张表里", "plan")
            self.groups[n], self.lack[n] = None, []                           # 正在分
            self.groups[n] = self.traced(("组", n), lambda: self.members(n, self.plan["groups"][n]))
        if self.groups[n] is None:
            raise BadInput(f"“{n}”这种组的条件用到了它自己，分不出来", "plan")
        self.used(("组", n))
        return self.groups[n]

    def members(self, name, g):
        """一种组 → {组号: 这一组}。三种来路：读数的名字、某一块里的逐条记录、另一张表里写了某个字段的行。
        算不算一组定不了的，不当一组，记进 lack：接着它加几项的合计要空着。"""
        lack = self.lack.setdefault(name, [])
        if "rows" in g:
            return self.by_name(g, lack)
        if "in" in g:
            out = {}
            for i, (at, y) in enumerate(self.records(g["in"], g.get("at", "")), 1):
                if g.get("unused") and (g["in"], at) in self.taken:
                    continue
                row = Row({}, {}, recs={name: (g["in"], at, y)})
                ok = self.traced(("选", name, at), lambda: self.test(g.get("only"), row))        # noqa: B023 —— 当场就算
                self.used(("选", name, at))
                if ok:
                    out[i] = (g["in"], at, y)
                elif ok is None:
                    lack.append((g["in"] + at, None))
            return out
        rows = [r for t, r in self.rows() if t == g["table"] and g["has"] in r.entry]
        lack += [(f"{r.table['name']}/{r.name}", None) for r in rows if self.there(r) is None]
        return dict(enumerate((r for r in rows if self.there(r)), 1))

    def by_name(self, g, lack):
        """must 点名的格没有数的组不算；only 是这一组要满足的条件；join 给每组配上另一种组里对得上的头一个。
        must 那一格有这一行、没有读出数的，only 用到的格空着的，记进 lack。"""
        out = {}
        for n, rows in self.one.items():
            m = pattern(g["rows"]).fullmatch(n)
            if m and not (g.get("unused") and n in self.asked):
                out.setdefault(int(m["k"]) if m["k"].isdigit() else m["k"], {})[m["cell"]] = self.pick(n)
        if all(isinstance(k, int) for k in out):
            out = dict(sorted(out.items()))
        if "must" in g:
            out = {k: o for k, o in out.items() if g["must"] in o}
            for o in out.values():
                self.touch_reading(o[g["must"]])
            lack += [self.gap(o[g["must"]]) for o in out.values() if self.value(o[g["must"]]) is None]
            out = {k: o for k, o in out.items() if self.value(o[g["must"]]) is not None}
        if "only" in g:
            ok = {k: self.true(g["only"], o) for k, o in out.items()}
            lack += [next((self.gap(o[n]) for n in NAME.findall(g["only"]) if n in o and self.value(o[n]) is None), (o[g["must"]][self.R["name"]] if "must" in g else g["rows"], None))
                     for k, o in out.items() if ok[k] is None]
            out = {k: o for k, o in out.items() if ok[k]}
        for j, want in g.get("join", {}).items():
            theirs = self.by_name(want, [])
            for o in out.values():
                for h in theirs.values():
                    both = {**o, **{f"{j}.{c}": w for c, w in h.items()}}
                    if self.true(want["match"], both):
                        o.update(both)
                        break
        return out

    def records(self, source, at=""):
        """一份料、一个入参里的逐条记录 → [(位置, 记录)]。at 里的 * 是每一条都走进去；一条就是一段字的，当成只有“字”一栏。"""
        found = [("", self.given[source[len(GIVEN):]] if source.startswith(GIVEN) else self.src[source])]
        for p in at.split("/")[1:]:
            found = [(f"{a}/{i}", y) for a, o in found for i, y in (inside(o) if p == "*" else [(p, walk(o, "/" + p))])]
        return [(f"{a}/{i}", y if isinstance(y, dict) else Line(字=y)) for a, o in found for i, y in inside(o)]

    # ── 行 ──
    def place(self, want):
        """每张表的行摆好；placed 记清单里的每一条各出了哪几行。"""
        for t in self.tables:
            for i, e in enumerate(t["rows"] if isinstance(t["rows"], list) else ()):
                if "collect" in e or "take" in e or not want(e):
                    continue
                self.placed[t["id"], i] = rows = list(self.spread(t, i, e))
                for r in rows:
                    if r.name is None:
                        continue
                    if (t["id"], r.name) in self.index:
                        raise BadInput(f"“{t['name']}”里“{r.name}”有两行", "plan")
                    self.index[t["id"], r.name] = r

    def rows(self):
        """摆好的各行，照表的次序、清单里的次序 → [(表 id, 行)]。"""
        for t in self.tables:
            for i in range(len(t["rows"]) if isinstance(t["rows"], list) else 0):
                for r in self.placed.get((t["id"], i), ()):
                    yield t["id"], r

    @staticmethod
    def item(t, i, e, j=None):
        """清单里的哪一条：表 id/行名；没有行名的写它在清单里排第几。"""
        return f"{t.get('@item', t['id'])}/{e['name'] if 'name' in e else i + 1 if j is None else f'{i + 1}.{j + 1}'}"

    def spread(self, t, i, e):
        """清单里的一条 → 它出的几行；成组的每组各出一套，{k} 换成组号。"""
        if "each" not in e:
            r = Row(t, e, self.item(t, i, e))
            r.at += f"/rows/{i}"
            yield r
            return
        n = e["each"]
        g = self.plan["groups"][n]
        for k, m in self.group(n).items():
            for j, y in enumerate(e["rows"]):
                item, y = self.item(t, i, y, j), put_group(y, k)
                if "in" in g:
                    r = Row(t, y, item, recs={n: m})
                    if r.name is not None:
                        try:
                            named = r.name
                            r.name = self.traced(("行名", r), lambda: self.fmt(named, r))
                            r.deps = self.deps["行名", r]                      # entry 里留着原来的写法，出处要照它找到那条记录
                        except Missing as x:
                            raise BadInput(f"“{t['name']}”里从“{n}”第 {k} 条来的那一行，行名填不出来：没有“{x}”", "sources") from None
                elif "table" in g:
                    own = {a: b for a, b in m.entry.items() if a not in RESERVED}
                    r = Row(t, {**own, **m.entry[g["has"]], "条文": self.state("@条文", m)[1], **y}, item, m.own, m.recs, m.joins)
                    r.via = m
                else:
                    r = Row(t, y, item, m, joins=tuple(g.get("join", ())))
                r.at += f"/rows/{i}/rows/{j}"
                yield r

    def shown(self, t):
        """有没有这张表；条件用到的格空着、定不了的是 None。"""
        if t["id"] not in self.alive:
            self.ask(t["id"], t["name"])
            self.alive[t["id"]] = self.traced(("表", t["id"]), lambda: self.test(t.get("when"), Row(t, {})))
            self.asking.pop()
        self.used(("表", t["id"]))
        return self.alive[t["id"]]

    def there(self, r):
        """有没有这一行：这张表出了，when 成立才有，unless 成立就没有。用到的格空着的，unless 不算成立，when 定不了，是 None（也没有这一行）。"""
        if r not in self.alive:
            e = r.entry
            self.ask(r, f"{r.table['name']}/{r.name if r.name is not None else r.item}")

            def see():
                got = self.shown(r.table)
                if got is not False:
                    when = False if "unless" in e and self.holds(e["unless"], r) else self.test(e.get("when"), r)
                    got = when if got or when is False else None
                self.admitted(r)
                return got
            self.alive[r] = self.traced(("行", r), see)
            self.asking.pop()
        if self.free and r is self.free[0]:
            self.left_out.add(self.free)
        else:
            self.used(("行", r))
        return self.alive[r]

    def ask(self, k, name):
        """有没有这一行、这张表，正在看的记下来；看着看着又问到自己，就是绕成了圈。"""
        keys = [x for x, _n in self.asking]
        if k in keys:
            raise BadInput("这几样有没有，互相要看对方，定不下来：" + "、".join(n for _k, n in self.asking[keys.index(k):]), "plan")
        self.asking.append((k, name))

    def split(self, n):
        """[X]、[别名.X]、[X/列] → (表, 行名, 列)；没写列的，取那张表的 value 列。"""
        n, _, col = n.partition("/")
        a, dot, b = n.partition(".")
        t, x = (self.alias[a], b) if dot and a in self.alias else (self.alias[""], n)
        return t, x, col or t["value"]

    def find(self, n):
        """[X] 指的那一格 → (哪一行, 哪一列)；这一行这一次没有出的是 None。"""
        t, x, col = self.split(n)
        r = self.index.get((t["id"], x))
        if r is None and self.early:
            raise BadInput(f"分组的条件用到了“{n}”，它自己也要等分好组才有", "plan")
        return (r, col) if r is not None and self.there(r) else None

    def cell_name(self, n):
        t, x, col = self.split(n)
        return f"{t['name']}/{x}/{col}"

    @staticmethod
    def addr(r, title):
        """一格在格公式里怎么写：表名/行名/列；这一列写了 key 的用 key（列名带斜杠的，格公式引不到）。"""
        return f"{r.table['name']}/{r.name}/{next((c.get('key', title) for c in r.table['columns'] if c['title'] == title), title)}"

    # ── 条件 ──
    def look(self, n, own):
        """算式里 [n] 的数；空着是 None，这一行没有出就报 NoRow。"""
        if n in own:
            self.asked.add(own[n][self.R["name"]])
            self.touch_reading(own[n])
            return dec(self.value(own[n]))
        if n.startswith(CONST):
            self.touch_const(n[len(CONST):])
            return dec(self.const[n[len(CONST):]]["value"])
        at = self.find(n)
        if at is None:
            raise NoRow(n, self.open(n))
        return self.cell(*at).value

    def touch_const(self, n):
        self.touch(f"/plan/constants/{next(i for i, c in enumerate(self.plan['constants']) if c['name'] == n)}")

    def open(self, n):
        """[X] 指的那一行没有出，是因为有没有它还定不了。"""
        t, x, _col = self.split(n)
        r = self.index.get((t["id"], x))
        return r is not None and self.there(r) is None

    def true(self, src, own=None):
        """一条算式成不成立；用到的格空着、定不了的是 None。"""
        try:
            with self.frame(firm=True):
                v = calc(src, lambda n: self.look(n, own or {}))
        except NoRow as e:
            return None if e.open else False
        return None if v is None else v is True

    def state(self, key, r):
        """条件左边、字里要填的地方写的那样东西 → (有／空／没有……, 它的值)。"""
        some = lambda v: (HAS if v not in (None, "", []) else NONE, v)      # noqa: E731
        if key == "@条文":
            return some(r.entry.get("条文") or next((f.partition("/")[0] for f in r.entry.get("from", [])), None))
        if key[0] == "@" and r.deps:
            self.touch(*r.deps)
        if key == "@name" and r.name is not None:
            return HAS, Said(r.name)
        if key[0] == "@":
            v = r.entry.get(key[1:])
            return (HAS if v is not None else NONE), v
        if key[0] == "[":
            n = self.field(key, r)[1:-1]
            if n not in r.own and not n.startswith(CONST) and self.find(n) is None:
                return NONE, None
            v = self.look(n, r.own)
            return (HAS if v is not None else EMPTY), v
        a, dot, b = key.partition(".")
        if a == self.plan["readings"] and dot:
            w, _why = self.reading(b)
            return (HAS if w else EMPTY if b in self.one else NONE), w and self.value(w)
        if a == "组":
            g, _, c = b.partition(".")
            rows = list(self.group(g).values())
            if c:
                rows = [self.value(o[c]) for o in rows if c in o]
            return (NONE if not rows else HAS if not c or any(v is not None for v in rows) else EMPTY), len(rows)
        if a == "入参":
            self.touch_at(GIVEN + b)
            return some(self.given[b])
        if a in r.joins:
            return (HAS if any(x.startswith(a + ".") for x in r.own) else NONE), None
        if not dot:
            st = self.link(a, r)[0]
            return st, st
        st, found = self.link_by(a, r, b)
        return some(field_of(found[0][2], b) if st == HAS else None)

    def holds(self, c, r):
        return self.test(c, r) is True

    def test(self, c, r):
        """条件：没写就算成立；一条算式；或者几样东西各是什么状态、什么值，都对上才成立；any 是有一个成立就成立。
        用到的格空着、定不了的是 None：几样里有一样不成立就是不成立，any 里有一个成立就是成立，别的情形有一个定不了就定不了。"""
        with self.frame(firm=True):
            return self._test(c, r)

    def _test(self, c, r):
        if c is None:
            return True
        if isinstance(c, str):
            return self.true(self.field(c, r), r.own)
        if "any" in c:
            got = [self.test(x, r) for x in c["any"]]
            return True if True in got else None if None in got else False
        sure = True
        for k, want in c.items():
            try:                                                              # 右边写 {链.栏} 的，填好再比；有一处填不出来，这一条不成立
                want = [self.fmt(x, r) if isinstance(x, str) and "{" in x else x for x in as_list(want)]
            except Missing:
                return False
            st, v = self.state(k, r)
            if st in want or v is not None and v in want:
                continue
            blank = st == EMPTY or st == NONE and k[0] == "[" and self.open(self.field(k, r)[1:-1])
            if not blank or all(x in STATES for x in want):                   # 要的是哪种状态，空着也看得出来；要的是值，空着就定不了
                return False
            sure = None
        return sure

    def gaps(self, c, r):
        """条件定不了，是哪几处空着 → [(格名, None) 或 (读数名, 原因)…]，照条件里的先后。"""
        if isinstance(c, str):
            return [(n, None) for n in NAME.findall(self.field(c, r))]
        if "any" in c:
            return [g for x in c["any"] if self.test(x, r) is None for g in self.gaps(x, r)]
        read = self.plan["readings"] + "."
        return [(self.field(k, r)[1:-1], None) if k[0] == "[" else (k[len(read):], self.reading(k[len(read):])[1] or self.say("no_reason", r))
                for k in c if k[0] == "[" or k.startswith(read) and self.state(k, r)[0] == EMPTY]

    # ── 配记录 ──
    def link(self, n, r):
        """这一行在某一块里配上的记录 → (状态, [(哪一块, 位置, 记录)])。
        有、没有、不止一条（不挑）、不能用（只有一条，但不合 usable）。"""
        got = self._link(n, r)
        for b, at, _y in got[1]:
            self.touch_at(b, at)
        if n not in r.recs:
            self.used(("配", n, r))
        return got

    def link_by(self, n, r, *cols):
        """同 link，只用到配上的记录里这几栏的（2.11.12）：来处记到栏，靠哪几栏配上的也算用到。一条也不挑、不能用的，记整条。"""
        st, found = self._link(n, r)
        if st != HAS:
            return self.link(n, r)
        self.touch_columns(found[0], cols)
        if n not in r.recs:
            self.used(("配", n, r))
        return st, found

    def admitted(self, r):
        """行的条件——这种组的 only，这一行的 when、unless——看过的那几栏，正好是这里已经用到的那几条记录里的，也算用到（2.11.12）。三种写法一个规矩。
        别的记录、读数、别的格不添。这一行是从另一张表的一行来的，那一行凭什么出的也算。列上写明 row_free 的不算。"""
        recs = [*r.recs.values(), *(x for n in r.table.get("links", {}) for x in self.linked.get((n, r), (None, []))[1])]
        seen = [x[1:] if x[0] == DONE else x for x in self.frames[-1]]        # 只在核对里看过那条记录的，行的条件照旧算
        near = [p for p in uniq(self.place_of(s, at) for s, at, _y in recs) if p and any(x == p or x.startswith(p + "/") for x in seen)]
        while near and r is not None:
            looked = [x for k in [("行", r), *(("选", n, at) for n, (_s, at, _y) in r.recs.items())] for x in self.deps.get(k, ())]
            self.touch(*(x for x in looked if any(x.startswith(p + "/") for p in near)))
            r = r.via

    def touch_columns(self, rec, cols):
        """用到一条记录里的哪几栏。记录里没有这一栏的记整条；读数那一份照旧记整行：没读到的是按行认的。"""
        s, at, y = rec
        for b in cols:
            self.touch_at(s, at + ("" if s == self.plan["readings"] else way_to(y, b)))

    def _link(self, n, r):
        if n in r.recs:
            return HAS, [r.recs[n]]
        if (n, r) in self.linked:
            return self.linked[n, r]
        if n not in r.table.get("links", {}):
            return NONE, []                                                   # 这一行不是从这种组来的
        d = r.table["links"][n]
        every = self.records(d["in"], d.get("at", ""))

        def look_up():
            if "key" in d:
                try:
                    k = self.fmt(d["key"], r)
                except Missing:
                    k = None
                return [(at, y) for at, y in every if at.rpartition("/")[2] == k]
            if "same_place" in d:
                st, other = self.link(d["same_place"], r)
                k = other[0][1].rpartition("/")[2] if st == HAS else None
                return [(at, y) for at, y in every if at.rpartition("/")[2] == k]
            found = []
            for way in d["by"]:
                found = found or [(at, y) for at, y in every if self.fits(self.called(y, d["called"]), way, r)]
            return found

        def matched():
            found = look_up()
            by_name = "key" not in d and "same_place" not in d
            for at, y in found:                                               # 靠哪几栏配上的（按次序看到头一个有字的为止）、合不合用看的哪几栏
                tried = [w if isinstance(w, str) else w["of"] for w in d["called"]] if by_name else []
                last = next((i for i, b in enumerate(tried, 1) if y.get(b)), 0)
                self.touch_columns((d["in"], at, y), [b for b in [*tried[:last], *d.get("usable", {})] if b in y])
            return found
        found = self.traced(("配", n, r), matched, True)
        if not found:
            st = NONE
        elif len(found) > 1:
            st = MANY
        else:
            st = HAS if all(found[0][1].get(a) in as_list(b) for a, b in d.get("usable", {}).items()) else UNUSABLE
        self.linked[n, r] = st, [(d["in"], at, y) for at, y in found]
        return self.linked[n, r]

    @staticmethod
    def called(y, ways):
        """这条记录叫什么：按次序取第一个有字的；until 是从头取到这些字符为止。"""
        for w in ways:
            if isinstance(w, str):
                if y.get(w):
                    return y[w]
            elif y.get(w["of"]):
                return "".join(itertools.takewhile(lambda c: c not in w["until"], y[w["of"]]))
        return ""

    def fits(self, name, way, r):
        try:
            if "same" in way:
                return name != "" and name == self.fmt(way["same"], r)
            c = self.plan.get("classes", {}).get(self.fmt(way["like"], r))
        except Missing:
            return False
        return (bool(c) and (not c.get("end") or any(name.endswith(x) for x in c["end"])) and all(x in name for x in c.get("has", []))
                and not any(x in name for x in c.get("not", [])))

    # ── 拼字 ──
    def field(self, t, r):
        """@字段 换成清单这一行写的那个字段。"""
        def one(m):
            self.touch(*r.deps)
            v = r.name if m[1] == "name" and r.name is not None else r.entry.get(m[1])
            if v is None:
                raise Missing(m[1])
            return show(v)
        return FIELD.sub(one, t)

    def slot(self, x, r, extra):
        x, other, default = x.partition("?")
        try:
            with self.frame(firm=bool(other)):                                # 填不出来就换成默认的字：也是选路
                return self._slot(x, r, extra)
        except Missing:
            if other:
                return default
            raise

    def _slot(self, x, r, extra):
        if x in extra:
            return extra[x]
        if x[0] == "#":
            return format(self.number(r), f"0{x[1:] or 1}d")
        if x.startswith("空因."):
            return self.why_of(self.field(x[3:], r), r)
        if x in self.plan.get("texts", {}):
            return self.cut(self.plan["texts"][x], r)
        if "|" in x:                                                          # {链.栏|‘’}：配上几条都写，各套上这一对括号
            x, _, q = x.partition("|")
            a, _, b = x.partition(".")
            return "".join(q[0] + show(y.get(b, "")) + q[1] for y in self.each_of(a, r, b))
        a, _, b = x.partition(".")
        if a in self.src and a != self.plan["readings"]:
            v = walk(self.src[a], "/" + b.replace(".", "/"))
            self.touch_at(a, "/" + b.replace(".", "/") if v is not None else "")
            st = HAS if v not in (None, "", []) else NONE
        else:
            st, v = self.state(x, r)
            if st != HAS and a in r.table.get("links", {}) and self.link(a, r)[0] == UNUSABLE:
                v = field_of(self.link(a, r)[1][0][2], b)                           # 不能用的那一条，它的栏还可以写进句子
                st = HAS if v else st
        if st != HAS:
            raise Missing(x)
        if x[0] == "@" and isinstance(v, (str, list, dict)):
            return self.say(v, r, **extra)
        return self.words["and"].join(map(show, v)) if isinstance(v, list) else show(v)

    def fmt(self, t, r, **extra):
        return SLOT.sub(lambda m: self.slot(m[1], r, extra), t)

    def say(self, x, r, **extra):
        """一句给人看的字：words 里的名字或句子本身；一串，条件成立的几段接起来；first，头一段条件成立的。"""
        if isinstance(x, Said):
            return str(x)
        if isinstance(x, str):
            x = self.words.get(x, x)
        if isinstance(x, str):
            return self.fmt(x, r, **extra)
        if isinstance(x, list):
            return "".join(self.say(y, r, **extra) for y in x if not isinstance(y, dict) or self.holds(y.get("if"), r))
        if "first" in x:
            y = next((y for y in x["first"] if self.holds(y.get("if"), r)), None)
            return self.say(y["say"], r, **extra) if y else ""
        return self.say(x["say"], r, **extra) if self.holds(x.get("if"), r) else ""      # 单写一段的，if 也要看（2.11.11）

    def remark(self, x, r, clauses):
        """备注的一句：里头有一处填不出来，这一句就不写，表照出；哪一行少了哪一条的备注、缺哪一处，记进回执 unsaid。"""
        try:
            return self.say(x, r)
        except Missing as e:
            gone = {"row": f"{r.table['name']}/{r.label}", "clause": clause_ids(f for _i, f in clauses), "lacks": str(e)}
            self.unsaid += [gone] if gone not in self.unsaid else []
            return None

    def each_of(self, n, r, b):
        """配上几条都要的，用到每一条的这一栏。"""
        found = self._link(n, r)[1]
        for x in found:
            self.touch_columns(x, [b])
        if n not in r.recs:
            self.used(("配", n, r))
        return [y for _s, _at, y in found]

    def cut(self, how, r):
        """从一条记录或一个入参的原文里裁出一截。次序固定：去掉别的栏已有的字、去掉这几处、去空白、去尾巴、换成一种写法、只留这些字符。"""
        a, _, b = how["of"].partition(".")
        y = {}
        if a == "入参":
            self.touch_at(GIVEN + b)
            t = self.given[b]
        else:
            st, found = self.link_by(a, r, b, *(z for z in how.get("drop_fields", []) if z))
            y = found[0][2] if st == HAS else {}
            t = y.get(b)
        if not t:
            raise Missing(how["of"])
        t = show(t)
        for x in [*(y.get(z) for z in how.get("drop_fields", [])), *how.get("drop", [])]:
            t = t.replace(show(x), "", 1) if x else t
        t = re.sub(r"\s+", "", t)
        for x in how.get("tail", []):
            t = t.removesuffix(x)
        for x, others in how.get("same", {}).items():
            for z in others:
                t = t.replace(z, x)
        if "keep" in how:
            t = "".join(c for c in t if c in how["keep"])
        if not t:
            raise Missing(how["of"])
        return t

    # ── 一格 ──
    @staticmethod
    def number(r):
        if r.no is None:
            raise BadInput(f"“{r.table['name']}/{r.name}”的行号要等行都排好才有，算式和条件里引不到它", "plan")
        return r.no

    def steps(self, col, r):
        """这一格的几步：列上写的，或者 @字段 指的、清单这一行自己写的；use 是 shared 里几处共用的那几步。"""
        f = col["fill"]
        f = r.entry.get(f[1:]) if isinstance(f, str) else f
        for x in as_list(f):
            if "use" not in x:
                yield x
                continue
            ok = self.test(x.get("if"), r)
            if ok:
                yield from self.plan["shared"][x["use"]]
            elif ok is None:
                yield {"if": x["if"], "blank": "no_reason"}                   # 定不了走不走这几步：照这个条件空着

    def cell(self, r, title):
        key = (r, title)
        if key in self.memo:
            self.used(key)
            return self.memo[key]
        if key in self.busy:
            ring = self.busy[self.busy.index(key):]
            raise BadInput("这几格互相引用，算不出来：" + "、".join(f"{q.table['name']}/{q.label}/{c}" for q, c in ring), "plan")
        self.busy.append(key)

        def go():
            col = next(x for x in r.table["columns"] if x["title"] == title)
            self.free = (r, title) if col.get("row_free") else None
            c = self._cell(r, col)
            if not self.free:
                self.admitted(r)
            return c
        self.memo[key] = self.traced(key, go)
        self.busy.pop()
        self.used(key)
        return self.memo[key]

    def _cell(self, r, col):
        """checks 是“给空”的步子的条件看过的入参。里头别处没看过的，读到了的是核对做成了，
        通过、拦下都不算这一格用到（2.11.13）；没读到的，给出了数的格是核对没做成，也不算，空着的格照旧算：空着就是因为它。给出来的是域包自己写的定值的，都算。"""
        checks = {}
        c = self._walk(r, col, checks)
        lost = self.missing()
        for p in checks:
            at = p[1:] if p[0] in (SPARE, DONE) else p
            if p[0] == IDLE or at in self.frames[-1] or c.value is not None and not c.sourced:
                self.touch(p if p[0] == IDLE else at)
            else:
                self.touch(DONE + at if at not in lost else at if c.value is None else SPARE + at)
        return c

    def goes_on(self, x, r, col):
        """这一步填不出来的话，后面还有没有别的给数的步子（条件成不成立不管）。"""
        f = r.entry.get(col["fill"][1:]) if isinstance(col["fill"], str) else col["fill"]
        every = [z for y in as_list(f) for z in (self.plan["shared"][y["use"]] if "use" in y else [y])]
        at = next((i for i, y in enumerate(every) if y is x), -1)
        return any("blank" not in y for y in every[at + 1:])

    def by_material(self, seen):
        """给出来的东西有没有用到料里、任务里有的东西；没有的是域包自己写的定值，不能因为少记一处就当成有出处。"""
        return any(p[0] == "/" and not p.startswith("/plan/") and p not in self.missing() for p in seen)

    def _walk(self, r, col, checks):
        main, said, c = col["title"] == r.table.get("value"), None, Cell()
        for x in self.steps(col, r):
            c.src, c.uses, c.lack, c.clauses = {}, [], [], self.came(r, col, x)
            try:
                ok = self.meets(x, r, checks)
                if ok is None:
                    # 用到的格空着，定不了走哪一步：这一格也空着，原因照那一格
                    gaps = self.gaps(x["if"], r)
                    c.uses, c.lack = [n for n, w in gaps if w is None], [g for g in gaps if g[1] is not None]
                    c.why = self.reason(r, c, main)
                    return c
                if not ok:
                    continue
                verb = next(v for v in VERBS if v in x)
                c.uses, before = [], [*self.frames[-1], *checks]
                seen = {}
                try:
                    with self.frame(seen, verb in ("pick", "text") and self.goes_on(x, r, col)):      # 这两样填不出来就走下一步：也是选路
                        done, why = getattr(self, "_do_" + verb)(c, x[verb], x, r)
                finally:
                    self.touch(*seen)
                c.sourced = self.by_material(seen)
                if done and verb in ("index", "const", "text"):               # 次序号、写死的字：清单里写它的那一处
                    self.touch(self.home(r, col))
                if done and verb == "expr" and not c.uses:                    # 只有一个写死的数：写在清单这一行的字段里，就是这一行
                    self.touch(r.at if r.at and FIELD.search(x["expr"]) else self.home(r, col))
            except Missing:
                continue
            except NoRow as e:
                c.put = c.value = None
                c.src, c.why = {}, self.say("no_row", r, 名=str(e))
                return c
            if not done:
                said = said or why
                continue
            if verb in ("read", "expr") and main and c.put is not None:
                lit = c.put
                if self.broken(r):
                    c.value = None
                c.put = self.guard(lit, r)
            long = verb in ("read", "expr") and c.put is not None and len(c.put) > F.MAX_LEN
            if long:                                                          # 一格公式写不下这么多项：写算好的数，用到的每一格照样列在来处里
                c.put = None if c.value is None else show(c.value)
            if verb in ("read", "expr") and c.put is not None:
                c.put = json.loads(c.put) if re.fullmatch(r"\d+(\.\d+)?", c.put) else {EXPR_KEY: c.put}
            if c.value is None and verb not in ("blank", "copy"):
                c.why = self.reason(r, c, main)
            if "as" in x:
                c.src["how"] = x["as"]
            if main and "basis" in r.entry:
                c.src["basis"] = r.entry["basis"]
            c.clauses = uniq([*c.clauses, *((f"constants/{n}", f) for n in c.src.get("constants", []) for f in self.const[n]["from"]),
                              *((f"given/{n}", f) for n in c.src.get("given", []) for f in self.plan["given"][n].get("from", []))])
            gone = self.detour(x, r, col, before) if verb in ("read", "expr") and c.value is not None else []
            for p in gone:
                self.frames[-1].pop(p, None)
                self.touch(IDLE + p)
            if gone and "detour" in self.words:
                c.notes.append((self.say("detour", r, 名=self.words["and"].join(uniq(self.missing()[p] for p in gone))), c.clauses))
            if long and c.value is not None and "long" in self.words:
                c.notes.append((self.say("long", r), c.clauses))
            if "note" in x:
                c.notes.append((self.remark(x["note"], r, c.clauses), c.clauses))
            if "issue" in x:
                c.issues += self.raised(x["issue"], r, r.item if isinstance(col["fill"], str) else self.column(r, col), c.clauses)
            return c
        c = Cell()
        c.why, c.clauses = said or self.say("no_reason", r), self.came(r, col, {"@": 1})
        return c

    def meets(self, x, r, checks):
        """这一步的条件成不成立。“给空”的步子看过的另记进 checks，算不算用到等这一格填完再定（_cell）。"""
        with self.frame(checks if "blank" in x else None, "blank" not in x):
            if isinstance(x.get("if"), str):
                calc(self.field(x["if"], r), lambda n: self.look(n, r.own))          # 引到没有出的行：NoRow，这一格空着
            return self._test(x.get("if"), r)

    def raised(self, x, r, item, clauses, **extra):
        """一条要写进问题表的 → [(各栏的字, 出自哪几条)]；条件不成立的没有。from 不写就照 clauses。@deps 是这几句用到的入参。"""
        def tell():
            return {k: self.say(x[k], r, **extra) for k in ("say", "source", "detail") if k in x} if self.holds(x.get("if"), r) else None
        free, self.free = self.free, None                                     # 写进问题表的话，不归写明 row_free 的那一格
        self.frames.append({})
        try:
            got = tell()
            self.admitted(r)
        finally:
            self.free = free
            deps = tuple(self.frames.pop())
        return [] if got is None else [({**got, "@deps": (*deps, r.at)}, [(item, f) for f in x["from"]] if "from" in x else clauses)]

    @staticmethod
    def home(r, col):
        """这一格的填法写在清单的哪一处：清单这一行，或者那一列。"""
        t = r.table
        return r.at if isinstance(col.get("fill"), str) and r.at else f"{t['@at']}/columns/{next(i for i, c in enumerate(t['columns']) if c['title'] == col['title'])}"

    @staticmethod
    def column(r, col):
        return f"{r.table.get('@item', r.table['id'])}/{col['title']}"

    def came(self, r, col, x):
        """这一格出自哪几条 [(清单里的哪一条, 条文号)…]：列上写的、这一步写的；填法用到清单这一行写的字段的，再加这一行写的。
        “单位”那一格只见证管单位的那条，不算到每一行的条文头上。"""
        mine, column = isinstance(col["fill"], str), self.column(r, col)
        own = r.clauses if mine or "@" in json.dumps(x, ensure_ascii=False) else []
        return uniq([*own, *((column, f) for f in col.get("from", [])), *((r.item if mine else column, f) for f in x.get("from", []))])

    # 每个动作 → (填出来没有, 没填出来的原因)；read、expr 的 put 先放算式，由 _cell 收口
    def _do_index(self, c, a, x, r):
        c.put = self.number(r) - 1 + a
        c.value, c.src = dec(c.put), {"how": HOW_INDEX}
        return True, None

    def _do_const(self, c, a, x, r):
        c.put = c.value = a
        c.src = {"how": HOW_PLAN}
        return True, None

    def _do_read(self, c, a, x, r):
        w, why = self.reading(self.field(a, r))
        if w is None:
            return False, why
        c.value, c.put = dec(self.value(w)), self.ref(w)
        c.src = {"how": self.R["as"], "readings": [w[self.R["id"]]]}
        return True, None

    def _do_expr(self, c, a, x, r):
        parts, c.lack = self.grow(self.field(a, r), x.get("add"), r)
        e = " + ".join(parts)
        c.uses = uniq(NAME.findall(e))
        c.value, c.put, c.src = plus(parts, lambda n: self.look(n, r.own)), self.write(e, r), self.origin(e, r)
        if c.lack or any(n in r.own and r.own[n][self.R["name"]] in self.clash for n in c.uses):
            c.value = c.put = None                                            # 少加了几项，或者引的读数有两个说法：不写算式，免得成表以后又有了数
        return True, None

    def _do_pick(self, c, a, x, r):
        st, v = self.state(a, r)
        if st != HAS:
            return False, None
        if next(q for q in r.table["columns"] if q["title"] == self.busy[-1][1]).get("type") == "number" and isinstance(v, str):
            if not re.fullmatch(r"\d+(\.\d+)?", v):                        # 料里写成字的数：正好是一个数的当数写，不是的走下一步
                return False, None
            v = json.loads(show(dec(v)))
        c.put, c.value, c.src = v, dec(v) if is_number(v) else v, self.made("{" + a + "}", r)
        return True, None

    def _do_picture(self, c, a, x, r):
        """记录里那一栏写的是一张图的内容号（回执 files[].sha256 的原样，或带 sha256 的那一条文件记录）：
        照引擎认的写法 {"attachment": 内容号} 抄进整本的 pictures，格里写图的 id。本件不读图。"""
        st, v = self.state(a, r)
        sha = (v.get("sha256") or v.get("attachment")) if isinstance(v, dict) else v
        if st != HAS or not isinstance(sha, str) or not SHA256.fullmatch(sha):
            return False, None
        v = {"attachment": sha}
        caption = self.fmt(x["caption"], r) if "caption" in x else ""
        got = next((p for p in self.pictures if p["file"] == v and p.get("caption", "") == caption), None)
        if got is None:
            got = {"id": f"p{len(self.pictures) + 1}", "file": v, **({"caption": caption} if caption else {})}
            self.pictures.append(got)
        c.put = c.value = got["id"]
        c.src = self.made("{" + a + "}", r)
        return True, None

    def _do_text(self, c, a, x, r):
        c.put = c.value = self.fmt(a, r)
        c.src = self.made(a, r)
        return True, None

    def _do_copy(self, c, a, x, r):
        """那一格写了东西就引它；没写的这里也空着，同一个原因。那一格本来就没有话要写的（备注），这里也没有，不算空着。"""
        put, c.value, c.why = self.done[r.base].get(a, (None, None, None))
        self.used(("出", r.base, a))
        c.same = r.base, a
        if put is not None:
            c.put, c.src = {EXPR_KEY: self.addr(r.base, a)}, {"how": HOW_COPY, "cells": [f"{r.base.table['name']}/{r.base.label}/{a}"]}
        return True, None

    def rows_with(self, a, ids):
        """编号 → 这条记录出在哪几行。in 是几张表，照次序找，头一张里有的就算；写了 filled 的，那几列都空着的行不算。
        返回 (编号 → 行, 哪张表里都没有的编号, 编号 → 照清单没有出的那几行)；有行、那一列都空着的，哪边都不在。
        照清单没有出：配得上这条记录的行是有的，照 when、unless 这一次不出（或者 when 定不了）。"""
        found, seen, away = {}, set(), {}
        for tid in as_list(a["in"]):
            left = [x for x in ids if x not in seen]
            for q in [q for i, q in self.rows() if i == tid] if left else ():
                out = self.there(q)
                st, v = self.state(a["by"], q)
                if st != HAS or v not in left:
                    continue
                if not out:
                    away.setdefault(v, []).append(q)
                else:
                    seen.add(v)
                    if "filled" not in a or any(self.cell(q, z).value is not None for z in as_list(a["filled"])):
                        found.setdefault(v, []).append(q)
        away = {x: qs for x, qs in away.items() if x not in seen}
        return found, [x for x in ids if x not in seen and x not in away], away

    def not_out(self, where, ids, away):
        """点了名、照清单没有出的行：哪一处点的、哪个编号、哪一行、为什么没有出，记进回执 rows_away。"""
        for x in ids:
            for q in away.get(x, ()):
                y = {"at": where, "id": str(x), "row": f"{q.table['name']}/{q.item if q.name is None else q.name}", "why": "unknown" if self.there(q) is None else "when"}
                self.away += [y] if y not in self.away else []

    def _do_rows_of(self, c, a, x, r):
        """一串编号 → 这几条记录各出在哪一行，写成“表名/行名”，或者照 say 写（{表}、{行}，别的照那一行填）。
        有一个编号哪张表里都没有，这一步填不出来；照清单没有出的行不写，记进回执；一行都写不出的，也填不出来。"""
        st, ids = self.state(a["ids"], r)
        if st != HAS:
            return False, None
        ids = ids_of(ids, a)
        found, lost, away = self.rows_with(a, ids)
        if lost:
            return False, None
        self.not_out(f"{r.table['name']}/{r.label}", ids, away)
        if not found:                                                         # 下一步没有写原因的，就说这一句
            names = uniq(f"{q.table['name']}/{q.item if q.name is None else q.name}" for qs in away.values() for q in qs)
            return False, f"这一处带出的行这次表上没有：{self.words['and'].join(names)}" if names else "这一处带出的行，数都空着"
        said = []
        for q in uniq([q for y in ids for q in found.get(y, ())]):
            self.touch(*q.deps)
            said.append(self.say(a["say"], q, 表=q.table["name"], 行=q.label) if "say" in a else f"{q.table['name']}/{q.label}")
        c.put = c.value = self.words["and"].join(uniq(said))
        c.src = self.made("{" + a["ids"] + "}", r)
        return True, None

    def matched(self, t, m, rows, at, where):
        """marks 里写了 listed 的：标出来的行，要和另一份记录里点名的正好是同一批（那几列都空着的、照清单没有出的，两边都不算）。对不上就整本不出。"""
        L = m["listed"]
        g, _, b = L["ids"].partition(".")
        ids = uniq([x for y in self.group(g).values() for x in ids_of(field_of(y[2], b), L)])
        found, lost, away = self.rows_with({"in": t["id"], "by": L["by"], "filled": m["columns"]}, ids)
        want, got = {q for qs in found.values() for q in qs}, {rows[k][0] for k in at}
        if want != got or lost:
            more, less = [q.label for q in got if q not in want], [q.label for q in want if q not in got]
            tell = [f"{w}：{'、'.join(sorted(map(str, x))[:5])}" + (f" 等 {len(x)} 处" if len(x) > 5 else "") for w, x in
                    (("标了、没有点名的行", more), ("点了名、没有标的行", less), ("点了名、表里没有的编号", lost)) if x]
            raise BadInput(f"“{t['name']}”标出来的有 {len(got)} 行，“{L['ids']}”点名的有 {len(want)} 行，对不上，不出。" + "；".join(tell), "sources")
        self.not_out(where, ids, away)

    def starts(self, want, r):
        """这一行的这几列，都是以写明的那几个字开头。"""
        return all(str(self.cell(r, x).value or "").startswith(y) for x, y in want.items())

    def covered(self, t, C, rows, marked):
        """2.11.10：上方说了话的各条标出来的行合在一起，要正好是有一列以那几个字开头的行（filled 那一列空着的两边都不算；一行合两条的只算一行）。对不上就整本不出。"""
        have = {k for k, (r, _y, _got) in enumerate(rows) if self.cell(r, C["filled"]).value is not None}
        want = {k for k in have if self.starts(C["starts"], rows[k][0])}
        more, less = [sorted(x) for x in ((marked & have) - want, want - marked)]
        if more or less:
            word = "、".join(f"“{x}”写“{y}”" for x, y in C["starts"].items())
            tell = [f"{w}：{'、'.join(str(rows[k][0].label) for k in x[:5])}" + (f" 等 {len(x)} 处" if len(x) > 5 else "") for w, x in (("标了、没有这样写的行", more), ("这样写了、没有标的行", less)) if x]
            raise BadInput(f"“{t['name']}”标出来的有 {len(marked & have)} 行，{word}的有 {len(want)} 行，对不上，不出。" + "；".join(tell), "plan")

    @staticmethod
    def legend(colors, rows):
        """2.11.14：颜色各是什么意思，只说这张表里真有的几种底色，照清单写的先后；一种都没有就没有这一句。"""
        styles = [s for _r, y, _got in rows for d in [y.get(DISPLAY_KEY, {})] for s in (d, *d.get("cells", {}).values())]
        used = {COLOR_ALIAS.get(s["fill"], s["fill"]) for s in styles if "fill" in s}
        has = [say for name, say in colors["fills"].items() if COLOR_ALIAS.get(name, name) in used]
        return colors["say"].replace("{各色}", colors["sep"].join(has)) if has else ""

    def marked(self, t, rows):
        """2.11.9：清单的 marks——行上的依据合条件、那几列里又有字的行：给那几格上色，数有几行，写在表格上方。
        行 y 就地加 $style；返回 (表格上方的字, [(清单里的哪一条, 条文号, [行的位置])…])。照另一张表拿行的表写 "take"：照那张表的那几条，条件看原来那一行。
        表上写了 banner 的，各条的 say 是半句，有几行合的才有，用 sep 接起来放进 {各句}，合成一句；一条都没有就没有这一句。"""
        name, taken, (how, whole) = t.get("@item", t["id"]), t.get("marks") == "take", self.marks_of(t)
        said, hits, before = [], [], set()                                    # before：前面几条标了、上方也说了的行
        for i, m in enumerate(how, 1):
            at = []
            for k, (r, y, got) in enumerate(rows):
                has = [title for title, z in got if title in m["columns"] and z.value is not None]
                seen = {}
                with self.frame(seen, True):
                    ok = bool(has) and not (m.get("rest") and k in before) and self.holds(m.get("if"), r.base if taken else r) and self.starts(m.get("starts", {}), r.base if taken else r)
                    self.admitted(r.base if taken else r)
                if not ok:
                    continue
                at.append(k)
                if "style" in m:
                    cells = y.setdefault(DISPLAY_KEY, {"cells": {}})["cells"]
                    for title in has:
                        cells[title] = {**m["style"], **cells.get(title, {})}
                    key = ("出", r, DISPLAY_KEY)
                    self.deps[key] = tuple(uniq([*self.deps.get(key, ()), *seen]))
            hits.append((f"{name}/marks/{i}", m["from"], at))
            if "listed" in m and not taken:
                self.matched(t, m, rows, at, f"{name}/marks/{i}")
            half = self.say(m["say"], Row(t, {}), n=str(len(at))) if at and "say" in m else ""
            if half:                                                          # 只上色的、这句话写出来是空的，上方那句话没有数它：rest、cover 都不看
                said.append(half)
                before.update(at)
        if whole and "cover" in whole and not taken:
            self.covered(t, whole["cover"], rows, before)
        text = self.say(whole["say"], Row(t, {}), 各句=whole["sep"].join(said)) if whole and said else "\n".join(said)
        if text and whole and "colors" in whole:
            text += self.legend(whole["colors"], rows)
        if len(text) > MAX_BANNER:
            raise BadInput(f"“{t['name']}”上方的字有 {len(text)} 个，超过 {MAX_BANNER} 个的上限", "plan")
        return text, hits

    def _do_blank(self, c, a, x, r):
        c.put = c.value = None
        c.why = self.cell(r, a["as"]).why if isinstance(a, dict) and "as" in a else self.say(a, r) or self.say("no_reason", r)
        return True, None

    # ── 写成格公式 ──
    def ref(self, w):
        return f"{self.books}/{w[self.R['id']]}/{self.R['value']}"

    def grow(self, e, add, r):
        """add：这种组有几组就接着加几项 → (要加的几项，头一项是算式本身；定不了该不该加的)。条件不成立、没有出的行，那一项不加；
        有没有还定不了的，或者算不算一组就定不了的，都记下来，这个合计要空着。"""
        parts, lack = [e], []
        for k in self.group(add["each"]) if add else ():
            for t in add["terms"]:
                t = put_group(t, k)
                gone = [n for n in NAME.findall(t) if not n.startswith(CONST) and self.find(n) is None]
                if not gone:
                    parts.append(t)
                lack += [(self.cell_name(n), self.say("no_row", r, 名=n)) for n in gone if self.open(n)]
        if add:
            lack += [(n, self.words["sep"].join(x for x in (self.say("no_row", r, 名=n), why) if x)) for n, why in self.lack[add["each"]]]
        return parts, uniq(lack)

    def kept(self, a, r):
        try:
            return calc(self.field(a["must"], r), lambda n: self.look(n, r.own))
        except NoRow:
            return None

    def broken(self, r):
        """agree：用到的几个数都有，就必须成立，不成立不给数；缺一个的当没核过，不拦。返回头一条不成立的。"""
        return next((a for a in r.entry.get("agree", []) if self.kept(a, r) is False), None)

    def guard(self, lit, r):
        """agree 核得了的几条写进格里，成表以后照样看得见。"""
        for a in r.entry.get("agree", []):
            if self.kept(a, r) is not None:
                lit = f"if({self.write(self.field(a['must'], r), r)}, {lit}, \"\")"
        return lit

    def write(self, e, r):
        """清单的方括号换成格公式认的指法：表名/行名/列名。"""
        def one(m):
            n = m[1]
            if n in r.own:
                return self.ref(r.own[n])
            if n.startswith(CONST):
                return show(self.const[n[len(CONST):]]["value"])
            return self.addr(*self.find(n))
        return NAME.sub(one, e)

    # ── 出处 ──
    def origin(self, e, r):
        """算出来的一格用了哪几样。只引一个读数的来历照那份料，只用定值的算清单定值。"""
        names = uniq(NAME.findall(e))
        reads = [r.own[n][self.R["id"]] for n in names if n in r.own]
        fixed = [n[len(CONST):] for n in names if n not in r.own and n.startswith(CONST)]
        cells = [self.cell_name(n) for n in names if n not in r.own and not n.startswith(CONST)]
        how = HOW_FIXED if fixed and not reads and not cells else self.R["as"] if reads and e == f"[{names[0]}]" else HOW_COMPUTED
        return {"how": how, **{a: b for a, b in (("readings", reads), ("constants", fixed), ("cells", cells)) if b}}

    def made(self, t, r):
        """一段字是用哪几样拼的：配上的记录（写到哪一块的哪个位置）、别的格、入参、清单里写的字。"""
        recs, reads, cells, given, todo = [], [], [], [], SLOT.findall(t)
        while todo:
            x = todo.pop(0).partition("?")[0].partition("|")[0]
            if x in self.plan.get("texts", {}):
                x = self.plan["texts"][x]["of"]
            a, _, b = x.partition(".")
            if x[0] == "@":
                v = r.entry.get(x[1:])
                todo += SLOT.findall(v) if type(v) is str else []             # 已经拼好的字（Said）不再拆
            elif x[0] == "[":
                n = self.field(x, r)[1:-1]
                if n in r.own:
                    reads.append(r.own[n][self.R["id"]])
                elif not n.startswith(CONST):
                    cells.append(self.cell_name(n))
            elif a == "入参":
                given.append(b)
            elif a == self.plan["readings"] and b:
                w = self.reading(b)[0]
                reads += [w[self.R["id"]]] if w else []
            elif a in r.recs or a in r.table.get("links", {}):
                for s, at, _y in self._link(a, r)[1]:                         # 只写它叫什么；用到哪一栏，取它的时候已经记了
                    if s.startswith(GIVEN):
                        given.append(s[len(GIVEN):])
                    else:
                        recs.append(f"{s}{at}/{b}")
            elif a in self.src:
                recs.append(f"{a}/{b.replace('.', '/')}")
        how = (self.how[recs[0].partition("/")[0]] if recs else self.R["as"] if reads and not cells else HOW_COMPUTED if cells
               else HOW_GIVEN if given else HOW_PLAN)
        return {"how": how, **{a: uniq(b) for a, b in (("records", recs), ("readings", reads), ("cells", cells), ("given", given)) if b}}

    # ── 空着的原因 ──
    def reason(self, r, c, main):
        """清单写了的照写；没有写的，照算式里排在最前的那个空格的原因。agree、why 只管 value 那一列。"""
        a = self.broken(r) if main else None
        if a:
            return self.say(a["say"], r)
        for w in r.entry.get("why", []) if main else ():
            if self.holds(w.get("if"), r):
                return self.chase(r, self.cited(w["say"], r)) or self.say(w["say"], r)
        return (c.lack[0][1] if c.lack else None) or self.chase(r, c.uses) or self.say("no_reason", r)

    def cited(self, x, r):
        """一句话里直接写出来的几格：有一格空着，这句话就写不成，改照那一格的原因。"""
        x = self.words.get(x, x) if isinstance(x, str) else x
        return [self.field(y, r)[1:-1] for y in SLOT.findall(x) if y[0] == "[" and "?" not in y] if isinstance(x, str) else []

    def chase(self, r, names):
        for n in names:
            if n in r.own:
                if self.value(r.own[n]) is None:
                    return r.own[n].get(self.R["why"]) or self.say("no_reason", r)
                continue
            if n.startswith(CONST):
                continue
            at = self.find(n)
            if at is None:
                return self.say("no_row", r, 名=n)
            c = self.cell(*at)
            if c.value is None:
                return c.why
        return None

    def why_of(self, n, r):
        """{空因.X}：X 是一格的名字，或者 读数.名字。"""
        a, dot, b = n.partition(".")
        why = self.reading(b)[1] if dot and a == self.plan["readings"] else self.chase(r, [n])
        if why is None:
            raise Missing(n)
        return why

    def roots(self, r, c, title, seen=()):
        """这一格空着，追到底是哪几处空：[(哪一处, 原因)…]，一处不少。"""
        if c.same:
            return self.roots(c.same[0], self.cell(*c.same), c.same[1])
        out = list(c.lack)
        for n in c.uses:
            if n in r.own:
                if self.value(r.own[n]) is None:
                    out.append((r.own[n][self.R["name"]], r.own[n].get(self.R["why"]) or self.say("no_reason", r)))
                continue
            if n in seen or n.startswith(CONST):
                continue
            at = self.find(n)
            if at is None:
                out.append((self.cell_name(n), self.say("no_row", r, 名=n)))
                continue
            z = self.cell(*at)
            if z.value is None:
                out += self.roots(at[0], z, at[1], (*seen, n))
        return uniq(out) or [(f"{r.table['name']}/{r.label}/{title}", c.why)]


# ---------------------------------------------------------------- 整本
class Book(Filler):
    """→ sheets：[(表, 列, 行 | None)]，行是 [(Row, 写进表里的一行, [(列名, Cell)])]；None 是整块放进来的那张表。"""

    def run(self):
        self.absent, self.issues, self.left, done = [], [], set(), {}
        self.unsaid = []                                                      # 没写出来的备注
        self.pictures = []                                                    # 格里放的图：[{id, file, caption?}]，同一张图只记一次
        self.away = []                                                        # 点了名、照清单没有出的行
        self.heads = {}                                                       # 表 id → [(从第几行起, 上方的一句)…]
        self.columns = set()                                                  # 只因为一行都没有才记下的列：别的几张里有行的，不算没有出
        for t in self.bare:
            self.not_there(t, "none", {f"组.{t['each']}": NONE})
        kind = lambda t: 0 if isinstance(t["rows"], dict) else 2 if any("collect" in e for e in t["rows"]) else 1 if any("take" in e for e in t["rows"]) else 0      # noqa: E731
        for t in sorted(self.tables, key=kind):                               # 照抄别的表的后出，收问题的那张最后出
            if self.shown(t):
                done[t["id"]] = None if isinstance(t["rows"], dict) else self.sheet(t, kind(t) == 2)
            else:
                self.not_there(t, "unknown" if self.shown(t) is None else "when", t["when"])
        self.settle()
        return [(t, [{k: v for k, v in c.items() if k not in COLUMN_KEYS} for c in t["columns"]], done[t["id"]]) for t in self.tables if t["id"] in done]

    def not_there(self, t, why, because):
        """这张表没有出：它自己，和它下面的每一条（列、行、notes、issues），都是同一个缘故没有出。"""
        name = t.get("@item", t["id"])
        self.absent.append((name, t.get("from", []), why, because))
        rows = t["rows"] if isinstance(t["rows"], list) else []
        for i, e in enumerate(rows):
            if "take" in e:
                self.absent.append((f"{name}/{e['take']}", e["from"], why, because))
            elif "collect" not in e:
                self.absent += [(self.item(t, i, y, j), y.get("from", []), why, because) for j, y in ([(None, e)] if "each" not in e else enumerate(e["rows"]))]
        self.no_columns(t, why, because)
        for k in ("notes", "issues"):
            self.absent += [(f"{name}/{k}/{i}", x.get("from", []), why, because) for i, x in enumerate(t.get(k, []), 1)]
        self.absent += [(f"{name}/marks/{i}", m["from"], why, because) for i, m in enumerate(self.marks_of(t)[0], 1)]

    def marks_of(self, t):
        """这张表的 marks 和 banner；从另一张表拿行、写 take 的，是那张表的。"""
        if t.get("marks") == "take":
            t = next(q for q in self.tables if q["id"] == t["rows"][0]["take"])
        return t.get("marks", []), t.get("banner")

    def no_columns(self, t, why, because):
        name = t.get("@item", t["id"])
        for c in t["columns"]:
            clauses = column_clauses(c)
            if clauses:
                self.absent.append((f"{name}/{c['title']}", clauses, why, because))
                self.columns.add(f"{name}/{c['title']}")

    def sheet(self, t, last):
        rows, heads = [], self.heads.setdefault(t["id"], [])
        if last:
            self.settle()
            self.groups.update({n: self.members(n, self.plan["groups"][n]) for n in self.late})
            self.left = {w[self.R["name"]] for n in self.late if "rows" in self.plan["groups"][n] for m in self.groups[n].values() for w in m.values()}
        for i, e in enumerate(t["rows"]):
            if "collect" in e:
                for q, f in self.issues:
                    r = Row(t, q, clauses=f)
                    r.deps = q.get("@deps", ())
                    rows.append(r)
                continue
            if "take" in e:
                rows += self.take(t, i, e)
                continue
            if e.get("each") in self.late:
                self.placed[t["id"], i] = list(self.spread(t, i, e))
            got = self.placed[t["id"], i]
            if "each" in e and not got:
                self.absent += [(self.item(t, i, y, j), y["from"], "none", {f"组.{e['each']}": NONE}) for j, y in enumerate(e["rows"])]
            n = len(rows)
            for r in got:
                if self.there(r):
                    rows.append(r)
                    if "head" in e and len(rows) == n + 1:
                        heads.append((n, e["head"]))
                else:
                    c = {k: r.entry[k] for k in ("when", "unless") if k in r.entry}
                    self.absent.append((r.item, r.entry["from"], "unknown" if self.there(r) is None else "when", c))
        if "order" in t:
            rows.sort(key=lambda r: self.nth(t["order"], r) or (float("inf"),))
        if last:
            rows = self.merged(t, rows)
        for i, r in enumerate(rows, 1):
            r.no = i
        if not rows:
            self.no_columns(t, "none", {t["id"]: "没有行"})
        return [self.line(t, r) for r in rows]

    def nth(self, n, r):
        """这一行在那一份料里配上的是第几条；没有配上，或者不止一条的，是 None。"""
        st, found = self.link(n, r)
        return tuple(int(x) for x in found[0][1].split("/")[1:] if x.isdigit()) if st == HAS else None

    def take(self, t, i, e):
        """从另一张表里拿几行：那张表的 by 配上的，正好在这张表的那条记录里头；次序照记录里的先后。"""
        src, at, _y = t["@home"][t["each"]]
        got = []
        for tid, q in self.rows():
            if tid == e["take"] and self.there(q):
                st, found = self.link(e["by"], q)
                if st == HAS and found[0][0] == src and found[0][1].startswith(at + "/"):
                    got.append(q)
        got.sort(key=lambda q: self.nth(e["by"], q))
        item = f"{t['@item']}/{e['take']}"
        if not got:
            self.absent.append((item, e["from"], "none", {"take": e["take"]}))
        return [Row(t, {"name": q.name, "from": e["from"]}, item, base=q) for q in got]

    def settle(self):
        """落到了行里的记录：有一行配上它，或者有一行就是从它来的；一条记录出了一张表的，也算。"""
        self.taken = {(s, at) for t in self.tables for s, at, _y in t.get("@home", {}).values()}
        for _t, r in self.rows():
            if self.there(r):
                self.taken |= {(s, at) for n, (s, at, _y) in r.recs.items() if n not in self.late}
                self.taken |= {(s, at) for n in r.table.get("links", {}) for s, at, _y in self.link(n, r)[1]}

    def merged(self, t, rows):
        """问题表里说的是同一句、出处也相同的，并成一行：涉及的行接起来，细节接起来；同一张表的只写一次表名。"""
        out = {}
        pictured = any(c.get("type") == "picture" for c in t["columns"])      # 2.12.0：有图的列时，各行要凭行名和它那条记录配图

        def told(r):
            e = {**r.entry, **{k: self.say(r.entry[k], r) for k in ISSUE_KEYS if k in r.entry}}
            self.admitted(r)
            return e
        for r in rows:
            e = self.traced(("问题", r), lambda: told(r))
            own = r if pictured and r.name is not None else None                 # 这样的行：名字不同的不并，名字和记录带到并出来的行上
            o, clauses = out.setdefault((e["say"], e["source"], own and own.name), ({**e, "where": [], "detail": [], "@deps": [], "@own": own}, []))
            o["@deps"] += [*r.deps, *self.deps["问题", r], *([r.at] if "/rows/" in r.at else [])]
            o["where"].append(e["where"])
            o["detail"] += [e["detail"]] if e.get("detail") else []
            clauses += r.clauses
        res = []
        for o, clauses in out.values():
            parts, before = [], None
            for w in uniq(o["where"]):
                a, slash, b = w.partition("/")
                parts += [w] if a != before else [b] if slash else []
                before = a
            o["where"], o["detail"] = self.words["and"].join(parts), self.words["sep"].join(uniq(o["detail"])) or None
            own = o.pop("@own")
            res.append(Row(t, {k: Said(v) if isinstance(v, str) else v for k, v in o.items() if v is not None}, clauses=uniq(clauses)))
            if own is not None:
                res[-1].name, res[-1].recs, res[-1].own, res[-1].joins = own.name, own.recs, own.own, own.joins
            res[-1].deps = tuple(uniq(o["@deps"]))
        return res

    def leaned(self, r, title):
        """写明 row_free 的一格，照没有写时算，用到了哪几处入参。"""
        with self.frame(seen := {}):
            self.used((r, title))
            if (r, title) in self.left_out:
                self.used(("行", r))
            self.admitted(r)
        return tuple(seen)

    def tells(self, col, r, z, where):
        """列上的 tells——这一行合 if、不合 unless，这一格又有字的，字里要有写明的那几个字；少了就整本不出（2.11.12）。定不了合不合的，当要写明。
        只核，不算这一格的来处。"""
        with self.frame({}):
            for x in col.get("tells", ()) if z.value not in (None, "") else ():          # 写了空字的也是空着
                if x["has"] not in show(z.value) and self.test(x.get("if"), r) is not False and not ("unless" in x and self.holds(x["unless"], r)):
                    raise BadInput(f"“{where}”的“{col['title']}”里要写明“{x['has']}”，这次没有写，不出", "plan")

    def line(self, t, r):
        """一行：填各格；没有数的格，原因收进 collect: reasons 那一列。"""
        name, where = t.get("@item", t["id"]), f"{t['name']}/{r.label}"
        y, whys, got = {ID_KEY: f"{t['row_id']}{r.no:03d}"}, [], []
        self.deps["出", r, ID_KEY] = (f"{t['@at']}/row_id",)

        def told(f):                                                          # 一句话，连同它用到的入参
            self.frames.append({})
            try:
                x = f()
                self.admitted(r)
            finally:
                deps = tuple(self.frames.pop())
            return x, deps
        notes = [(*told(lambda: self.remark(n, r, r.clauses)), r.clauses) for n in r.entry.get("notes", [])]
        for c in t["columns"]:
            if "fill" not in c:
                continue
            title = c["title"]
            z = self.cell(r, title)
            deps = self.deps["出", r, title] = self.deps[r, title]
            if c.get("row_free"):                                             # 它的备注、缺数原因、问题写在别处，那几处照旧算行的条件
                deps = self.leaned(r, title)
            if z.put is None and z.value is None and z.why is None:
                continue                                                      # 照抄的那一格本来就没有话要写
            got.append((title, z))
            self.tells(c, r, z, where)
            if z.put is not None:
                y[title] = z.put
            issues = list(z.issues)
            if z.value is None:                                               # 为什么空着，说的就是核对：它看过的，算这句话的来处
                deps = tuple(uniq(d[1:] if d[0] == DONE else d for d in deps))
                whys.append((self.say("reason", r, 格=title, 原因=z.why), deps, z.clauses))
                if "if_blank" in c:
                    issues += [({**q, "@deps": (*q["@deps"], *deps)}, f) for q, f in self.raised(c["if_blank"], r, self.column(r, c), z.clauses, 原因=z.why)]
            notes += [(x, deps, f) for x, f in z.notes]
            self.issues += [({**q, "where": where}, f) for q, f in issues]
        for i, n in enumerate(t.get("notes", []), 1):
            x, deps = told(lambda: self.remark(n["say"], r, [(None, f) for f in n["from"]]) if self.holds(n.get("if"), r) else None)
            notes += [(x, deps, [(f"{name}/notes/{i}", f) for f in n["from"]])] if x is not None else []
        self.issues += [({**q, "where": where}, f) for i, x in enumerate(t.get("issues", []), 1) for q, f in self.raised(x, r, f"{name}/issues/{i}", [])]
        for c in t["columns"]:
            said = [x for x in {"notes": notes, "reasons": whys}.get(c.get("collect"), []) if x[0]]
            if not said and not c.get("always"):
                continue
            y[c["title"]] = self.words["sep"].join(x for x, _d, _f in said)
            self.deps["出", r, c["title"]] = tuple(uniq([d for _x, deps, _f in said for d in deps])) or (self.home(r, c),)
            if said:
                z = Cell()
                z.put = z.value = y[c["title"]]
                z.src, z.gathered = {"how": HOW_GATHER}, True
                z.clauses = uniq([*((self.column(r, c), f) for f in c.get("from", [])), *(p for _x, _d, f in said for p in f)])
                got.append((c["title"], z))
        self.done[r] = {title: (z.put, z.value, z.why) for title, z in got}
        self.done[r].update({c["title"]: ("", "", None) for c in t["columns"] if y.get(c["title"]) == ""})
        return r, y, got

    def unused(self):
        """没用到的读数（名字）；要逐条落到行里的几块材料里，没有落到任何一行的记录（位置）。"""
        blocks = [(d["in"], d.get("at", "")) for t in self.tables for d in t.get("links", {}).values() if "by" in d]
        blocks += [(g["in"], g.get("at", "")) for g in self.plan.get("groups", {}).values() if "in" in g]
        names = [n for n in self.one if n not in self.asked or n in self.left]       # 只在“没用到”那句话里出现的，照样算没用到
        return {self.plan["readings"]: names, **{b + at: [p for p, _y in self.records(b, at) if (b, p) not in self.taken] for b, at in uniq(blocks)}}


def column_clauses(c):
    """一列自己的条文：列上写的，和它的填法写在列上时各步写的。"""
    steps = [x for x in as_list(c.get("fill")) if isinstance(x, dict)]
    return uniq([*c.get("from", []), *(f for x in steps for f in x.get("from", []))])


def places_of(given, key, value):
    """名字 → 它在入参里的位置：[(位置, 有几项)]。只写了一条的不用数几项，写 None。"""
    out = {}
    for i, x in enumerate(given or []):
        out.setdefault(x["name"], []).append((f"/{key}/{i}/{value}", len(x[value]) if isinstance(x[value], list) else None))
    return {n: [(at[0][0], None)] if len(at) == 1 else at for n, at in out.items()}


class Origins:
    """填好的每一格由哪几处入参算出。出自同几处的格并成一条；一整行都出自同几处的，只写那一行。"""

    def __init__(self, assumed=()):
        self.by, self.assumed = {}, set(assumed)             # assumed：清单里写明是约定的几个定值的位置

    def row(self, ptr, y, deps):
        """y 是写进表里的一行；deps：列名 → 入参位置。"""
        got = {}
        for k in y:
            d = {x for x in deps(k) if x[0] == "/"}
            idle = {x[1:] for x in deps(k) if x[0] in (IDLE, SPARE)} - d
            done = {x[1:] for x in deps(k) if x[0] == DONE} - d - idle
            d = {x for x in d if not x.startswith("/plan/tables/")} or d      # 有别的入参的，不再说清单里写填法的那一处
            got[k] = tuple(tuple(sorted(x, key=natural)) for x in (d, idle, done))
        if len(set(got.values())) == 1:
            got = {None: next(iter(got.values()))}
        for k, d in got.items():
            self.by.setdefault(d, []).append(ptr if k is None else f"{ptr}/{step(k)}")

    def at(self, ptr, place):
        """整块搬来的一格，出自材料里的那一格。"""
        if place is not None:
            self.by.setdefault(((place,), (), ()), []).append(ptr)

    def out(self):
        return [{"at": at, "from": list(d), **({"absent": list(idle)} if idle else {}), **({"checked": list(done)} if done else {}),
                 **({"assumed": [x for x in d if x in self.assumed]} if self.assumed & set(d) else {})} for (d, idle, done), at in self.by.items() if d or idle or done]


class Claims:
    """每个有字的格自称是什么等级（2.11.16）：清单在写来处的那一列上写 grade，说它管哪几列、来处以哪几个字开头算读出来的、哪几个字算推出来的。
    只是照来处那一格的字说自称什么，配不配得上由引擎顺着 origins 查。来处没写、开头的字清单没有说的，是 unsaid。没有写 grade 的列不列。"""

    def __init__(self):
        self.by = {"proved": [], "inferred": [], "unsaid": []}

    def row(self, ptr, grades, cell):
        """cell：列名 → (这一列在行里的键, 值)；没有这一格的是 None。"""
        for c in grades:
            g, said = c["grade"], (cell(c["title"]) or (None, None))[1]
            level = next((k for k in ("proved", "inferred") if isinstance(said, str) and said.startswith(tuple(g[k]))), "unsaid")
            for k, v in filter(None, map(cell, as_list(g["of"]))):
                if v not in (None, ""):
                    self.by[level].append(f"{ptr}/{step(k)}")

    def out(self):
        return [{"level": k, "at": at} for k, at in self.by.items() if at]


def column_of(y, columns):
    """整块搬来的一行：列名 → (它在行里的键, 值)。"""
    if not isinstance(y, dict):
        return {c["title"]: (i, v) for i, (c, v) in enumerate(zip(columns, y))}.get
    return {c["title"]: (k, y[k]) for c in columns for k in (c.get("key"), c["title"]) if k in y}.get


def natural(ptr):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in ptr.split("/")]


def sources_of(given):
    """名字 → 一整块。同名的几条照次序接起来（一块超过一条引用的上限、分几条写时）。"""
    out = {}
    for name, blocks in given.items():
        if len(blocks) > 1 and not all(isinstance(b, list) for b in blocks):
            raise BadInput(f"“{name}”写了几条，每一条都要指到一个数组才接得起来", "sources")
        out[name] = blocks[0] if len(blocks) == 1 else [x for b in blocks for x in b]
    return out


class Witness:
    """清单的哪一条填出了哪几行哪几格。同一条里填法相同的几行并成一项；一段里每一行都在的，只写这一段的指针。"""

    def __init__(self):
        self.tables, self.rows, self.size = {}, {}, {}         # size：一段的指针 → 这一段有几行

    def whole(self, at):
        out, by = [], {}
        for p in at:
            by.setdefault(p.rpartition("/")[0], []).append(p)
        for part, ps in by.items():
            out += [part] if len(ps) == self.size.get(part, 0) > 1 else ps
        return out

    def add(self, item, clauses, at, col, filled):
        clauses = tuple(clause_ids(clauses))
        if clauses:
            got = self.rows.setdefault((item, clauses), {}).setdefault(at, ([], []))[0 if filled else 1]
            if col not in got:
                got.append(col)

    def there(self, item, clauses, at):
        """这张表、这一行出了：at 指到它，没有哪一格。"""
        if clauses:
            self.tables.setdefault((item, tuple(clause_ids(clauses))), []).append(at)

    def out(self):
        res = [{"item": i, "clause": list(c), "at": self.whole(uniq(at)), "filled": [], "blank": []} for (i, c), at in self.tables.items()]
        for (item, clauses), rows in self.rows.items():
            same = {}
            for at, (f, b) in rows.items():
                same.setdefault((tuple(f), tuple(b)), []).append(at)
            same = {k: self.whole(at) for k, at in same.items()}
            res += [{"item": item, "clause": list(clauses), "at": at, "filled": list(f), "blank": list(b)} for (f, b), at in same.items()]
        return res


def _check_rows(sources, sheets, rows_of, pictures=None):
    """填好的整本交表格工具自己的求值器整本算一遍，和本件算出的逐格比；不同就不出。"""
    text = lambda v: "" if v is None else show(v)                            # noqa: E731
    table = {"title": "x", **({"pictures": pictures} if pictures else {}), "sheets": [{"id": s["id"], "name": s["name"], "columns": s["columns"],
                                       "rows": [r for p in s["parts"] for r in p] if "parts" in s else sources[s["source"]]} for s in sheets]}
    for s, sh in zip(sheets, normalize(table, True).sheets):
        at = {k.title: j for j, k in enumerate(sh.columns)}
        for (r, _y, got), vals in zip(rows_of.get(s["id"], ()), sh.rows):
            for title, z in got:
                if text(vals[at[title]]) != text(z.value):
                    raise BadInput(f"“{s['name']}/{r.label}/{title}”填的时候是“{text(z.value)}”，出成表以后是“{text(vals[at[title]])}”，对不上，不出。"
                                   "格公式按前三列里的字找行，引到的那一行，前三列里要有一格正好写着它的行名", "plan")


def fill(plan, package, version, sources, given=None, where=None):
    """→ (回执, 出处全表)。清单先过自查。"""
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, DEEP))                                  # 一格引上一格，一百多行连着引也要算得出
    try:
        out, report, rows_of = _fill(plan, package, version, sources, given or {}, where)
    except Missing as e:                                                      # 表头、问题、空着的原因里的一句：不写会让人少看到一件事，整本不出，说清是哪里
        raise BadInput(f"清单里有一句话填不出来：没有“{e}”。那一处写上默认的字（{{{e}?默认的字}}），或者给这一句加上条件", "plan") from None
    finally:
        sys.setrecursionlimit(limit)
    _check_rows(sources, out["sheets"], rows_of, out.get("pictures"))         # 照出表时的上限算：这里算不动的，出表也算不动，早说
    return out, report


def _fill(plan, package, version, sources, given, where=None):
    from fill_plan import check
    from filled import lean
    try:
        bad = check(plan)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:      # 该写对象的地方写了别的：自查自己走不下去
        raise BadInput(f"清单没过自查：有一处写的不是该有的样子（{type(e).__name__}：{str(e)[:80]}）", "plan") from None
    if bad:
        raise BadInput(f"清单没过自查（{len(bad)} 处）：" + "；".join(bad[:5]), "plan")
    b = Book(plan, sources, given, where)
    origins, claims = Origins(f"/plan/constants/{i}" for i, c in enumerate(plan.get("constants", [])) if c.get("assumed")), Claims()
    sheets, rows_of, wit, cells, tally = [], {}, Witness(), [], []
    counts, blanks, reasons = {}, {}, {}
    for n, (t, head, rows) in enumerate(b.run()):
        s = {"id": t["id"], "name": t["name"], "columns": head}
        extra = {k: v for k, v in t.items() if k not in TABLE_KEYS}
        if extra:
            s["extra"] = extra
        if "caption" in t:
            s["caption"] = b.say(t["caption"], Row(t, {}))
        wit.there(t.get("@item", t["id"]), t.get("from", []), f"/sheets/{n}")
        if t.get("closed"):
            s["closed"] = True
        sheets.append(s)
        grades = [c for c in t["columns"] if "grade" in c]
        if rows is None:
            name = s["source"] = t["rows"]["ref"]
            whole = [lean(y, head) for y in sources[name]]
            for i, y in enumerate(whole):                                    # 整块搬的：一格一处，就是材料里的那一格；只有整本里有这几行
                ptr = f"/book/sheets/{n}/parts/0/{i}"
                for k, v in y.items() if isinstance(y, dict) else enumerate(y):
                    if v not in (None, "") and k not in (ID_KEY, DISPLAY_KEY):
                        origins.at(f"{ptr}/{step(k)}", b.place_of(name, f"/{i}/{step(k)}"))
                claims.row(ptr, grades, column_of(y, t["columns"]))
            continue
        banner, hits = b.marked(t, rows)
        if banner:
            s["banner"] = banner
        if b.heads.get(t["id"]):
            s.setdefault("extra", {})["group"] = {"by": "heads", "heads": [{"row": rows[k][1][ID_KEY], "label": b.say(x, Row(t, {}))} for k, x in b.heads[t["id"]]]}
        parts = segments([y for _r, y, _g in rows])
        s.update(rows=len(rows), parts=parts, **({} if parts else {"empty": []}))
        rows_of[t["id"]] = rows
        wit.size.update({f"/sheets/{n}/parts/{i}": len(p) for i, p in enumerate(parts)})
        at = [f"/sheets/{n}/parts/{i}/{j}" for i, p in enumerate(parts) for j in range(len(p))]
        for item, clauses, ks in hits:
            for k in ks:
                wit.there(item, clauses, at[k])
            if not ks:
                b.absent.append((item, clauses, "when", {}))
        for ptr, (r, y, got) in zip(at, rows):
            origins.row(ptr, y, lambda k: b.deps.get(("出", r, k), ()))
            claims.row(ptr, grades, {title: (title, z.value) for title, z in got}.get)
            if r.base:                                                       # 从别的表拿来的行：见证的是有这一行，不是哪一格
                wit.there(r.item, r.entry["from"], ptr)
            for title, z in got:
                ok, where, by = z.value is not None, f"{t['name']}/{r.label}/{title}", {}
                for item, f in z.clauses:
                    by.setdefault(item, []).append(f)
                for item, fs in by.items():
                    wit.add(item, fs, ptr, title, ok)
                e = {"at": ptr, "cell": where, **z.src, "from": uniq(f for _i, f in z.clauses)}
                if not ok:
                    e.pop("how", None)
                    roots = b.roots(r, z, title)
                    e.update(why=z.why, roots=[{"cell": x, "why": w} for x, w in roots])
                    if roots == [(where, z.why)] or z.same and roots == [("/".join((z.same[0].table["name"], z.same[0].label, z.same[1])), z.why)]:
                        blanks.setdefault(((), z.why), []).append(where)
                    else:
                        reasons.update(roots)
                        blanks.setdefault((tuple(x for x, _w in roots), None), []).append(where)
                kind = z.src["how"] if ok else NO_VALUE
                counts[kind] = counts.get(kind, 0) + 1
                cells.append(e)
        for c in (c["title"] for c in t["columns"] if "fill" in c):
            each = [z.value is not None for _r, _y, got in rows for title, z in got if title == c]
            if each:
                tally.append({"table": t["name"], "column": c, "rows": len(each), "filled": sum(each), "blank": len(each) - sum(each)})
    seen = {w["item"] for w in wit.out()}
    b.absent = [x for x in b.absent if x[0] not in b.columns or x[0] not in seen]
    out = {
        "plan": {"package": package, "version": version,
                 "sha256": hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()},
        "title": b.say(plan["title"], Row({}, {})),
        "notice": NOTICE,
        "sheets": sheets,
        "stats": counts,
        "tally": tally,
        # 空着的格：自己这一步就空的写 why；算式引到空格的写 roots（追到底是哪几处，一处不少），各处的原因只在 roots_why 里写一次
        "blanks": [{"cells": c, **({"roots": list(x)} if x else {"why": w})} for (x, w), c in blanks.items()],
        "roots_why": [{"cell": x, "why": w} for x, w in reasons.items()],
        "witness": wit.out(),
        "origins": origins.out(),
        "claims": claims.out(),
        "not_applied": [{"item": i, "clause": clause_ids(f), "why": w} for i, f, w, _c in _once(b.absent)],
        "unused": [{"source": n, "items": v} for n, v in b.unused().items() if v],
    }
    if b.unsaid:
        out["unsaid"] = b.unsaid
    if b.pictures:
        out["pictures"] = b.pictures
    if b.away:
        out["rows_away"] = b.away
    return out, {"cells": cells, "absent": [{"item": i, "from": f, "why": w, "because": c} for i, f, w, c in b.absent]}, rows_of


def _once(absent):
    """同一条清单、同一种情形只写一次（成组的几行可能各有几组没有出）。"""
    return list({(i, w): (i, f, w, c) for i, f, w, c in reversed(absent)}.values())[::-1]


def clause_ids(xs):
    """条文编号：小款用斜杠隔开，见证按斜杠前面的编号记。"""
    return uniq(str(x).split("/")[0] for x in xs)
