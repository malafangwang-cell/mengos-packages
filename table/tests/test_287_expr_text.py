"""2.8.7（工-13 工具-待-08，架构组 12-12 05:32）：文字格里写成一串字的格公式只提示、不拦，回执 hints 说出是哪几格。
用例照合流实验 0.12.34 运行1、0.12.36 运行3 的写法：规格格写成字符串 "{\"$expr\": \"排布事实/下立柱高/值\"}"。"""
import tempfile

from table_tool import table_build

FACT = {"id": "facts", "name": "排布事实", "columns": [{"title": "项名"}, {"title": "值", "type": "number"}],
        "rows": [{"$id": "h", "项名": "下立柱高", "值": 6000}]}


def build(rows):
    sheet = {"id": "total", "name": "总清单", "columns": [{"title": "产品名称"}, {"title": "规格", "type": "text"}], "rows": rows}
    with tempfile.TemporaryDirectory() as d:
        return table_build({"table": {"title": "t", "sheets": [FACT, sheet]}, "formats": ["csv"]}, d)


def test_quoted_expr_is_hinted_not_blocked():
    q = '{"$expr": "排布事实/h/值"}'
    out = build([{"产品名称": f"件{i}", "规格": q} for i in range(7)] + [{"产品名称": "好", "规格": {"$expr": "排布事实/h/值"}}])
    assert out["unfilled"] == []
    assert out["hints"] == ["总清单/件0/规格、总清单/件1/规格、总清单/件2/规格、总清单/件3/规格、总清单/件4/规格 等 7 格 里是一串字"
                            "“{\"$expr\": \"排布事实/h/值\"}”，按文字收了，不会按 $expr 处理；要它起作用，格里写对象 {\"$expr\": 式}，外面不加引号"]


def test_no_hints_key_when_nothing_found():
    out = build([{"产品名称": "a", "规格": "Z100*95*2.5"}, {"产品名称": "b", "规格": "说明 {\"$expr\" 在中间"}])
    assert "hints" not in out


def test_288_other_object_keys():
    """2.8.8：$ref、$calc、$blank 加了引号也提示，句里写原文的那个键；同一列几种键各一句，次序 $expr、$ref、$calc、$blank。"""
    out = build([{"产品名称": "a", "规格": '{"$calc": "2*3"}'}, {"产品名称": "b", "规格": ' { "$ref": "abc#/x" }'},
                 {"产品名称": "c", "规格": '{"$blank": "T2.3"}'}])
    assert out["hints"] == [
        "总清单/b/规格 里是一串字“{ \"$ref\": \"abc#/x\" }”，按文字收了，不会按 $ref 处理；要它起作用，格里写对象 {\"$ref\": 引用}，外面不加引号",
        "总清单/a/规格 里是一串字“{\"$calc\": \"2*3\"}”，按文字收了，不会按 $calc 处理；要它起作用，格里写对象 {\"$calc\": 算式}，外面不加引号",
        "总清单/c/规格 里是一串字“{\"$blank\": \"T2.3\"}”，按文字收了，不会按 $blank 处理；要它起作用，格里写对象 {\"$blank\": 条文号}，外面不加引号"]
