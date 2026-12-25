"""r20（本地实验）：功能清单《表格引用与 COMPARE》补一 D1（黄底）、D3（自检类核对项的话、核对项带提示）、D4（恒真核对项的记号）的单元验收。"""
import io

import diag  # 2.6.5：诊断与解释到产出文件里取（tests/diag.py）
import table_tool
from checker import split_hint
from model import NO_SOURCE_NOTE

FACTS = {"id": "facts", "name": "排布事实", "columns": [{"title": "项名", "type": "text"}, {"title": "取数/算式", "type": "text"},
                                                    {"title": "值", "type": "number", "required": True, "count": True}]}


def _facts(rows):
    return {**FACTS, "rows": rows}


def _bom(rows):
    return {"id": "bom", "name": "总清单", "columns": [{"title": "序号", "numbering": "seq"}, {"title": "产品名称", "type": "text"},
                                                     {"title": "数量", "type": "number", "required": True, "count": True},
                                                     {"title": "备注", "type": "text"}], "rows": rows}


def check(table, expect):
    r = diag.check_full({"table": table, "expect": expect})       # 2.6.5：带全字段的逐条结果在 check-report.json
    assert r["ok"], r
    return r["output"]


def _export(table, expect, tmp_path):
    obj = {"kind": "produce-record", "tool": "table.build", "args": {"table": table}, **({"export_marks": {"expect": expect}} if expect is not None else {})}
    r = table_tool.run({"tool": "table.export", "payload": {"object": obj, "formats": ["xlsx"]}, "workdir": str(tmp_path)})
    assert r["ok"], r
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO((tmp_path / r["output"]["files"][0]["path"]).read_bytes()))
    marked = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.fill is not None and c.fill.fgColor is not None and str(c.fill.fgColor.rgb).upper().endswith("FFF2CC"):
                    marked.setdefault(ws.title, set()).add((c.row, c.column))
    return wb, marked


# ---------------------------------------------------------------- D1
# 2.11.19：负责人 2026-12-24 定“只留一种黄”：只标引擎报来没有出处的数，不再看核对项，也不标由它算出来的格；字和底色随之换。
# 原来 D1 的几条（核到的不标、没被核到的标、由黄格算出的标、恒真的不算核到）随那条规矩一起撤掉，换成下面这一条。
def test_d1_yellow_means_no_source_whatever_the_checks_say(tmp_path):
    t = {"title": "T", "sheets": [_facts([
        {"$id": "a", "项名": "横梁", "取数/算式": "读出：图上数到的", "值": {"$unaudited": 999}},
        {"$id": "b", "项名": "立柱", "取数/算式": "读出：读数工具数到 15 处", "值": 15},
        {"$id": "c", "项名": "合起来", "取数/算式": "", "值": {"$expr": "排布事实/横梁/值 + 排布事实/立柱/值"}}])]}
    for expect in (None, "cell 排布事实/横梁/值 = 999", "cell 排布事实/横梁/值 = 1", "cell 排布事实/合起来/值 = 1014"):
        wb, marked = _export(t, expect, tmp_path)
        assert marked == {"排布事实": {(2, 3)}}, expect          # 从前核到了 999 就不标，反而标没核到的 15
        ws = wb["排布事实"]
        assert ws.cell(ws.max_row, 1).value == NO_SOURCE_NOTE.format(n=1)


# ---------------------------------------------------------------- D3
PALLET = [
    {"$id": "p1", "项名": "托盘数", "值": 100},
    {"$id": "p2", "项名": "列数", "值": 3},
    {"$id": "p3", "项名": "层数", "值": 11},
    {"$id": "p4", "项名": "排数", "值": {"$expr": "排布事实/托盘数/值 / (排布事实/列数/值 * 排布事实/层数/值)"}},
    {"$id": "p5", "项名": "组数", "值": {"$expr": "排布事实/排数/值 / 2"}},
]
INT = "cell 排布事实/排数/值 = floor(排布事实/排数/值)"
HINT = "排数应为整数；层间距的段数只数一条竖向尺寸链上的（G3），主视图上的那条链最可靠。"


def test_d3_1_self_check_on_formula_names_inputs():
    out = check({"title": "T", "sheets": [_facts(PALLET)]}, INT)
    c = [x for x in out["checks"] if x["line"] == 1][0]
    assert c["verdict"] == "fail" and c.get("self") is True
    assert "把这一格改成它" not in c["message"]
    assert c["message"] == ("排布事实/排数/值 现为 3.0303030303，核对项‘" + INT + "’不过；这一格是算出来的，不要直接改它，"
                            "重新读它用到的读出量：排布事实/托盘数/值、排布事实/列数/值、排布事实/层数/值")
    # 追到底：组数的格公式经排数读到三件读出量
    out2 = check({"title": "T", "sheets": [_facts(PALLET)]}, "cell 排布事实/组数/值 = floor(排布事实/组数/值)")
    m = [x for x in out2["checks"] if x["line"] == 1][0]["message"]
    assert m.endswith("重新读它用到的读出量：排布事实/托盘数/值、排布事实/列数/值、排布事实/层数/值")


def test_d3_2_hint_appended_on_failure_only():
    line = INT + " # 提示：" + HINT
    out = check({"title": "T", "sheets": [_facts(PALLET)]}, line)
    c = [x for x in out["checks"] if x["line"] == 1][0]
    assert c["src"] == INT and c["hint"] == HINT
    assert c["message"].endswith("。提示：" + HINT)
    assert f"核对项“{INT}”未满足。提示：{HINT}" in out["failed"]   # 2.6.4：F1 + F6（作者的提示照附）
    ok = [dict(r) for r in PALLET]
    ok[2] = {"$id": "p3", "项名": "层数", "值": 10}
    ok[0] = {"$id": "p1", "项名": "托盘数", "值": 90}
    out2 = check({"title": "T", "sheets": [_facts(ok)]}, line)
    c2 = [x for x in out2["checks"] if x["line"] == 1][0]
    assert c2["verdict"] == "pass" and "message" not in c2 and HINT not in str(out2["failed"])


def test_d3_3_non_self_check_message_unchanged():
    out = check({"title": "T", "sheets": [_facts(PALLET)]}, "cell 排布事实/组数/值 = 7")
    c = [x for x in out["checks"] if x["line"] == 1][0]
    assert "self" not in c
    assert c["message"].endswith("按规范它应等于 7，把这一格改成它")
    # 自检类、但被核的格不是格公式（直接写的数）：r21 起改为读出格的自检话（立法者 2026-11-24：自检类一律不说“把这一格改成它”，见 test_r21.py）
    t = [dict(r) for r in PALLET]
    t[3] = {"$id": "p4", "项名": "排数", "值": 3.5}
    c2 = [x for x in check({"title": "T", "sheets": [_facts(t)]}, INT)["checks"] if x["line"] == 1][0]
    assert c2["message"] == "排布事实/排数/值 现为 3.5，核对项‘" + INT + "’不过；重新读这一格"


def test_d3_hint_split_keeps_hash_in_text():
    assert split_hint('text 总清单/背拉接地件/规格 = "10#角钢*150L"') == ('text 总清单/背拉接地件/规格 = "10#角钢*150L"', None)
    assert split_hint("cell a/b/c = 1 # 提示：看图") == ("cell a/b/c = 1", "看图")
    assert split_hint("cell a/b/c = 1  #提示:看图") == ("cell a/b/c = 1", "看图")


# ---------------------------------------------------------------- D4
def test_d4_restates_flag_and_inputs():
    expect = "cell 排布事实/排数/值 = 排布事实/托盘数/值 / (排布事实/列数/值 * 排布事实/层数/值)\n" + INT + "\ncell 排布事实/托盘数/值 = 100"
    out = check({"title": "T", "sheets": [_facts(PALLET)]}, expect)
    cs = {x["line"]: x for x in out["checks"] if x["line"] > 0}
    assert cs[1]["verdict"] == "pass" and cs[1].get("restates") is True
    assert [p["label"] for p in cs[1]["inputs"]] == ["排布事实/托盘数/值", "排布事实/列数/值", "排布事实/层数/值"]
    assert "restates" not in cs[2] and "restates" not in cs[3]
    # 同一个式子换个写法（多空格、@行id.列）也认
    out2 = check({"title": "T", "sheets": [_facts(PALLET)]}, "cell 排布事实/排数/值 = 排布事实/托盘数/值/(排布事实/列数/值*排布事实/层数/值)")
    assert [x for x in out2["checks"] if x["line"] == 1][0].get("restates") is True
    # 被核的格是直接写的数：不是恒真的
    t = [dict(r) for r in PALLET]
    t[3] = {"$id": "p4", "项名": "排数", "值": 16}
    out3 = check({"title": "T", "sheets": [_facts(t)]}, expect.splitlines()[0])
    c3 = [x for x in out3["checks"] if x["line"] == 1][0]
    assert c3["verdict"] == "fail" and "restates" not in c3 and "inputs" not in c3
