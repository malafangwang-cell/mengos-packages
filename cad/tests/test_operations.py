"""包清单操作表 operations（mengosv2 EG-7，规格 17 T-6，架构线格式件 17 §二）。

- 行与架构线定的一致：只有 local_edit 行写 method、requires、requires_hint；2.10.0 起 local_edit 行加 attest_by（单个工具 id，须是本包登记的工具；04 第 7.4 节，引擎线程 2026-12-17 定写法）；requires_hint 是 mengosv2 pro-gate 原句，一字不改。
- operations 进 lock，排在登记资产之后（与安装器 recomputeToolsLock 同法）；去掉这一段，lock 回到 2.7.3 的值，
  即本版只有操作表这一处进了 lock。
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = [
    {"object": "cad_part", "op": "local_edit", "tool": "cad.build", "attest_by": "cad.build", "method": "tooled", "selection": "named-parts",
     "requires": "cad-pro", "requires_hint": "这个工作区还没有安装‘CAD追问Pro’，暂时不能局部修改三维零件。"},
]
LOCK_WITHOUT_OPERATIONS = "47f908f1d8ce3a35"   # 2.10.2 去掉操作表时的值（2.10.1 为 b7e262db1a69d601，2.10.0 为 d0cfa4d0116d2fa7，2.9.6 为 ebe069e3468534c2，2.9.5 为 5b7f1369223f378f，2.9.4 为 5926d5e566b928a2，2.9.2、2.9.3 为 26c03da71e3975a4，2.9.1 为 90b0ee320b961913，2.9.0 为 48b53ddabf247053）


def _lock_module():
    spec = importlib.util.spec_from_file_location("pkg_lock_ops", ROOT / "lock.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _manifest():
    return json.loads((ROOT / "mengos-package.json").read_text(encoding="utf-8"))


def test_operations_rows():
    assert _manifest()["operations"] == EXPECTED


def test_operations_refer_to_own_types_and_tools():
    m = _manifest()
    reg = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
    types = {t["name"] for t in m["types"]}
    tools = {u["tool_id"] for u in reg["units"]}
    for row in m["operations"]:
        assert row["object"] in types and row["tool"] in tools


def test_lock_counts_operations(monkeypatch):
    mod = _lock_module()
    reg = json.loads((ROOT / "registration.json").read_text(encoding="utf-8"))
    assert mod.lock_hash() == reg["lock_hash"]
    assert all(u["version"] == reg["lock_hash"] for u in reg["units"])
    monkeypatch.setattr(mod, "MANIFEST_LOCK_SECTIONS", ())
    assert mod.lock_hash() == LOCK_WITHOUT_OPERATIONS


def test_lock_changes_with_operations(monkeypatch, tmp_path):
    mod = _lock_module()
    before = mod.lock_hash()
    m = _manifest()
    m["operations"] = m["operations"][:1] + [dict(m["operations"][0], op="direct_edit")]
    real = mod.ROOT
    fake = tmp_path / "pkg"
    fake.mkdir()
    for name in mod.SOURCES + ["registration.json"]:
        src = real / name
        dst = fake / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.exists():
            dst.write_bytes(src.read_bytes())
    (fake / "mengos-package.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(mod, "ROOT", fake)
    assert mod.lock_hash() != before
