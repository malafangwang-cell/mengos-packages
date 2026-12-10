"""2.8.4（PK 赛工具问题二、三，负责人 2026-12-10 19:36 同意修）：
  · result 没过时回执带 cells.reads：没过的格与它那一行的理由格的位置（同 cell、text 核对的 cells 的写法），
    引擎据此只去掉碍事的那几处写入；原先不带，引擎报“找不到是哪一处写入牵涉到它”，整版不收（52 次运行里 71 次）。
  · 没过时给模型的话说出整句的格式“<列名>空：<理由>”（丙组取证 run-mxhro5bq-1：原句不提这个开头，模型原样重交）。"""
import checker
from test_280_result import BEC, SRC, book, check, one


def test_sentences_verbatim():
    assert checker.RESULT_MISSING == "{row} 的 {col} 还没有结果：没有值，{reason}里也没有一句“{col}空：<理由>”{because}"
    assert checker.RESULT_BECAUSE == "，理由要写成{shown}的样子"


def test_reason_without_head_is_told_the_head():
    src = f"result 数量 reason=备注 {BEC} sheet=总清单"
    out = check(book([{"$id": "p37", "产品名称": "调节地脚", "备注": "图纸上没有标现场地坪标高"}]), src)
    assert out["failed"] == [f"核对项“{src}”未满足：总清单/调节地脚 的 数量 还没有结果：没有值，备注里也没有一句“数量空：<理由>”，"
                             "理由要写成“图纸上没有…”或“规格库…没有…”的样子"]
    ok = check(book([{"$id": "p37", "产品名称": "调节地脚", "备注": "数量空：图纸上没有标现场地坪标高"}]), src)
    assert one(ok, src)["verdict"] == "pass"


def test_failed_result_reports_cells_for_the_engine():
    rows = [
        {"$id": "a", "产品名称": "立柱", "图纸号": "LZ-01", "规格": "80x60", "数量": 4},
        {"$id": "b", "产品名称": "螺栓", "规格": "M8", "备注": "图纸号空：读不出来"},      # 图纸号、数量两格没过，理由格只报一次
    ]
    c = one(check(book(rows), SRC), SRC)
    assert c["verdict"] == "fail"
    reads = c["cells"]["reads"]
    assert "target" not in c["cells"]
    assert [(p["sheet"], p["row"], p["rid"], p["title"]) for p in reads] == [(0, 1, "b", "图纸号"), (0, 1, "b", "备注"), (0, 1, "b", "数量")]
    assert [p["label"] for p in reads] == ["总清单/螺栓/图纸号", "总清单/螺栓/备注", "总清单/螺栓/数量"]


def test_passed_result_has_no_cells():
    rows = [{"$id": "a", "产品名称": "立柱", "图纸号": "LZ-01", "规格": "80x60", "数量": 4}]
    assert "cells" not in one(check(book(rows), SRC), SRC)


def test_cells_are_capped():
    rows = [{"$id": f"r{i}", "产品名称": f"件{i}"} for i in range(300)]
    c = one(check(book(rows), "result 数量 reason=备注 sheet=总清单"), "result 数量 reason=备注 sheet=总清单")
    assert len(c["cells"]["reads"]) == checker.MAX_RESULT_CELLS
