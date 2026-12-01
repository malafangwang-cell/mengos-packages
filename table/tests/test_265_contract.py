"""2.6.5 回执即模型所见（mengosv2 17 TL-4c、TL-21a 条目契约与 report.na，立法者 2026-12-01；
工程设计-table265与na闸 2026-12-01 §1.3 的 9 项）。

· build、export：output 不带 warnings，告警全文写进 <名>.diagnostics.json（role table.diagnostics）；
· check：output.checks 条目只留 line、src、kind、verdict、na、hint、cells、restates、inputs、where；带全字段的逐条结果写进
  check-report.json（role table.check.report）；summary 只计数（S1）；verify.report 声明 na 的位置；
· failed、unfilled、verdict、covered、cells、restates、inputs 与 2.6.4 逐条相同（夹具 tests/fixtures/out_264.json 由
  tools/make_out_264.py 在 2.6.4 代码上录）。
卡上新增文字 S1–S5 是 Fable 审定稿，逐字待用户确认；改句只改 checker.SUMMARY_* 与 make_registration.CARD_S*，这里跟着改。数据全部虚构。"""
import json
import sys
import tempfile
from pathlib import Path

import jsonschema
import pytest

import checker
import diag
import table_tool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_out_264  # noqa: E402
import make_registration as MR  # noqa: E402

REG = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
UNITS = {u["tool_id"]: u for u in REG["units"]}
OUT264 = json.loads((ROOT / "tests" / "fixtures" / "out_264.json").read_text(encoding="utf-8"))
CASES = make_out_264.cases()
REC = OUT264["cases"]

CONTRACT = {"line", "src", "kind", "verdict", "na", "hint", "cells", "restates", "inputs", "where"}
# §1.3 第 7 条：整份 output 序列化后不该出现的字样（原因、改法、复述现值，以及诊断字段名）
FORBIDDEN = ["没过：没有名为", "表里没有这些列", "现为", "应等于", "改成它", "不认识的函数", "可用：", "重新读", "不要直接改", "它要用的",
             "没有收：", "（现有", "这些列一个值都没有", '"reason"', '"expected"', '"actual"', '"problems"', '"message"', '"warnings"']

# S1–S5 定稿原文（Fable 审 2026-12-01；逐字待用户确认）
S1_UNMET, S1_UNKNOWN, S1_NA, S1_ALL = "{n} 条核对项未满足，共 {m} 处", "；{k} 条核不了", "；{j} 条这次不适用", "适用的核对项都已满足"
S2 = "未满足项：每条未满足的核对项一句（同一行按格的几条并成一句），只说哪一条、哪几处、还差多少；为空表示没有未满足的核对项"
S3 = ("逐条结果：每条核对项的原文 src、种类 kind、结论 verdict（pass 满足、fail 未满足、unknown 核不了）、这次不适用 na、"
      "牵涉的格 cells、未满足的位置 where、规范包作者的提示 hint")
S4 = "未填项：必填列没有值的格；没有收的格、行或表最上一层的键；没有算出值的格或列公式；没有数据行的表。每处一条，只说是哪一处；为空表示没有未填项"
S5 = ("未满足的核对项按种类报：按格的核对项只说这一条；整本、整列的核对项和工具内置的核对列出不合的格或列（至多 5 处，再多写“等 n 处”，n 是总处数）；"
      "指到的表不存在写“缺表 表名”；行数不够或超出写“还差 n 行”“多了 n 行”；缺列或次序不对列出列名；两处一致、合计相等列出对不上的键或格；"
      "规范包作者写在核对项后面的提示，照原文接在句末（“。提示：……”）。")


def run(cid, workdir):
    c = CASES[cid]
    r = table_tool.run({"tool": c["tool"], "payload": c["payload"], "workdir": str(workdir)})
    assert r["ok"], (cid, r)
    jsonschema.validate(r["output"], UNITS[c["tool"]]["signature"]["output_schema"])
    return r["output"]


def ids(tool):
    return sorted(k for k, v in REC.items() if v["tool"] == tool)


def test_fixture_recorded_on_264():
    assert OUT264["recorded_on"] == {"package": "table", "version": "2.6.4", "lock": "0fac44a63838b993"}
    assert {"x_build_ceil_formula", "x_build_missing_row_ref", "x_build_bad_count", "x_export_div_zero",
            "x_zong_all_kinds", "x_empty_content_checks", "x_facts_cells", "x_unknown_only"} <= set(REC)


# ── 1 正：build、export 的 output 没有 warnings；告警全文在诊断文件里，与 2.6.4 的 warnings 逐条相同 ─────────────

@pytest.mark.parametrize("cid", ["x_build_ceil_formula", "x_build_missing_row_ref", "x_build_bad_count", "x_export_div_zero"])
def test_1_pos_warnings_moved_to_diagnostics_file(cid, tmp_path):
    out = run(cid, tmp_path)
    assert "warnings" not in out and "warnings" not in out.get("stats", {})
    diags = [f for f in out["files"] if f["role"] == "table.diagnostics"]
    assert len(diags) == 1 and diags[0]["format"] == "json" and diags[0]["path"] == out["name"] + ".diagnostics.json"
    old = REC[cid]["output"]["warnings"]
    assert old and diag.warnings(out, tmp_path) == old


def test_1_pos_three_triggers_keep_original_messages(tmp_path):
    msgs = []
    for i, cid in enumerate(["x_build_ceil_formula", "x_build_missing_row_ref", "x_build_bad_count"]):
        (tmp_path / str(i)).mkdir()
        msgs += [w["message"] for w in diag.warnings(run(cid, tmp_path / str(i)), tmp_path / str(i))]
    text = "\n".join(msgs)
    assert "不认识的函数 ceil" in text and "在表里没有这一行" in text and "$count 应当是对象" in text


def test_1_pos_no_diagnostics_file_without_warnings(tmp_path):
    out = run("b_simple", tmp_path)
    assert not any(f["role"] == "table.diagnostics" for f in out["files"])


@pytest.mark.parametrize("cid", ids("table.build") + ids("table.export"))
def test_1_pos_all_recorded_build_export_warnings_preserved(cid, tmp_path):
    out = run(cid, tmp_path)
    assert diag.warnings(out, tmp_path) == REC[cid]["output"]["warnings"]


# ── 2 正：check 的 output.checks 条目只含契约字段 ─────────────────────────────────────────

@pytest.mark.parametrize("cid", ids("table.check"))
def test_2_pos_check_entries_only_contract_keys(cid):
    out = table_tool.table_check(CASES[cid]["payload"])
    for c in out["checks"]:
        assert set(c) <= CONTRACT, (cid, sorted(set(c) - CONTRACT))


# ── 3 正：带 workdir 时写 check-report.json，条目与 2.6.4 的 checks 逐条相同 ──────────────────────

@pytest.mark.parametrize("cid", ids("table.check"))
def test_3_pos_check_report_file_has_full_entries(cid, tmp_path):
    out = run(cid, tmp_path)
    assert [(f["path"], f["role"], f["format"]) for f in out["files"]] == [("check-report.json", "table.check.report", "json")]
    rep = diag.report(out, tmp_path)
    assert rep["checks"] == REC[cid]["output"]["checks"]


def test_3_pos_report_carries_reason_expected_actual(tmp_path):
    rep = diag.report(run("x_zong_all_kinds", tmp_path), tmp_path)
    keys = {k for c in rep["checks"] for k in c}
    assert {"reason", "expected", "actual", "message"} <= keys


def test_3_pos_no_workdir_no_file():
    out = table_tool.table_check(CASES["x_zong_all_kinds"]["payload"])
    assert out["files"] == []


# ── 4 正：空表上的内容类核对项带 na，verdict 照常 ─────────────────────────────────────────

def test_4_pos_empty_table_content_checks_na():
    out = table_tool.table_check(CASES["x_empty_content_checks"]["payload"])
    by = {c["src"]: c for c in out["checks"]}
    for src in ("range 数量 min=1 sheet=总表", "nonempty 物品 数量 sheet=总表", "unique 物品 sheet=总表"):
        assert by[src].get("na") is True, src
    assert by["columns 物品 数量 sheet=总表"].get("na") is None and by["rows min=1 sheet=总表"].get("na") is None
    old = {c["src"]: c["verdict"] for c in REC["x_empty_content_checks"]["output"]["checks"]}
    assert {s: c["verdict"] for s, c in by.items()} == old


# ── 5 正：核验接入声明带 report.na ──────────────────────────────────────────────

def test_5_pos_verify_report_declares_na():
    assert UNITS["table.check"]["verify"]["report"] == {"pointer": "/failed", "checks": "/checks", "na": "/na"}


# ── 6 正：summary 是计数句（S1），卡上说明 S2–S5 逐字 ─────────────────────────────────────

@pytest.mark.parametrize("cid,want", [
    ("x_zong_all_kinds", S1_UNMET.format(n=9, m=11)),
    ("x_empty_content_checks", S1_UNMET.format(n=1, m=1) + S1_NA.format(j=5)),
    ("x_unknown_only", S1_UNMET.format(n=0, m=0) + S1_UNKNOWN.format(k=1)),
    ("x_facts_cells", S1_UNMET.format(n=1, m=1)),
    ("x_builtin_only", S1_ALL),
])
def test_6_pos_summary_counts_only(cid, want):
    assert table_tool.table_check(CASES[cid]["payload"])["summary"] == want


def test_6_pos_summary_constants_verbatim():
    assert (checker.SUMMARY_UNMET, checker.SUMMARY_UNKNOWN, checker.SUMMARY_NA, checker.SUMMARY_ALL_MET) == (S1_UNMET, S1_UNKNOWN, S1_NA, S1_ALL)


def test_6_pos_card_texts_verbatim():
    assert (MR.CARD_S2_FAILED, MR.CARD_S3_CHECKS, MR.CARD_S4_UNFILLED, MR.CARD_S5_UNMET) == (S2, S3, S4, S5)
    co = UNITS["table.check"]["signature"]["output_schema"]
    assert co["properties"]["failed"]["description"] == S2
    assert co["properties"]["checks"]["description"] == S3
    assert co["description"] == S5
    assert UNITS["table.build"]["signature"]["output_schema"]["properties"]["unfilled"]["description"] == S4


# ── 7 反：整份 output（build、check、export）不含禁用字样 ────────────────────────────────────

@pytest.mark.parametrize("cid", sorted(REC))
def test_7_neg_whole_output_has_no_forbidden_words(cid, tmp_path):
    text = json.dumps(run(cid, tmp_path), ensure_ascii=False)
    hit = [w for w in FORBIDDEN if w in text]
    assert not hit, (cid, hit)


# ── 8 反：verdict、covered、cells、restates、inputs、failed、unfilled 与 2.6.4 逐条相同 ─────────────────

@pytest.mark.parametrize("cid", sorted(REC))
def test_8_neg_results_and_states_same_as_264(cid, tmp_path):
    out, old = run(cid, tmp_path), REC[cid]["output"]
    if REC[cid]["tool"] == "table.check":
        for k in ("verdict", "covered", "failed", "table_sha256", "assumptions"):
            assert out.get(k) == old.get(k), (cid, k)
        assert len(out["checks"]) == len(old["checks"])
        for a, b in zip(out["checks"], old["checks"]):
            assert a == {k: b[k] for k in CONTRACT if k in b}, (cid, a, b)      # cells、restates、inputs、na、where 原样
    else:
        want = {k: v for k, v in old.items() if k != "warnings"}       # 只少 warnings，stats 只少告警条数
        if "stats" in want:
            want["stats"] = {k: v for k, v in want["stats"].items() if k != "warnings"}
        assert {k: v for k, v in out.items() if k != "files"} == want, cid


# ── 9 反：卡上函数集与 x-mengos-expr-params 不变 ──────────────────────────────────────────

def test_9_neg_function_set_and_expr_params_unchanged():
    b = UNITS["table.build"]
    s = json.dumps(b["signature"]["input_schema"], ensure_ascii=False)
    assert '"x-mengos-expr-params": {"round": [2], "roundup": [2], "rounddown": [2], "ceiling": [2], "floor": [2]}' in s
    assert b["capability"]["constraints"]["formula_functions"] == [
        "round", "abs", "min", "max", "sqrt", "roundup", "rounddown", "ceiling", "floor",
        "and", "or", "not", "if", "total", "cumsum", "sumif", "countif"]
    assert "ceil(" not in s


def test_cli_entry_same_shape():
    """经进程入口（引擎同一信封）跑 check：output 同直调，文件写进 workdir。"""
    import subprocess
    with tempfile.TemporaryDirectory() as d:
        env = {"tool": "table.check", "payload": CASES["x_zong_all_kinds"]["payload"], "workdir": d}
        p = subprocess.run([sys.executable, str(ROOT / "table_tool.py")], input=json.dumps(env, ensure_ascii=False).encode(),
                           capture_output=True, cwd=str(ROOT), timeout=120)
        out = json.loads(p.stdout)["output"]
        assert (Path(d) / "check-report.json").is_file() and out["files"][0]["path"] == "check-report.json"
