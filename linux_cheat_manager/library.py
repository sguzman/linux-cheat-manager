"""Local trainer profiles stored under the XDG configuration directory."""
import json
import os
from pathlib import Path
import tempfile


def profile_path():
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linux-cheat-manager" / "profiles.json"


def load_profiles(path):
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(
        isinstance(p, dict)
        and all(isinstance(p.get(k), str) for k in ("name", "executable", "bottle"))
        and isinstance(p.get("game", ""), str)
        and p.get("backend", "bottles") in ("bottles", "native", "steam")
        and all(isinstance(p.get(k, ""), str) for k in ("source_page", "source_url", "web_url", "steam_appid"))
        and (p.get("backend") != "steam" or p.get("steam_appid", "").isdigit())
        and all(isinstance(p.get(k, False), bool) for k in ("latest", "auto_update"))
        for p in data
    ):
        raise ValueError("Invalid trainer profile file")
    return data


def save_profiles(path, profiles):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(profiles, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
