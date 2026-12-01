"""2.6.1（mengosv2 读图器 2.0 第 2 轮 T6）：列的 key 写了不合规的字符（如中文）时不拒整张表——这个 key 不作 key（工具另编 c<序号>），
留作别名：对象行、公式里写它照样找得到这一列；回执 warnings 记一条；表模型写出 alias，重读时照样认。数据全部虚构。"""
import json
from pathlib import Path

import jsonschema

import table_tool
import diag  # 2.6.5：诊断与解释到产出文件里取（tests/diag.py）

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
COLS = [{"key": "名目", "title": "名目"}, {"key": "数值", "title": "数值", "type": "number"}, {"key": "备注", "title": "备注"}]


def build(table, workdir):
    return table_tool.run({"tool": "table.build", "payload": {"table": table}, "workdir": str(workdir)})


def model(workdir, name="虚构表"):
    return json.loads((Path(workdir) / f"{name}.table.json").read_text(encoding="utf-8"))["sheets"][0]


def test_bad_keys_dropped_not_whole_table_rejected(tmp_path):
    r = build({"title": "虚构表", "columns": COLS, "rows": [["甲", 12.5, "虚构"], ["乙", 7, None]]}, tmp_path)
    assert r["ok"], r
    out = r["output"]
    jsonschema.validate(out, UNITS["table.build"]["signature"]["output_schema"])
    sh = model(tmp_path)
    assert [(c["key"], c["title"]) for c in sh["columns"]] == [("c1", "名目"), ("c2", "数值"), ("c3", "备注")]
    assert sh["rows"][0] == ["甲", "12.5", "虚构"] and out["unfilled"] == []
    dropped = [w for w in diag.warnings(out, tmp_path) if w["code"] == "key_dropped"]
    assert [w["where"] for w in dropped] == ["table.columns[0].key", "table.columns[1].key", "table.columns[2].key"]
    assert dropped[1]["message"] == "列“数值”的 key“数值”不合规（key 由字母、数字、下划线组成，字母或下划线开头，最多 32 个字符），工具另编了 key；写“数值”的地方照样认这一列"
    assert [c.get("alias") for c in sh["columns"]] == ["名目", "数值", "备注"]


def test_object_rows_and_formula_by_title_still_work(tmp_path):
    cols = COLS[:2] + [{"key": "两倍", "title": "两倍", "type": "number", "formula": "数值 * 2"}]
    r = build({"title": "虚构表", "columns": cols, "rows": [{"名目": "甲", "数值": 3}, {"名目": "乙", "数值": 4}]}, tmp_path)
    assert r["ok"], r
    assert [row[2] for row in model(tmp_path)["rows"]] == ["6", "8"] and r["output"]["stats"]["formula_columns"] == 1


def test_dropped_key_kept_as_alias_for_formulas_and_object_rows(tmp_path):
    """被丢掉的 key 与标题不同：公式、对象行里写这个 key 照样找得到这一列（不再整列留空）。"""
    cols = [{"key": "名甲", "title": "名目"}, {"key": "量甲", "title": "数量", "type": "number"},
            {"key": "amt", "title": "合价", "type": "number", "formula": "量甲 * 2"}]
    r = build({"title": "虚构表", "columns": cols, "rows": [{"名甲": "甲", "量甲": 2}, {"名目": "乙", "数量": 5}]}, tmp_path)
    assert r["ok"], r
    sh = model(tmp_path)
    assert sh["rows"] == [["甲", "2", "4"], ["乙", "5", "10"]] and r["output"]["stats"]["formula_columns"] == 1
    assert [c.get("alias") for c in sh["columns"]] == ["名甲", "量甲", None]
    assert not any("没有收" in u for u in r["output"]["unfilled"])
    # 别名不压过别的列的 key：key 先认，别名其次，标题最后
    cols2 = [{"key": "qty", "title": "量甲"}, {"key": "量甲", "title": "数量", "type": "number"}]
    (tmp_path / "b").mkdir()
    r2 = build({"title": "虚构表", "columns": cols2, "rows": [{"qty": "x", "量甲": 7}]}, tmp_path / "b")
    assert r2["ok"], r2
    assert model(tmp_path / "b")["rows"] == [["x", "7"]]


def test_model_with_alias_rereads(tmp_path):
    """表模型里写着 alias：table.export 拿表模型（object）重读，公式里的别名照样认，算出的值不变。"""
    cols = [{"key": "量甲", "title": "数量", "type": "number"}, {"key": "amt", "title": "合价", "type": "number", "formula": "量甲 * 3"}]
    r = build({"title": "虚构表", "columns": cols, "rows": [[2, None]]}, tmp_path)
    assert r["ok"], r
    obj = json.loads((tmp_path / "虚构表.table.json").read_text(encoding="utf-8"))
    out = tmp_path / "e"
    out.mkdir()
    e = table_tool.run({"tool": "table.export", "payload": {"object": obj, "formats": ["csv"]}, "workdir": str(out)})
    assert e["ok"], e
    csv = next(out.glob("*.csv")).read_bytes().decode("utf-8-sig")
    assert "2,6" in csv.replace(" ", "")
    # 入参（不是表模型）里写 alias 照旧不认
    bad = build({"title": "虚构表", "columns": [{"title": "数量", "alias": "x"}], "rows": [[1]]}, tmp_path / "e")
    assert bad["ok"] is False and bad["error"]["code"] == "BAD_INPUT"


def test_compliant_keys_unchanged(tmp_path):
    r = build({"title": "虚构表", "columns": [{"key": "name", "title": "名目"}, {"key": "v_1", "title": "数值", "type": "number"}],
               "rows": [["甲", 1]]}, tmp_path)
    assert r["ok"], r
    assert [c["key"] for c in model(tmp_path)["columns"]] == ["name", "v_1"]
    assert not any(w["code"] == "key_dropped" for w in diag.warnings(r["output"], tmp_path))


def test_schema_accepts_non_compliant_key_strings_only():
    """签名里列的 key 只要求是非空字符串（不合规由执行体丢掉，不由引擎整件拒收）；说明文字照旧写“字母、数字、下划线”。"""
    table = {"title": "虚构表", "columns": COLS, "rows": [["甲", 1, ""]]}
    payloads = {"table.build": {"table": table}, "table.check": {"table": table, "expect": "columns 名目 数值 备注"},
                "table.export": {"table": table, "formats": ["csv"]}}
    for tid, payload in payloads.items():
        s = UNITS[tid]["signature"]["input_schema"]
        v = jsonschema.Draft202012Validator(s)
        assert v.is_valid(payload), (tid, [e.message for e in v.iter_errors(payload)][:3])
        bad = {**payload, "table": {**table, "columns": [{"key": 3, "title": "名目"}]}}
        assert not v.is_valid(bad), tid
        assert "key（可选，字母、数字、下划线" in s["properties"]["table"]["description"]


def test_check_and_export_also_tolerate_bad_keys(tmp_path):
    table = {"title": "虚构表", "columns": COLS, "rows": [["甲", 1, ""]]}
    c = table_tool.run({"tool": "table.check", "payload": {"table": table, "expect": "columns 名目 数值 备注"}, "workdir": str(tmp_path)})
    assert c["ok"], c
    e = table_tool.run({"tool": "table.export", "payload": {"table": table, "formats": ["csv"]}, "workdir": str(tmp_path)})
    assert e["ok"], e


def test_two_columns_with_the_same_non_compliant_key_rejected_like_duplicate_keys(tmp_path):
    """两列写了同一个不合规 key：与合规 key 重复同样整件拒、同一句拒因（否则只有第一列认得到别名，后一列静默留空）。"""
    dup_ok = build({"title": "虚构表", "columns": [{"key": "k1", "title": "甲"}, {"key": "k1", "title": "乙"}], "rows": [["x", "y"]]}, tmp_path)
    assert dup_ok["ok"] is False and dup_ok["error"]["message"] == "列的 key 重复：k1" and dup_ok["error"]["where"] == "table.columns"
    for second in ("名目", "名 目"):            # 比时同 Sheet.find：去空白
        r = build({"title": "虚构表", "columns": [{"key": "名目", "title": "甲"}, {"key": second, "title": "乙"}], "rows": [{"名目": "x"}]}, tmp_path)
        assert r["ok"] is False and r["error"]["code"] == "BAD_INPUT", r
        assert r["error"]["message"] == "列的 key 重复：名目" and r["error"]["where"] == "table.columns"
    # 不同的不合规 key 照收，各认各的列
    r = build({"title": "虚构表", "columns": [{"key": "名甲", "title": "甲"}, {"key": "名乙", "title": "乙"}], "rows": [{"名甲": "x", "名乙": "y"}]}, tmp_path)
    assert r["ok"], r
    assert model(tmp_path)["rows"] == [["x", "y"]]
