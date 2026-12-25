# Linux Cheat Manager

A Linux desktop trainer manager built on the Game Cheats Manager source, with
trainer integrations and Bottles support.
The original application is retained under `src/` for reference and further
porting. The Linux entry point is a separate PyQt6 frontend sharing the
`cheater/` provider code.

## Run with Nix

```sh
nix run github:sguzman/linux-cheat-manager
nix develop
nix flake check
```

For a local checkout, use `nix run .` and `nix develop`. The flake tracks
nixpkgs `release-26.11`. The committed `flake.lock` records the tested revision. Bottles must be installed separately, either with
`bottles-cli` on PATH or the Flatpak application
`com.usebottles.bottles`.

## Use with Bottles

1. Open the manager and select the native or Flatpak backend if auto detection
   chooses the wrong one.
2. Refresh bottles and select the bottle containing the game.
3. Optionally choose a saved Bottles program with **Choose Bottles program**.
4. Add a trusted trainer executable. The profile remembers its bottle and selected game.
5. Select the profile and use **Launch game** or **Launch trainer**. You can
   change the association with **Edit**. Right-click a search result or a saved
profile with a source URL to visit the source page or copy its link.

**Add native** registers a Linux executable for direct launch. It must already
have executable permissions. Compatibility with a Windows game running under
Bottles depends on the trainer.

Flatpak must be able to read the trainer path. If needed, grant access to the
specific trainer directory using Bottles' Flatpak filesystem permissions.
Windows trainers vary in Wine compatibility and may require the game and
trainer to share a process environment. A successful CLI invocation does not
verify trainer attachment or game compatibility. Only use trainers you trust.

Search **All providers** (the default), or select FLiNG or XiaoXing individually. Double-click a
result or select it and click **Download** to resolve and download a standalone
trainer automatically. If a result only offers WeMod or Cheat Engine, it is
excluded. Public ZIP/EXE links are supported.
Some providers require authentication or offer only cloud-share pages, which
cannot be downloaded automatically. FLiNG search uses a bundled offline catalog. Use **Refresh FLiNG index** to
request an updated catalog when the site permits access.
Select a FLiNG result and click **Download** to choose a release and save it
to the private trainer library under `$XDG_DATA_HOME/linux-cheat-manager/trainers`
(default `~/.local/share/linux-cheat-manager/trainers`). The manager validates
archive paths and size, keeps previous downloads, and never executes a download
automatically. If the site denies access, the download reports the error.

For other providers, use **Import archive** with a local ZIP or EXE, or
**Import direct link** with a public HTTPS ZIP/EXE URL obtained from the
provider. Login-protected pages and cloud-drive sharing links require the
provider's browser interface. Imported files do not receive automatic updates.

**Check update** lets you select another FLiNG release for a saved profile.
For a profile downloaded from the first listed release, **Edit** offers an
opt-in automatic update check on startup and every 24 hours. It follows the
first release on the source page and retains old files. Game-version
compatibility still needs your judgment. Encrypted ZIPs can require a password;
automatic updates cannot supply one.

## Steam and Proton

On x86-64, the default Nix package includes Protontricks for launching Windows
trainers in the selected Steam game's Proton prefix. The lighter
`#bottles` package omits Protontricks. The `#steam` package explicitly includes it.

1. Launch the Windows version of your game through Steam with Proton at least
   once to create its prefix.
2. Choose **Steam/Proton** as the launch target and refresh the Steam games list.
3. Select the game, then download a matching trainer or use **Add trainer**.
4. Select the saved profile and click **Launch game** to start it through Steam.
5. Once in-game, click **Launch trainer**.
6. If the trainer reports that the game is missing, select the profile and use
   **Check game visibility** while the game is running. Enter the Windows
   executable name or leave it blank to inspect the process list.

The trainer must match the Windows game version and support Wine/Proton.
The visibility check lists processes from the selected Proton prefix. A visible
process still does not establish that the trainer supports the game build.
The Nix Protontricks runtime shares the host temporary directory so Wine can
connect to the running game’s Wine server. Launching successfully does not
guarantee attachment. Use trainers in offline
single-player games. The manager does not bypass anti-cheat.

The manager detects standard Steam libraries and `STEAM_DIR`. Custom
`STEAM_COMPAT_DATA_PATH` overrides and Flatpak sandbox permissions may require
additional configuration. Steam must be installed separately. Native Steam is
the recommended setup for the Nix Protontricks launcher.

The Nix package supplies timezone data inside the Steam runtime for distributions
without `/etc/zoneinfo`. No host system directory changes are required.

On non-NixOS NVIDIA hosts with the Arch-style driver layout, the Protontricks
runtime uses read-only host NVIDIA libraries and the host Vulkan ICD. NixOS
continues to use its configured GPU driver paths. Other driver layouts may need
separate configuration.

## Preferences

**Settings** provides a system, light or dark theme, English and Simplified or
Traditional Chinese interface labels, and the default Bottles backend. Restart
to apply theme and language changes. Settings are stored under the XDG config
directory. Provider search results and external tool messages retain their
original language. Profiles are stored under
`$XDG_CONFIG_HOME/linux-cheat-manager/profiles.json` (default
`~/.config/linux-cheat-manager/profiles.json`).

## Development

```sh
nix develop
python -m pytest tests
python -c 'from linux_cheat_manager.gui import main; main()'
```

## Upstream and scope

The baseline is [98d2e54](https://github.com/sguzman/Game-Cheats-Manager/commit/98d2e54982f9c39d7f2366d01734ff7ad8446357).
It includes the original Windows UI, providers, assets and tests. The
Windows release deployment workflow is archived under `docs/upstream/` and
is inactive. The bundled background MIDI is omitted. Legacy Windows-only
features and third-party binaries are retained for reference and are not
used by the Linux package. The upstream license is in `LICENSE.txt`.

The repository's `LICENSE` contains the original MIT notice for the new
project scaffold. Upstream code remains subject to `LICENSE.txt` (GPLv3);
the combined application is distributed under GPLv3. Third-party assets
retain their respective notices and terms.
