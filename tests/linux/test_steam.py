from pathlib import Path
from unittest.mock import patch

import pytest

from linux_cheat_manager import steam


def make_library(root, extra):
    (root / "steamapps").mkdir(parents=True)
    (extra / "steamapps").mkdir(parents=True)
    (root / "steamapps/libraryfolders.vdf").write_text(
        '"libraryfolders" { "0" { "path" "' + str(root) + '" } "1" { "path" "' + str(extra) + '" } }'
    )
    (extra / "steamapps/appmanifest_123.acf").write_text(
        '"AppState" { "appid" "123" "name" "Example Game" "StateFlags" "4" }'
    )


def test_discovery_and_prefix(tmp_path):
    root, extra = tmp_path / "Steam", tmp_path / "Library"
    make_library(root, extra)
    games = steam.discover_games([root])
    assert len(games) == 1
    assert games[0].name == "Example Game" and not games[0].proton_ready
    games[0].prefix.mkdir(parents=True)
    assert steam.find_game("123", [root]).proton_ready


def test_malformed_and_uninstalled_manifests_are_skipped(tmp_path):
    root = tmp_path / "Steam"
    (root / "steamapps").mkdir(parents=True)
    (root / "steamapps/appmanifest_1.acf").write_text('"AppState" {')
    (root / "steamapps/appmanifest_2.acf").write_text(
        '"AppState" { "appid" "2" "name" "Missing" "StateFlags" "0" }'
    )
    assert steam.discover_games([root]) == []


def test_launch_trainer_uses_matching_appid_and_root(tmp_path):
    root, extra = tmp_path / "Steam", tmp_path / "Library"
    make_library(root, extra)
    (extra / "steamapps/compatdata/123/pfx").mkdir(parents=True)
    exe = tmp_path / "Trainer One.exe"
    exe.write_bytes(b"MZ")
    game = steam.find_game("123", [root])
    with patch.object(steam, "find_game", return_value=game), \
         patch.object(steam, "launch_log_directory", return_value=tmp_path / "logs"), \
         patch.object(steam.shutil, "which", return_value="/bin/protontricks-launch"), \
         patch.object(steam.subprocess, "Popen") as popen:
        launch = steam.launch_trainer("123", exe)
    assert "launch diagnostics: no-bwrap" in launch.log_path.read_text()
    assert launch.process is popen.return_value
    assert popen.call_args.args[0] == ["/bin/protontricks-launch", "--no-bwrap", "--appid", "123", str(exe)]
    assert popen.call_args.kwargs["env"]["STEAM_DIR"] == str(root)


def test_uninitialized_prefix_and_missing_launcher(tmp_path):
    root, extra = tmp_path / "Steam", tmp_path / "Library"
    make_library(root, extra)
    game = steam.find_game("123", [root])
    with patch.object(steam, "find_game", return_value=game):
        with pytest.raises(steam.SteamError, match="Proton"):
            steam.launch_trainer("123", tmp_path / "a.exe")
        game.prefix.mkdir(parents=True)
        exe = tmp_path / "a.exe"
        exe.write_bytes(b"MZ")
        with patch.object(steam.shutil, "which", return_value=None):
            with pytest.raises(steam.SteamError, match="Protontricks"):
                steam.launch_trainer("123", exe)


def test_launch_game_uses_steam(tmp_path):
    game = steam.SteamGame("123", "Game", tmp_path / "Steam", tmp_path / "pfx")
    with patch.object(steam, "find_game", return_value=game), \
         patch.object(steam.shutil, "which", return_value="/bin/steam"), \
         patch.object(steam.subprocess, "Popen") as popen:
        steam.launch_game("123")
    assert popen.call_args.args[0] == ["steam", "-applaunch", "123"]


def test_steam_target_is_saved_with_profile(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from linux_cheat_manager.gui import ManagerWindow
    from linux_cheat_manager.settings import DEFAULTS

    app = QApplication.instance() or QApplication([])
    game = steam.SteamGame("123", "Example Game", tmp_path, tmp_path / "pfx")
    with patch.object(ManagerWindow, "refresh"), \
         patch("linux_cheat_manager.gui.load_profiles", return_value=[]), \
         patch.object(steam, "discover_games", return_value=[game]):
        window = ManagerWindow(DEFAULTS.copy())
        window.target.setCurrentText("Steam/Proton")
        assert window.current_target() == "steam:123"
        fields = window.target_fields(window.current_target())
        assert fields == {"backend": "steam", "bottle": "", "steam_appid": "123", "game": "Example Game"}
        window.close()
        app.processEvents()


def test_launch_log_monitor_reports_exit(tmp_path):
    import os
    from unittest.mock import MagicMock
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from linux_cheat_manager.gui import ManagerWindow
    from linux_cheat_manager.settings import DEFAULTS

    app = QApplication.instance() or QApplication([])
    with patch.object(ManagerWindow, "refresh"), \
         patch("linux_cheat_manager.gui.load_profiles", return_value=[]):
        window = ManagerWindow(DEFAULTS.copy())
    process = MagicMock()
    process.poll.return_value = 0
    window.steam_launches = [steam.TrainerLaunch(process, tmp_path / "launch.log")]
    window.check_steam_launches()
    assert not window.steam_launches
    assert "exited" in window.statusBar().currentMessage()
    window.close()
    app.processEvents()


def test_visible_processes_checks_selected_proton_prefix(tmp_path):
    import subprocess

    game = steam.SteamGame("123", "Game", tmp_path, tmp_path / "pfx")
    game.prefix.mkdir()
    result = subprocess.CompletedProcess([], 0, '"GTA5_Enhanced.exe","123"\n"explorer.exe","4"\n', "")
    with patch.object(steam, "find_game", return_value=game), \
         patch.object(steam.shutil, "which", return_value="/bin/protontricks"), \
         patch.object(steam.subprocess, "run", return_value=result) as run:
        assert steam.visible_processes("123") == ["explorer.exe", "GTA5_Enhanced.exe"]
    assert run.call_args.args[0] == ["/bin/protontricks", "--no-bwrap", "-c", "wine tasklist /fo csv /nh", "123"]
    assert run.call_args.kwargs["env"]["STEAM_DIR"] == str(tmp_path)


def test_visible_processes_reports_failed_check(tmp_path):
    import subprocess

    game = steam.SteamGame("123", "Game", tmp_path, tmp_path / "pfx")
    game.prefix.mkdir()
    result = subprocess.CompletedProcess([], 1, "", "runtime failed")
    with patch.object(steam, "find_game", return_value=game), \
         patch.object(steam.shutil, "which", return_value="/bin/protontricks"), \
         patch.object(steam.subprocess, "run", return_value=result):
        with pytest.raises(steam.SteamError, match="runtime failed"):
            steam.visible_processes("123")


def test_proton_environment_matches_existing_fsync(tmp_path, monkeypatch):
    prefix = tmp_path / "pfx"
    prefix.mkdir()
    shm = tmp_path / "shm"
    shm.mkdir()
    game = steam.SteamGame("123", "Game", tmp_path, prefix)
    monkeypatch.setenv("WINEFSYNC", "1")
    assert steam.proton_environment(game, shm)["WINEFSYNC"] == "0"
    (shm / f"wine-{prefix.stat().st_ino:x}-fsync").touch()
    monkeypatch.setenv("WINEFSYNC", "0")
    env = steam.proton_environment(game, shm)
    assert env["WINEFSYNC"] == "1"
    assert env["STEAM_DIR"] == str(tmp_path)


def test_proton_environment_uses_wineserver_shared_mount(tmp_path):
    prefix = tmp_path / "pfx"
    prefix.mkdir()
    shm = tmp_path / "shm"
    shm.mkdir()
    proc = tmp_path / "proc"
    server = proc / "123"
    server.mkdir(parents=True)
    (server / "comm").write_text("wineserver\n")
    (server / "environ").write_bytes(b"WINEPREFIX=" + bytes(prefix) + b"\0")
    server_shm = server / "root/dev/shm"
    server_shm.mkdir(parents=True)
    (server_shm / f"wine-{prefix.stat().st_ino:x}-fsync").touch()
    game = steam.SteamGame("123", "Game", tmp_path, prefix)
    env = steam.proton_environment(game, shm, proc)
    assert env["WINEFSYNC"] == "1"
    assert env["LCM_WINESERVER_SHM"] == str(server_shm)
