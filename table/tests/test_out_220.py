"""2.2.0 做出的旧表在 2.3.x 上逐字节不变（局部追问 r10 架构线补查 b）。
金样 tests/fixtures/out_220.json 由 tools/make_out_220.py 在 table 2.2.0 代码上录（golden_cases.json 里每条成功的
table.build、table.export）。同一入参在本版上：表模型、Markdown、CSV 逐字节相同；产出台数据去掉 2.3.0 新增的输出字段后
逐字节相同；xlsx 逐格的值相同，公式只在外面多一层“引到的格都有数才算”（2.11.7，见 outer_layer.py；合计和派生表里的相加没有套），剥掉以后逐字相同。"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
from make_out_220 import run, xlsx_cells  # noqa: E402
from outer_layer import same  # noqa: E402

import hashlib  # noqa: E402

GOLD = json.loads((ROOT / "tests" / "fixtures" / "out_220.json").read_text(encoding="utf-8"))
CASES = {c["id"]: c for c in (lambda G: G["cases"] if isinstance(G, dict) else G)(json.loads((ROOT / "golden_cases.json").read_text(encoding="utf-8")))}
# 2.3.0 产出台数据新增的输出字段（只加，不改原有字段）
NEW_VIEW_FIELDS_230 = ("id", "ids", "src", "col_kinds", "deps", "row_kind", "derived_keys", "layout_keys")


def _table(payload):
    return payload["table"] if "table" in payload else (payload["object"].get("args") or {}).get("table", payload["object"])


def test_gold_covers_build_and_export():
    tools = {v["tool"] for v in GOLD["cases"].values()}
    assert tools == {"table.build", "table.export"} and len(GOLD["cases"]) >= 40


@pytest.mark.parametrize("cid", sorted(GOLD["cases"]))
def test_same_as_2_2_0(cid, tmp_path):
    import render
    g = GOLD["cases"][cid]
    r = run(ROOT, g["tool"], CASES[cid]["payload"], tmp_path)
    assert r.get("ok"), r
    # 2.6.5：有告警时多一个诊断文件（role table.diagnostics），不在 2.2.0 的金样里
    files = {f["path"]: f for f in r["output"].get("files", []) if f["role"] != "table.diagnostics"}
    assert set(files) == set(g["files"])
    for path, want in g["files"].items():
        data = (tmp_path / path).read_bytes()
        assert files[path]["format"] == want["format"]
        if want["format"] == "xlsx":
            got = xlsx_cells(data)
            assert {n: set(s) for n, s in got.items()} == {n: set(s) for n, s in want["xlsx"].items()}, path
            derived = {sh.get("name") for sh in _table(CASES[cid]["payload"]).get("sheets", []) if sh.get("derive")}
            for n, s in want["xlsx"].items():
                for at, (formula, value) in s.items():          # 2.11.7：算式外面一律多一层“引到的格都有数才算”；剥掉以后逐字相同，值相同
                    assert got[n][at][1] == value and same(got[n][at][0], formula, n in derived), (path, n, at, got[n][at], formula)
        elif want["format"] == "view":
            v = json.loads(data)
            for sh in v["sheets"]:
                for k in NEW_VIEW_FIELDS_230:
                    sh.pop(k, None)
                for c in sh.get("columns", []):
                    c.pop("ref", None)          # 2.7.2：列上新增 ref（入参里的列名，只在和 key 不同时写出）
            assert hashlib.sha256(render.dumps(v)).hexdigest() == want["sha256"], path
        else:
            assert hashlib.sha256(data).hexdigest() == want["sha256"], path
