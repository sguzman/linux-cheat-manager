import pytest

from linux_cheat_manager.library import load_profiles, save_profiles


def test_roundtrip(tmp_path):
    path = tmp_path / "config" / "profiles.json"
    profiles = [{"name": "Trainer", "bottle": "Game", "executable": "/tmp/trainer.exe"}]
    assert load_profiles(path) == []
    save_profiles(path, profiles)
    assert load_profiles(path) == profiles


def test_invalid_file_is_rejected(tmp_path):
    path = tmp_path / "profiles.json"
    path.write_text('{"bad": true}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_profiles(path)
