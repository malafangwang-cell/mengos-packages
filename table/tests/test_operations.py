"""包清单操作表 operations（mengosv2 EG-7，规格 17 T-6，架构线格式件 17 §二）。

- 行与架构线定的一致：只有 local_edit 行写 method、requires、requires_hint；requires_hint 是 mengosv2 pro-gate 原句，一字不改。
- operations 进 lock，排在登记资产之后（与安装器 recomputeToolsLock 同法）；去掉这一段，lock 回到 2.6.9 的值，
  即本版只有操作表这一处进了 lock。
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = [
    # 2.9.0（工具契约 v3，04 第 7.4 节；写法照引擎侧 2026-12-17 定：单个本包工具 id，只写在 local_edit 行）：局部改表由 table.check 作证
    {"object": "table", "op": "local_edit", "tool": "table.build", "attest_by": "table.check", "method": "tooled", "selection": "by-id-rows",
     "requires": "table-pro", "requires_hint": "这个工作区还没有安装‘表格追问Pro’，暂时不能局部修改表格。"},
    {"object": "table", "op": "direct_edit", "tool": "table.build", "selection": "by-id-rows"},
    {"object": "table", "op": "refetch", "tool": "table.build"},
]
LOCK_WITHOUT_OPERATIONS = "8bdbe4c733bcd317"   # 2.9.1（17 TL-30h）量出处显式写担保范围后随之变；2.9.0 值 c7fa63d3028a9010。2.9.0（工具契约 v3）三件回执 output_schema 写来源声明后随之变（local_edit 行加 attest_by 只动带操作表的 lock）；2.8.4 值 98e9e6df0c01e2c6。2.8.4（PK 赛工具问题）文字列单个引用照抄、result 带 cells、没过的话说出格式后随之变；2.8.3 值 f323e6e0268c1fd2。2.8.3（工-13）“没有收”的未填项说出没满足的要求、没有数据行的表排在最前后随之变；2.8.2 值 97f0d90357911972。2.8.2（工-13）result 只核一列时名不限、卡上那句改写后随之变；2.8.1 值 d8905f33d28338ce。2.8.1（工-13）并入 2.7.8 后随之变；2.8.0 值 86a84b535721dcbc。2.8.0（工-13）check 说明与能力 kinds 加 result 后随之变；2.7.9 值 3b5ba02d2d36d504。2.7.9（工-13 补四第 4 处）跟着留空的格不进未填、blanks 加一句后随之变；2.7.7 值 bf623ba721851059。2.7.7（工-13 引-15）表 id 中文也收、卡上那一句改写后随之变；2.7.6 值 c78e445e6f425b2e。2.7.6（工-13 引-8）check 说明加 sheets 与 except=、能力 kinds 加 sheets 后随之变；2.7.5 值 0c3cd9ff4acaf459。2.7.5（判-13 第十一节）撤“有数据行”、整列为空与占位只提醒、卡上内置句改写后随之变；2.7.4 值 ed2fa802e42968af。工-09（2.7.4）check 说明加两处、核对加“有数据行”后随之变；原 2.7.2 值 11764e41ade69f3c。2.7.2 去掉操作表时的值（2.7.0 时为 2.6.9 在册值 0cf8a99ef9bac49b；2.7.2 卡上改字、样式加 editable 后随之变）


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
        if "attest_by" in row:
            assert row["op"] == "local_edit" and row["attest_by"] in tools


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
