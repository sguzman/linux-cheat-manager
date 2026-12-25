# Linux port status

| Feature | State |
| --- | --- |
| Bottles native and Flatpak discovery | Implemented |
| Associate and launch a Bottles game and trainer | Implemented |
| Edit, remove and persist profiles | Implemented |
| Linux-native trainer launch | Implemented |
| MrAntiFun, FLiNG and XiaoXing source search | Implemented; FLiNG uses a bundled offline catalog |
| FLiNG download and version selection | Implemented for accessible official ZIP/EXE links |
| FLiNG update checks | Manual and opt-in automatic checks of the first listed release |
| Other providers' downloads | Local ZIP/EXE and user-supplied public HTTPS direct links; authenticated/cloud-drive pages require browser handling |
| Themes and localization | System/light/dark; English and Chinese UI labels |
| Nix packaging | Flake and CI checks |
| Live game attachment | Unverified on a real game installation |

The original Windows UI remains in `src/` as an unshipped upstream reference.
Trainer compatibility depends on the bottle and installed runtime versions.
