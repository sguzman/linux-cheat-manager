"""Launch an explicitly selected Linux executable without a shell."""
import os
from pathlib import Path
import subprocess


def launch_native(executable):
    path = Path(executable).expanduser()
    if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Select an absolute path to an executable Linux file.")
    try:
        return subprocess.Popen([str(path)], cwd=path.parent)
    except OSError as exc:
        raise ValueError(f"Could not launch native trainer: {exc}") from exc
