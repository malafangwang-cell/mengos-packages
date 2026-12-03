"""录 2.6.4 回执金样（mengosv2 工程设计-table265与na闸 2026-12-01 §1.3 第 8 条：同一组输入跑 2.6.4 与 2.6.5 对比）。
用法：python tools/make_out_264.py <table 2.6.4 包目录> <输出 json>
  对 golden_cases.json 里每条成功的用例与下面 EXTRA 里的核对用例，用 2.6.4 的 table_tool.py 经同一进程入口与信封跑一次，
  记下 output（去掉 files，文件另有 out_220 与金样管）。2.6.4 代码只用来出金样，不进本包。数据全部虚构。"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

_COLS = [{"title": "物品"}, {"title": "数量", "type": "integer"}]
_ZONG = {"title": "虚构", "sheets": [{"id": "zong", "name": "总表", "columns": _COLS,
                                    "rows": [{"物品": "螺栓", "数量": 4}, {"物品": "", "数量": None}]}]}
_CLEAN = {"title": "虚构", "sheets": [{"id": "zong", "name": "总表", "rows": [{"物品": "螺栓", "数量": 4}],
                                     "columns": _COLS + [{"title": "单价", "type": "number"}]}]}
_EMPTY = {"title": "虚构", "sheets": [{"id": "zong", "name": "总表", "columns": _COLS, "rows": []}]}
_FACTS = {"title": "虚构", "sheets": [{"id": "f", "name": "排布事实", "columns": [{"title": "项名"}, {"title": "值", "type": "number"}],
                                     "rows": [{"$id": "a", "项名": "排数", "值": 3}, {"$id": "b", "项名": "列数", "值": 4},
                                              {"$id": "c", "项名": "托盘数", "值": {"$expr": "排布事实/排数/值 * 排布事实/列数/值"}}]}]}
_LINES = ["rows min=5 sheet=总表", "rows max=1 sheet=总表", "rows min=1 sheet=分表", "columns 物品 规格 型号 sheet=总表",
          "nonempty 物品 数量 sheet=总表", "unique 物品 sheet=总表", "range 数量 min=5 sheet=总表",
          "sum_equal 数量 sheet=总表 from=分表 by=物品", "cell 总表/螺栓/数量 = 5 # 提示：数量按图上数", "text 总表/螺栓/物品 = \"螺母\""]
_CG_COLS = [{"key": "name", "title": "零件", "type": "text"}, {"key": "a", "title": "用量", "type": "number"},
            {"key": "q", "title": "需求数量", "type": "integer", "required": True}]


def _cg(rows, formula=None):
    cols = _CG_COLS[:2] + [{**_CG_COLS[2], **({"formula": formula} if formula else {})}]
    return {"title": "采购", "sheets": [{"id": "cg", "name": "采购", "columns": cols, "rows": rows}]}


EXTRA = {
    # §1.3 第 1 条的三种告警情形：列公式用了 ceil、跨行引用缺行、$count 写坏
    "x_build_ceil_formula": {"tool": "table.build", "payload": {"table": _cg([{"$id": "r1", "零件": "螺栓", "用量": 3}], formula="ceil(a * 2.5)")}},
    "x_build_missing_row_ref": {"tool": "table.build", "payload": {"table": _cg(
        [{"$id": "r1", "零件": "螺栓", "用量": 3, "需求数量": {"$expr": "采购/垫圈/用量 * 2"}}])}},
    "x_build_bad_count": {"tool": "table.build", "payload": {"table": {"title": "计数", "sheets": [{
        "id": "s", "name": "计数", "columns": [{"title": "名称"}, {"title": "数量", "type": "integer", "count": True}],
        "rows": [{"$id": "r1", "名称": "甲", "$count": {"数量": "x"}}, {"$id": "r2", "名称": "乙", "$count": "坏"}]}]}}},
    "x_export_div_zero": {"tool": "table.export", "payload": {"table": {"title": "除零", "columns": [
        {"title": "a", "type": "number"}, {"title": "b", "type": "number"}, {"title": "c", "formula": "a/b"}], "rows": [[1, 0], [4, 2]]},
        "formats": ["md"]}},
    "x_zong_all_kinds": {"tool": "table.check", "payload": {"table": _ZONG, "expect": "\n".join(_LINES)}},
    "x_empty_content_checks": {"tool": "table.check", "payload": {"table": _EMPTY, "expect": "\n".join(
        ["range 数量 min=1 sheet=总表", "nonempty 物品 数量 sheet=总表", "unique 物品 sheet=总表", "columns 物品 数量 sheet=总表",
         "rows min=1 sheet=总表"])}},
    "x_facts_cells": {"tool": "table.check", "payload": {"table": _FACTS, "expect": "\n".join(
        ["cell 排布事实/托盘数/值 = 排布事实/排数/值 * 排布事实/列数/值", "cell 排布事实/托盘数/值 = 13", "cell 排布事实/排数/值 = 3"])}},
    "x_builtin_only": {"tool": "table.check", "payload": {"table": _ZONG}},
    "x_unknown_only": {"tool": "table.check", "payload": {"table": _CLEAN, "expect": "optional 单价 sheet=总表\nrange 单价 min=1 sheet=总表"}},
}


def run(pkg: Path, tool: str, payload, workdir: Path):
    env = {"tool": tool, "payload": payload, "workdir": str(workdir)}
    p = subprocess.run([sys.executable, str(pkg / "table_tool.py")], input=json.dumps(env, ensure_ascii=False).encode(),
                       capture_output=True, cwd=str(pkg), timeout=120)
    return json.loads(p.stdout.decode("utf-8"))


def cases():
    G = json.loads((HERE / "golden_cases.json").read_text(encoding="utf-8"))
    out = {c["id"]: {"tool": c["tool"], "payload": c["payload"]} for c in (G["cases"] if isinstance(G, dict) else G)}
    out.update(EXTRA)
    return out


def record(pkg: Path):
    out = {}
    for cid, c in cases().items():
        with tempfile.TemporaryDirectory() as d:
            r = run(pkg, c["tool"], c["payload"], Path(d))
        if r.get("ok"):
            out[cid] = {"tool": c["tool"], "output": {k: v for k, v in r["output"].items() if k != "files"}}
    return out


if __name__ == "__main__":
    pkg, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    m = json.loads((pkg / "mengos-package.json").read_text(encoding="utf-8"))
    reg = json.loads((pkg / "registration.json").read_text(encoding="utf-8"))
    body = {"recorded_on": {"package": "table", "version": m["version"], "lock": reg["lock_hash"]}, "cases": record(pkg)}
    dst.write_text(json.dumps(body, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(len(body["cases"]), "cases")
