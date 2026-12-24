from unittest.mock import patch

import pytest

from linux_cheat_manager.native import launch_native


def test_native_requires_absolute_executable(tmp_path):
    path = tmp_path / "trainer"
    path.write_text("test")
    path.chmod(0o644)
    with pytest.raises(ValueError):
        launch_native(path)
    with pytest.raises(ValueError):
        launch_native("relative")


def test_native_launch_uses_no_shell(tmp_path):
    path = tmp_path / "trainer with spaces"
    path.write_text("test")
    path.chmod(0o755)
    with patch("subprocess.Popen") as launch:
        launch_native(path)
        launch.assert_called_once_with([str(path)], cwd=path.parent)
