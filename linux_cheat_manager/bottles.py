"""Bottles CLI adapter. Commands are passed as argument lists."""
import json
import shutil
import subprocess


class BottlesError(RuntimeError):
    pass


class Bottles:
    def __init__(self, mode="auto"):
        if mode not in ("auto", "native", "flatpak"):
            raise ValueError("Unknown Bottles mode")
        if mode == "native" or (mode == "auto" and shutil.which("bottles-cli")):
            self.command = ["bottles-cli"]
        elif mode == "flatpak" or (mode == "auto" and shutil.which("flatpak")):
            self.command = ["flatpak", "run", "--command=bottles-cli", "com.usebottles.bottles"]
        else:
            raise BottlesError("Install Bottles or make bottles-cli available.")

    def bottles(self):
        try:
            result = subprocess.run(
                self.command + ["--json", "list", "bottles"],
                capture_output=True, text=True, timeout=30, check=True,
            )
            data = json.loads(result.stdout)
            if isinstance(data, dict):
                return sorted(data)
            if isinstance(data, list) and all(isinstance(x, str) for x in data):
                return sorted(data)
            raise ValueError("Unexpected bottle list format")
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            detail = getattr(exc, "stderr", None) or str(exc)
            raise BottlesError(f"Could not list bottles: {detail}") from exc

    def launch(self, bottle, executable):
        if not bottle or not executable:
            raise BottlesError("Select a bottle and a trainer first.")
        try:
            return subprocess.Popen(self.command + ["run", "-b", bottle, "-e", executable])
        except OSError as exc:
            raise BottlesError(f"Could not launch Bottles: {exc}") from exc
