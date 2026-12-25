"""出表清单（format 2）自查：一处一句；一句都没有才算合格式。table.fill 收清单时照这个查，域包打包时也跑一遍。

本文件以域包线《出表清单》第2版的 查清单.py 为准，只换了引用的模块；写法有改动时两边一起改。
用法：python fill_plan.py <清单.json> [包里的条文号，逗号隔开]；check(plan, clauses=None) → [哪里、什么毛病]
"""
import json, re, sys
import formula as FM
from model import COLOR_ALIAS, COLOR_NAMES, BadInput, _style as style_of
from fill import NAME, FIELD, SLOT, VERBS, STATES, CONST, GIVEN, RESERVED, TABLE_KEYS, as_list, tree, uniq

TOP = {'format': 1, 'title': 1, 'given': 0, 'readings': 1, 'sources': 1, 'constants': 0, 'groups': 0, 'classes': 0, 'texts': 0, 'shared': 0, 'words': 1, 'tables': 1, 'closed': 0}
WORDS = ('reason', 'no_reason', 'no_row', 'sep', 'and')                       # 程序自己要用的几句，清单必须写
MAY_WORDS = ('detour', 'long')                                                  # 可以不写，都写在这一行的备注里。detour：换了另一条路算的那一句，带 {名}；long：加的项太多、格里写不下算式只写了数的那一句
STEP = {'if', 'add', 'note', 'issue', 'as', 'use', 'from', 'caption', *VERBS}
BARE = re.compile(r'(?<![\w.])\d+(?:\.\d+)?')
ID = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,27}')


def check(plan, clauses=None):
    bad = []; say = lambda where, what: bad.append(f'{where}：{what}')

    def keys(where, o, need, may):
        if not isinstance(o, dict): say(where, '要写成对象'); return False
        for k in need:
            if k not in o: say(where, f'少写了 {k}')
        for k in o:
            if k not in need and k not in may: say(where, f'不认识的键 {k}')
        return True

    if not keys('最上层', plan, [k for k, v in TOP.items() if v], list(TOP)): return bad
    if any(k not in plan for k, v in TOP.items() if v): return bad
    if plan['format'] != 2: say('format', '只认 2')
    src, words, groups, texts, classes, shared, given = (plan.get(k, {}) for k in ('sources', 'words', 'groups', 'texts', 'classes', 'shared', 'given'))
    const = {c.get('name'): c for c in plan.get('constants', [])}; tables = {t.get('id'): t for t in plan['tables']}; used = {'const': set(), 'words': {*WORDS, *MAY_WORDS}, 'texts': set(), 'classes': set(), 'shared': set(), 'groups': set(), 'given': set(), 'field': set()}
    alias = {t['as']: t for t in plan['tables'] if 'as' in t}
    # 格公式指着什么：整块放读数的表、哪几张表里的行。没有指着的，那张表、那一栏行名都不要求。列上自己写的算式带“/”或表名的，认不准指谁，全照要
    loose = any(isinstance(c.get('formula'), str) and ('/' in c['formula'] or any(str(x.get('name')) in c['formula'] for x in plan['tables']))
                for t in plan['tables'] for c in t.get('columns', []))
    reads, pointed = [loose], {id(t) for t in plan['tables']} if loose else set()

    def points(n, each):
        """格公式里的一个 [名] 指着什么；分不清是读数还是行的两样都记。"""
        if '@' in n: reads[0] = True; pointed.update(map(id, plan['tables'])); return      # 名字要到出表时才拼得出来
        if n.startswith(CONST): return
        a, dot, _ = n.partition('/')[0].partition('.'); g = groups.get(each, {})
        if ('table' in g and not (dot and a in alias)) or ('rows' in g and (not dot or a in g.get('join', {}))): reads[0] = True
        t = alias.get(a if dot and a in alias else '')
        if t: pointed.add(id(t))

    def clause(where, L):
        if not isinstance(L, list) or not L: say(where, 'from 要写条文号的数组，不能空'); return
        for f in L:
            if not re.fullmatch(r'[^\s/、，]+(/[^\s/、，]+)?', f): say(where, f'from 里的“{f}”不是一个条文号')
            elif clauses is not None and f.partition('/')[0] not in clauses: say(where, f'包里没有“{f}”这一条')

    # ── 名字不打架 ──
    seen = {}
    for what, ns in (('保留字', ['定', '组', '入参', '空因', '格', '原因', '名']), ('sources', src), ('texts', texts), ('groups', groups), ('表的 as', [a for a in alias if a]),
                     *((f"{t.get('name')} 的 links", t.get('links', {})) for t in plan['tables']), *((f'{g} 的 join', o.get('join', {})) for g, o in groups.items())):
        for n in ns:
            if n in seen and not (n == plan['readings'] and what == 'sources'): say(what, f'“{n}”和{seen[n]}里的重名')
            if re.search(r'[\[\]{}@/.|?#\s]', n): say(what, f'“{n}”里有不能用的字符')
            seen[n] = what
    if '' not in alias: say('tables', '要有一张表的 as 写成空字，[X] 指的就是它')
    for t in ('id', 'name'):
        L = [x.get(t) for x in plan['tables']]
        if len(set(L)) != len(L): say('tables', f'{t} 有重的')

    # ── 几份料 ──
    for n, o in src.items():
        r = n == plan['readings']; keys(f'sources.{n}', o, ['as', 'tool', 'at', *(['name', 'value', 'why', 'id'] if r else [])], [])
    if plan['readings'] not in src: say('readings', 'sources 里没有这一份')
    for n, o in given.items():
        if not keys(f'given.{n}', o, ['about'], ['from', 'each']): continue
        if 'from' in o: clause(f'given.{n}', o['from'])
        if 'each' in o and not (isinstance(o['each'], dict) and o['each'] and all(isinstance(w, str) or isinstance(w, list) and len(w) == 1 and isinstance(w[0], str) for w in o['each'].values())): say(f'given.{n}', 'each 写一条记录有哪几栏：{"栏": "说明"}，值是一串字的写 ["说明"]')
    for c in plan.get('constants', []):
        w = f"定值“{c.get('name')}”"; keys(w, c, ['name', 'value', 'basis', 'from'], ['about', 'assumed'])
        if not isinstance(c.get('value'), (int, float)) or isinstance(c.get('value'), bool): say(w, 'value 要写数')
        if not c.get('basis'): say(w, '没写依据')
        if c.get('assumed', True) is not True: say(w, 'assumed 只能写 true：这个数是约定的，用了它的格不算读出来的')
        clause(w, c.get('from'))
    if len(const) != len(plan.get('constants', [])): say('constants', '有重名的')
    for w in WORDS:
        if w not in words: say('words', f'少写了 {w}')

    def block(where, o):
        """in 写的那一块：sources 里的名字，或者 入参.名（那个入参要是一串记录）。"""
        n = o.get('in') or ''
        if n.startswith(GIVEN):
            used['given'].add(n[len(GIVEN):])
            if 'each' not in given.get(n[len(GIVEN):], {}): say(where, f'“{n}”不是一串记录：given 里要有它，还要写 each')
        elif n not in src: say(where, f'sources 里没有“{n}”')
        if not re.fullmatch(r'(/[^/]+)*', o.get('at', '')): say(where, f"at 要写成 /一段/一段：{o['at']}")

    # ── 引到的都要有 ──
    def rows_of(t):
        """表里有哪些行名；成组的留着 {k}。"""
        out = {}
        for e in t.get('rows', []) if isinstance(t.get('rows'), list) else ():
            for y in e.get('rows', [e]) if 'each' in e else [] if 'take' in e else [e]:
                if 'name' in y: out.setdefault(y['name'], []).append(e.get('each'))
        return out
    names = {a: rows_of(t) for a, t in alias.items()}

    def cells_of(g):
        """这种组自己有哪些格，只有读数来的组才查得了：格名在读法里，这里只认 must、match、join 写过的那几种样子。"""
        return groups.get(g, {}).get('join', {})

    def name(where, n, each):
        if n.startswith(CONST):
            if n[len(CONST):] not in const: say(where, f'没有“{n}”这个定值')
            used['const'].add(n[len(CONST):]); return
        n, bar, col = n.partition('/'); a, dot, b = n.partition('.'); g = groups.get(each, {})
        t = alias.get(a if dot and a in alias else '')
        if t and (bar or t.get('value')): reach(where, t, col if bar else t['value'], True)
        if dot and a in alias: L = names[a].get(b); x = b
        elif dot and a in cells_of(each): return
        else: L = names.get('', {}).get(n); x = n
        if L is None:
            if 'rows' in g and not dot: return                                  # 这一组自己的格
            if any('.' in q for q in names.get(a if dot and a in alias else '', {})): return      # 行名从记录里来，有没有这一行要看图
            say(where, f'[{n}] 没有这一行'); return
        for q in L:
            if q is not None and '{k}' in x and q != each: say(where, f'[{n}] 是“{q}”那种组的行，这里引不到')

    def reach(where, t, col, math=False):
        """引一格要写列名：要有这一列；列名里有算式不认的字符的，这一列要写 key；算式要用、又是从记录里取来的，要写 type: number。"""
        c = next((c for c in t['columns'] if c.get('title') == col), None)
        if c is None: say(where, f"{t.get('name')}没有“{col}”这一列")
        elif re.search(r'[\[\]/@\s=+\-*(),<>"]', c.get('key', col)): say(where, f"{t.get('name')}的“{col}”这一列要写 key，不然算式里引不到")
        elif math and c.get('type') != 'number' and any('pick' in x for x in [*as_list(c.get('fill')), *(z for e in t['rows'] for y in e.get('rows', [e]) if isinstance(c.get('fill'), str) for z in as_list(y.get(c['fill'][1:])))] if isinstance(x, dict)): say(where, f"{t.get('name')}的“{col}”这一列要写 type: number，不然取来的可能是字，算不了")

    def expr(where, e, each, entry, fields=True, cell=False):
        """算式：能不能解、有没有没起名的数、引到的有没有。"""
        if not isinstance(e, str): say(where, '算式要写成字'); return
        for f in FIELD.findall(e) if fields else ():
            used['field'].add(f)
        e2 = e
        if entry is not None:
            for f in FIELD.findall(e):
                if f not in entry: return                                       # 这一行没写这个字段，这一步不会用到
            e2 = FIELD.sub(lambda m: str(entry[m[1]]), e)
            if e2 != e and FIELD.search(e2): say(where, f'字段里又写了 @：{e2}')
        elif FIELD.search(e):
            if cell:
                for n in NAME.findall(e): points(n, each)
            return
        for n in NAME.findall(e2):
            name(where, n, each)
            if cell: points(n, each)
        z = re.sub(r'"[^"]*"', '', NAME.sub('', e2))
        for x in BARE.findall(z):
            if x not in ('0', '1'): say(where, f'算式里的 {x} 没有起名字，要写进 constants：{e2[:80]}')
        try: tree(e2.replace('{k}', '1'))
        except Exception as x: say(where, f'算式解不了（{str(x)[:80]}）：{e2[:80]}')
        else:                                                               # 出成格公式以后表格工具收不收（定值写成数，别的都当引一格）
            values = {c.get('name'): c.get('value') for c in plan.get('constants', [])}
            lit = NAME.sub(lambda m: str(values.get(m[1][len(CONST):], 1)) if m[1].startswith(CONST) else 'v', e2.replace('{k}', '1'))
            try: FM.kind_of(FM.parse(lit, lambda n: n), {'v': 'num'})
            except (FM.FormulaError, KeyError) as x: say(where, f'{x}：{e2}')

    def cond(where, c, each, entry, t):
        if c is None: return
        if isinstance(c, str): expr(where, c, each, entry); return
        if not isinstance(c, dict): say(where, '条件要写成算式或对象'); return
        if 'any' in c:
            for x in c['any']: cond(where, x, each, entry, t)
            if len(c) > 1: say(where, 'any 要单独写')
            return
        for k, v in c.items():
            left(where, k, each, entry, t)
            if not as_list(v): say(where, f'{k} 后面没写要什么')
            for x in as_list(v):
                if isinstance(x, str) and '{' in x: fmt(where, x, each, entry, t)

    def left(where, k, each, entry, t):
        """条件左边、字里要填的地方。"""
        if k == '@条文': return
        if k[0] == '@': used['field'].add(k[1:]); return
        if k[0] == '[': expr(where, k, each, entry); return
        a, dot, b = k.partition('.')
        if a == plan['readings'] and dot: return
        if a == '组':
            g = b.partition('.')[0]; used['groups'].add(g)
            if g not in groups: say(where, f'没有“{g}”这种组')
        elif a == '入参':
            used['given'].add(b)
            if b not in given: say(where, f'given 里没有“{b}”')
        elif a in t.get('links', {}) or a in cells_of(each) or 'in' in groups.get(a, {}): return
        else: say(where, f'不认识“{k}”')

    def sentence(where, x, each, entry, t, extra=()):
        if isinstance(x, str) and x in words: used['words'].add(x); w = words[x]; return sentence(f'{where} words.{x}', w, each, entry, t, extra) if not isinstance(w, str) or w not in words else None
        if isinstance(x, str) and re.fullmatch(r'[a-z][a-z0-9_]+', x): say(where, f'words 里没有“{x}”，会照这几个字母原样印出来')
        if isinstance(x, str): return fmt(where, x, each, entry, t, extra)
        for y in x if isinstance(x, list) else x.get('first', []) if isinstance(x, dict) and 'first' in x else [x] if isinstance(x, dict) else []:
            if isinstance(y, dict) and 'first' not in y:
                if keys(where, y, ['say'], ['if']): cond(where, y.get('if'), each, entry, t); sentence(where, y.get('say', ''), each, entry, t, extra)
            else: sentence(where, y, each, entry, t, extra)
        if not isinstance(x, (list, dict)): say(where, '句子要写成字、一串或 first')

    def fmt(where, x, each, entry, t, extra=()):
        for y in SLOT.findall(x):
            y = y.partition('?')[0]
            if y in extra or y == 'k' and each or re.fullmatch(r'#\d*', y): continue
            if y in texts: used['texts'].add(y); continue
            if y.startswith('空因.'):
                y = y[3:]
                if not y.startswith(plan['readings'] + '.'): expr(where, f'[{y}]', each, entry)
                continue
            y, bar, q = y.partition('|')
            if bar and len(q) != 2: say(where, f'“|”后面要正好写一对括号：{q}')
            a = y.partition('.')[0]
            if a in src and a != plan['readings']: continue
            left(where, y, each, entry, t)

    def steps(where, L, each, entry, t):
        for i, x in enumerate(as_list(L), 1):
            w = f'{where} 第 {i} 步'
            if not isinstance(x, dict): say(w, '要写成对象'); continue
            for k in x:
                if k not in STEP: say(w, f'不认识的键 {k}')
            cond(w, x.get('if'), each, entry, t)
            if 'use' in x:
                used['shared'].add(x['use'])
                if x['use'] not in shared: say(w, f"shared 里没有“{x['use']}”")
                else: steps(f"{w} shared.{x['use']}", shared[x['use']], each, entry, t)
                if set(x) - {'use', 'if'}: say(w, 'use 只能和 if 一起写')
                continue
            v = [k for k in VERBS if k in x]
            if len(v) != 1: say(w, f'要正好写一个动作，写了 {v}'); continue
            a = x[v[0]]
            if v[0] == 'index' and not (isinstance(a, int) and a >= 0): say(w, 'index 写从几编起')
            if v[0] == 'const' and not isinstance(a, str): say(w, 'const 只写字；数写进 constants，用 [定.X] 引')
            if v[0] == 'expr': expr(w, a, each, entry, cell=True)
            if v[0] == 'read': reads[0] = True
            if v[0] == 'pick': left(w, a, each, entry, t)
            if v[0] == 'picture':
                if not isinstance(a, str) or '.' not in a: say(w, 'picture 写成 连接名.栏名：记录里放图的那一栏')
                else: left(w, a, each, entry, t)
            if 'caption' in x:
                if v[0] != 'picture': say(w, 'caption 只和 picture 一起写')
                else: fmt(w + ' caption', x['caption'], each, entry, t)
            if v[0] == 'copy' and a not in [c.get('title') for e in t['rows'] if 'take' in e for c in tables.get(e['take'], {}).get('columns', [])]: say(w, f'copy 只能写在照另一张表拿行（take）的表里，那张表要有“{a}”这一列')
            elif v[0] == 'copy':
                q = next(tables[e['take']] for e in t['rows'] if 'take' in e); reach(w, q, a); pointed.add(id(q))
            if v[0] == 'rows_of' and keys(w, a, ['ids', 'by', 'in'], ['say', 'filled', 'split']):
                left(w, a['ids'], each, entry, t); split(w, a)
                for q in as_list(a['in']):
                    if not isinstance(tables.get(q, {}).get('rows'), list): say(w, f'in 写的“{q}”要是一张照清单填行的表')
                    else:
                        for f in as_list(a.get('filled')):
                            if f not in [c.get('title') for c in tables[q]['columns']]: say(w, f'filled 写的“{f}”，“{q}”那张表没有这一列')
                if 'say' in a: sentence(w + ' say', a['say'], a['by'].partition('.')[0], None, t, ('表', '行'))
                if a['by'].partition('.')[0] not in groups: say(w, f"by 要写成 组名.栏：{a['by']}")
            if v[0] == 'text': fmt(w, a, each, entry, t)
            if v[0] == 'blank':
                if isinstance(a, dict) and 'as' in a:
                    if a['as'] not in [c.get('title') for c in t['columns']]: say(w, f"没有“{a['as']}”这一列")
                else: sentence(w, a, each, entry, t)
            if 'add' in x:
                if v[0] != 'expr' or not keys(w + ' add', x['add'], ['each', 'terms'], []): say(w, 'add 只能跟在 expr 后面')
                elif x['add']['each'] not in groups: say(w, f"没有“{x['add']['each']}”这种组")
                else:
                    used['groups'].add(x['add']['each'])
                    for z in x['add']['terms']: expr(w + ' add', z, x['add']['each'], entry, cell=True)
            if 'note' in x: sentence(w + ' note', x['note'], each, entry, t)
            if 'issue' in x: raised(w + ' issue', x['issue'], each, entry, t, [])
            if 'from' in x: clause(w, x['from'])

    def raised(where, x, each, entry, t, must, extra=()):
        """一条要写进问题表的。"""
        if not keys(where, x, ['say', 'source', *must], ['if', 'detail', 'from']): return
        cond(where, x.get('if'), each, entry, t)
        for f in ('say', 'source', 'detail'): sentence(where, x.get(f, ''), each, entry, t, extra)
        if 'from' in x: clause(where, x['from'])
        if not gather: say(where, '没有一张表收问题')

    def early(where, e):
        """分组的条件：成组的行这时候还没有，引不到。"""
        for n in NAME.findall(e if isinstance(e, str) else json.dumps(e or {}, ensure_ascii=False)):
            a, dot, b = n.partition('.'); L = names[a].get(b) if dot and a in alias else names.get('', {}).get(n)
            if L and all(q is not None for q in L): say(where, f'[{n}] 是成组的行，分组的时候还没有')

    def split(w, o):
        if 'split' in o and not (isinstance(o['split'], str) and o['split']): say(w, 'split 要写隔开编号的那个字')

    def marks(T, t):
        """上色、点名几行：[{if, columns, from, say?, style?}]；从另一张表拿行的表写 "take"。"""
        got = t.get('marks', []); taken = any('take' in e for e in t['rows']); titles = [c.get('title') for c in t['columns']]
        def starts(w, o):
            if not isinstance(o, dict) or not o or not all(isinstance(y, str) and y for y in o.values()): say(w, 'starts 要写成 {列名: 开头的字}'); return
            for c in o:
                if c not in titles: say(w, f'starts：没有“{c}”这一列')
        def colors(w, o, how):
            if not isinstance(o['say'], str) or SLOT.findall(o['say']) != ['各色']: say(w, 'say 要写成一句字，里面正好有一处 {各色}，别的不能填')
            if not isinstance(o['sep'], str): say(w, 'sep 要写成字')
            f = o['fills']
            if not isinstance(f, dict) or not f or not all(isinstance(y, str) and y for y in f.values()): say(w, 'fills 要写成 {底色的名字: 这种颜色是什么意思}'); return
            named = [COLOR_ALIAS.get(c, c) for c in f]
            for c in f:
                if c not in COLOR_NAMES: say(w, f'fills：没有“{c}”这种颜色')
            if len(set(named)) != len(named): say(w, 'fills：同一种颜色写了两次')
            for c in uniq([m['style']['fill'] for m in how if isinstance(m, dict) and isinstance(m.get('style'), dict) and isinstance(m['style'].get('fill'), str)]):
                if COLOR_ALIAS.get(c, c) not in named: say(w, f'fills：marks 上了“{c}”，没有写它是什么意思')
        if 'banner' in t:
            w = f'{T} banner'; b = t['banner']
            if taken or not any(isinstance(m, dict) and 'say' in m for m in as_list(got)): say(w, '要和带 say 的 marks 写在同一张表里；从另一张表拿行的表跟着那张表，不用写')
            elif keys(w, b, ['say', 'sep'], ['cover', 'colors']) and {'say', 'sep'} <= set(b):
                if not isinstance(b['sep'], str): say(w, 'sep 要写成字')
                if 'cover' in b and keys(w + ' cover', b['cover'], ['starts', 'filled'], []) and {'starts', 'filled'} <= set(b['cover']):
                    starts(w + ' cover', b['cover']['starts'])
                    if b['cover']['filled'] not in titles: say(w, f"cover 的 filled：没有“{b['cover']['filled']}”这一列")
                if 'colors' in b and keys(w + ' colors', b['colors'], ['say', 'sep', 'fills'], []) and {'say', 'sep', 'fills'} <= set(b['colors']): colors(w + ' colors', b['colors'], as_list(got))
                parts = b['say'] if isinstance(b['say'], list) else [b['say']]
                text = [x if isinstance(x, str) else x.get('say') if isinstance(x, dict) else None for x in parts]
                if not all(isinstance(x, str) for x in text) or sum(x.count('{各句}') for x in text) != 1: say(w, 'say 要写成一句字或者几段（段上可以带 if），合起来正好有一处 {各句}')
                elif any('{各句}' in x['say'] and 'if' in x for x in parts if isinstance(x, dict)): say(w, '写 {各句} 的那一段不能带 if')
                else: sentence(w, b['say'], None, None, t, ('各句',))
        if taken or got == 'take':
            if 'marks' in t and not (taken and got == 'take'): say(f'{T} marks', 'take 只能写在从另一张表拿行的表里，那种表也只能写 take')
            elif 'marks' in t:
                for m in tables.get(next(e['take'] for e in t['rows'] if 'take' in e), {}).get('marks', []):
                    for c in m.get('columns', []) if isinstance(m, dict) else ():
                        if c not in titles: say(f'{T} marks', f'拿来的那张表要标“{c}”，这张表没有这一列')
            return
        if not isinstance(got, list): say(f'{T} marks', '要写成数组'); return
        for i, m in enumerate(got, 1):
            w = f'{T} marks 第 {i} 条'
            if not keys(w, m, ['columns', 'from'], ['if', 'starts', 'rest', 'say', 'style', 'listed']): continue
            if 'say' not in m and 'style' not in m: say(w, 'say、style 至少写一样')
            if 'if' not in m and 'starts' not in m: say(w, 'if、starts 至少写一样')
            if 'starts' in m: starts(w, m['starts'])
            if 'rest' in m and m['rest'] is not True: say(w, 'rest 只能写 true')
            clause(w, m.get('from')); cond(w, m.get('if'), None, None, t)
            if not isinstance(m.get('columns'), list) or not m['columns']: say(w, 'columns 要写列名的数组，不能空')
            else:
                for c in m['columns']:
                    if c not in titles: say(w, f'没有“{c}”这一列')
            if 'listed' in m and keys(w + ' listed', m['listed'], ['ids', 'by'], ['split']):
                split(w, m['listed'])
                for f in ('ids', 'by'):
                    g = str(m['listed'][f]).partition('.')[0]; used['groups'].add(g)
                    if 'in' not in groups.get(g, {}): say(w, f'listed 的 {f} 要写成 组名.栏，那种组要是一块里的逐条记录：{m["listed"][f]}')
            if 'say' in m: sentence(w, m['say'], None, None, t, ('n',))
            if 'style' in m:
                try:
                    if not style_of(m['style'], w): say(w, 'style 是空的')
                except BadInput as e: say(w, f'style 写得不对：{e}')

    gather = [t['name'] for t in plan['tables'] if isinstance(t.get('rows'), list) and any('collect' in e for e in t['rows'])]

    def graded(T, t):
        """列上的 grade：这一列写的是哪几列的来处，以哪几个字开头算读出来的、算推出来的。"""
        titles, mine = {c.get('title'): c for c in t['columns']}, []
        if t.get('closed') is not True and any('grade' in c for c in t['columns']): say(T, '写了 grade 的表要写 "closed": true：另写的行没有来处，不能混在写明等级的行里')
        for c in t['columns']:
            if 'grade' not in c: continue
            w, g = f"{T} 列“{c.get('title')}” grade", c['grade']
            if not keys(w, g, ['of', 'proved', 'inferred'], []) or set(g) != {'of', 'proved', 'inferred'}: continue
            for n in as_list(g['of']):
                if n not in titles or n == c.get('title'): say(w, f'of 要写这张表里别的列，没有“{n}”')
                elif isinstance(t.get('rows'), list) and 'fill' not in titles[n]: say(w, f'“{n}”不是照填法填的，不能写在 of 里')
                mine.append(n)
            if isinstance(t.get('rows'), list) and 'fill' not in c: say(w, 'grade 只写在有 fill 的列上')
            if not all(isinstance(g[k], list) and g[k] and all(isinstance(x, str) and x.strip() for x in g[k]) for k in ('proved', 'inferred')): say(w, 'proved、inferred 各写一串开头的字，不能空')
            elif any(a.startswith(x) or x.startswith(a) for a in g['proved'] for x in g['inferred']): say(w, 'proved、inferred 里的字分不开：一个是另一个的开头')
        for n in uniq(mine):
            if mine.count(n) > 1: say(T, f'“{n}”的来处写在了两列的 grade 里')

    # ── 组、类、裁字 ──
    fmt('title', plan['title'], None, None, {})
    for n, g in groups.items():
        w = f'groups.{n}'; k = [x for x in ('rows', 'in', 'table') if x in g]
        if len(k) != 1: say(w, 'rows、in、table 要正好写一个'); continue
        if k[0] == 'rows':
            keys(w, g, ['rows'], ['must', 'only', 'join', 'unused'])
            for j, o in {'': g, **g.get('join', {})}.items():
                if '{k}' not in o.get('rows', '') or '{cell}' not in o.get('rows', ''): say(f'{w} {j}'.strip(), 'rows 里要有 {k} 和 {cell}')
                if j: keys(f'{w} join.{j}', o, ['rows', 'match'], ['must', 'only', 'join'])
                for f in ('only', 'match'):
                    if f in o: expr(f'{w} {j} {f}', o[f], n, None); early(f'{w} {j} {f}', o[f])
        elif k[0] == 'in':
            keys(w, g, ['in'], ['at', 'only', 'unused'])
            block(w, g); cond(w, g.get('only'), n, None, {}); early(w, g.get('only'))
        else:
            keys(w, g, ['table', 'has'], []); used['field'].add(g.get('has'))
            if g['table'] not in tables: say(w, f"没有“{g['table']}”这张表")
    for n, c in classes.items():
        keys(f'classes.{n}', c, [], ['end', 'has', 'not'])
        if not c.get('end') and not c.get('has'): say(f'classes.{n}', 'end、has 至少写一样')
    for n, x in texts.items():
        if keys(f'texts.{n}', x, ['of'], ['drop_fields', 'drop', 'tail', 'same', 'keep']) and x['of'].startswith('入参.'): used['given'].add(x['of'][3:])

    # ── 表 ──
    if plan.get('closed', True) is not True: say('closed', '只能写 true：这一本不收另加的表')
    first = [t.get('name') for t in plan['tables'] if t.get('open')]
    if len(first) > 1: say('tables', f'打开时只能先停在一张表，写了 open 的有：{first}')
    if len(gather) > 1: say('tables', f'收问题的只能有一张表：{gather}')
    for t in plan['tables']:
        T = t.get('name'); listed = isinstance(t.get('rows'), list)
        for k in ('id', 'name', 'columns', 'rows', *(['row_id'] if listed else [])):
            if k not in t: say(T, f'少写了 {k}')
        if not ID.fullmatch(re.sub(r'\{[^{}]*\}', '0', t.get('row_id', 'a'))): say(T, 'row_id 要以字母开头，只用字母、数字、下划线，最长 28 个')
        if 'as' in t and t.get('value') not in [c.get('title') for c in t['columns']]: say(T, 'value 要写这张表里的一列')
        cond(T, t.get('when'), None, None, t)
        if 'from' in t: clause(T, t['from'])
        if 'open' in t and (t['open'] is not True or 'each' in t): say(T, 'open 只能写 true，写在只出一张的表上')
        if t.get('closed', True) is not True: say(T, 'closed 只能写 true：这张表不收另写的行')
        graded(T, t)
        if 'caption' in t: sentence(f'{T} caption', t['caption'], None, None, t)
        if 'each' in t:
            g = groups.get(t['each'], {}); used['groups'].add(t['each'])
            if 'in' not in g or set(g) & {'only', 'unused'}: say(T, f"按“{t['each']}”出几张表：这种组要是一块里的逐条记录（in），不带 only、unused")
            for k in ('id', 'name', 'row_id'): 
                if '{' not in t.get(k, ''): say(T, f'出几张的表，{k} 里要有 {{k}} 或 {{组名.栏}}，不然几张同名')
                fmt(f'{T} {k}', t.get(k, '').replace('{k}', ''), None, None, t)
            if 'as' in t or 'when' in t: say(T, '出几张的表不能写 as、when')
        if not listed:
            if set(t['rows']) != {'ref'} or t['rows']['ref'] not in src: say(T, 'rows 写成 {"ref": sources 里的名字}')
            if any('fill' in c or 'collect' in c for c in t['columns']): say(T, '整块放的表，列上不写填法')
            continue
        for n, D in t.get('links', {}).items():
            w = f'{T} links.{n}'; k = [x for x in ('by', 'key', 'same_place') if x in D]
            if len(k) != 1: say(w, 'by、key、same_place 要正好写一个')
            keys(w, D, ['in'], ['at', 'called', 'by', 'key', 'same_place', 'usable'])
            block(w, D)
            if 'by' in D and 'called' not in D: say(w, '用 by 找的，要写 called')
            for y in D.get('by', []):
                if list(y) not in (['same'], ['like']): say(w, 'by 里每一样写 same 或 like')
                for z in y.values(): fmt(w, z, None, None, t)
            if 'key' in D: fmt(w, D['key'], None, None, t)
            if 'same_place' in D and D['same_place'] not in t['links']: say(w, f"没有“{D['same_place']}”")
        if 'order' in t and t['order'] not in t.get('links', {}): say(T, f"order 要写 links 里的名字，没有“{t['order']}”")
        for n in t.get('notes', []):
            if keys(f'{T} notes', n, ['say', 'from'], ['if']): cond(f'{T} notes', n.get('if'), None, None, t); sentence(f'{T} notes', n['say'], None, None, t); clause(f'{T} notes', n['from'])
        marks(T, t)
        for n in t.get('issues', []): raised(f'{T} issues', n, None, None, t, ['from'])
        if 'notes' in t and not any(c.get('collect') == 'notes' for c in t['columns']): say(T, '写了 notes，却没有收备注的一列')
        titles = [c.get('title') for c in t['columns']]
        if len(set(titles)) != len(titles): say(T, '列名有重的')
        entries = []
        for e in t['rows']:
            if 'collect' in e:
                if e != {'collect': 'issues'}: say(T, 'collect 只能单独写 "issues"')
                continue
            if 'take' in e:
                q = tables.get(e['take'], {}); ids = list(tables); L = q.get('links', {}).get(e.get('by'), {}); g = groups.get(t.get('each'), {})
                if keys(f'{T} take', e, ['take', 'by', 'from'], []): clause(f'{T} take', e['from'])
                if len(t['rows']) > 1: say(T, 'take 要单独写，一张表只从一张表里拿')
                if not q or ids.index(e['take']) > ids.index(t.get('id')): say(T, f"take 写的“{e['take']}”要是排在前面的一张表")
                elif L.get('in') != g.get('in') or not L.get('at', '').startswith(g.get('at', '') + '/*/'): say(T, f"by 写的“{e.get('by')}”，要在“{t.get('each')}”那种组的记录里头找（at 比它深）")
                for c in t['columns']: 
                    if 'fill' in c: steps(f"{T}/{c['title']}", c['fill'], None, None, t)
                continue
            if 'head' in e:
                sentence(f'{T} head', e['head'], None, None, t)
                if 'order' in t or 'group' in t or T in gather: say(T, 'head 不能和 order、group、收问题的一起写：行的先后要照清单，一段才连在一起')
            if 'each' in e:
                used['groups'].add(e['each'])
                if e['each'] not in groups: say(T, f"没有“{e['each']}”这种组"); continue
                keys(f'{T} each {e["each"]}', e, ['each', 'rows'], ['head'])
                entries += [(y, e['each']) for y in e['rows']]
            else: entries.append((e, None))
        late = lambda g: g and (groups[g].get('unused') or 'table' in groups[g])
        if T not in gather and any(late(g) for _, g in entries): say(T, '用 unused、table 来的组，只能写在收问题的那张表里')
        ns = [(y.get('name'), g) for y, g in entries if 'name' in y]
        if len(set(ns)) != len(ns): say(T, f'行名有重的：{[n for n in ns if ns.count(n) > 1][:3]}')
        mine = set()                                                              # 列、配记录用到的字段
        for c in t['columns']: mine |= set(FIELD.findall(json.dumps(c, ensure_ascii=False))); mine |= {f for w in fields_in_words(c, words, shared) for f in w}
        mine |= set(FIELD.findall(json.dumps(t.get('links', {}), ensure_ascii=False)))
        for y, g in entries:
            w = f"{T}/{y.get('name') or str(y.get('say'))[:20]}"
            if 'name' not in y and ('as' in t or T not in gather): say(w, '少写了 name')
            if 'name' in y and 'as' in t and re.search(r'[\[\]/@\s=+\-*(),<>"]', y['name'].replace('{k}', '')): say(w, '行名里有算式不认的字符')
            if 'name' in y and g and '{k}' not in y['name'] and 'in' not in groups[g]: say(w, '成组的行，名字里要有 {k}')
            clause(w, y.get('from'))
            cond(w + ' when', y.get('when'), g, y, t); cond(w + ' unless', y.get('unless'), g, y, t)
            if ('agree' in y or 'why' in y) and 'value' not in t: say(w, '这张表没写 value，agree、why 没有地方用')
            for a in y.get('agree', []):
                if keys(w + ' agree', a, ['must', 'say'], []): expr(w + ' agree', a['must'], g, y, cell=True); sentence(w + ' agree', a['say'], g, y, t)
            for a in y.get('why', []):
                if keys(w + ' why', a, ['say'], ['if']): cond(w + ' why', a.get('if'), g, y, t); sentence(w + ' why', a.get('say', ''), g, y, t)
            for a in y.get('notes', []): sentence(w + ' notes', a, g, y, t)
            if T in gather:
                for f in ('say', 'where', 'source', 'detail'):
                    if f not in y: say(w, f'问题表的行少写了 {f}') if f != 'detail' else None
                    else: sentence(f'{w} {f}', y[f], g, None if g and 'table' in groups[g] else y, t)
            has = [k for k in y if k not in RESERVED and k not in mine]
            for k in has:
                if k not in {o.get('has') for o in groups.values()} and not (late(g) or T in gather): say(w, f'字段 {k} 没有一列用到')
            own = {f: v for f, v in y.items()}
            if g and 'table' in groups[g]: own = None                            # 字段要到那张表的行里去找，这里不查
            for c in t['columns']:
                if isinstance(c.get('fill'), str): steps(f"{w}/{c['title']}", y.get(c['fill'][1:], []), g, own, t)
                elif 'fill' in c: steps(f"{w}/{c['title']}", c['fill'], g, own, t)
            for o in y.values():                                                 # 要对照的那一组字段，值也要引得到
                if isinstance(o, dict) and 'first' not in o:
                    for f, v in o.items():
                        if isinstance(v, str) and v in names.get('', {}): used['field'].add(f)
        for c in t['columns']:
            w = f"{T} 列“{c.get('title')}”"
            if sum(k in c for k in ('fill', 'collect', 'formula')) != 1: say(w, 'fill、collect、formula 要正好写一个')
            if c.get('collect') not in (None, 'notes', 'reasons'): say(w, 'collect 只有 notes、reasons 两种')
            if isinstance(c.get('fill'), str) and c['fill'][0] != '@': say(w, 'fill 写成字的，要写 @字段')
            if 'from' in c: clause(w, c['from'])
            if 'row_free' in c and (c['row_free'] is not True or 'fill' not in c): say(w, 'row_free 只能写 true，只写在有 fill 的列上')
            for x in c['tells'] if isinstance(c.get('tells'), list) else [None] if 'tells' in c else ():
                if keys(w + ' tells', x, ['has'], ['if', 'unless']) and 'has' in x:
                    if 'if' not in x and 'unless' not in x: say(w, 'tells 的 if、unless 至少写一样')
                    for k in ('if', 'unless'): cond(w + ' tells', x.get(k), None, None, t)
                    if not isinstance(x['has'], str) or not x['has'].strip(): say(w, 'tells 的 has 要写成那几个字，不能空')
            if 'tells' in c and 'fill' not in c: say(w, 'tells 只写在有 fill 的列上')
            if 'if_blank' in c:
                raised(w + ' if_blank', c['if_blank'], None, None, t, [], ('原因',))
                if 'fill' not in c: say(w, 'if_blank 只写在有 fill 的列上')
        if not any(c.get('collect') == 'reasons' for c in t['columns']) and any('blank' in json.dumps(c) for c in t['columns']): say(T, '有会留空的列，却没有收原因的一列')
    # ── 格公式指着的，这时候才知道 ──
    if reads[0] and not any(isinstance(t.get('rows'), dict) and t['rows'].get('ref') == plan['readings'] for t in plan['tables']): say('tables', '没有一张表整块放读数，算式引不到读数')
    for t in plan['tables']:
        if id(t) in pointed and isinstance(t.get('rows'), list):
            T = t.get('name')
            if ('as' in t or any(e.get('take') == t.get('id') for q in plan['tables'] if isinstance(q.get('rows'), list) for e in q['rows'])) and [{'text': '{@name}'}] not in [c.get('fill') for c in t['columns'][:3]]: say(T, '别处要引这张表的格，前三列里要有一列照写行名，填法只写 {"text": "{@name}"}；没有这一列，表格工具的算式找不到行')
    # ── 写了没用到 ──
    for n in const:
        if n not in used['const']: say(f'定值“{n}”', '没有用到')
    for w in words:
        if w not in used['words']: say(f'words.{w}', '没有用到')
    for k, o in (('texts', texts), ('shared', shared), ('groups', groups), ('given', given)):
        for n in o:
            if n not in used[k]: say(f'{k}.{n}', '没有用到')
    return list(dict.fromkeys(bad))


def fields_in_words(c, words, shared):
    """一列用到的句子里写的 @字段。"""
    out, todo, done = [], [c], set()
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            if 'use' in x and x['use'] in shared: todo.append(shared[x['use']])
            todo += list(x.values())
        elif isinstance(x, list): todo += x
        elif isinstance(x, str):
            out.append(FIELD.findall(x))
            if x in words and x not in done: done.add(x); todo.append(words[x])
    return out


if __name__ == '__main__':
    bad = check(json.load(open(sys.argv[1], encoding='utf-8')), set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None)
    print('\n'.join(bad) or '合格'); sys.exit(bool(bad))
