"""实验用：把一份已录下的模型请求（如 K-0 第四轮 request4-g1A.json）里的表格卡换成 2.7.2 的卡（TB-3、TB-4 改的那几句），其余一字不动。
不是产品代码，不在 lock 内。用法：python tools/swap_card_272.py <原请求.json> <新请求.json>
做法：按 make_registration.CARD_272 的（旧句 → 新句）在请求的原文里替换；卡在请求里可能是原样、转义一次或两次（JSON 里套 JSON），按卡上带引号的几句认出层数后照那一层换（K-0 第四轮、第五轮的卡都认得）。
每一句至少要换到一处，否则报错退出（说明那份请求里的卡不是 2.6.8 及以上的卡，或句子不在里面）。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import make_registration as MR  # noqa: E402


def at_level(s, level):
    for _ in range(level):
        s = json.dumps(s, ensure_ascii=False)[1:-1]
    return s


src, dst = Path(sys.argv[1]), Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
# 卡在请求里转义了几层：要换的三句旧句里没有要转义的字，层数只影响新句里的引号怎么写。
#   拿卡上带引号、r19 起就有的几句认层数（K-0 第四轮的卡没有 2.6.9 定稿句，第五轮起有），按次序取第一句认得出的。
ANCHORS = [MR.CARD_269_FINAL, "{\"$expr\": \"物料/钢板/数量 * 单价/钢板/值\"}", "{\"$ref\": \"回执id#路径\"}"]
levels = []
for anchor in ANCHORS:
    levels = [lv for lv in (0, 1, 2, 3) if at_level(anchor, lv) in text]
    if levels:
        break
if len(levels) != 1:
    sys.exit(f"认不出卡的转义层数（认层数的几句在 {levels} 层出现）")
lv = levels[0]
report = []
for old, new in MR.CARD_272:
    fo, fn = at_level(old, lv), at_level(new, lv)
    n = text.count(fo)
    if n == 0:
        sys.exit(f"没换到：{old!r}")
    text = text.replace(fo, fn)
    report.append((old[:24], n))
json.loads(text)   # 换完仍是合法 JSON
dst.write_text(text, encoding="utf-8")
for o, n in report:
    print(f"{n} 处  {o}…")
