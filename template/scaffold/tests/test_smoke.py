"""最小冒烟测试：项目内 memtrace CLI 可运行。"""

import os
import subprocess
import sys
from pathlib import Path


def test_memtrace_cli() -> None:
    """项目内 CLI 输出版本，且能读取已初始化的任务根。"""
    root = Path(__file__).resolve().parents[1]
    source = root / "src"
    sys.path.insert(0, str(source))
    try:
        from memtrace import __version__
    finally:
        sys.path.pop(0)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(source)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    version = subprocess.run(
        [sys.executable, "-m", "memtrace", "--version"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert version.returncode == 0, version.stderr
    assert version.stdout.strip() == f"memtrace {__version__}"

    listing = subprocess.run(
        [sys.executable, "-m", "memtrace", "read", "--list"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert listing.returncode == 0, listing.stderr
    assert "（无任务）" in listing.stdout
