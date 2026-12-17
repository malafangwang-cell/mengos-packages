"""2.6.0：缺项声明（设计线 2026-12-17 定：如实报缺项是一个结果，漏填的占位是一个毛病，两者靠结构分开，不靠用词）。

文档在 doc.gaps 里逐条写缺什么、本该从哪来，正文在缺的位置写 [[gap:id]]：
- 交付时换成“缺项 N”并链到文末缺项清单，Word、PDF、网页、Markdown、产出台都出这份清单；
- “没有待补的占位”只查模板没填的痕迹（TODO、XXX、【待填】、成串下划线、空括号……），gaps 里的文字不扫；
  正文、标题里的“待定、待补充”一类词不判失败，只记提醒（pending_word），并记在 doc.check 那条核对的 note 里（设计线 2026-12-17，
  按负责人“约束落在能担责的主体上”）；
- doc.check 多一条内置核对“缺项已声明”（actual 是条数），回执 gaps 逐条列出；
- 没有缺项的文档，文档模型、哈希与各件回执与 2.5.0 相同。
"""
import copy
import io
import json
import re
from pathlib import Path

import docx
import pytest

import doc_tool

ROOT = Path(__file__).resolve().parents[1]

DOC = {
    "title": "实验室通风改造实施方案",
    "requirements": [{"id": "R1", "text": "给出改造范围", "priority": "must"}],
    "gaps": [{"id": "g_rooms", "text": "房间与功能清单、改造对象明细", "source": "附件《需求清单.md》"},
             {"id": "g_site", "text": "既有通风与机电系统参数", "source": "附件《项目资料.md》"}],
    "sections": [
        {"id": "overview", "heading": "项目概述", "responds_to": ["R1"],
         "body": "改造范围以需求清单为准；房间与功能清单未提供，见[[gap:g_rooms]]。"},
        {"id": "site", "heading": "现场条件", "body": "既有系统参数未提供[[gap:g_site]]，按通行做法估算的部分标为假设。"},
    ],
}


def _run(tool, payload, tmp_path=None):
    env = {"tool": tool, "payload": payload}
    if tmp_path is not None:
        env["workdir"] = str(tmp_path)
    r = doc_tool.run(env)
    assert r["ok"], r
    return r["output"]


def test_declared_gaps_pass_check_and_are_listed():
    out = _run("doc.check", {"doc": DOC})
    assert out["verdict"] == "pass", out["checks"]
    c = next(c for c in out["checks"] if c["kind"] == "gaps")
    assert c == {"line": 0, "src": "（内置）缺项已声明", "kind": "gaps", "actual": 2, "verdict": "pass"}
    assert out["gaps"] == [
        {"id": "g_rooms", "label": "缺项 1", "text": "房间与功能清单、改造对象明细", "source": "附件《需求清单.md》", "sections": ["overview"]},
        {"id": "g_site", "label": "缺项 2", "text": "既有通风与机电系统参数", "source": "附件《项目资料.md》", "sections": ["site"]},
    ]


def test_pending_words_only_remind():
    d = copy.deepcopy(DOC)
    d["gaps"][0]["text"] = "房间清单待补充"                       # 声明里的字不扫
    out = _run("doc.check", {"doc": d})
    assert out["verdict"] == "pass" and "note" not in next(c for c in out["checks"] if c["kind"] == "placeholder")
    d["sections"][1]["heading"] = "假设与待定项"                  # 标题、句子里的待办词：不判失败，只提醒
    d["sections"][1]["body"] += "设备参数待定。"
    out = _run("doc.check", {"doc": d})
    ph = next(c for c in out["checks"] if c["kind"] == "placeholder")
    assert out["verdict"] == "pass" and ph["verdict"] == "pass"
    assert ph["note"].startswith("正文或标题里有 2 处") and "sections[1]" in ph["note"] and "[[gap:id]]" in ph["note"]


@pytest.mark.parametrize("trace", ["TODO：补参数", "XXX 公司", "联系人：【待填】", "日期：________", "金额（　）元", "单位【】"])
def test_mechanical_placeholders_fail(trace, tmp_path):
    d = {"title": "t", "sections": [{"id": "a", "heading": "a", "body": f"正文。{trace}"}]}
    out = _run("doc.check", {"doc": d})
    ph = next(c for c in out["checks"] if c["kind"] == "placeholder")
    assert out["verdict"] == "fail" and ph["verdict"] == "fail", trace
    w = next(w for w in _run("doc.build", {"doc": d, "formats": []}, tmp_path)["warnings"] if w["code"] == "placeholder")
    assert "[[gap:id]]" in w["hint"]


def test_pending_word_warning_points_to_gaps(tmp_path):
    d = {"title": "t", "sections": [{"id": "a", "heading": "a", "body": "参数暂缺，待补充。"}]}
    ws = [w for w in _run("doc.build", {"doc": d, "formats": []}, tmp_path)["warnings"] if w["code"] == "pending_word"]
    assert len(ws) == 2 and all("gaps" in w["hint"] for w in ws) and "不算失败" in ws[0]["message"]


def test_unknown_and_unplaced_gaps(tmp_path):
    d = copy.deepcopy(DOC)
    d["sections"][1]["body"] = "见[[gap:nope]]。"
    out = _run("doc.check", {"doc": d})
    refs = next(c for c in out["checks"] if c["kind"] == "refs")
    assert refs["verdict"] == "fail" and "nope" in refs["reason"]        # 标出不存在的缺项 = 引用失效
    w = {x["code"]: x for x in _run("doc.build", {"doc": d, "formats": []}, tmp_path)["warnings"]}
    assert w["gap_unplaced"]["where"] == "gaps[1]"                       # 声明了却没标位置：提醒，不判失败
    assert next(c for c in out["checks"] if c["kind"] == "gaps")["verdict"] == "pass"


def test_no_gaps_keeps_model_and_hash():
    d = {k: v for k, v in DOC.items() if k != "gaps"}
    d["sections"] = [{**s, "body": re.sub(r"\[\[gap:[^\]]+\]\]", "", s["body"])} for s in d["sections"]]
    a = _run("doc.check", {"doc": d})
    b = _run("doc.check", {"doc": {**d, "gaps": []}})
    assert a == b and "gaps" not in a and all(c["kind"] != "gaps" for c in a["checks"])


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    wd = tmp_path_factory.mktemp("gaps")
    out = _run("doc.export", {"doc": {**DOC, "meta": {"trace_table": True}}, "formats": ["docx", "pdf", "html", "md", "json"]}, wd)
    files = {f["format"]: (wd / f["path"]).read_bytes() for f in out["files"]}
    view = _run("doc.build", {"doc": DOC, "formats": []}, tmp_path_factory.mktemp("view"))
    vf = next(f for f in view["files"] if f["format"] == "view")
    return files, json.loads((tmp_path_factory.getbasetemp() / "view0" / vf["path"]).read_bytes())


def test_markdown_and_html_list_gaps(built):
    files, _ = built
    md = files["md"].decode()
    assert "[缺项 1](#sec-_gaps)" in md and '<a id="sec-_gaps"></a>' in md and "## 附：缺项清单" in md
    assert md.index("附：要求响应对照表") < md.index("附：缺项清单")
    assert "| 缺项 2 | 既有通风与机电系统参数 | 附件《项目资料.md》 | 2 现场条件 |" in md
    html = files["html"].decode()
    assert 'href="#sec-_gaps"' in html and '<section id="sec-_gaps"' in html


def test_docx_and_pdf_list_gaps(built):
    files, _ = built
    d = docx.Document(io.BytesIO(files["docx"]))
    assert [p.text for p in d.paragraphs if p.style.name == "Heading 1"][-1] == "附：缺项清单"
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    marks = {e.get(W + "name") for e in d.element.body.iter(W + "bookmarkStart")}
    anchors = {e.get(W + "anchor") for e in d.element.body.iter(W + "hyperlink") if e.get(W + "anchor")}
    assert "sec__gaps" in marks and anchors <= marks
    assert d.tables[-1].rows[1].cells[0].text == "缺项 1"
    assert files["pdf"].startswith(b"%PDF")
    m = json.loads(files["json"])
    assert m["gaps"][1] == {"id": "g_site", "text": "既有通风与机电系统参数", "source": "附件《项目资料.md》"}


def test_view_lists_gaps(built):
    _, view = built
    assert view["gaps"][0]["label"] == "缺项 1" and view["gaps"][0]["sections"] == ["overview"]
    assert view["appendix"][-1]["id"] == "_gaps" and "缺项 2" in view["appendix"][-1]["html"]


def test_check_gaps_are_measured():
    from test_provenance import OUT, provenance_at
    out = _run("doc.check", {"doc": DOC})
    assert provenance_at(OUT["doc.check"], out, "/gaps/0/text") == "measured"
    assert provenance_at(OUT["doc.check"], out, "/gaps/1/sections/0") == "measured"


def test_gap_in_table_cell(tmp_path):
    """表格的格是纯文字：[[gap:id]] 换成“缺项 N”（不带链接），所在表的节记进缺项位置；文档模型里仍是原文。"""
    d = copy.deepcopy(DOC)
    d["sections"][1]["body"] += "\n\n[[tab:t1]]"
    d["tables"] = [{"id": "t1", "caption": "参数", "columns": ["项目", "取值"], "rows": [["换气次数", "[[gap:g_site]]"], ["面风速", "0.5 m/s"]]}]
    out = _run("doc.export", {"doc": d, "formats": ["md", "json", "docx"]}, tmp_path)
    files = {f["format"]: (tmp_path / f["path"]).read_bytes() for f in out["files"]}
    assert "| 换气次数 | 缺项 2 |" in files["md"].decode()
    assert json.loads(files["json"])["tables"][0]["rows"][0][1] == "[[gap:g_site]]"
    assert docx.Document(io.BytesIO(files["docx"])).tables[0].rows[1].cells[1].text == "缺项 2"
    chk = _run("doc.check", {"doc": d})
    assert chk["verdict"] == "pass" and chk["gaps"][1]["sections"] == ["site"]
    d["tables"][0]["rows"][1][1] = "【待填】"                     # 表里模板没填的占位照旧不过
    assert _run("doc.check", {"doc": d})["verdict"] == "fail"
