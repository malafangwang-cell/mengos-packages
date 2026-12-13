"""工-13 引-15（2.7.7，架构组 12-10 定甲）：表的 id 中文也收。
run 76 第 6 轮：七张分部表的 id 照表名写成“01立柱”“04吊梁、天轨”，入参校验不过，整件被拒，分部表从此没再建。
各处用到表 id 的写法都要认这样的 id：格公式“表/行/列”、跨表汇总“表id.列”、@表id/行id.列、derive.from、sheet_order、核对项 sheet=。"""
import json
from pathlib import Path

import pytest

import table_tool
from model import BadInput, SHEET_ID_RE

COLS = [{"title": "产品名称"}, {"title": "数量", "type": "integer"}]
REG = json.loads((Path(__file__).resolve().parents[1] / "registration.json").read_text(encoding="utf-8"))


def book(id1="01立柱", id2="04吊梁、天轨"):
    return {"title": "分解单", "sheets": [
        {"id": id1, "name": "01立柱", "columns": COLS, "rows": [{"$id": "a", "产品名称": "下立柱", "数量": 4}]},
        {"id": id2, "name": "04吊梁、天轨", "columns": COLS, "rows": [{"$id": "b", "产品名称": "吊梁", "数量": 2}]},
        {"id": "total", "name": "总清单", "columns": COLS,
         "rows": [{"$id": "c", "产品名称": "下立柱", "数量": {"$expr": "01立柱/下立柱/数量 + 04吊梁、天轨/吊梁/数量"}}]},
    ]}


def build(tb, tmp_path):
    return table_tool.table_build({"table": tb}, workdir=str(tmp_path))


def model_of(tb):
    return table_tool._table({"table": tb}, build=True)


@pytest.mark.parametrize("sid", ["01立柱", "04吊梁、天轨", "div_01", "立柱表"])
def test_sheet_ids_accepted(sid):
    assert SHEET_ID_RE.match(sid)
    pat = next(u for u in REG["units"] if u["tool_id"] == "table.build")
    import re
    p = pat["signature"]["input_schema"]["properties"]["table"]
    assert re.search(r'"id": \{"type": "string", "pattern": "\^\[\^\\\\s/\.,\*=', json.dumps(p, ensure_ascii=False))
    assert re.match("^[^\\s/.,*=\"“”]{1,64}$", sid)


@pytest.mark.parametrize("sid", ["a b", "a/b", "a.b", "a,b", "*", "a=b", "", "x" * 65])
def test_sheet_ids_still_rejected(sid):
    with pytest.raises(BadInput):
        model_of(book(id1=sid))


def test_chinese_ids_build_and_path_refs(tmp_path):
    out = build(book(), tmp_path)
    assert out["unfilled"] == []
    t = model_of(book())
    total = next(s for s in t.sheets if s.name == "总清单")
    j = next(k for k, c in enumerate(total.columns) if c.title == "数量")
    assert int(total.rows[0][j]) == 6


@pytest.mark.parametrize("sid", ["01立柱", "04吊梁、天轨", "立柱表"])
def test_cross_sheet_total_reads_chinese_id(sid, tmp_path):
    tb = book(id1=sid, id2="hanging") if sid != "04吊梁、天轨" else book(id1="pillars", id2=sid)
    tb["sheets"].append({"id": "sum", "name": "合计", "rows": [{"名": "x"}],
                         "columns": [{"title": "名"}, {"title": "合计", "type": "number", "formula": f"total({sid}.数量)"}]})
    assert build(tb, tmp_path)["unfilled"] == []
    t = model_of(tb)
    s = next(x for x in t.sheets if x.id == "sum")
    assert int(s.rows[0][1]) == (4 if sid != "04吊梁、天轨" else 2)


def test_at_ref_with_dunhao_id(tmp_path):
    tb = book()
    tb["sheets"][2]["rows"][0]["数量"] = {"$expr": "@04吊梁、天轨/b.数量 * 3"}
    assert build(tb, tmp_path)["unfilled"] == []
    t = model_of(tb)
    assert int(t.sheets[2].rows[0][1]) == 6


def test_derive_and_sheet_order_take_chinese_ids(tmp_path):
    tb = book()
    tb["sheets"].append({"id": "派生", "name": "派生", "columns": COLS,
                         "derive": {"from": ["01立柱", "04吊梁、天轨"], "by": ["产品名称"], "agg": {"数量": "sum"}}})
    tb["sheet_order"] = ["total", "01立柱"]
    assert build(tb, tmp_path)["unfilled"] == []
    assert [s.name for s in model_of(tb).sheets][:2] == ["总清单", "01立柱"]


def test_check_sheet_param_takes_chinese_id():
    out = table_tool.table_check({"table": book(), "expect": "rows sheet=04吊梁、天轨 min=1\nrows sheet=01立柱 min=1"})
    assert out["verdict"] == "pass"


def test_numbers_still_numbers():
    import formula as F
    assert F.tokenize("数量*1.5") == [("id", "数量"), ("op", "*"), ("num", "1.5")]
    assert F.tokenize("1.5+2")[0] == ("num", "1.5")
