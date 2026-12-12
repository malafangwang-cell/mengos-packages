"""2.6.9 表格卡引用说明句定稿（K-0 第五轮复跑新乙首写 10/10；用户 2026-12-03 定稿，逐字，标点也算）。

交接卡：mengosv2 claude/pm-handoff pm-handoff/pm/cards/表格卡末句定稿-交表格工具线.md。
原 2.3.3 P5 B1 句“格里的值取自某张回执时……”整句换成定稿句；build、check、export 三份各一处。
$count 说明与 $count 字段描述里的单值 $ref 不动；卡上别的字一字不动（还原后钉 2.6.8 的说明哈希）。"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_registration as MR  # noqa: E402

REG = __import__("diag").strip_272(json.loads((ROOT / "registration.json").read_text(encoding="utf-8")))   # 2.7.2：去掉 readonly 再比早先的钉值
UNITS = {u["tool_id"]: u for u in REG["units"]}
TIDS = ("table.build", "table.check", "table.export")

# 定稿句原文照抄在这里（不从 make_registration 取），与交接卡逐字比对
FINAL = ("整张表的行取自某张回执里的一整块行（例如取数回执的 readings.rows）时，rows 整个写成一条 {\"$ref\": \"回执id#/readings/rows\"}，"
         "由系统按回执整块搬入，不逐行抄写，也不逐格写引用：回执id 照输入材料里那张回执的 id 原样写；"
         "路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。"
         "只有零散的单格取自回执时，才在那一格写 {\"$ref\": \"回执id#路径\"} 代替它。"
         "要一起交的几张表（例如读数表与出量表），都写在 sheets 里，一次交出，不要只交其中一张。")
FINAL_SHA16 = "eec9dc5bb8be0ee1"
OLD = ("格里的值取自某张回执时，写 {\"$ref\": \"回执id#路径\"} 代替它：回执id 照输入材料里那张回执的 id 原样写；"
       "路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。")
PINNED_268 = {"table.build": "9dc9c1c7cf3a8a7f", "table.check": "1cbea4fbac242811", "table.export": "1cbea4fbac242811"}


def _desc(tid):
    return UNITS[tid]["signature"]["input_schema"]["properties"]["table"]["description"]


def test_final_sentence_is_verbatim():
    assert MR.CARD_269_FINAL == FINAL
    assert hashlib.sha256(FINAL.encode()).hexdigest()[:16] == FINAL_SHA16
    assert MR.CARD_269 == [(OLD, FINAL)] and MR.REF_ADD[0] == OLD


def test_final_sentence_once_on_each_card_old_sentence_gone():
    for tid in TIDS:
        d = _desc(tid)
        assert d.count(FINAL) == 1, tid
        assert OLD not in d and "格里的值取自某张回执时" not in d, tid


def test_only_this_sentence_changed_since_268():
    for tid, h in PINNED_268.items():
        d = _desc(tid)
        for new, old in __import__("diag").card_286_edits() + __import__("diag").card_w15_edits() + __import__("diag").card_272_edits():   # 2.7.7 表 id 那一句先还原
          # 2.7.2 卡上改字先还原
            d = d.replace(new, old)
        d = d.replace(FINAL, OLD)
        assert hashlib.sha256(d.encode()).hexdigest()[:16] == h, tid


def test_count_wording_untouched():
    for tid in TIDS:
        d = _desc(tid)
        assert "值的写法与普通格相同（数、{\"$ref\": \"回执id#路径\"} 或格公式）" in d, tid
    assert MR.COUNT["description"] == MR.COUNT_DESC
    assert "回执引用 {\"$ref\": \"<回执id>#<指针>\"}" in MR.COUNT_DESC


def test_rows_position_is_an_array_so_a_block_ref_can_land_there():
    """引擎 LD-E1（08 PD-1e、17 TL-30f）：入参位置的 schema 声明为数组时可收整块引用；rows 一直是数组，签名不用改。"""
    for tid in TIDS:
        t = UNITS[tid]["signature"]["input_schema"]["properties"]["table"]
        assert t["properties"]["rows"]["type"] == "array", tid
        sheet = t["properties"]["sheets"]["items"]
        assert sheet["properties"]["rows"]["type"] == "array", tid
