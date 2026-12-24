from linux_cheat_manager.settings import DEFAULTS, load_settings, save_settings
from linux_cheat_manager.i18n import set_language, tr


def test_settings_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    settings = dict(DEFAULTS, theme="dark", language="zh_CN")
    save_settings(path, settings)
    assert load_settings(path) == settings


def test_translation():
    try:
        set_language("zh_CN")
        assert tr("Settings") == "设置"
        set_language("zh_TW")
        assert tr("Settings") == "設定"
    finally:
        set_language("en")
