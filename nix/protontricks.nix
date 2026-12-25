{ pkgs }:
let
  # nixpkgs' Steam FHS wrapper binds /etc/zoneinfo unconditionally.
  # Arch and other non-NixOS hosts may only have /usr/share/zoneinfo.
  steam = pkgs.steam.override {
    buildFHSEnv = args: pkgs.buildFHSEnv (args // {
      extraBwrapArgs = map
        (arg:
          if arg == "--bind /etc/zoneinfo /usr/share/zoneinfo"
          then "--ro-bind ${pkgs.tzdata}/share/zoneinfo /usr/share/zoneinfo"
          else arg)
        (args.extraBwrapArgs or [ ]);
    });
  };
in
pkgs.protontricks.override { inherit steam; }
