"""2.11.8：表的最上一层多收一栏 notice，标在总标题旁边（页面、Excel、Markdown），CSV 放不下就在回执里说；填表回执也带这一栏。
没有 notice 的表各种文件逐字节不变，由旧样本（test_out_220）和这里的一对一比较看住。"""
import csv
import io
import json
from pathlib import Path

import openpyxl
import pytest

import formula as F
from fill import NOTICE
from model import MAX_NOTICE, NOTICE_NOT_IN_CSV, BadInput, normalize
from render import to_markdown, to_view
from table_tool import run
from xlsx_writer import RULE_TOO_LONG, to_xlsx

ROOT = Path(__file__).resolve().parents[1]
TABLE = {"title": "总表", "subtitle": "副", "columns": [{"title": "名"}, {"title": "数", "type": "number"}], "rows": [["甲", 1], ["乙", 2]], "sources": ["图"]}
TEXTS = [NOTICE, "别的字", "长" * MAX_NOTICE, 'a|b\\c\n第二行 <b>&"=1+1', "=1+1"]


def made(tool, tmp_path, formats, **kw):
    r = run({"tool": tool, "payload": {"table": {**TABLE, **kw}, "formats": formats, "name": "表"}, "workdir": str(tmp_path)})
    assert r["ok"], r
    return r["output"], {f["format"]: (tmp_path / f["path"]).read_bytes() for f in r["output"]["files"] if f["role"] != "table.diagnostics"}


@pytest.mark.parametrize("text", TEXTS)
def test_the_sentence_is_beside_the_title(text):
    t = normalize({**TABLE, "notice": text})
    assert to_view(t)["notice"] == text and t.to_json()["notice"] == text
    lines = to_markdown(t).split("\n")
    assert lines[0] == "# 总表" and lines[2].startswith("> ") and lines[4] == "副"
    assert lines[2][2:] == text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")
    ws = openpyxl.load_workbook(io.BytesIO(to_xlsx(t)))["说明"]
    assert [ws["A1"].value, ws["B1"].value, ws["A2"].value, ws["B2"].value, ws["B3"].value] == ["项目", "总表", "说明", text, "副"]
    assert ws["B2"].data_type == "s" and ws["B2"].alignment.wrap_text            # 是字不是算式，长了换行


def test_a_table_with_nothing_else_to_say_still_gets_the_sheet():
    t = normalize({"title": "总表", "columns": [{"title": "名"}], "rows": [["甲"]], "notice": "一句"})
    assert openpyxl.load_workbook(io.BytesIO(to_xlsx(t)))["说明"]["B2"].value == "一句"


@pytest.mark.parametrize("empty", [None, "", "  "])
def test_without_it_nothing_changes(tmp_path, empty):
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    out, files = made("table.build", tmp_path / "a", ["xlsx", "csv"])
    out2, files2 = made("table.build", tmp_path / "b", ["xlsx", "csv"], notice=empty)
    assert files == files2 and out == out2 and "notices" not in out and "notice" not in json.loads(files["json"])


@pytest.mark.parametrize("tool", ["table.build", "table.export"])
def test_csv_cannot_hold_it_and_the_receipt_says_so(tmp_path, tool):
    out, files = made(tool, tmp_path, ["xlsx", "csv"], notice=NOTICE)
    assert out["notices"] == [NOTICE_NOT_IN_CSV]
    assert list(csv.reader(io.StringIO(files["csv"].decode("utf-8-sig")))) == [["名", "数"], ["甲", "1"], ["乙", "2"]]
    out, _ = made(tool, tmp_path, ["xlsx"], notice=NOTICE)
    assert "notices" not in out


def test_too_long_or_not_text_is_refused():
    for bad in ("长" * (MAX_NOTICE + 1), 3, ["一"]):
        with pytest.raises(BadInput) as e:
            normalize({**TABLE, "notice": bad})
        assert e.value.where == "table.notice"


def test_the_contract_and_the_fill_receipt(tmp_path):
    units = {u["tool_id"]: u for u in _units()}
    for name in ("table.build", "table.check", "table.export"):
        node = units[name]["signature"]["input_schema"]["properties"]["table"]["properties"]["notice"]
        assert node["type"] == "string" and node["maxLength"] == MAX_NOTICE
    top = units["table.fill"]["signature"]["output_schema"]
    assert top["properties"]["notice"] == {"type": "string", "x-mengos-witness-same": True} and "notice" in top["required"]
    r = run({"tool": "table.fill", "payload": json.loads((ROOT / "samples/fill/example.json").read_text(encoding="utf-8"))})
    assert r["ok"] and r["output"]["notice"] == NOTICE == "总标题、副标题、来源、假定是模型写的，程序没有核对。数以表里的为准。"


def _units():
    found, stack = [], [json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            found += [x] if "tool_id" in x and "signature" in x else []
            stack += x.values()
        elif isinstance(x, list):
            stack += x
    return found


def test_the_page_escapes_it_and_draws_nothing_without_it():
    page = (ROOT / "renderer" / "index.html").read_text(encoding="utf-8")
    assert page.count('v.notice ? `<div class="notice">${esc(v.notice)}</div>` : ""') == 2


def test_a_rule_that_does_not_fit_in_excel_is_said(tmp_path, monkeypatch):
    rules = [{"when": "数 > 1", "style": {"color": "红"}}, {"when": "数 > 1000", "style": {"color": "红"}}]
    _, ok = made("table.build", tmp_path, ["xlsx"], rules=rules)
    assert RULE_TOO_LONG not in str([c.value for c in openpyxl.load_workbook(io.BytesIO(ok["xlsx"]))["说明"]["B"]])
    full = {len(c.formula[0]): c for x in openpyxl.load_workbook(io.BytesIO(ok["xlsx"]))["总表"].conditional_formatting for c in x.rules}
    monkeypatch.setattr(F, "MAX_EXCEL", max(full))                   # 两条里长的那一条刚好放不下
    r = run({"tool": "table.build", "payload": {"table": {**TABLE, "rules": rules}, "formats": ["xlsx"], "name": "表"}, "workdir": str(tmp_path)})
    book = openpyxl.load_workbook(tmp_path / "表.xlsx")
    said = [c.value for c in book["说明"]["B"] if c.value and c.value.startswith("规则 ")]
    assert [x.endswith(RULE_TOO_LONG) for x in said] == [False, True]
    assert sum(len(x.rules) for x in book["总表"].conditional_formatting) == 1
    diag = next(f for f in r["output"]["files"] if f["role"] == "table.diagnostics")
    warned = [w for w in json.loads((tmp_path / diag["path"]).read_text(encoding="utf-8"))["warnings"] if w["code"] == "rule_too_long"]
    assert len(warned) == 1 and "规则 2" in warned[0]["message"]
