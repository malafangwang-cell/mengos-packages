"""不带私有提示词的包的 CI 核对入口（负责人 2026-12-20：工具仓库先跑不读私有提示词仓库的 CI）。

用法（在仓库根目录）：
  python tools/ci_check.py list                 # 列出本脚本核对的包（不在 prompts.lock.json 里的包目录）
  python tools/ci_check.py check <包>           # 核对一个包

核对内容，与 tools/pkgbuild.py 的 verify、test 同一口径，只是不放提示词：
  1. mengos-package.json 能解析；包内有 tools/make_package.py 的，content_hash 实测与登记一致；
     有 lock.py 与 registration.json 的，lock_hash 实测与登记一致；
  2. 有 pyproject.toml 的：uv sync --frozen 后跑 pytest tests；有 tools/run_golden.py 的再跑金样。
hash 在工作区之外的临时拷贝上算；测试在包目录原地跑（有的测试用 git show main:… 对比上一版），
运行环境建在临时目录、不写字节码和 pytest 缓存，跑完临时目录整个删掉。包内文件一个不改。
CI 里要有本地分支 main（工作流里从 origin/main 建）。

带提示词的包（prompts.lock.json 里登记的，现为 mathdisc）本脚本拒绝核对（退出码 2），
仍按 README 用 tools/pkgbuild.py 在有私有仓库副本的机器上跑；CI 不读私有仓库。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOCK = json.loads((REPO / "prompts.lock.json").read_text(encoding="utf-8"))
# 已决定撤下、CI 不再核对的包: 负责人 2026-12-17 14:18 定撤下 pick、count, 连同 subcontract-bom 与它的通用包
# (mengosv2 docs/alignment/v3/设计/法典修订/修订稿-退出旧兜底-其余工具写来源声明-2026-12-17.md 第 3、129 行)。
RETIRED = {"subcontract-bom", "subcontract-bom-generic"}
SKIP_DIRS = {".venv", "__pycache__", ".pytest_cache", "__MACOSX"}   # 与包内 make_package.py 同一口径
SKIP_FILES = {".DS_Store"}

_HASHES = (
    "import json, sys, os; sys.path[:0] = ['tools', '.']\n"
    "out = {}\n"
    "if os.path.isfile('tools/make_package.py'):\n"
    "    import make_package; out['content_hash'] = make_package.content_hash()\n"
    "if os.path.isfile('lock.py') and os.path.isfile('registration.json'):\n"
    "    import lock; out['lock_hash'] = lock.lock_hash()\n"
    "print(json.dumps(out))\n"
)


class CheckError(Exception):
    pass


def packages() -> list[str]:
    return sorted(p.name for p in REPO.iterdir()
                  if p.is_dir() and (p / "mengos-package.json").is_file() and p.name not in LOCK["packages"]
                  and p.name not in RETIRED)


def _ignore(_dir, names):
    return [n for n in names if n in SKIP_DIRS or n in SKIP_FILES or n.endswith(".pyc")]


def _run(cmd, cwd: Path, env=None):
    print("$ " + " ".join(map(str, cmd)), flush=True)
    p = subprocess.run(cmd, cwd=str(cwd), env=env)
    if p.returncode != 0:
        raise CheckError(f"命令失败（退出码 {p.returncode}）：{' '.join(map(str, cmd))}")


def _verify(root: Path):
    manifest = json.loads((root / "mengos-package.json").read_text(encoding="utf-8"))
    out = subprocess.run([sys.executable, "-I", "-c", _HASHES], cwd=str(root), capture_output=True, text=True)
    if out.returncode != 0:
        raise CheckError("计算 hash 失败：\n" + out.stderr[-2000:])
    got = json.loads(out.stdout)
    want = {}
    if "content_hash" in got:
        want["content_hash"] = manifest["content_hash"]
    if "lock_hash" in got:
        want["lock_hash"] = json.loads((root / "registration.json").read_text(encoding="utf-8"))["lock_hash"]
    if not got:
        print("mengos-package.json 解析通过；包内没有 tools/make_package.py 与 lock.py，不核 hash")
    for k in got:
        print(f"{k}: 实测 {got[k]} / 登记 {want[k]} → {'一致' if got[k] == want[k] else '不一致'}")
    if got != want:
        raise CheckError("hash 与登记值不一致")


def check(pkg: str):
    if pkg in LOCK["packages"]:
        raise CheckError(f"{pkg} 带私有提示词，CI 不核对；请在有私有仓库副本的机器上用 tools/pkgbuild.py")
    if pkg in RETIRED:
        raise CheckError(f"{pkg} 已决定撤下（负责人 2026-12-17 14:18），CI 不再核对")
    if pkg not in packages():
        raise CheckError(f"{pkg} 不是本仓库的包目录")
    tmp = Path(tempfile.mkdtemp(prefix="mengos-ci-check-"))
    try:
        copy = tmp / pkg
        shutil.copytree(REPO / pkg, copy, ignore=_ignore)
        _verify(copy)
        # 测试在仓库里的包目录原地跑（有的测试用 git show main:… 对比上一版，要在 git 工作区里）；
        # 运行环境建在临时目录 (UV_PROJECT_ENVIRONMENT)，pytest 不写缓存，工作区不留 .venv
        root = REPO / pkg
        if (root / "pyproject.toml").is_file():
            env = dict(os.environ)
            env["UV_PROJECT_ENVIRONMENT"] = str(tmp / "venv")
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            _run(["uv", "sync", "--frozen", "--quiet"], root, env)
            if (root / "tests").is_dir():
                # 规范包的回放用例要用它所配的工具包 (清单 "for"，如 subcontract-bom 配 table) 的源码与依赖：
                # 源码按包仓布局从 ../<包> 找，依赖从那个包的 uv.lock 导出后一并装进本次运行环境
                extra = []
                manifest = json.loads((root / "mengos-package.json").read_text(encoding="utf-8"))
                for dep in manifest.get("for", []):
                    if (REPO / dep / "uv.lock").is_file():
                        req = tmp / f"req-{dep}.txt"
                        out = subprocess.run(["uv", "export", "--frozen", "--no-hashes", "--no-dev", "--no-emit-project",
                                              "--project", str(REPO / dep), "-o", str(req), "--quiet"], env=env)
                        if out.returncode != 0:
                            raise CheckError(f"导出 {dep} 的依赖失败")
                        extra += ["--with-requirements", str(req)]
                _run(["uv", "run", "--frozen", "--with", "pytest", *extra, "python", "-m", "pytest", "tests", "-q", "--tb=short",
                      "-p", "no:cacheprovider"], root, env)
            if (root / "tools" / "run_golden.py").is_file():
                _run(["uv", "run", "--frozen", "python", "tools/run_golden.py"], root, env)
        print(f"{pkg}: 核对通过")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "list":
        print(json.dumps(packages()))
        return
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        try:
            check(sys.argv[2])
        except CheckError as e:
            print(f"错误：{e}", file=sys.stderr)
            sys.exit(2)
        return
    print(__doc__, file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
