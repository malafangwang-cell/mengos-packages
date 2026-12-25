"""2.11.6：式里有 if 的，没走到的那一支里空着，导出的 Excel 照样算得出；走到的那一支里空着，还是空，不把空当 0。样本是书架的下料，内容和真图无关。"""
import io
import shutil
import subprocess

import openpyxl
import pytest

import table_tool
from model import normalize
from xlsx_writer import to_xlsx

OFFICE = shutil.which("soffice") or shutil.which("libreoffice")
COLS = [{"title": "项名"}, {"title": "值", "type": "number"}]
# 排数是 1 的时候用不着“排间距”，它空着；总深后面还有一格接着算
ROWS = [["排数", 1], ["板深", 300], ["排间距", None],
        ["总深", {"$expr": "量/排数/值 * 量/板深/值 + if(量/排数/值 = 2, 量/排间距/值, 量/排数/值 - 1)"}],
        ["两面", {"$expr": "量/总深/值 * 2"}]]


def book(rows=ROWS, columns=COLS):
    return to_xlsx(normalize({"title": "书架", "sheets": [{"id": "q", "name": "量", "columns": columns, "rows": rows}]}, True))


def opened(data, tmp_path, **change):
    """打开、全部重算（存着的数丢掉）→ 各格的值。change：先把哪几格改成什么，None 是清空。"""
    wb = openpyxl.load_workbook(io.BytesIO(data))
    for at, v in change.items():
        wb["量"][at] = v
    (tmp_path / "in").mkdir(exist_ok=True)
    wb.save(tmp_path / "in/a.xlsx")                                          # openpyxl 存出来的不带存着的数，只能重算
    subprocess.run([OFFICE, f"-env:UserInstallation=file://{tmp_path}/lo", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "out"), str(tmp_path / "in/a.xlsx")],
                   check=True, capture_output=True, timeout=110)
    ws = openpyxl.load_workbook(tmp_path / "out/a.xlsx", data_only=True)["量"]
    return {c.coordinate: None if c.value == "" else c.value for r in ws.iter_rows() for c in r}


def formula(data, at):
    return openpyxl.load_workbook(io.BytesIO(data))["量"][at].value


def test_only_the_branch_taken_has_to_be_filled():
    f = formula(book(), "B5")
    assert f.startswith("=IF(IF(COUNT(B2,B3,B2)=3,IF(") and ",COUNT(B4)=1,TRUE),FALSE),(B2*B3)+IF(" in f and f.endswith(',"")')


def test_the_layer_is_there_even_when_nothing_is_blank():
    """2.11.7：出表时一格不空也套。"""
    assert formula(book([*ROWS[:2], ["排间距", 50], *ROWS[3:]]), "B5") == formula(book(), "B5")


needs_office = pytest.mark.skipif(OFFICE is None, reason="这台机器没有能重算 Excel 的软件")


@needs_office
@pytest.mark.parametrize("change, depth, both", [
    ({}, 300, 600),                                    # 照原样打开：有数，后面接着算的也有
    ({"B2": 2, "B4": 50}, 650, 1300),                  # 改成两排、填上排间距：数对
    ({"B3": None}, None, None),                        # 总要用的那一格清掉：空，接着算的也空
    ({"B2": 2}, None, None),                           # 改成两排、排间距还空着：空，不是少算一段的 600
])
def test_opened_and_recalculated(tmp_path, change, depth, both):
    got = opened(book(), tmp_path, **change)
    assert (got["B5"], got["B6"]) == (depth, both)


ALONG = [{"title": "项名"}, *({"title": x, "key": k, "type": "number"} for x, k in (("排数", "n"), ("排间距", "g"), ("除数", "d"))),
         {"title": "类别", "key": "s", "type": "text"}, {"title": "深", "type": "number", "formula": 'if(n = 2, g, if(s = "单", n * 300, g + n))'},
         {"title": "比", "type": "number", "formula": "if(n / d > 1, g, n)"}]
LINES = [["甲", 1, None, 1, "单"], ["乙", 2, None, 1, "单"], ["丙", 2, 50, 4, None], ["丁", 1, None, 1, None], ["戊", 1, None, 2, "双"], ["己", 1, 7, 0, "双"]]


@needs_office
def test_a_column_formula_opens_the_same_as_the_table(tmp_path):
    """整列的算式也一样：重算出来的和表里的逐格相同（里头套着 if、比文字、条件里除以零）。"""
    t = {"title": "书架", "sheets": [{"id": "q", "name": "量", "columns": ALONG, "rows": LINES}]}
    mine = [r[-2:] for r in normalize(t, True).sheets[0].rows]
    got = opened(book(LINES, ALONG), tmp_path)
    assert [[got[f"{c}{i}"] for c in "FG"] for i in range(2, 8)] == [[None if v is None else float(v) for v in r] for r in mine]
    assert mine[0][0] == 300 and mine[1][0] is None and mine[2][0] == 50 and mine[3][0] is None


def test_the_tool_still_builds_it(tmp_path):
    out = table_tool.run({"tool": "table.build", "payload": {"table": {"title": "书架", "sheets": [{"id": "q", "name": "量", "columns": COLS, "rows": ROWS}]}}, "workdir": str(tmp_path)})
    assert out["ok"]
