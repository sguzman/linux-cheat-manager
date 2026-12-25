"""Discover Steam libraries and launch trainers in the matching Proton prefix."""
from dataclasses import dataclass
import os
import csv
import io
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


class SteamError(RuntimeError):
    pass


def read_vdf(path):
    """Read the quoted-key/value subset of Valve KeyValues used by manifests."""
    text = re.sub(r"(?m)^\s*//.*$", "", path.read_text(encoding="utf-8-sig"))
    tokens = iter(re.findall(r'"(?:\\.|[^"\\])*"|[{}]', text))

    def unquote(token):
        if not token.startswith('"'):
            raise ValueError("Invalid VDF key or value")
        return re.sub(r'\\(["\\])', r'\1', token[1:-1])

    def parse(nested=False):
        result = {}
        for token in tokens:
            if token == "}":
                if nested:
                    return result
                raise ValueError("Unexpected VDF closing brace")
            key = unquote(token).casefold()
            value = next(tokens, None)
            if value is None:
                raise ValueError("Incomplete VDF")
            result[key] = parse(True) if value == "{" else unquote(value)
        if nested:
            raise ValueError("Unclosed VDF")
        return result

    return parse()


@dataclass(frozen=True)
class SteamGame:
    appid: str
    name: str
    root: Path
    prefix: Path

    @property
    def proton_ready(self):
        return self.prefix.is_dir()


def steam_roots():
    home = Path.home()
    candidates = [
        Path(os.environ["STEAM_DIR"]).expanduser()
    ] if os.environ.get("STEAM_DIR") else []
    candidates += [
        home / ".local/share/Steam", home / ".steam/steam",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    ]
    roots = []
    for path in candidates:
        path = path.resolve()
        if (path / "steamapps").is_dir() and path not in roots:
            roots.append(path)
    return roots


def discover_games(roots=None):
    games = {}
    for root in steam_roots() if roots is None else roots:
        libraries = [root]
        folders = root / "steamapps/libraryfolders.vdf"
        try:
            data = read_vdf(folders).get("libraryfolders", {})
            for key, entry in data.items():
                if key.isdigit():
                    location = entry.get("path") if isinstance(entry, dict) else entry
                    if isinstance(location, str) and location:
                        libraries.append(Path(location))
        except (OSError, ValueError):
            pass
        for library in dict.fromkeys(p.resolve() for p in libraries):
            for manifest in (library / "steamapps").glob("appmanifest_*.acf"):
                try:
                    state = read_vdf(manifest).get("appstate", {})
                    appid, name = state.get("appid", ""), state.get("name", "")
                    if not isinstance(appid, str) or not appid.isdigit() or not isinstance(name, str) or not name:
                        continue
                    flags = state.get("stateflags")
                    if flags is not None and (not flags.isdigit() or not (int(flags) & 4)):
                        continue
                    prefix = library / "steamapps/compatdata" / appid / "pfx"
                    games.setdefault(appid, SteamGame(appid, name, root, prefix))
                except (OSError, ValueError):
                    continue
    return sorted(games.values(), key=lambda game: game.name.casefold())


def find_game(appid, roots=None):
    if not isinstance(appid, str) or not appid.isdigit():
        raise SteamError("A valid Steam App ID is required.")
    for game in discover_games(roots):
        if game.appid == appid:
            return game
    raise SteamError("Steam game was not found. Refresh the Steam library.")


@dataclass
class TrainerLaunch:
    process: subprocess.Popen
    log_path: Path


def launch_log_directory():
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "linux-cheat-manager/logs"


def proton_environment(game, shm_dir=Path("/dev/shm"), proc_dir=Path("/proc")):
    """Locate the fsync file in the running prefix's wineserver mount namespace."""
    env = dict(os.environ, STEAM_DIR=str(game.root))
    env.pop("LCM_WINESERVER_SHM", None)
    try:
        inode = game.prefix.stat().st_ino
        filename = f"wine-{inode:x}-fsync"
        shared = (shm_dir / filename).exists()
        if not shared:
            for process in proc_dir.iterdir():
                if not process.name.isdecimal():
                    continue
                try:
                    if not (process / "comm").read_text().strip().startswith("wineserver"):
                        continue
                    entries = (process / "environ").read_bytes().split(b"\0")
                    prefix = str(game.prefix)
                    if not any(entry.startswith(b"WINEPREFIX=") and
                               os.path.realpath(os.fsdecode(entry[11:])) == os.path.realpath(prefix)
                               for entry in entries):
                        continue
                    candidate = process / "root/dev/shm"
                    if (candidate / filename).exists():
                        env["LCM_WINESERVER_SHM"] = str(candidate)
                        shared = True
                        break
                except (OSError, ValueError):
                    continue
    except OSError as exc:
        raise SteamError(f"Could not inspect the Proton prefix: {exc}") from exc
    env["WINEFSYNC"] = "1" if shared else "0"
    return env


def launch_trainer(appid, executable):
    game = find_game(appid)
    if not game.proton_ready:
        raise SteamError("Launch this game through Proton in Steam once to create its prefix.")
    if not Path(executable).is_file():
        raise SteamError("The trainer executable was not found.")
    launcher = shutil.which("protontricks-launch")
    if not launcher:
        raise SteamError("Protontricks is missing. Run the Nix #steam package or install protontricks-launch.")
    env = proton_environment(game)
    try:
        directory = launch_log_directory()
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                         prefix=f"steam-{appid}-", suffix=".log", delete=False) as log:
            path = Path(log.name)
            log.write(f"Linux Cheat Manager launch diagnostics: no-bwrap, "
                      f"WINEFSYNC={env['WINEFSYNC']}, prefix={game.prefix}, "
                      f"server_shm={env.get('LCM_WINESERVER_SHM', 'host')}\n")
            log.flush()
            process = subprocess.Popen(
                [launcher, "--no-bwrap", "--appid", appid, str(Path(executable).resolve())],
                env=env, stdout=log, stderr=subprocess.STDOUT,
            )
        return TrainerLaunch(process, path)
    except OSError as exc:
        raise SteamError(f"Could not launch Protontricks: {exc}") from exc


def visible_processes(appid):
    """List Windows processes from the same Proton environment used for trainers."""
    game = find_game(appid)
    if not game.proton_ready:
        raise SteamError("Launch the game through Proton once to create its prefix.")
    launcher = shutil.which("protontricks")
    if not launcher:
        raise SteamError("Protontricks is missing. Use the Nix Steam package.")
    try:
        result = subprocess.run(
            [launcher, "--no-bwrap", "-c", "wine tasklist /fo csv /nh", appid],
            env=proton_environment(game),
            capture_output=True, text=True, timeout=90, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SteamError(f"Could not check Proton processes: {exc}") from exc
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-4000:]
        raise SteamError(f"Proton process check failed ({result.returncode}): {detail}")
    processes = set()
    for row in csv.reader(io.StringIO(result.stdout)):
        if row and row[0].strip().lower().endswith(".exe"):
            processes.add(row[0].strip())
    if not processes:
        raise SteamError("Proton returned no process list. " + result.stderr.strip()[-2000:])
    return sorted(processes, key=str.casefold)


def launch_game(appid):
    game = find_game(appid)
    flatpak_root = ".var/app/com.valvesoftware.Steam/" in str(game.root)
    if flatpak_root and shutil.which("flatpak"):
        command = ["flatpak", "run", "com.valvesoftware.Steam", "-applaunch", appid]
    elif shutil.which("steam"):
        command = ["steam", "-applaunch", appid]
    else:
        raise SteamError("Steam is not available on PATH.")
    try:
        return subprocess.Popen(command)
    except OSError as exc:
        raise SteamError(f"Could not launch Steam: {exc}") from exc
