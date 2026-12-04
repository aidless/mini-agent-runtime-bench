"""Offline tests for the sandbox skip logic (tools/docker_sandbox.py).

R6/R7 曾经把「镜像不在本地」报成「隔离失效」——docker 会隐式 pull，卡满
20s 超时后返回 ok=False。这里钉住判据：

- daemon 在、镜像在  → 必须真跑（None）
- daemon 在、镜像缺  → SKIP，且原因里带 pull 命令
- daemon 不在        → SKIP，原因是 daemon 而不是镜像
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from docker_sandbox import DEFAULT_IMAGE, sandbox_skip_reason  # noqa: E402


def test_ready_when_daemon_and_image_present():
    assert sandbox_skip_reason(True, True) is None


def test_missing_image_is_skip_with_pull_command():
    reason = sandbox_skip_reason(True, False)
    assert reason is not None
    assert "docker pull" in reason
    assert DEFAULT_IMAGE in reason


def test_missing_daemon_blames_daemon_not_image():
    reason = sandbox_skip_reason(False, False)
    assert reason is not None
    assert "daemon" in reason
    assert "docker pull" not in reason
