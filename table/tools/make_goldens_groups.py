"""把 table.check 2.11.0 新写法的金样写进 golden_cases.json：期望值手写。只换编号以 g_ 开头的这几条，别的原样不动。"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLS = [{"title": "序号", "type": "integer"}, {"title": "书名"}, {"title": "编号"}, {"title": "册数", "type": "number"}, {"title": "单价", "type": "number"},
        {"title": "金额", "type": "number"}, {"title": "状态"}]
BOOK = {"title": "登记册", "sheets": [
    {"id": "total", "name": "总册", "columns": COLS, "rows": [[1, "茶经", "A-1", 2, 10, 20, "在架"], [2, "水经注", "A-2", 3, 1.5, 4.5, "在架"], [3, "山海经", "A-3", 1, 8, 8, "借出"]]},
    {"id": "f1", "name": "一楼", "columns": COLS, "rows": [[1, "茶经", "A-1", 2, 10, 20, "在架"], [2, "水经注", "A-2", 3, 1.5, 4.5, "在架"]]},
    {"id": "f2", "name": "二楼", "columns": COLS, "rows": [[1, "山海经", "A-3", 1, 8, 8, "借出"]]},
    {"id": "count", "name": "清点", "columns": [{"title": "项"}, {"title": "数", "type": "number"}], "rows": [["茶经的册数", 2], ["水经注的册数", 3]]}]}
ALL = """unique 编号 sheet=f*
match 册数 sheet=total key=编号 against=f*
rows min=1 sheet=* except=count
range 册数 min=1 int sheet=f*
filled 册数 min=3 sheet=total
numbered 序号 from=1 sheet=f*
oneof 状态 在架 借出 sheet=total
row 金额 = 册数 * 单价 tol=0.01 sheet=f*
order 序号 书名 编号 册数 单价 金额 状态 only sheet=f*
sheet_order total f* count only
cell 一楼/…/册数 = 清点/…的册数/数"""
C = []


def case(id, note, change, expect_lines, expect):
    t = copy.deepcopy(BOOK)
    change({s["id"]: s["rows"] for s in t["sheets"]}, t)
    C.append({"id": id, "note": note, "tool": "table.check", "payload": {"table": t, "expect": expect_lines}, "expect": expect})


def put(sheet, row, col, v):
    return lambda s, t: s[sheet][row].__setitem__(col, v)


same = lambda s, t: None                                                     # noqa: E731
case("g_all", "一组表、一组行和五种新的核对，全过，两次一样", same, ALL, {"verdict": "pass", "failed": [], "summary": "适用的核对项都已满足", "twice": True})
case("g_unique", "两张分册重号", put("f2", 0, 2, "A-1"), "unique 编号 sheet=f*", {"failed": ["核对项“unique 编号 sheet=f*”未满足：一楼!C2、二楼!C2"]})
case("g_row", "一行的数和同一行的算式对不上", put("f1", 1, 5, 5), "row 金额 = 册数 * 单价 tol=0.01 sheet=f*", {"failed": ["核对项“row 金额 = 册数 * 单价 tol=0.01 sheet=f*”未满足：一楼!F3"]})
case("g_each", "一组行里有一行对不上", put("count", 1, 1, 9), "cell 一楼/…/册数 = 清点/…的册数/数", {"failed": ["核对项“cell 一楼/…/册数 = 清点/…的册数/数”未满足：一楼/水经注/册数"]})
case("g_int", "件数不是整数", put("total", 0, 3, 1.5), "range 册数 int sheet=total", {"failed": ["核对项“range 册数 int sheet=total”未满足：总册!D2"]})
case("g_none", "一张表都没对上：不算过，也说出来", same, "numbered 序号 sheet=q*",
     {"verdict": "pass", "summary": "适用的核对项都已满足；1 条这次不适用；“q*”没有对上哪一张表（或哪一行），1 条核对项用到它，这一部分没有核"})
case("g_sheets", "表的先后不对", lambda s, t: t["sheets"].reverse(), "sheet_order total f1 f2 count", {"failed": ["核对项“sheet_order total f1 f2 count”未满足：先后不对的表 清点、二楼、一楼、总册"]})

if __name__ == "__main__":
    f = ROOT / "golden_cases.json"
    kept = [c for c in json.loads(f.read_text(encoding="utf-8")) if not c["id"].startswith("g_")]
    f.write_text(json.dumps(kept + C, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(kept), "+", len(C))
