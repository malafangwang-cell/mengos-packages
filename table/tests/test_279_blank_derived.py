"""2.7.9（工-13 补四第 4 处，架构组 2026-12-10 取甲）：格公式算不出、一路追到的空格是按条文留空的（$count 里 {"$blank": 条文号}）
  ⟹ 这一格不进未填（不再说“引用的 X 没有值”让模型去填条文要它留空的格），回执 blanks 加一句“跟着留空”；warnings 原因句照旧。
  · 条文号只在 $blank 写法合格时才记下（非空、合 BLANK_RE），拿到的必是完整条文号；根格不是按条文留空的，照旧出 UNFILLED_CELL_EMPTY 整句。"""
import json

import model
from test_220 import run

COLS = [{"key": "name", "title": "产品名称", "type": "text"},
        {"key": "qty", "title": "数量", "type": "integer", "count": True, "required": True},
        {"key": "w", "title": "总数", "type": "number"}]


def call(tmp_path, rows, name="c"):
    r, _ = run("table.build", {"table": {"title": "总清单", "sheets": [{"id": "total", "name": "总清单", "columns": COLS, "rows": rows}]}}, tmp_path, name)
    return r


def test_sentence_verbatim():
    assert model.BLANK_DERIVED == "{cell} 用到的 {ref} 按 {clause} 留空，这一格跟着留空"


def test_formula_on_blank_not_unfilled(tmp_path):
    r = call(tmp_path, [{"$id": "r1", "产品名称": "立柱片", "$count": {"数量": 12}},
                        {"$id": "r2", "产品名称": "背靠背合用处数", "$count": {"数量": {"$blank": "G7"}}},
                        {"$id": "r3", "产品名称": "背交叉面数", "$count": {"数量": 1}, "总数": {"$expr": "总清单/背靠背合用处数/数量 * 2"}}])
    assert r["ok"], r
    out = r["output"]
    assert out["unfilled"] == []
    assert out["blanks"] == ["表 total 行 r2 列 qty（数量）按 G7 留空",
                             "总清单/背交叉面数/总数 用到的 总清单/背靠背合用处数/数量 按 G7 留空，这一格跟着留空"]


def test_two_level_chain_names_root(tmp_path):
    r = call(tmp_path, [{"$id": "r2", "产品名称": "C", "$count": {"数量": {"$blank": "G7"}}},
                        {"$id": "r3", "产品名称": "B", "$count": {"数量": 1}, "总数": {"$expr": "总清单/C/数量 * 2"}},
                        {"$id": "r4", "产品名称": "A", "$count": {"数量": 1}, "总数": {"$expr": "总清单/B/总数 + 1"}}])
    assert r["ok"], r
    out = r["output"]
    assert out["unfilled"] == []
    assert sorted(out["blanks"][1:]) == sorted(["总清单/B/总数 用到的 总清单/C/数量 按 G7 留空，这一格跟着留空",
                                                "总清单/A/总数 用到的 总清单/C/数量 按 G7 留空，这一格跟着留空"])


def test_plain_empty_root_unchanged(tmp_path):
    cols_plain = [{"key": "name", "title": "产品名称", "type": "text"}, {"key": "v", "title": "值", "type": "number"}, {"key": "w", "title": "总数", "type": "number"}]
    r, _ = run("table.build", {"table": {"title": "总清单", "sheets": [{"id": "total", "name": "总清单", "columns": cols_plain, "rows": [
        {"$id": "r2", "产品名称": "C"}, {"$id": "r3", "产品名称": "B", "总数": {"$expr": "总清单/C/值 * 2"}}]}]}}, tmp_path, "p")
    assert r["ok"], r
    assert "总清单/B/总数 的格公式引用的 总清单/C/值 没有值" in r["output"]["unfilled"]
    assert "blanks" not in r["output"]


def test_warning_reason_kept(tmp_path):
    t = model.normalize({"title": "T", "sheets": [{"id": "total", "name": "总清单", "columns": COLS, "rows": [
        {"$id": "r2", "产品名称": "C", "$count": {"数量": {"$blank": "G7"}}},
        {"$id": "r3", "产品名称": "B", "$count": {"数量": 1}, "总数": {"$expr": "总清单/C/数量 * 2"}}]}]}, build=True)
    ws = json.dumps(model.unfilled_warnings(t), ensure_ascii=False)
    assert "算不出" in ws and model.unfilled(t) == []
