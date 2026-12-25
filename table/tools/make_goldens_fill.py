"""把 table.fill 的金样写进 golden_cases.json（2.10.0）：入参都从 samples/fill/example.json 改一两处来，期望值手写。
只换 table.fill 的几条，别的工具的金样原样不动。清单样例改了以后重跑本文件。"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))
CALC, LIST = "sheets[1].parts[0]", "sheets[2].parts[0]"
C = []


def case(id, note, change, expect):
    p = copy.deepcopy(EXAMPLE)
    change({x["name"]: x["block"] for x in p["sources"]}, p)
    C.append({"id": id, "note": note, "tool": "table.fill", "payload": p, "expect": expect})


def reading(i, **kw):
    return lambda s, p: s["读数"][i].update(kw)


case("f_book", "照清单填一本，两次一样", lambda s, p: None,
     {"title": "书桌DD-7下料单", "sheets[0].source": "读数", "sheets[1].rows": 7, "sheets[2].rows": 3, CALC + "[0].值": {"$expr": "读数表/r1/value"},
      CALC + "[1].值": 25, LIST + "[0].规格": "50*50*2", "file_count": 1, "twice": True})
case("f_blank_root", "读不出的数，用到它的格留空，原因一路追下去", reading(0, value=None, where="图纸上没有标桌高"),
     {CALC + "[2].缺数原因": "值空：图纸上没有标桌高", "roots_why[0].cell": "推算/桌高/值"})
case("f_agree", "图上另有一个数对不上，不给数", reading(2, value=700),
     {CALC + "[2].缺数原因": "值空：图上腿长是700，桌高减桌面厚对不上，不能给数"})
case("f_read_wins", "图上标了就用图上的，不用定值", reading(1, value=25), {CALC + "[1].值": {"$expr": "读数表/r2/value"}, "stats.图上读的": 6})
case("f_no_records", "件表是空的，没有行", lambda s, p: s["件表"].clear(),
     {"sheets[2].rows": 0, "sheets[2].empty": [], "not_applied[0].item": "list/{件.name}", "not_applied[0].why": "none"})
case("f_without", "几份材料这次都没有", lambda s, p: p.update(sources=[], without=["读数", "规格文字", "件表"]),
     {"sheets[2].rows": 0, "tally[1].column": "值", "tally[1].filled": 2})
case("f_given_null", "任务没说的值写空", lambda s, p: p["given"][0].update(value=None), {"title": "书桌下料单"})
case("f_unused", "没用到的读数和记录列出来", lambda s, p: None,
     {"unused[0].items": ["图上件#1 数"], "unused[1].items": ["/1"], "sheets[5].parts[0][0].问题": "图上有‘抽屉滑轨 450’，清单里没有对应的行"})
case("f_boxes", "照任务分几张表，次序照原话，没点到的写进备注", lambda s, p: p["given"][1].update(value=[{"箱": "甲", "装": ["脚垫", "桌腿"]}, {"箱": "乙", "装": []}]),
     {"sheets[3].name": "甲", "sheets[3].rows": 2, "sheets[4].rows": 0, LIST + "[0].名称": "脚垫", LIST + "[2].备注": "任务没有说装进哪一箱"})
case("f_missing_source", "少给一份材料，拒收", lambda s, p: p["sources"].pop(), {"error.code": "BAD_INPUT", "error.where": "sources"})
case("f_bad_plan", "清单没过自查，拒收", lambda s, p: p["plan"]["constants"][0].update(basis=""), {"error.code": "BAD_INPUT", "error.where": "plan"})
case("f_same_name", "两行同名，拒收", lambda s, p: s["件表"][1].update(name="桌腿"), {"error.code": "BAD_INPUT", "error.where": "plan"})

if __name__ == "__main__":
    f = ROOT / "golden_cases.json"
    kept = [c for c in json.loads(f.read_text(encoding="utf-8")) if c["tool"] != "table.fill"]
    f.write_text(json.dumps(kept + C, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(kept), "+", len(C))
