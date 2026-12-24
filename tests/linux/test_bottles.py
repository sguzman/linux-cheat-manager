import json
import subprocess
from unittest.mock import patch

import pytest

from linux_cheat_manager.bottles import Bottles, BottlesError


def test_list_dict_and_launch():
    backend = Bottles("flatpak")
    with patch("subprocess.run") as run:
        run.return_value.stdout = json.dumps({"Game": {}, "Other": {}})
        assert backend.bottles() == ["Game", "Other"]
        assert run.call_args.args[0][-3:] == ["--json", "list", "bottles"]
    with patch("subprocess.Popen") as popen:
        backend.launch("Game", "/home/user/Trainer One.exe")
        assert popen.call_args.args[0][-5:] == ["run", "-b", "Game", "-e", "/home/user/Trainer One.exe"]


def test_bad_response_is_reported():
    with patch("subprocess.run") as run:
        run.return_value.stdout = "not json"
        with pytest.raises(BottlesError):
            Bottles("native").bottles()


def test_cli_failure_is_reported():
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("bottles-cli", 30)):
        with pytest.raises(BottlesError):
            Bottles("native").bottles()
