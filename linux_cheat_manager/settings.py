"""User preferences and desktop appearance."""
import json
import os
from pathlib import Path
import tempfile

from PyQt6.QtGui import QColor, QPalette

DEFAULTS = {
    "theme": "system",
    "language": "en",
    "bottles_mode": "auto",
    "wemod_program": "WeMod",
    "cheat_engine_program": "Cheat Engine",
}


def settings_path():
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linux-cheat-manager/settings.json"


def load_settings(path):
    if not path.exists():
        return DEFAULTS.copy()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Invalid settings file")
    result = DEFAULTS.copy()
    result.update({key: value for key, value in data.items() if key in DEFAULTS and isinstance(value, str)})
    for key, allowed in (("theme", ("system", "light", "dark")), ("language", ("en", "zh_CN", "zh_TW")),
                         ("bottles_mode", ("auto", "native", "flatpak"))):
        if result[key] not in allowed:
            result[key] = DEFAULTS[key]
    return result


def save_settings(path, settings):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(settings, stream, indent=2)
            stream.write("\n")
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def apply_theme(app, theme):
    if theme == "system":
        return
    app.setStyle("Fusion")
    palette = QPalette()
    colors = {
        "dark": ("#292b30", "#35383e", "#202227", "#eeeeee", "#4386df"),
        "light": ("#efefef", "#ffffff", "#ffffff", "#202124", "#286ac5"),
    }
    window, base, button, text, highlight = colors[theme]
    for role, color in (
        (QPalette.ColorRole.Window, window), (QPalette.ColorRole.Base, base),
        (QPalette.ColorRole.AlternateBase, window), (QPalette.ColorRole.Button, button),
        (QPalette.ColorRole.WindowText, text), (QPalette.ColorRole.Text, text),
        (QPalette.ColorRole.ButtonText, text), (QPalette.ColorRole.ToolTipBase, base),
        (QPalette.ColorRole.ToolTipText, text), (QPalette.ColorRole.Highlight, highlight),
        (QPalette.ColorRole.HighlightedText, "#ffffff"),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
