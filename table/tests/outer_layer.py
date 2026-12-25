"""2.11.7：导出的算式外面一律多一层 IF(引到的格都有数, 原来的算式, "")。拿以前录的公式比的，用这里剥掉那一层再比；只认这一层，别的差一个字也不认。
第三稿（审核线二 2026-12-23 11:20）：那一层看的格要和算式里引着的格一样多；没有套的只认合计，和派生表里的相加。"""
import re

CELL = re.compile(r"(?:'(?:[^']|'')+'!)?\$?[A-Z]{1,3}\$?\d+")


def _args(s):
    """IF(甲,乙,丙) → [甲, 乙, 丙]；不是一整个 IF 的是空的。"""
    if not s.startswith("IF(") or not s.endswith(")"):
        return []
    out, deep, quote, start = [], 0, None, 3
    for i, ch in enumerate(s):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            deep += 1
        elif ch == ")":
            deep -= 1
            if deep == 0 and i != len(s) - 1:
                return []
        elif ch == "," and deep == 1:
            out.append(s[start:i])
            start = i + 1
    return [*out, s[start:-1]]


RANGE = re.compile(CELL.pattern + r":\$?[A-Z]{1,3}\$?\d+")
REF = f"(?:{RANGE.pattern}|{CELL.pattern})"
TOTAL = re.compile(rf"(?:SUM|AVERAGE|MIN|MAX|COUNTA?|SUBTOTAL)\((?:\d+,)?{REF}(?:,{REF})*\)")
PLUS = re.compile(rf"{CELL.pattern}(?:\+{CELL.pattern})*")


def cells(s):
    """算式里一格一格引着的格。引号里的字、一整段（B2:B9，合计里空的本来就跳过）、LOG10 这个函数名不算。"""
    s = re.sub(r'"[^"]*"', '""', s)
    return {c.replace("$", "") for c in CELL.findall(RANGE.sub("", s).replace("LOG10(", "("))}


def _counts_all(cond):
    """数“有数的有几格”的每一处，都要等于它点了名的格数。"""
    found = re.findall(r"COUNT\(([^()]*)\)(=\d+)?", cond)
    return all(n == f"={len(CELL.findall(args))}" for args, n in found)


def same(new, old, derived=False):
    """new 就是 old 外面套着那一层：那一层看的格和 old 里引着的格一样多，一格不少、一格不多。old 自己已经带着一层的，两边剥开再比。
    没有套的只认两种：合计（只对一段或几行求和、计数，空的本来就跳过），和派生表里几格相加或照抄一格（derived：这一格在派生表里）。
    条件写得对不对不靠这里，靠重算的测试（test_2116、test_2117）。"""
    if not (isinstance(new, str) and isinstance(old, str) and new.startswith("=") and old.startswith("=")):
        return new == old
    a = _args(new[1:])
    if len(a) == 3 and a[2] == '""' and re.match(r"(COUNT|LEN|AND|IF|IFERROR)\(", a[0]) and re.search(r"(COUNT|LEN)\(", re.sub(r'"[^"]*"', '""', a[0])):
        b = _args(old[1:])
        bare = b[1] if len(b) == 3 and b[2] == '""' and a[1] == b[1] else old[1:]
        return a[1] == bare and cells(a[0]) == cells(bare) and _counts_all(a[0])
    return new == old and (not cells(TOTAL.sub("", new)) or derived and bool(PLUS.fullmatch(new[1:])))
