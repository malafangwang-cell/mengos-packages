"""2.10.0 table.fill：照出表清单填整本表。用一份不是货架的清单（书桌下料单，件从件表逐条来）逐条验写法；内容和真图无关。"""
import copy
import json
import re
from pathlib import Path

import jsonschema
import pytest

import fill as M
import table_tool
from fill_plan import check
from model import BadInput

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))
PLAN = EXAMPLE["plan"]


def T(p, i):
    return next(t for t in p["tables"] if t["id"] == i)


def R(p, i, name):
    return next(r for r in T(p, i)["rows"] if r.get("name") == name)


class Out:
    """一次填表的结果，按 表名/行名/列名 查。"""

    def __init__(self, plan=None, material=None):
        p, m = copy.deepcopy(PLAN), {"sources": {x["name"]: copy.deepcopy(x["block"]) for x in EXAMPLE["sources"]}, "given": {x["name"]: x["value"] for x in EXAMPLE["given"]}}
        for f, x in ((plan, p), (material, m)):
            if f:
                f(x)
        self.receipt, self.report = M.fill(p, "desk", "1", m["sources"], m["given"])
        self.cell = {c["cell"]: c for c in self.report["cells"]}
        self.material = m

    def rows(self, i):
        return [r for p in next(s for s in self.receipt["sheets"] if s["id"] == i)["parts"] for r in p]

    def why(self, where):
        return self.cell[where].get("why")

    def built(self, i):
        """交 table.build 真出一遍，取这张表各行的值。"""
        sheets = [{"id": s["id"], "name": s["name"], "columns": s["columns"],
                   "rows": self.material["sources"][s["source"]] if "source" in s else self.rows(s["id"])} for s in self.receipt["sheets"]]
        from model import normalize
        sh = next(s for s in normalize({"title": self.receipt["title"], "sheets": sheets}, True).sheets if s.id == i)
        return [{c.title: v for c, v in zip(sh.columns, r)} for r in sh.rows]


def reading(name, **kw):
    return lambda m: next(r for r in m["sources"]["读数"] if r["name"] == name).update(kw)


def box(*v):
    """任务怎么说装箱：每箱一条记录。"""
    return lambda m: m["given"].update(装箱=[{"箱": a, "装": b} for a, b in v])


def weigh(p):
    """下料单加两列：名字带斜杠的单重，和引同一行别的列算出来的总重。"""
    T(p, "list")["columns"][-2:-2] = [
        {"title": "单重/件", "key": "w", "type": "number", "fill": [{"pick": "件.weight"}, {"blank": "件表这一行没有单重"}]},
        {"title": "总重", "fill": [{"expr": "[单.@name/数量] * [单.@name/单重/件]"}], "if_blank": {"say": "总重定不下来：{原因}", "source": "B4"}}]


# ---------------------------------------------------------------- 清单自查
BAD_PLANS = [
    ('算式里有没起名的数', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌高] - 25'), '算式里的 25 没有起名字'),
    ('0 和 1 可以直接写，别的不行', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌高] * 2'), '算式里的 2'),
    ('const 写数', lambda p: R(p, 'calc', '桌面厚')['value'].append({'const': 25}), 'const 只写字'),
    ('定值没写依据', lambda p: p['constants'][0].pop('basis'), '少写了 basis'),
    ('定值没写出自哪条', lambda p: p['constants'][0].pop('from'), 'from 要写条文号的数组'),
    ('条文号连着写', lambda p: p['constants'][0].update({'from': ['B2、B3']}), '不是一个条文号'),
    ('引了没有的行', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌深] - [定.桌面厚]'), '[桌深] 没有这一行'),
    ('引了没有的定值', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌高] - [定.板厚]'), '没有“定.板厚”这个定值'),
    ('写了没用到的定值', lambda p: p['constants'].append({'name': '多余', 'value': 3, 'basis': '企业约定', 'from': ['B2']}), '没有用到'),
    ('没用到的句子', lambda p: p['words'].update(spare='多余的一句'), 'words.spare：没有用到'),
    ('没用到的字段', lambda p: R(p, 'calc', '桌高').update(备忘='随手写的'), '字段 备忘 没有一列用到'),
    ('行没写出自哪条', lambda p: R(p, 'calc', '桌高').pop('from'), 'from 要写条文号的数组'),
    ('不认识的键', lambda p: p.update(extra=1), '不认识的键 extra'),
    ('不认识的动作', lambda p: R(p, 'calc', '桌高')['value'].append({'guess': 1}), '不认识的键 guess'),
    ('一步写了两个动作', lambda p: R(p, 'calc', '桌高')['value'].append({'read': '桌高', 'text': 'x'}), '要正好写一个动作'),
    ('算式写错', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌高] - ('), '算式解不了'),
    ('成组的行名字里没有组号', lambda p: T(p, 'calc')['rows'][4]['rows'][0].update(name='孔距'), '名字里要有 {k}'),
    ('别的组的行引不到', lambda p: R(p, 'calc', '桌腿长')['value'][1].update(expr='[桌高] - [孔距{k}]'), '这里引不到'),
    ('没用到的字的组写在别的表里', lambda p: T(p, 'list')['rows'].append({'each': '没落行的字', 'rows': [{'name': '{没落行的字.text}', 'count': [{'blank': '没数'}], 'from': ['B5']}]}), '只能写在收问题的那张表里'),
    ('入参没声明', lambda p: p.pop('given'), 'given 里没有“订单号”'),
    ('名字重了', lambda p: p['sources'].update(孔={'as': 'x', 'tool': 'x', 'at': '/x'}), '重名'),
    ('少写了程序要用的句子', lambda p: p['words'].pop('no_row'), '少写了 no_row'),
    ('copy 写在平常的表里', lambda p: T(p, 'list')['columns'][2]['fill'].insert(0, {'copy': '名称'}), 'copy 只能写在'),
    ('copy 了没有的列', lambda p: T(p, 'box{k}')['columns'][2]['fill'][0].update(copy='图纸号'), 'copy 只能写在'),
    ('出几张的表名字相同', lambda p: T(p, 'box{k}').update(name='装箱单'), 'name 里要有 {k} 或 {组名.栏}'),
    ('从后面的表里拿行', lambda p: p['tables'].insert(1, p['tables'].pop(3)), '要是排在前面的一张表'),
    ('入参不是一串记录', lambda p: p['given']['装箱'].pop('each'), '不是一串记录'),
    ('排行序写了没有的配法', lambda p: T(p, 'list').update(order='箱'), 'order 要写 links 里的名字'),
    ('引的那一列名字里有斜杠，又没写 key', lambda p: (weigh(p), T(p, 'list')['columns'][-4].pop('key')), '要写 key'),
    ('引了没有的列', lambda p: (weigh(p), T(p, 'list')['columns'][-3]['fill'][0].update(expr='[单.@name/重量]')), '没有“重量”这一列'),
    ('分组的条件引了成组的行', lambda p: p['groups']['孔'].update(only='[孔距1] > 0') or T(p, 'calc')['rows'].append({'each': '孔', 'rows': [{'name': '孔距1', 'value': [{'expr': '0'}], 'from': ['B3']}]}), '分组的时候还没有'),
]


def test_sample_plan_passes():
    assert check(PLAN) == []


@pytest.mark.parametrize("what,change,word", BAD_PLANS, ids=[x[0] for x in BAD_PLANS])
def test_plan_check_names_the_fault(what, change, word):
    p = copy.deepcopy(PLAN)
    change(p)
    said = check(p)
    assert any(word in x for x in said), said[:5]
    with pytest.raises(BadInput, match="清单没过自查"):
        Out(plan=change)


def test_plan_check_knows_the_clauses_when_told():
    every = {f"B{i}" for i in range(1, 8)}
    assert any("包里没有“B5”" in x for x in check(PLAN, every - {"B5"}))
    assert check(PLAN, every) == []


@pytest.mark.parametrize("plan", [None, [], {}, {"format": 1}, {**PLAN, "tables": 3}, {**PLAN, "tables": [3]}, {**PLAN, "groups": []}, {**PLAN, "words": {"reason": 1}}])
def test_malformed_plan_is_refused_in_words(plan):
    r = table_tool.run({"tool": "table.fill", "payload": {**EXAMPLE, "plan": plan}})
    assert r["ok"] is False and r["error"]["code"] == "BAD_INPUT" and "清单" in r["error"]["message"]


# ---------------------------------------------------------------- 填出来的
def test_values_are_live_expressions():
    o = Out()
    assert o.receipt["title"] == "书桌DD-7下料单"
    calc = o.rows("calc")
    assert calc[0]["值"] == {"$expr": "读数表/r1/value"}
    assert calc[1]["值"] == 25 and o.cell["推算/桌面厚/值"]["constants"] == ["桌面厚"]      # 图上没标，走下一步，用定值
    assert calc[2]["值"]["$expr"].startswith("if(推算/图上腿长/值 = ")                       # 核得了的写进格里
    assert [float(r["值"]) for r in o.built("calc")] == [750, 25, 725, 725, 32, 64.5, 96.5]


def test_rows_come_from_records():
    o = Out()
    assert [r["名称"] for r in o.rows("list")] == ["桌腿", "横档", "脚垫"]                    # 不合 only 的块7 不出行
    assert [(r["$id"], r["序号"]) for r in o.rows("list")] == [("p001", 1), ("p002", 2), ("p003", 3)]
    assert o.cell["下料单/桌腿/规格"]["records"] == ["规格文字/0/尺寸"]
    assert o.cell["下料单/桌腿/数量"]["records"] == ["件表/0/count"]


def test_unused_is_listed_and_raised_as_issues():
    o = Out()
    assert o.receipt["unused"] == [{"source": "读数", "items": ["图上件#1 数"]}, {"source": "规格文字", "items": ["/1"]}, {"source": "件表", "items": ["/2"]}]
    assert [r["问题"] for r in o.rows("issues")][:2] == ["图上有‘抽屉滑轨 450’，清单里没有对应的行", "图上数出 2 个件，清单里没有对应的行"]


def test_tally():
    t = {(x["table"], x["column"]): x for x in Out().receipt["tally"]}
    assert t["下料单", "数量"] == {"table": "下料单", "column": "数量", "rows": 3, "filled": 3, "blank": 0}
    assert t["下料单", "规格"]["blank"] == 2 and all(x["rows"] == x["filled"] + x["blank"] for x in t.values())


def test_blank_carries_the_first_reason_down():
    o = Out(material=reading("桌高", value=None, state="empty", where="图纸上没有标桌高"))
    assert o.why("推算/桌高/值") == o.why("推算/桌腿长/值") == "图纸上没有标桌高"
    assert o.cell["推算/桌腿长/值"]["roots"] == [{"cell": "推算/桌高/值", "why": "图纸上没有标桌高"}]
    assert o.rows("calc")[2] == {"$id": "f003", "项名": "桌腿长", "值": {"$expr": "推算/桌高/值 - 推算/桌面厚/值"}, "缺数原因": "值空：图纸上没有标桌高"}
    assert {"cells": ["推算/桌腿长/值"], "roots": ["推算/桌高/值"]} in o.receipt["blanks"]
    assert o.receipt["roots_why"] == [{"cell": "推算/桌高/值", "why": "图纸上没有标桌高"}]
    assert o.built("calc")[2]["值"] is None


def test_agree_refuses_the_number():
    o = Out(material=reading("图上腿长", value=700))
    assert o.why("推算/桌腿长/值") == "图上腿长是700，桌高减桌面厚对不上，不能给数"
    assert o.built("calc")[2]["值"] in (None, "")


def test_same_name_different_numbers_is_not_read():
    o = Out(material=lambda m: m["sources"]["读数"].append({"$id": "r9", "name": "桌高", "how": "b", "state": "read", "where": "x", "value": 760}))
    assert "why" in o.cell["推算/桌高/值"]


def test_task_did_not_say():
    assert Out(material=lambda m: m["given"].update(订单号=None)).receipt["title"] == "书桌下料单"


def test_no_records_no_rows():
    o = Out(material=lambda m: m["sources"].update(件表=[]))
    s = next(s for s in o.receipt["sheets"] if s["id"] == "list")
    assert (s["rows"], s["parts"], s["empty"]) == (0, [], [])
    assert {"item": "list/{件.name}", "clause": ["B4"], "why": "none"} in o.receipt["not_applied"]
    assert {"item": "list/脚垫", "clause": ["B2"], "why": "when"} in o.receipt["not_applied"]


def test_absent_row_leaves_the_cell_blank():
    o = Out(material=lambda m: m["sources"]["件表"].pop(0))
    assert o.why("下料单/脚垫/数量") == "‘单.桌腿’这一行没有出"


def test_absent_table_has_no_rows_to_point_at():
    def f(p):
        T(p, "list")["when"] = {"读数.桌高": "没有"}
        R(p, "calc", "孔距合计")["value"] = [{"expr": "[单.脚垫]"}]
    o = Out(plan=f)
    assert [s["id"] for s in o.receipt["sheets"]] == ["readings", "calc", "box1", "box2", "issues"]
    assert {"source": "规格文字", "items": ["/0", "/1"]} in o.receipt["unused"]                # 只在没有出的表里用的，不算用到
    assert o.why("推算/孔距合计/值") == "‘单.脚垫’这一行没有出"


def test_condition_that_cannot_be_decided_is_unknown():
    f = lambda p: R(p, "calc", "孔距合计").update(when="[桌高] > 0")                              # noqa: E731
    o = Out(plan=f, material=reading("桌高", value=None))
    assert {"item": "calc/孔距合计", "clause": ["B3"], "why": "unknown"} in o.receipt["not_applied"]
    o = Out(plan=f, material=reading("桌高", value=-1))
    assert {"item": "calc/孔距合计", "clause": ["B3"], "why": "when"} in o.receipt["not_applied"]


@pytest.mark.parametrize("change", [
    lambda m: m["sources"]["规格文字"].append({"text": "桌腿 60*60*2", "state": "read", "件名": "桌腿", "尺寸": "60*60*2"}),
    lambda m: m["sources"]["规格文字"][0].update(state="unread")], ids=["配上两条不挑", "配上一条但不能用"])
def test_link_never_picks(change):
    assert Out(material=change).why("下料单/桌腿/规格") == "图上没有写‘桌腿’的规格"


# ---------------------------------------------------------------- 照任务分几张表
def test_one_table_per_record():
    o = Out()
    assert [s["name"] for s in o.receipt["sheets"]] == ["读数表", "推算", "下料单", "A箱", "B箱", "问题表"]
    assert [(s["id"], s["caption"]) for s in o.receipt["sheets"][3:5]] == [("box1", "A箱装箱单；订单号：DD-7"), ("box2", "B箱装箱单；订单号：DD-7")]
    r = o.rows("box2")[1]
    assert (r["$id"], r["序号"], r["名称"], r["数量"]) == ("x2r002", 2, {"$expr": "下料单/脚垫/名称"}, {"$expr": "下料单/脚垫/数量"})
    assert [x["名称"] for x in o.built("box2")] == ["横档", "脚垫"]


def test_copied_blank_keeps_reason_and_root():
    o = Out()
    c = o.cell["B箱/横档/图号"]
    assert "图号" not in o.rows("box2")[0] and c["why"] == "件表这一行没有图号" and c["roots"] == [{"cell": "下料单/横档/图号", "why": "件表这一行没有图号"}]
    assert {"cells": ["下料单/横档/图号", "下料单/脚垫/图号", "B箱/横档/图号", "B箱/脚垫/图号"], "why": "件表这一行没有图号"} in o.receipt["blanks"]
    assert not any("备注" in x for b in o.receipt["blanks"] for x in b["cells"])                # 备注本来没有话，不算空着


def test_rows_follow_the_order_the_task_names_them():
    o = Out(material=box(("A箱", ["各脚垫", "桌腿"]), ("B箱", [])))
    assert [r["名称"] for r in o.rows("list")] == ["脚垫", "桌腿", "横档"]                      # 没点到的排最后
    assert o.rows("box2") == [] and o.receipt["sheets"][4]["empty"] == []                       # 没有件的那一箱，表照出
    assert o.rows("list")[2]["备注"] == o.rows("issues")[0]["问题"] == "任务没有说装进哪一箱"
    assert o.cell["下料单/横档/备注"]["from"] == ["B6"]


def test_named_twice_or_unknown_goes_to_issues():
    o = Out(material=box(("A箱", ["桌腿", "横档"]), ("B箱", ["桌腿", "脚垫", "抽屉"])))
    assert [[r["名称"]["$expr"] for r in o.rows(i)] for i in ("box1", "box2")] == [["下料单/横档/名称"], ["下料单/脚垫/名称"]]
    assert o.rows("issues")[0]["问题"] == "任务把这一件装进了不止一箱"
    assert [r["依据"] for r in o.rows("issues") if r["问题"] == "任务点名要装箱的件，下料单里没有"] == ["B7：‘抽屉’"]


def test_task_named_no_boxes():
    o = Out(material=lambda m: m["given"].update(装箱=None))
    assert [s["name"] for s in o.receipt["sheets"]] == ["读数表", "推算", "下料单", "问题表"]
    assert {"item": "box{k}", "clause": ["B6"], "why": "none"} in o.receipt["not_applied"]
    assert not any("备注" in r for r in o.rows("list"))


@pytest.mark.parametrize("boxes,word", [([{"箱": "A箱"}], "要给一串记录"), ([{"箱": "A箱", "装": "桌腿、横档"}], "要给一串记录"), ("A箱", "要给一串记录"),
                                        ([{"箱": "A箱", "装": []}, {"箱": "A箱", "装": []}], "有两张表的 name 都是“A箱”")])
def test_bad_boxes_are_refused(boxes, word):
    with pytest.raises(BadInput, match=word):
        Out(material=lambda m: m["given"].update(装箱=boxes))


def test_table_and_taken_rows_are_witnessed_as_present():
    w = {(x["item"], tuple(x["clause"])): x for x in Out().receipt["witness"] if not x["filled"] and not x["blank"]}
    assert w["box{k}", ("B6",)]["at"] == ["/sheets/3", "/sheets/4"]
    assert w["box{k}/list", ("B7",)]["at"] == ["/sheets/3/parts/0/0", "/sheets/4/parts/0"]


# ---------------------------------------------------------------- 引同一行的别的列
def test_column_of_the_same_row():
    o = Out(plan=weigh, material=lambda m: m["sources"]["件表"][0].update(weight=1.5))
    assert o.rows("list")[0]["总重"] == {"$expr": "下料单/桌腿/数量 * 下料单/桌腿/w"} and float(o.built("list")[0]["总重"]) == 6
    assert o.why("下料单/横档/总重") == "件表这一行没有单重"
    assert [(r["问题"], r["涉及的行"]) for r in o.rows("issues") if r["问题"].startswith("总重")] == [("总重定不下来：件表这一行没有单重", "下料单/横档、脚垫")]


def test_row_number_cannot_be_used_in_a_formula():
    with pytest.raises(BadInput, match="行号要等行都排好才有"):
        Out(plan=lambda p: R(p, "calc", "孔距合计").update(value=[{"expr": "[单.桌腿/序号]"}]))


def test_ordinary_group_in_the_issue_table():
    o = Out(plan=lambda p: T(p, "issues")["rows"].append({"each": "孔", "rows": [{"say": "孔距{[值]}核过", "where": "推算", "source": "B3", "from": ["B3"]}]}))
    assert [r["问题"] for r in o.rows("issues")][-2:] == ["孔距32核过", "孔距64.5核过"]


def test_text_taken_from_a_block_names_its_source():
    def f(p):
        p["sources"]["库"] = {"as": "库里的", "tool": "x", "at": "/x"}
        T(p, "list")["columns"][2]["fill"] = [{"text": "{@name}{库.版本}"}]
    o = Out(plan=f, material=lambda m: m["sources"].update(库={"版本": "v3"}))
    assert o.cell["下料单/桌腿/图号"]["records"] == ["库/版本", "件表/0/name"]


# ---------------------------------------------------------------- 拒收
def test_refuses_two_rows_of_one_name():
    with pytest.raises(BadInput, match="“桌腿”有两行"):
        Out(material=lambda m: m["sources"]["件表"][1].update(name="桌腿"))


def test_cycle_names_the_cells():
    with pytest.raises(BadInput, match="互相引用.*推算/桌高/值.*推算/桌腿长/值"):
        Out(plan=lambda p: R(p, "calc", "桌高").update(value=[{"expr": "[桌腿长] + [定.桌面厚]"}]))


def test_rows_that_wait_for_each_other():
    def f(p):
        R(p, "calc", "桌高")["when"] = {"[桌腿长]": "有"}
        R(p, "calc", "桌腿长")["when"] = {"[桌高]": "有"}
    with pytest.raises(BadInput, match="互相要看对方.*推算/桌高、推算/桌腿长"):
        Out(plan=f)


def test_row_name_must_be_readable_in_the_table():
    """格公式按前三列里的字找行：行名没有照写在前三列里的，引它会落空，自查就拦。"""
    with pytest.raises(BadInput, match="前三列里要有一列照写行名"):
        Out(plan=lambda p: T(p, "list")["columns"][1].update(fill=[{"text": "件：{@name}"}]))


# ---------------------------------------------------------------- 定不了的，都留空，不给数
def extra(name="孔距#2 值", **kw):
    """读数里再添一行。"""
    return lambda m: m["sources"]["读数"].append({"$id": "r9", "name": name, "how": "x", "state": "read", "where": "", "value": None, **kw})


TOTAL = "推算/孔距合计/值"


def test_grouped_readings_that_disagree_are_not_read():
    """成组的读数同名两行、数不同：当没读出，用到它的都空着；合计写明缺哪一项。"""
    o = Out(material=extra("孔距#1 值", value=40))
    assert "推算/孔距1/值" not in o.cell and o.why(TOTAL) == "‘孔距#1 值’这一行没有出"
    assert o.cell[TOTAL]["roots"] == [{"cell": "孔距#1 值", "why": "‘孔距#1 值’这一行没有出"}] and "值" not in o.rows("calc")[-1]
    assert Out(material=extra("孔距#1 值", value=32)).cell[TOTAL].get("how") == "算出来的"           # 两行一样的照用
    # 组里不是 must 的那一格两个数：组还在，引它的那一格空着，格里也不留算式
    f = lambda m: (extra("孔距#1 深", value=3)(m), extra("孔距#1 深", value=4)(m), m["sources"]["读数"][-1].update({"$id": "r10"}))      # noqa: E731
    o = Out(material=f, plan=lambda p: T(p, "calc")["rows"][4]["rows"][0].update(value=[{"expr": "[值] + [深]"}]))
    assert "值" not in o.rows("calc")[4] and o.why("推算/孔距1/值") == "没有写原因"


def test_total_is_blank_when_one_member_was_not_read():
    o = Out(material=reading("孔距#2 值", value=None, state="empty", where="这一处的尺寸盖住了"))
    assert o.why(TOTAL) == "‘孔距#2 值’这一行没有出；这一处的尺寸盖住了" and "推算/孔距2/值" not in o.cell
    o = Out(material=reading("孔距#2 值", value=None), plan=lambda p: p["groups"]["孔"].update(only="[值] > 0"))
    assert o.why(TOTAL).startswith("‘孔距#2 值’")
    # 条件真的不成立的那一组，不算，合计照给
    o = Out(plan=lambda p: (p["constants"].append({"name": "小孔", "value": 40, "basis": "x", "from": ["B3"]}), p["groups"]["孔"].update(only="[值] <= [定.小孔]")))
    assert o.cell[TOTAL]["how"] == "算出来的" and float(o.built("calc")[-1]["值"]) == 32


def test_total_is_blank_when_a_member_row_is_undecided():
    """有一项那一行有没有定不了：合计留空；条件不成立、没有出的，不加，照给。"""
    f = lambda c: lambda p: T(p, "calc")["rows"][4]["rows"][0].update(when=c)                      # noqa: E731
    o = Out(plan=f("[桌面厚] > 1"), material=reading("桌面厚", value=30))
    assert o.cell[TOTAL]["how"] == "算出来的"
    g = lambda p: (f("[图上腿长] > [值]")(p))                                                       # noqa: E731
    o = Out(plan=g, material=reading("图上腿长", value=None))
    assert o.why(TOTAL) == "‘孔距1’这一行没有出" and [x["cell"] for x in o.cell[TOTAL]["roots"]] == ["推算/孔距1/值", "推算/孔距2/值"]
    assert {"item": "calc/孔距{k}", "clause": ["B3"], "why": "unknown"} in o.receipt["not_applied"]
    o = Out(plan=g, material=reading("图上腿长", value=50))
    assert float(o.built("calc")[-1]["值"]) == 32


WAYS = [("直接写算式", "[图上腿长] > 1"), ("写进 any", {"any": ["[图上腿长] > 1"]}), ("值相等", {"[图上腿长]": [30]}), ("读数的值相等", {"读数.图上腿长": [30]}),
        ("any 里有真有不知道的不算这里", {"any": [{"[图上腿长]": [30]}, {"读数.桌高": "没有"}]}), ("几样里有一样不知道", {"读数.桌高": "有", "[图上腿长]": [30]})]


@pytest.mark.parametrize("what,c", WAYS, ids=[w[0] for w in WAYS])
def test_step_condition_on_a_blank_cell(what, c):
    """条件用到的格空着：不管哪种写法，这一格都空着，不往下走。"""
    o = Out(plan=lambda p: R(p, "calc", "孔距合计").update(value=[{"if": c, "expr": "1 * [桌高]"}, {"expr": "0 * [桌高]"}]),
            material=reading("图上腿长", value=None, where="没有标"))
    assert o.why(TOTAL) == "没有标", what


def test_conditions_that_are_decided_even_when_a_cell_is_blank():
    put = lambda c: Out(plan=lambda p: R(p, "calc", "孔距合计").update(value=[{"if": c, "expr": "[桌高]"}, {"expr": "[桌面厚]"}]),      # noqa: E731
                        material=reading("图上腿长", value=None)).rows("calc")[-1]["值"]["$expr"]
    assert put({"[图上腿长]": "空"}) == "推算/桌高/值" and put({"[图上腿长]": "有"}) == "推算/桌面厚/值"
    assert put({"any": [{"[图上腿长]": [30]}, "[桌高] > 1"]}) == "推算/桌高/值"
    assert put({"[图上腿长]": [30], "读数.桌高": "没有"}) == "推算/桌面厚/值"


def test_shared_steps_behind_an_undecided_condition():
    def f(p):
        p["shared"] = {"几步": [{"expr": "[桌高]"}]}
        R(p, "calc", "孔距合计").update(value=[{"if": {"[图上腿长]": [30]}, "use": "几步"}, {"expr": "[桌面厚]"}])
    assert Out(plan=f, material=reading("图上腿长", value=None, where="没有标")).why(TOTAL) == "没有标"


def test_condition_compares_with_a_record_field():
    """条件右边写 {链.栏}：填好再比；填不出来就不成立。"""
    f = lambda p: T(p, "list")["columns"][2].update(fill=[{"if": {"@name": "{字.件名}"}, "text": "对上了"}, {"blank": "没对上"}])      # noqa: E731
    o = Out(plan=f)
    assert o.rows("list")[0]["图号"] == "对上了" and o.why("下料单/横档/图号") == "没对上"


@pytest.mark.parametrize("got,want", [("4", 4), ("4.50", 4.5), ("4个", None), ("1,200", None)])
def test_number_column_takes_text_that_is_exactly_a_number(got, want):
    o = Out(plan=lambda p: T(p, "list")["rows"][0]["rows"][0].update(count=[{"pick": "件.count"}, {"blank": "写的是‘{件.count}’"}]),
            material=lambda m: m["sources"]["件表"][1].update(count=got))
    assert o.rows("list")[1].get("数量") == want and (want is not None or o.why("下料单/横档/数量") == f"写的是‘{got}’")


def test_constant_arm_of_if_is_refused_by_the_check():
    for e in ('if([桌高] > 0, 1, "")', 'if([桌高] > 0, [定.桌面厚], "")'):
        p = copy.deepcopy(PLAN)
        R(p, "calc", "孔距合计")["value"] = [{"expr": e}]
        assert any("if 的两支不收数字常数" in x for x in check(p)), e


def _call(**kw):
    return table_tool.run({"tool": "table.fill", "payload": {**copy.deepcopy(EXAMPLE), **kw}})


def test_every_source_is_given_or_said_to_be_absent():
    two = [x for x in EXAMPLE["sources"] if x["name"] != "规格文字"]
    r = _call(sources=two)
    assert not r["ok"] and "规格文字（drawq.spec 的 /spec）" in r["error"]["message"] and "without" in r["error"]["message"]
    r = _call(sources=two, without=["规格文字"])
    assert r["ok"] and [b["why"] for b in r["output"]["blanks"] if b["cells"][0] == "下料单/桌腿/规格"] == ["图上没有写‘桌腿’的规格"]
    assert not _call(without=["规格文字"])["ok"]                                            # 又给又说没有
    assert not _call(sources=two, without=["规格文字", "别的"])["ok"]


def test_given_is_exact():
    assert not _call(given=[])["ok"]
    assert not _call(given=EXAMPLE["given"] * 2)["ok"]
    assert _call(given=[{"name": "订单号", "value": None}, EXAMPLE["given"][1]])["output"]["title"] == "书桌下料单"


def test_one_source_in_several_blocks():
    src = [y for x in EXAMPLE["sources"] for y in ([{**x, "block": x["block"][:2]}, {**x, "block": x["block"][2:]}] if x["name"] == "读数" else [x])]
    same = lambda o: {k: v for k, v in o.items() if k != "origins"}      # noqa: E731   位置随分几条而变
    assert same(_call(sources=src)["output"]) == same(_call()["output"])


@pytest.mark.parametrize("row", [{"$id": "x", "value": 1}, {"name": "桌高", "value": 1}, {"$id": "x", "name": "桌高", "value": "750"}, 3])
def test_bad_reading_row(row):
    r = _call(sources=[{**x, "block": x["block"] + [row]} if x["name"] == "读数" else x for x in EXAMPLE["sources"]])
    assert not r["ok"] and r["error"]["code"] == "BAD_INPUT"


# ---------------------------------------------------------------- 回执
def test_receipt_matches_its_schema_and_repeats():
    r = _call()
    unit = next(u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"] if u["tool_id"] == "table.fill")
    jsonschema.validate(EXAMPLE, unit["signature"]["input_schema"])
    jsonschema.validate(r["output"], unit["signature"]["output_schema"])
    assert r == _call()


def test_witness_points_at_real_rows():
    o = Out()
    assert o.receipt["witness"]
    for w in o.receipt["witness"]:
        for at in w["at"]:
            y = M.walk(o.receipt, at)
            for r in y if isinstance(y, list) else [y]:
                assert ("$id" in r or "/parts/" not in at) and all(c in r for c in w["filled"]) and not any(c in r for c in w["blank"]), (w, r)
    by = {w["item"]: w for w in o.receipt["witness"]}
    assert by["calc/孔距{k}"]["at"] == ["/sheets/1/parts/0/4", "/sheets/1/parts/0/5"] and by["calc/孔距{k}"]["clause"] == ["B3"]
    assert by["constants/每张桌子脚垫数"]["filled"] == ["数量"] and by["constants/每张桌子脚垫数"]["clause"] == ["B2"]   # 小款按斜杠前面的编号记
    assert "单位" not in str(by)


def test_segments_keep_order_and_fit_one_reference():
    n = 260
    o = Out(material=lambda m: m["sources"].update(件表=[{"name": f"件{i}", "state": "matched", "count": i, "drawing_no": None} for i in range(n)]))
    s = next(s for s in o.receipt["sheets"] if s["id"] == "list")
    assert len(s["parts"]) > 2 and all(0 < M.block_items(p) <= M.BLOCK_MAX for p in s["parts"])
    assert [r["$id"] for p in s["parts"] for r in p] == [f"p{i + 1:03d}" for i in range(n + 1)]
    whole = next(w for w in o.receipt["witness"] if w["item"] == "list/序号")
    assert whole["at"] == [f"/sheets/2/parts/{i}" for i in range(len(s["parts"]))]


def test_long_chain_of_cells():
    """一格引上一格，连着引一百多格也算得出；再深，出表的求值器自己也算不动，填的时候就说。"""
    def f(p):
        T(p, "calc")["rows"] += [{"name": f"连{i}", "value": [{"expr": f"[{'桌高' if i == 0 else f'连{i - 1}'}] + 1"}], "from": ["B2"]} for i in range(n)][::-1]
    n = 150
    assert Out(plan=f).built("calc")[7]["值"] == 900
    n = 1000
    with pytest.raises(RecursionError):
        Out(plan=f)


def test_report_file_holds_every_cell(tmp_path):
    r = table_tool.run({"tool": "table.fill", "payload": EXAMPLE, "workdir": str(tmp_path)})
    f, = r["output"]["files"]
    d = json.loads((tmp_path / f["path"]).read_text(encoding="utf-8"))
    assert f["role"] == "table.fill.report" and sum(r["output"]["stats"].values()) == len(d["cells"]) and all(c["from"] or "项名" in c["cell"] or "问题表" in c["cell"] for c in d["cells"])


def test_tool_knows_no_trade_and_no_other_tool():
    """换一行也能用：代码里没有行业的词、没有件名、没有别的工具的名字。"""
    for f in ("fill.py", "fill_plan.py"):
        s = (ROOT / f).read_text(encoding="utf-8")
        assert not re.findall(r"货架|立柱|横梁|斜撑|吊梁|背靠背|层板|牛腿|桌|drawq|stdlib|subcontract|规格文字|查卡|规格库|图上读的|图上认的", s), f


# ---------------------------------------------------------------- 2.11.0：每一格由哪几处入参算出（origins）；整张表没出时，下面各条也列进 not_applied
def _origins(o):
    out = {}
    for x in o["origins"]:
        for a in x["at"]:
            assert a not in out
            out[a] = x["from"]
    return out


def _of(o, sheet, row, col):
    got = _origins(o)
    n = next(i for i, s in enumerate(o["sheets"]) if s["name"] == sheet)
    ptrs = [f"/sheets/{n}/parts/{i}/{j}" for i, p in enumerate(o["sheets"][n]["parts"]) for j in range(len(p))]
    return got.get(f"{ptrs[row]}/{col}") or got.get(ptrs[row])


def test_every_filled_cell_says_which_inputs_it_came_from():
    o = _call()["output"]
    got = _origins(o)
    for n, s in enumerate(o["sheets"]):
        for i, p in enumerate(s.get("parts", [])):
            for j, r in enumerate(p):
                at = f"/sheets/{n}/parts/{i}/{j}"
                assert at in got or all(f"{at}/{k}" in got for k in r)
    assert all(x["from"] and x["from"] == sorted(set(x["from"]), key=x["from"].index) for x in o["origins"])


def test_origin_goes_back_to_the_inputs_not_to_other_cells():
    o = _call()["output"]
    assert _of(o, "推算", 0, "值") == ["/sources/0/block/0"]                                     # 直接引的读数
    assert _of(o, "推算", 2, "值") == ["/plan/constants/0", "/sources/0/block/0", "/sources/0/block/1", "/sources/0/block/2"]    # 算出来的，连同走哪一步时看过的
    assert _of(o, "推算", 0, "项名") == ["/plan/tables/1/columns/0"]                              # 写死的字


@pytest.mark.parametrize("cut", [1, 2, 4])
def test_origin_points_into_the_right_block_when_a_source_comes_in_pieces(cut):
    src = [y for x in EXAMPLE["sources"] for y in ([{**x, "block": x["block"][:cut]}, {**x, "block": x["block"][cut:]}] if x["name"] == "读数" else [x])]
    o = _call(sources=src)["output"]
    ids = lambda ptrs, s: [s[int(p.split("/")[2])]["block"][int(p.split("/")[4])] for p in ptrs if p.startswith("/sources")]      # noqa: E731
    assert ids(_of(o, "推算", 2, "值"), src) == ids(_of(_call()["output"], "推算", 2, "值"), EXAMPLE["sources"])


def test_changing_an_input_only_moves_cells_that_name_it():
    """改一处入参，看哪几格变了：变了的格，origins 里都写着这一处。"""
    base = _call()["output"]
    moved = 0
    for si, s in enumerate(EXAMPLE["sources"]):
        for i, y in enumerate(s["block"]):
            for k, v in y.items():
                if k in ("$id", "name") or not isinstance(v, (int, float, str)):
                    continue
                p = copy.deepcopy(EXAMPLE["sources"])
                p[si]["block"][i][k] = v + "改" if isinstance(v, str) else v + 1
                r = _call(sources=p)
                if not r["ok"] or [x.get("rows") for x in r["output"]["sheets"]] != [x.get("rows") for x in base["sheets"]]:
                    continue
                for a, b, name in zip(base["sheets"], r["output"]["sheets"], [x["name"] for x in base["sheets"]]):
                    rows = lambda x: [q for w in x.get("parts", []) for q in w]      # noqa: E731
                    for j, (u, w) in enumerate(zip(rows(a), rows(b))):
                        for c in u:
                            if u[c] != w.get(c):
                                moved += 1
                                assert {f"/sources/{si}/block/{i}", f"/sources/{si}/block/{i}/{k}"} & set(_of(base, name, j, c)), (name, j, c)      # 2.11.12：整条，或者正好是改的这一栏
    assert moved > 5


def test_lines_under_a_sheet_that_did_not_come_out_are_listed():
    o = _call(given=[EXAMPLE["given"][0], {**EXAMPLE["given"][1], "value": None}])["output"]
    got = {x["item"]: x["why"] for x in o["not_applied"]}
    t = next(t for t in EXAMPLE["plan"]["tables"] if "each" in t)
    assert got[t["id"]] == "none"
    want = {f"{t['id']}/{c['title']}" for c in t["columns"] if c.get("from")} | {f"{t['id']}/{e['take']}" for e in t["rows"] if "take" in e}
    assert want and want <= set(got) and {got[x] for x in want} == {"none"}
    assert not want & {w["item"] for w in o["witness"]}


def test_columns_of_a_sheet_without_rows_are_listed_only_if_no_sibling_has_rows():
    one = lambda boxes: _call(given=[EXAMPLE["given"][0], {**EXAMPLE["given"][1], "value": boxes}])["output"]      # noqa: E731
    t = next(t for t in EXAMPLE["plan"]["tables"] if "each" in t)
    col = next(f"{t['id']}/{c['title']}" for c in t["columns"] if c.get("from"))
    names = lambda o: {x["item"] for x in o["not_applied"]}      # noqa: E731
    assert col in names(one([{"箱": "甲", "装": ["没有这一件"]}]))
    assert col not in names(one([{"箱": "甲", "装": ["桌腿"]}, {"箱": "乙", "装": ["没有这一件"]}]))


def test_caption_name_and_rows_are_declared():
    unit = next(u for u in json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))["units"] if u["tool_id"] == "table.fill")
    p = unit["signature"]["output_schema"]["properties"]["sheets"]["items"]["properties"]
    assert p["name"]["x-mengos-ref"] is p["caption"]["x-mengos-ref"] is True
    assert p["parts"]["x-mengos-derived-rows"] == {"list": "/origins", "at": "at", "from": "from", "absent": "absent", "assumed": "assumed"}


# ---------------------------------------------------------------- 一句话里有填不出来的地方（2.11.0）
def gone_plan(change):
    p = copy.deepcopy(PLAN)
    change(p)
    return p


def unread(m):
    reading("桌高", value=None, where="图上没标")(m)


def test_a_remark_that_cannot_be_filled_is_left_out():
    """备注里引了一格，那一格空着：这一句不写，表照出；读得出来时照写。"""
    def plan(p):
        R(p, "calc", "桌腿长")["notes"] = ["按桌高 {[桌高]} 算"]
        T(p, "calc")["columns"].append({"title": "备注", "collect": "notes"})
    row = lambda o: next(r for r in o.rows("calc") if "桌腿长" in r.values())       # noqa: E731
    assert "按桌高" in row(Out(plan))["备注"]
    assert "unsaid" not in Out(plan).receipt
    gone = Out(plan, unread)
    assert "按桌高" not in row(gone).get("备注", "")
    assert gone.receipt["unsaid"] == [{"row": "推算/桌腿长", "clause": R(gone_plan(plan), "calc", "桌腿长")["from"], "lacks": "[桌高]"}]


def test_a_remark_left_out_does_not_witness_its_clause():
    """整张表的备注另出一条的：没写出来，那一条就没有见证，也不算不适用。"""
    def plan(p):
        T(p, "calc")["notes"] = [{"say": "按桌高 {[桌高]} 算", "from": ["B99"]}]
        T(p, "calc")["columns"].append({"title": "备注", "collect": "notes"})
    said = lambda o: [k for k in ("witness", "not_applied") for x in o.receipt[k] if "B99" in x["clause"]]       # noqa: E731
    assert said(Out(plan)) == ["witness"]
    gone = Out(plan, unread)
    assert said(gone) == [] and {x["row"].split("/")[0] for x in gone.receipt["unsaid"]} == {T(PLAN, "calc")["name"]}
    assert all(x["clause"] == ["B99"] and x["lacks"] == "[桌高]" for x in gone.receipt["unsaid"])


def test_a_question_that_cannot_be_filled_is_a_clear_refusal():
    """问题里引了空着的一格：悄悄少问一句不行，整本不出，说清缺哪一处、怎么改。"""
    def plan(p):
        next(c for c in T(p, "calc")["columns"] if c.get("fill") == "@value")["if_blank"] = {"say": "桌高 {[桌高]} 对不对", "source": "B4"}
    with pytest.raises(BadInput, match=r"有一句话填不出来：没有“\[桌高\]”"):
        Out(plan, unread)


# ---------------------------------------------------------------- 先找过、没读到，换另一条路算的（origins 的 absent）
def two_ways(*steps, rows=()):
    """桌腿长换成给的几步；另加几条读数：整腿长没读到，上半截、下半截读到了。"""
    def plan(p):
        for n in ("整腿长", "上半截", "下半截"):
            T(p, "calc")["rows"].insert(0, {"name": n, "value": [{"read": n}], "from": ["B2"]})
        T(p, "calc")["rows"][:0] = list(rows)
        R(p, "calc", "桌腿长").update(value=list(steps))
        R(p, "calc", "桌腿长").pop("agree")
        T(p, "calc")["columns"].append({"title": "备注", "collect": "notes"})
    def more(m):
        for i, (n, v) in enumerate((("整腿长", None), ("上半截", 300), ("下半截", 425))):
            m["sources"]["读数"].append({"$id": f"t{i}", "name": n, "how": n, "state": "read" if v else "empty", "where": "图上没标", "value": v})
    return plan, more


def leg(plan, more, word=None):
    def with_word(p):
        plan(p)
        p["words"].update({"detour": word} if word else {})
    o = Out(with_word, more)
    n = next(i for i, s in enumerate(o.receipt["sheets"]) if s["id"] == "calc")
    at, r = next((f"/sheets/{n}/parts/0/{i}", r) for i, r in enumerate(o.rows("calc")) if r["项名"] == "桌腿长")
    e = next(e for e in o.receipt["origins"] if at in e["at"] or at + "/值" in e["at"])
    name = lambda ptr: o.material["sources"]["读数"][int(ptr.rsplit("/", 1)[1])]["name"] if "/block/" in ptr else ptr        # noqa: E731
    return {name(x) for x in e["from"]}, {name(x) for x in e.get("absent", [])}, r


WHOLE = {"read": "整腿长"}
HALVES = {"expr": "[上半截] + [下半截]"}


@pytest.mark.parametrize("first", [WHOLE, {"expr": "[整腿长]", "if": {"[整腿长]": "有"}}, {"read": "整腿长", "if": {"读数.整腿长": "有"}}])
def test_another_way_puts_the_unread_one_aside(first):
    used, gone, r = leg(*two_ways(first, HALVES), word="先找过{名}，没读到")
    assert (used, gone) == ({"上半截", "下半截"}, {"整腿长"})
    assert r["备注"] == "先找过整腿长，没读到"
    assert "备注" not in leg(*two_ways(first, HALVES))[2]


@pytest.mark.parametrize("steps,rows", [
    ([WHOLE, {"expr": "[桌高] - [定.桌面厚]"}], ()),                                                                       # 定值顶替
    ([WHOLE, {"expr": "[上半截] + 0"}], ()),                                                                               # 0 顶替
    ([{"if": {"[整腿长]": "有"}, "expr": "[上半截] + [整腿长]"}, {"expr": "[上半截]"}], ()),                                    # 少加一项
    ([{"if": {"读数.整腿长": "空"}, "expr": "[上半截]"}, {"expr": "[上半截] + [整腿长]"}], ()),                                  # 同上，先写空着的
    ([{"if": {"读数.整腿长": "空"}, "expr": "[上半截] + [下半截]"}, {"expr": "[桌高]"}], ()),                                    # 没有就当没有
    ([WHOLE, {"expr": "[上半截] + [补]"}], ({"name": "补", "value": [{"expr": "0"}], "from": ["B2"]},)),                       # 0 写在别的格里
    ([WHOLE, {"expr": "[上半截] + [补]"}], ({"name": "补", "value": [{"expr": "[定.桌面厚]"}], "from": ["B2"]},)),
    ([{"if": {"读数.整腿长": "有"}, "expr": "[上半截] + [整腿长]"}, {"expr": "[别名]"}], ({"name": "别名", "value": [{"read": "上半截"}], "from": ["B2"]},)),        # 少加一项，换个名字引
    ([{"if": {"读数.整腿长": "有"}, "expr": "[别名] + [整腿长]"}, {"expr": "[上半截]"}], ({"name": "别名", "value": [{"read": "上半截"}], "from": ["B2"]},)),
    ([{"if": {"读数.整腿长": "空"}, "expr": "[上半截]"}, {"expr": "[别名] + [整腿长]"}], ({"name": "别名", "value": [{"read": "上半截"}], "from": ["B2"]},)),
])
def test_a_stand_in_value_keeps_the_unread_one(steps, rows):
    used, gone, r = leg(*two_ways(*steps, rows=rows), word="先找过{名}，没读到")
    assert "整腿长" in used and gone == set() and "先找过" not in r.get("备注", "")


@pytest.mark.parametrize("fill,where", [("1", "/columns/"), ("@几个", "/rows/")])
def test_a_bare_number_comes_from_the_plan(fill, where):
    """算式里只有一个写死的数：来处是清单里写它的那一处（写在列上，或者写在这一行的字段里），不能一处都不列。"""
    def f(p):
        T(p, "list")["columns"].insert(-2, {"title": "应有", "type": "number", "fill": [{"expr": fill}], "from": ["B2"]})
        for r in T(p, "list")["rows"] if fill[0] == "@" else ():
            for x in r.get("rows", [r]):
                x["几个"] = "1"
    o = Out(f)
    got = _origins(o.receipt)
    n = next(i for i, s in enumerate(o.receipt["sheets"]) if s["id"] == "list")
    for j, r in enumerate(o.rows("list")):
        src = got[f"/sheets/{n}/parts/0/{j}/应有"]
        plain = fill[0] != "@" or r["名称"] == "脚垫"                       # 别的行是件表一条一条来的，行上的字段算那一条记录的
        assert r["应有"] == 1
        if plain:
            assert len(src) == 1 and where in src[0]
        else:                                                                 # 2.11.12：记到栏——行名取的那一栏，和这种组挑它看的那一栏，都是同一条记录的
            assert set(src) == {f"/sources/2/block/{j}/name", f"/sources/2/block/{j}/state"}


def test_two_readings_of_one_name():
    """同名两行，一行没读到、一行读到了：没读到的那行另列。"""
    def more(m):
        m["sources"]["读数"].append({"$id": "x", "name": "桌高", "how": "桌高.b", "state": "empty", "where": "俯视图上没标", "value": None})
    o = Out(None, more)
    last = f"/sources/0/block/{len(o.material['sources']['读数']) - 1}"
    assert any(last in e.get("absent", []) for e in o.receipt["origins"]) and not any(last in e["from"] and "/值" in str(e["at"]) for e in o.receipt["origins"])


# ---------------------------------------------------------------- 要加的行事先不知道有多少：一格公式最多 500 个字符
def holes(n, blank=None):
    """图上读出 n 个孔距，第 i 个是 i；blank 那一个没读到。"""
    def more(m):
        m["sources"]["读数"] = [r for r in m["sources"]["读数"] if not r["name"].startswith("孔距#")] + [
            {"$id": f"h{i}", "name": f"孔距#{i} 值", "how": "孔距.a", "state": "empty" if i == blank else "read", "where": "俯视图 1 处", "value": None if i == blank else i} for i in range(1, n + 1)]
    return more


def with_long(p):
    p["words"]["long"] = "加的项太多，这一格写的是算好的数"
    T(p, "calc")["columns"].append({"title": "备注", "collect": "notes"})


@pytest.mark.parametrize("n", [3, 40, 60, 300])
def test_a_sum_of_many_rows_still_fills(n):
    o = Out(with_long, holes(n))
    r, whole = next(r for r in o.rows("calc") if r["项名"] == "孔距合计"), n * (n + 1) // 2
    assert next(r for r in o.built("calc") if r["项名"] == "孔距合计")["值"] == whole
    kept = isinstance(r["值"], dict)
    assert kept == (n <= 40) and kept == ("备注" not in r)                     # 写得下的留算式；写不下的写算好的数，并说一句
    assert kept or r["值"] == whole and r["备注"] == "加的项太多，这一格写的是算好的数"
    c = o.cell["推算/孔距合计/值"]
    assert c["cells"] == [f"推算/孔距{i}/值" for i in range(1, n + 1)]            # 来处照样一格一格列着


@pytest.mark.parametrize("n", [3, 60, 300])
def test_a_long_sum_with_one_unread_term_stays_blank(n):
    o = Out(with_long, holes(n, blank=n))
    r = next(r for r in o.rows("calc") if r["项名"] == "孔距合计")
    assert next(r for r in o.built("calc") if r["项名"] == "孔距合计")["值"] is None and "没有写原因" not in r["缺数原因"]


# ---------------------------------------------------------------- 没有算式指着的，读数整表和行名栏都不要求
def bare():
    """只照料抄的清单：一张表，没有算式。"""
    return {"format": 2, "title": "件单", "readings": "数件",
            "sources": {"数件": {"as": "图上数的", "tool": "count", "at": "/rows", "name": "name", "value": "count", "why": "why", "id": "$id"},
                        "件": {"as": "认的件", "tool": "parts", "at": "/rows"}},
            "groups": {"一件": {"in": "件"}},
            "words": {"reason": "{格}空：{原因}", "no_reason": "没有写原因", "no_row": "没有这一行", "sep": "；", "and": "、"},
            "tables": [{"id": "bom", "name": "清单", "as": "", "value": "数量", "row_id": "b", "closed": True,
                        "columns": [{"title": "件名", "fill": [{"pick": "一件.name"}]},
                                    {"title": "数量", "type": "number", "fill": [{"pick": "一件.count"}, {"blank": "没有数到"}]},
                                    {"title": "缺数原因", "collect": "reasons"}],
                        "rows": [{"each": "一件", "rows": [{"name": "图上{k}", "from": ["B1"]}]}]}]}


def test_no_formula_needs_neither_readings_table_nor_name_column():
    assert check(bare()) == []
    receipt, _ = M.fill(bare(), "desk", "1", {"数件": [], "件": [{"name": "撑杆", "count": 2}, {"name": "底座"}]})
    assert [s["id"] for s in receipt["sheets"]] == ["bom"]
    rows = [r for p in receipt["sheets"][0]["parts"] for r in p]
    assert [(r["$id"], r.get("件名"), r.get("数量")) for r in rows] == [("b001", "撑杆", 2), ("b002", "底座", None)]


def test_a_formula_at_a_row_still_needs_the_name_column():
    p = bare()
    p["tables"].append({"id": "sum", "name": "合计", "row_id": "s", "closed": True,
                        "columns": [{"title": "项", "fill": [{"text": "{@name}"}]}, {"title": "值", "fill": [{"expr": "[图上1]"}]}, {"title": "缺数原因", "collect": "reasons"}],
                        "rows": [{"name": "合计", "from": ["B1"]}]})
    p["tables"][1]["columns"][1]["fill"] = [{"expr": "[备用]"}]
    p["tables"][0]["rows"].append({"name": "备用", "from": ["B1"]})
    assert len(check(p)) == 1 and check(p)[0].startswith("清单：别处要引这张表的格，前三列里要有一列照写行名")
    p["tables"][0]["columns"].insert(0, {"title": "行名", "fill": [{"text": "{@name}"}]})
    assert check(p) == []


def test_a_formula_at_a_reading_still_needs_the_readings_table():
    p = bare()
    p["tables"][0]["columns"][1]["fill"] = [{"read": "{一件.name}"}, {"blank": "没有数到"}]
    assert check(p) == ["tables：没有一张表整块放读数，算式引不到读数"]
    p = copy.deepcopy(PLAN)                                                    # 成组的读数格写进算式
    p["tables"] = [t for t in p["tables"] if not isinstance(t["rows"], dict)]
    assert "tables：没有一张表整块放读数，算式引不到读数" in check(p)


def test_a_column_formula_that_may_point_elsewhere_keeps_both():
    p = bare()
    p["tables"][0]["columns"].insert(2, {"title": "折半", "formula": "[数量] / 2"})
    assert len(check(p)) == 2
