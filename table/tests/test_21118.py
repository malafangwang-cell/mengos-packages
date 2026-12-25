"""2.11.18：写了 grade 的表要写 closed；引到一串行的，由工具说该引哪里。"""
import copy
import json
from pathlib import Path

import jsonschema
import pytest

from fill_plan import check
from table_tool import run
from test_21116 import graded, make, table
from test_2119_marks import plan
from test_fill import EXAMPLE

REG = {u["tool_id"]: u["signature"] for u in json.loads((Path(__file__).resolve().parents[1] / "registration.json").read_text(encoding="utf-8"))["units"]}


@pytest.mark.parametrize("sheet", ["list", "readings"])
def test_a_graded_sheet_must_be_closed(sheet):
    p = plan(copy.deepcopy(EXAMPLE["plan"]))
    graded(p)
    assert check(p) == []
    del table(p, sheet)["closed"]
    bad = check(p)
    assert len(bad) == 1 and '写了 grade 的表要写 "closed": true' in bad[0]
    p["closed"] = True                                       # 最上一层写的是不收另加的表，不顶用
    assert check(p) == bad


def test_a_sheet_without_grades_need_not_be_closed():
    assert check(plan(copy.deepcopy(EXAMPLE["plan"]))) == []


@pytest.mark.parametrize("tool", ["table.build", "table.check", "table.export"])
def test_the_wrong_block_is_told_what_to_cite(tool, tmp_path):
    out, e = make()
    more = {"formats": ["csv"]} if tool == "table.export" else {}
    ok = jsonschema.Draft202012Validator(REG[tool]["input_schema"]).is_valid
    for wrong in (e["sources"][0]["block"], out["sheets"], out["book"]["sheets"][0], {**out, "book": None}):
        payload = {"table": {"filled": wrong}, **more}
        assert ok(payload)
        r = run({"tool": tool, "payload": payload, "workdir": str(tmp_path)})
        assert not r["ok"] and r["error"]["where"] == "table.filled"
        assert r["error"]["message"] == 'filled 只收填表回执里的整本：写成一条引用 {"$ref": "回执id#/book"}，回执是 table.fill 的'
    assert not list(tmp_path.iterdir())
