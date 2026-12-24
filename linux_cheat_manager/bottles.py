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

    def _json(self, arguments):
        try:
            result = subprocess.run(
                self.command + ["--json"] + arguments,
                capture_output=True, text=True, timeout=30, check=True,
            )
            return json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            detail = getattr(exc, "stderr", None) or str(exc)
            raise BottlesError(f"Bottles command failed: {detail}") from exc

    def bottles(self):
        data = self._json(["list", "bottles"])
        if isinstance(data, dict):
            return sorted(data)
        if isinstance(data, list) and all(isinstance(x, str) for x in data):
            return sorted(data)
        raise BottlesError("Unexpected bottle list format")

    def programs(self, bottle):
        if not bottle:
            raise BottlesError("Select a bottle first.")
        data = self._json(["programs", "-b", bottle])
        if not isinstance(data, list) or not all(
            isinstance(p, dict) and isinstance(p.get("name"), str) for p in data
        ):
            raise BottlesError("Unexpected Bottles program list format")
        return sorted({p["name"] for p in data if p["name"] and not p.get("removed")})

    def launch_program(self, bottle, program, arguments=()):
        if not bottle or not program:
            raise BottlesError("Select a bottle and a program first.")
        try:
            command = self.command + ["run", "-b", bottle, "-p", program]
            if arguments:
                command += ["--", *arguments]
            return subprocess.Popen(command)
        except OSError as exc:
            raise BottlesError(f"Could not launch Bottles: {exc}") from exc

    def launch(self, bottle, executable):
        if not bottle or not executable:
            raise BottlesError("Select a bottle and a trainer first.")
        try:
            return subprocess.Popen(self.command + ["run", "-b", bottle, "-e", executable])
        except OSError as exc:
            raise BottlesError(f"Could not launch Bottles: {exc}") from exc
