# Linux Cheat Manager

A Linux desktop trainer manager built on the Game Cheats Manager source and the
MrAntiFun integration from [the fork](https://github.com/sguzman/Game-Cheats-Manager).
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
nixpkgs `release-26.11`. Run `nix flake lock` in a checkout to record a revision. Bottles must be installed separately, either with
`bottles-cli` on PATH or the Flatpak application
`com.usebottles.bottles`.

## Use with Bottles

1. Open the manager and select the native or Flatpak backend if auto detection
   chooses the wrong one.
2. Refresh bottles and select the bottle containing the game.
3. Add a trusted trainer executable. The profile remembers its bottle.
4. Select the profile and launch it through Bottles.

Flatpak must be able to read the trainer path. If needed, grant access to the
specific trainer directory using Bottles' Flatpak filesystem permissions.
Windows trainers vary in Wine compatibility and may require the game and
trainer to share a process environment. A successful CLI invocation does not
verify trainer attachment or game compatibility. Only use trainers you trust.

The MrAntiFun search opens source pages in your browser. It does not download
or execute search results automatically. Profiles are stored under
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
