"""2.8.3（工-13，架构组 12-10 15:44）：“没有收”的未填项说出没满足的那一条要求。用例取自端到端第二组 run 149、150、151 与底子 146 的写错法。"""
import tempfile

from table_tool import table_build

COLS = [{"title": t} for t in ["量名", "读法", "状态", "缺数原因", "值"]]
RD = [{"how": "总长.a", "name": "总长", "state": "read", "value": 91080, "where": ""},
      {"how": "列距.a", "name": "列距", "state": "todo", "value": None, "where": "图纸上没有主视图"},
      {"how": "列数.a", "name": "列数", "state": "read", "value": 33, "where": ""}]


def _unfilled(table):
    with tempfile.TemporaryDirectory() as d:
        out = table_build({"table": table, "formats": ["csv"]}, d)
    return out["unfilled"]


def test_150_row_fields_not_columns():
    u = _unfilled({"title": "t", "sheets": [{"id": "readings", "name": "读数表", "columns": COLS, "rows": RD}]})
    assert u == ["表 读数表 第 1–3 行的 how、name、state、value、where 没有收：这张表没有这几列；"
                 "这张表的列是 量名、读法、状态、缺数原因、值，行里按列的 key 或标题写"]


def test_row_fields_with_keys_and_partial():
    cols = [{"key": "name", "title": "量名"}, {"key": "value", "title": "值"}]
    rows = [{"name": "a", "value": 1, "how": "a.a"}, {"name": "b", "value": 2, "how": "b.a"}, {"name": "c", "value": 3},
            {"name": "d", "value": 4, "how": "d.a", "where": ""}]
    u = _unfilled({"title": "t", "sheets": [{"id": "readings", "name": "读数表", "columns": cols, "rows": rows}]})
    assert u == ["表 读数表 第 1–2 行的 how 没有收：这张表没有这几列；这张表的列是 name（量名）、value（值），行里按列的 key 或标题写",
                 "表 读数表 第 4 行的 how、where 没有收：这张表没有这几列；这张表的列是 name（量名）、value（值），行里按列的 key 或标题写"]


def test_151_top_level_keys():
    u = _unfilled({"title": "t", "columns": COLS, "rows": RD, "sheets": [{"name": "排布事实", "columns": [{"title": "名"}], "rows": [["a"]]}]})
    assert u == ["表的最上一层的 columns、rows 没有收：有 sheets 时，这些写在 sheets 里的那一张表中"]


def test_146_block_in_one_cell():
    fact = {"id": "facts", "name": "排布事实", "columns": [{"key": "name", "title": "名"}, {"key": "v", "title": "值", "required": True}],
            "rows": [{"name": "总长", "v": 91080}, {"name": "列距", "v": RD}]}
    u = _unfilled({"title": "t", "sheets": [fact]})
    assert u[0] == "排布事实/列距/值 没有收：一格只放一个值，这里放的是一整块（3 项）；整块（例如回执的 rows）放在一张表的 rows 上"


def test_149_no_rows_listed_before_cells():
    fact = {"name": "排布事实", "columns": [{"key": "n", "title": "名"}, {"key": "v", "title": "值", "required": True}],
            "rows": [{"n": f"x{i}"} for i in range(120)]}
    u = _unfilled({"title": "t", "sheets": [fact, {"id": "readings", "name": "读数表", "columns": COLS}]})
    assert u[0] == "表 readings 没有数据行"   # 排在最前，不被截掉
    assert u[-1].startswith("还有 ")
