"""2.6.2（mengosv2 工程设计-结果分级与按需适用 2026-11-30 步 5；17 TL-21a 条目契约加可选 na）：
被核的对象没有数据行 ⟹ table.check 回执里这条标 na: true（“这次不适用”）；verdict 照常给、总判定不变，
所以老引擎读到新回执行为不变。核表头、列序、可空列、行数的写法不标；表不存在仍是不过。数据全部虚构。"""
import copy
import json
from pathlib import Path

import jsonschema

import checker
import table_tool

ROOT = Path(__file__).resolve().parent.parent
REG = __import__("diag").strip_272(json.loads((ROOT / "registration.json").read_text(encoding="utf-8")))   # 2.7.2：去掉 readonly 再比早先的钉值
UNITS = {u["tool_id"]: u for u in REG["units"]}
COLS = [{"key": "name", "title": "名称"}, {"key": "qty", "title": "数量", "type": "number"}, {"key": "kind", "title": "类别"}]


def book(**rows):
    """各表的行；表名：总表、分表、事实。"""
    return {"title": "虚构分解单", "sheets": [{"id": sid, "name": name, "columns": COLS, "rows": rows.get(sid, [])}
                                          for sid, name in (("zong", "总表"), ("fen", "分表"), ("shi", "事实"))]}


def check(table, lines):
    out = table_tool.table_check({"table": table, "expect": "\n".join(lines)})
    jsonschema.validate(out, UNITS["table.check"]["signature"]["output_schema"])
    return out


def by_line(out):
    return {c["line"]: c for c in out["checks"] if c["line"] > 0}


R1 = [["螺栓", 4, "自制"]]


def test_pos1_content_kinds_on_empty_sheet_are_na_and_verdict_unchanged():
    lines = ["nonempty 名称 数量 sheet=总表", "unique 名称 sheet=总表", "range 数量 min=1 sheet=总表", "sorted 数量 sheet=总表", "total 数量 sum=0 sheet=总表"]
    out = check(book(shi=R1), lines)
    cs = by_line(out)
    assert all(cs[i]["na"] is True for i in range(1, 6))
    # verdict 与 2.6.1 相同 (na 之外逐字节一样)
    assert [cs[i]["verdict"] for i in range(1, 6)] == ["pass", "pass", "unknown", "pass", "unknown"]


def test_pos2_pos3_cross_target_empty_or_all_sources_empty():
    m = "match 数量 sheet=总表 key=名称 against=分表"
    assert by_line(check(book(fen=R1), [m]))[1]["na"] is True            # 目标表空
    assert by_line(check(book(zong=R1), [m]))[1]["na"] is True           # 目标表有行, 来源表全空
    s = "sum_equal 数量 sheet=总表 from=分表,事实 by=名称"
    assert by_line(check(book(zong=R1), [s]))[1]["na"] is True


def test_pos4_whole_book_all_empty():
    assert by_line(check(book(), ["range 数量 min=1 sheet=*"]))[1]["na"] is True


def test_pos5_builtin_on_empty_sheet():
    out = check(book(shi=R1), [])
    built = [c for c in out["checks"] if c["line"] == 0 and not c["src"].endswith("：有数据行")]   # 工-09：没有行的表另报“有数据行”（fail，不是 na）
    for c in built:
        empty = c["src"].startswith("(内置) 总表") or c["src"].startswith("(内置) 分表")
        assert c.get("na") is (True if empty else None), c["src"]


def test_neg1_header_order_optional_rows_not_na():
    lines = ["columns 名称 数量 sheet=总表", "order 名称 数量 sheet=总表", "optional 类别 sheet=总表", "rows min=1 sheet=总表"]
    cs = by_line(check(book(), lines))
    assert all("na" not in c for c in cs.values())
    assert cs[4]["verdict"] == "fail"                                      # 行数那条照常判不过


def test_neg2_sheet_with_one_row_not_na():
    cs = by_line(check(book(zong=R1), ["nonempty 名称 sheet=总表", "unique 名称 sheet=总表"]))
    assert all("na" not in c for c in cs.values())


def test_neg3_cross_one_source_empty_one_with_rows():
    cs = by_line(check(book(zong=R1, fen=R1), ["sum_equal 数量 sheet=总表 from=分表,事实 by=名称"]))
    assert "na" not in cs[1]


def test_neg4_whole_book_one_sheet_has_rows():
    cs = by_line(check(book(shi=R1), ["range 数量 min=1 sheet=*"]))
    assert "na" not in cs[1]


def test_neg5_missing_sheet_still_fails_not_na():
    cs = by_line(check(book(), ["nonempty 名称 sheet=没有这张表"]))
    assert cs[1]["verdict"] == "fail" and "na" not in cs[1]


def test_compat_same_input_same_receipt_except_na():
    table = book(shi=R1)
    lines = ["nonempty 名称 数量 sheet=总表", "unique 名称 sheet=*", "match 数量 sheet=总表 key=名称 against=分表", "columns 名称 sheet=事实"]
    out = check(table, lines)
    stripped = copy.deepcopy(out)
    for c in stripped["checks"]:
        c.pop("na", None)
    # 去掉 na 后与“不标 na 的核对”逐字节相同: 关掉标记重跑一次对照
    orig = checker._not_applicable
    try:
        checker._not_applicable = lambda *a, **k: False
        before = table_tool.table_check({"table": table, "expect": "\n".join(lines)})
    finally:
        checker._not_applicable = orig
    for c in before["checks"]:
        c.pop("na", None)
    # 2.6.5 S1：summary 末尾计“这次不适用”的条数，关掉标记时没有这一段；其余逐字节相同
    import re
    sa, sb = stripped.pop("summary"), before.pop("summary")
    na_tail = lambda x: re.sub(r"；\d+ 条这次不适用$", "", x)
    assert na_tail(sa) == na_tail(sb)
    assert json.dumps(stripped, ensure_ascii=False, sort_keys=True) == json.dumps(before, ensure_ascii=False, sort_keys=True)
    assert out["verdict"] == before["verdict"] and out["failed"] == before["failed"]   # 总判定与给模型的未过项清单不变


def _undo_265(s):
    """把 2.6.5 卡上的改字还原成 2.6.4 的原句（K1–K5），去掉接进入参说明的 S2–S5（tests/diag.py）。"""
    import diag
    j = lambda t: json.dumps(t, ensure_ascii=False)[1:-1]
    s = s.replace('"result", "filled", "numbered", "oneof", "row", "sheet_order", "cell"', '"result", "cell"')   # 2.11.0：能力声明的 kinds 多五个
    s = s.replace('"表名或 id", "id 的开头加 *", "*"', '"表名或 id", "*"')          # 2.11.0：sheet= 可以管一组表
    s = s.replace('"sheets", "result", "cell"', '"sheets", "cell"')   # 2.8.0（工-13）：能力声明的 kinds 多一个 result
    s = s.replace('"optional", "sheets", "cell"', '"optional", "cell"')   # 2.7.6（工-13 引-8）：能力声明的 kinds 多一个 sheets
    for new, old in diag.card_2110_edits() + diag.card_280_edits() + diag.card_w15_edits() + diag.card_w13_edits() + diag.card_w09_edits() + diag.card_272_edits() + diag.card_269_edits() + diag.card_267_edits() + diag.card_265_edits():   # 2.6.9 引用句定稿、2.6.7 卡上可用函数合成一处，先还原
        s = s.replace(j(new), j(old))
    return s


def test_tool_card_text_unchanged_only_output_schema_gains_na():
    """给模型看的工具卡 (入参签名、说明、能力、示例、核验接入声明) 与 2.6.1 逐字节相同 (哈希钉 2.6.1 的值);
    输出 schema 的核验条目只多一个可选的 na"""
    import hashlib
    pinned = {"table.build": "2184ea2cfd6a164d", "table.check": "b4a7e62530aea19e", "table.export": "f0eb78b60f2e28dc"}
    assert {u["tool_id"] for u in REG["units"]} - set(pinned) == {"table.fill"}      # 2.10.0 新加的一件，2.6.1 没有
    for u in REG["units"]:
        if u["tool_id"] not in pinned:
            continue
        sig = {k: v for k, v in u["signature"].items() if k != "output_schema"}
        if u["tool_id"] == "table.check":          # 2.6.5（17 TL-21a report.na）：核验接入声明只多 report.na = "/na"
            u = copy.deepcopy(u)
            assert u["verify"]["report"].pop("na") == "/na"
        d = {"sig": sig, "desc": u.get("description"), "card": {k: v for k, v in u.items() if k not in ("signature", "version")}}
        d = __import__("diag").strip_2118(d)       # 2.11.8 的 notice、2.11.9 的 banner 先去掉
        d = __import__("diag").strip_277(d)        # 2.7.7（工-13 引-15）：表 id 的 pattern 与那一句先换回 2.7.6
        s = json.dumps(d, ensure_ascii=False, sort_keys=True)
        s = _undo_265(s)                           # 2.6.5（§3.1 K1–K5、§3.2 S 句进入参说明）：去掉这几处改字后与 2.6.1 逐字节相同
        if u["tool_id"] == "table.build":          # 2.6.3 修法 E：build 卡只多分工一句，去掉它与 2.6.1 逐字节相同
            from test_263_card_division import DIVISION_263     # _undo_265 已先还原 2.6.7，分工句回到 2.6.3 原句
            div = json.dumps(DIVISION_263, ensure_ascii=False)[1:-1]
            assert s.count(div) == 1
            s = s.replace(div, "")
        assert hashlib.sha256(s.encode()).hexdigest()[:16] == pinned[u["tool_id"]], u["tool_id"]
    items = UNITS["table.check"]["signature"]["output_schema"]["properties"]["checks"]["items"]["properties"]
    # 2.9.0：na 的量出继承自回执根上的声明，本节点不写；2.9.1（17 TL-30h）：显式写量出与担保范围
    assert items["na"] == {"type": "boolean", "x-mengos-provenance": "measured", "x-mengos-warrants": ["value"]}
