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


def test_programs_and_game_launch():
    backend = Bottles("native")
    with patch("subprocess.run") as run:
        run.return_value.stdout = json.dumps([
            {"name": "Game", "removed": None},
            {"name": "Hidden", "removed": True},
            {"name": "Utility"},
        ])
        assert backend.programs("Bottle") == ["Game", "Utility"]
        assert run.call_args.args[0] == ["bottles-cli", "--json", "programs", "-b", "Bottle"]
    with patch("subprocess.Popen") as popen:
        backend.launch_program("Bottle", "Game")
        assert popen.call_args.args[0] == ["bottles-cli", "run", "-b", "Bottle", "-p", "Game"]


def test_invalid_program_list():
    with patch("subprocess.run") as run:
        run.return_value.stdout = '{"unexpected": true}'
        with pytest.raises(BottlesError):
            Bottles("native").programs("Bottle")


def test_launch_table_argument_is_one_argument():
    with patch("subprocess.Popen") as popen:
        Bottles("native").launch_program("Game", "Cheat Engine", [r"Z:\games\table.CT"])
    assert popen.call_args.args[0] == [
        "bottles-cli", "run", "-b", "Game", "-p", "Cheat Engine", "--", r"Z:\games\table.CT"
    ]
