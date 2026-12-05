# 47 号第二十一节、48 号第 20 条（实验句，乙案）：规格库整份进包，以 md 为源，转成 S 开头的条文
"""design/规格库.md → S0 + S1…Sn 条文（kind 定义）。
图纸目录按源表自带的“类别”“系列”两列分段（按首次出现的次序，段内照源行次序）；其余各表各一条；说明表一条（含“(未收)”行）。
每条开头写这段的列名，后面一行一项，项内各列用“｜”隔开——就是 md 里的原行，一字不改。
2.1 包（subcontract-bom）出同一批条文，也调这里。"""
from pathlib import Path

S0 = "[定义] （S0）本规范 S 开头的条目是规格库的内容，条文里说“规格库”时指这些条目；任务不必另带规格库附件。"
CATALOG = "图纸目录"


def parse(md: str) -> list:
    """[(表名, 列名行, [行…])]，照 md 里的次序。"""
    out, name, rows = [], None, []
    for line in md.splitlines():
        if line.startswith("## "):
            if name:
                out.append((name, rows[0], rows[1:]))
            name, rows = line[3:].strip(), []
        elif name and line.strip():
            rows.append(line)
    if name:
        out.append((name, rows[0], rows[1:]))
    return out


def entries(md: str) -> list:
    """[(标题, 列名行, [行…])]：图纸目录按 (类别, 系列) 分段，其余一表一条。"""
    out = []
    for name, head, rows in parse(md):
        if name != CATALOG:
            out.append((f"规格库{name}表", head, rows))
            continue
        cols = head.split("｜")
        ic, iser = cols.index("类别"), cols.index("系列")
        groups = {}
        for r in rows:
            f = r.split("｜")
            groups.setdefault((f[ic], f[iser]), []).append(r)
        for (c, s), rs in groups.items():
            out.append((f"规格库{name}表（类别 {c}，系列 {s}）", head, rs))
    return out


def build(md: str) -> list:
    out = [S0]
    for i, (title, head, rows) in enumerate(entries(md), 1):
        out.append(f"[定义] （S{i}）{title}：\n" + "\n".join([head] + rows))
    return out


def load(root: Path) -> list:
    return build((root / "design" / "规格库.md").read_text(encoding="utf-8"))
