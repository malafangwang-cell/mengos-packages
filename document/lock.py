"""计算 lock hash（TL-6 version）：覆盖执行体源文件、依赖声明、锁文件与登记资产；任一变化即升版。

登记资产里本身写着 version 与 lock_hash，计算时把这两处置空，避免自引用。
包清单的 operations 段（操作表）也进 lock：带这一段时在登记资产之后追加 ⟨"(operations)"\0 规范 JSON\0⟩，
与 mengosv2 安装器 recomputeToolsLock 同法（EG-7、规格 17 T-6）；不带时字节序列不变。
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FONTS = ["fonts/NotoSansSC-Bold.ttf", "fonts/NotoSansSC-Regular.ttf", "fonts/NotoSerifSC-Bold.ttf", "fonts/NotoSerifSC-Regular.ttf",
         "fonts/OFL-NotoSansSC.txt", "fonts/OFL-NotoSerifSC.txt"]       # 随包字体与许可文本，逐个列出（安装器按文件名重算）
SOURCES = ["model.py", "assemble.py", "render.py", "docx_writer.py", "pdf_writer.py", "checker.py", "doc_tool.py",
           "chart.py", "pyproject.toml", "uv.lock"] + FONTS


def _registration_bytes() -> bytes:
    reg = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
    reg["lock_hash"] = ""
    for unit in reg["units"]:
        unit["version"] = ""
    return json.dumps(reg, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


# 安装器按这个次序把包清单的段追加进 lock；本包只带 operations，其余几段若出现须先在这里照安装器补上
MANIFEST_LOCK_SECTIONS = ("norms", "for", "checks", "ref_only", "console", "operations")


def _canonical(v) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _manifest_sections(h) -> None:
    m = json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))
    for key in MANIFEST_LOCK_SECTIONS:
        if key not in m:
            continue
        if key != "operations":
            raise SystemExit(f"包清单带 {key} 段，lock.py 尚未照安装器加这一段")
        h.update(f"({key})".encode() + b"\0" + _canonical(m[key]) + b"\0")


def lock_hash() -> str:
    h = hashlib.sha256()
    for name in SOURCES:
        p = ROOT / name
        h.update(name.encode() + b"\0" + (p.read_bytes() if p.exists() else b"") + b"\0")
    h.update(b"registration.json\0" + _registration_bytes() + b"\0")
    _manifest_sections(h)
    return h.hexdigest()[:16]


if __name__ == "__main__":
    reg_path = ROOT / "registration.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    v = lock_hash()
    reg["lock_hash"] = v
    for unit in reg["units"]:
        unit["version"] = v
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(v)
