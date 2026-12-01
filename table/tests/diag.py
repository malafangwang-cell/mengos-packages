"""2.6.5（mengosv2 17 TL-4c 回执即模型所见）测试用的取数帮手：诊断与解释不在 output 里了，到产出文件里取。

· table.build、table.export：原 output.warnings 全文在 <名>.diagnostics.json（files 里 role table.diagnostics；没有告警时不写）。
· table.check：带全字段的逐条结果（reason、expected、actual、problems、message、self……）在 check-report.json
  （files 里 role table.check.report；只在给了 workdir 时写）。
旧用例里断言 warnings 或 checks 诊断字段的，改为经这里取。"""
import json
import tempfile
from pathlib import Path

import table_tool

DIAG_ROLE = "table.diagnostics"
REPORT_ROLE = "table.check.report"


def _file(out, workdir, role):
    f = next((f for f in out.get("files", []) if f["role"] == role), None)
    return None if f is None else json.loads((Path(workdir) / f["path"]).read_text(encoding="utf-8"))


def warnings(out, workdir):
    """build、export 的告警全文（2.6.4 的 output.warnings）；没有诊断文件 ⟹ []。"""
    d = _file(out, workdir, DIAG_ROLE)
    return [] if d is None else d["warnings"]


def table_files(out):
    """files 里去掉诊断文件（与 2.6.4 及更早录的金样比文件集合用）。"""
    return [f for f in out["files"] if f["role"] != DIAG_ROLE]


def as_264(out, workdir):
    """build、export 的 output 还原成 2.6.4 的形状（warnings 放回、files 去掉诊断文件）；stats 不再有 warnings 计数。"""
    return {**out, "warnings": warnings(out, workdir), "files": table_files(out)}


def report(out, workdir):
    """table.check 的 check-report.json（2.6.4 形状的整份结果）。"""
    r = _file(out, workdir, REPORT_ROLE)
    assert r is not None, "没有 check-report.json"
    return r


def check_full(payload):
    """在临时 workdir 里跑 table.check，返回 {"ok", "output": check-report 的内容} 或失败回执——即 2.6.4 的回执形状。"""
    with tempfile.TemporaryDirectory() as wd:
        r = table_tool.run({"tool": "table.check", "payload": payload, "workdir": wd})
        if not r.get("ok"):
            return r
        return {**r, "output": report(r["output"], wd)}
