"""渲染器选区走查的夹具（2.4.2）：用 doc.build 把 samples/ 里的样例跑成产出，每个样例一个子目录（out.json 与视图文件），
另放一份 renderer.html。用法：uv run python tools/make_select_fixtures.py <夹具目录>，再 node tools/check_renderer_select.cjs <夹具目录>。"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from doc_tool import doc_build  # noqa: E402

SAMPLES = ["bid_tech", "illustrated", "reading_corner"]


def main(out_dir: str) -> None:
    base = Path(out_dir)
    base.mkdir(parents=True, exist_ok=True)
    for name in SAMPLES:
        doc = json.loads((ROOT / "samples" / f"{name}.json").read_text(encoding="utf-8"))
        wd = base / name
        shutil.rmtree(wd, ignore_errors=True)
        wd.mkdir()
        out = doc_build({"doc": doc, "formats": []}, workdir=str(wd))
        (wd / "out.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    shutil.copyfile(ROOT / "renderer" / "index.html", base / "renderer.html")
    print(base)


if __name__ == "__main__":
    main(sys.argv[1])
