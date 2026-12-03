"""给 tools/check_renderer_editable.cjs 出夹具：报价表，合同单价列 editable: false，第二行那一格 editable: true 解开；行带 $id（r1、r2），供人填标注按 表id/行id/栏键 对格；
2.7.2 加公式列“金额”（直接改拒 J2）与带 key 的“备用”列（第一行是格公式 {$expr}，直接改先问 B6），查请求里的列名用入参里的名字。
用法：python tools/make_editable_fixture.py <目录>"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import table_tool  # noqa: E402

out_dir = Path(sys.argv[1])
out_dir.mkdir(parents=True, exist_ok=True)
T = {"title": "报价", "columns": [{"title": "品名"}, {"title": "合同单价", "type": "money", "style": {"editable": False}}, {"title": "数量", "type": "integer"},
                 {"title": "金额", "type": "money", "formula": "合同单价 * 数量"}, {"key": "spare", "title": "备用", "type": "integer"}],
     "rows": [{"$id": "r1", "品名": "投影仪", "合同单价": 12800, "数量": 2, "spare": {"$expr": "2 * 3"}},
              {"$id": "r2", "品名": "幕布", "合同单价": 900, "数量": 3, "spare": 1, "$style": {"cells": {"合同单价": {"editable": True}}}}]}
r = table_tool.run({"tool": "table.build", "payload": {"table": T, "formats": ["csv"]}, "workdir": str(out_dir)})
assert r.get("ok"), r
(out_dir / "out.json").write_text(json.dumps(r["output"], ensure_ascii=False), encoding="utf-8")
shutil.copy(ROOT / "renderer" / "index.html", out_dir / "renderer.html")
print(out_dir)
