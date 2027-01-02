"""A1 结构判据的离线单测：造 fake 仓库集合，钉住"漂移必须报、不漂移必须静"。

check_gates.py 的 main() 依赖真实 git 仓库，没法在单测里造漂移。这里只测
抽出来的纯函数 file_set_drift()——它决定 A1 这条门在什么输入下变红。
"""
import sys
from pathlib import Path

from unittest import SkipTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from check_gates import EXPECTED, file_set_drift  # noqa: E402


def test_no_drift_returns_none():
    assert file_set_drift(["a.py", "b.md"], {"a.py", "b.md"}) is None


def test_extra_file_is_reported():
    msg = file_set_drift(["a.py", "b.md", "stray.txt"], {"a.py", "b.md"})
    assert msg == "A1 file set drift: extra=['stray.txt'] missing=[]"


def test_missing_file_is_reported():
    msg = file_set_drift(["a.py"], {"a.py", "b.md"})
    assert msg == "A1 file set drift: extra=[] missing=['b.md']"


def test_both_directions_sorted():
    msg = file_set_drift(["z.txt", "a.py"], {"a.py", "m.md"})
    assert msg == "A1 file set drift: extra=['z.txt'] missing=['m.md']"


def test_accepts_list_and_reports_duplicates_once():
    assert file_set_drift(["a.py", "a.py"], ["a.py"]) is None


def test_expected_has_no_duplicates_and_is_flat_strings():
    assert len(EXPECTED) == len(set(EXPECTED))
    assert all(isinstance(name, str) and not name.startswith("/") for name in EXPECTED)


def test_repo_expected_set_matches_tracked_files():
    """真仓库自检：EXPECTED 与实际 git 索引一致（这条就是 A1 的门内判据）。"""
    import subprocess

    repo = Path(__file__).resolve().parents[1]
    if not (repo / ".git").exists():
        raise SkipTest(
            "not a git checkout (tarball/export without .git); tracked-files check needs git index"
        )
    tracked = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True,
                             text=True, check=True).stdout.split()
    assert file_set_drift(tracked, EXPECTED) is None
