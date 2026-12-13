"""工-13（2.8.2，架构组 12-10 15:10）：result 只核一列时，“<名>空：”的名不限（列名、行的项名、上游那一格的名都行）；
核几列时名要是列名或这一行的名。验收用 0.12.21 草拟的两条核对项与 run 146 的真实写法。"""
import table_tool
from checker import public_checks, run_checks

BEC = ("because=图纸上没有…,规格库…没有…,任务没有给…,此为非标件，不在规格库，任务也没给图纸号,"
       "没有读数标准：本规范没有给…,…是…，…是…，有矛盾，不能给数")
FACT = f"result 值 reason=缺数原因 {BEC} sheet=排布事实"
LIST = f"result 数量 reason=缺数原因 {BEC} sheet=总清单"
FCOLS = [{"title": "项名"}, {"title": "值", "type": "number"}, {"title": "缺数原因"}]
LCOLS = [{"title": "产品名称"}, {"title": "数量", "type": "integer"}, {"title": "缺数原因"}]


def run(fact, lst, expect):
    tb = {"title": "分解单", "sheets": [{"id": "fact", "name": "排布事实", "columns": FCOLS, "rows": fact},
                                       {"id": "total", "name": "总清单", "columns": LCOLS, "rows": lst}]}
    out = table_tool.table_check({"table": tb, "expect": expect})
    return out, {c["src"]: c for c in out["checks"]}


def test_real_writings_from_run_146():
    fact = [
        {"项名": "总长", "值": 58550},
        {"项名": "横梁净长CE", "缺数原因": "横梁净长CE空：图纸上没有含‘横梁净长CE’字样的尺寸"},
        {"项名": "托盘区一水平交叉拉杆长度", "缺数原因": "横梁净长CE空：图纸上没有含‘横梁净长CE’字样的尺寸"},   # 照上游那一格写
        {"项名": "调节地脚A高度", "缺数原因": "调节地脚A高度空：任务没有给调节地脚的高度"},
        {"项名": "列数", "缺数原因": "列数空：列距.a是2760，列距.b是2000，有矛盾，不能给数"},
        {"项名": "天轨吊梁1线长"},                                                                   # 空、没原因
        {"项名": "标黄数字：未严格审计"},                                                            # 页脚行
    ]
    lst = [
        {"产品名称": "立柱A", "数量": 32},
        {"产品名称": "双边背交叉连接件1", "缺数原因": "没有读数标准：本规范没有给这一行查卡用的件型"},           # 没写“名空：”
        {"产品名称": "顶横梁", "缺数原因": "数量空：规格库 tianmen 没有‘顶横梁’的卡"},
        {"产品名称": "非标撑", "缺数原因": "数量空：此为非标件，不在规格库，任务也没给图纸号"},
        {"产品名称": "天轨", "缺数原因": "数量空：读不出来"},                                          # 不合样子
    ]
    out, cs = run(fact, lst, FACT + "\n" + LIST)
    assert cs[FACT]["verdict"] == "fail" and cs[FACT]["where"] == ["排布事实!B7", "排布事实!B8"]
    assert cs[LIST]["verdict"] == "fail" and cs[LIST]["where"] == ["总清单!B3", "总清单!B6"]
    shown = "“图纸上没有…”或“规格库…没有…”或“任务没有给…”或“此为非标件，不在规格库，任务也没给图纸号”或“没有读数标准：本规范没有给…”或“…是…，…是…，有矛盾，不能给数”"
    assert out["failed"][0] == (f"核对项“{FACT}”未满足：排布事实/天轨吊梁1线长 的 值 还没有结果：没有值，缺数原因里也没有一句“值空：<理由>”，理由要写成{shown}的样子；"
                                f"排布事实/标黄数字：未严格审计 的 值 还没有结果：没有值，缺数原因里也没有一句“值空：<理由>”，理由要写成{shown}的样子")


def test_several_columns_still_need_column_or_row_name():
    src = "result 值 项名 reason=缺数原因 sheet=排布事实"
    _, cs = run([{"缺数原因": "上游空：图纸上没有"}], [], src)
    assert cs[src]["verdict"] == "fail"
    _, cs = run([{"缺数原因": "值、项名空：图纸上没有"}], [], src)
    assert cs[src]["verdict"] == "pass"
