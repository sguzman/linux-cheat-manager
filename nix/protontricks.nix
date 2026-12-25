{ pkgs }:
let
  # Keep the host GPU libraries read-only and scoped to the FHS runtime.
  # NixOS continues to use its /run/opengl-driver setup.
  steam = pkgs.steam.override {
    # Wine uses /tmp/.wine-UID for its server socket. A private /tmp creates
    # a separate server from the running Steam game and hides its processes.
    privateTmp = false;
    buildFHSEnv = args: pkgs.buildFHSEnv (args // {
      extraBwrapArgs = map
        (arg:
          if arg == "--bind /etc/zoneinfo /usr/share/zoneinfo"
          then "--ro-bind ${pkgs.tzdata}/share/zoneinfo /usr/share/zoneinfo"
          else arg)
        (args.extraBwrapArgs or [ ]) ++ [ "\"\${lcmGpuArgs[@]}\"" "\"\${lcmShmArgs[@]}\"" ];
    });
    extraPreBwrapCmds = ''
      lcmShmArgs=()
      # Wine may keep fsync memory in the running game's mount namespace.
      if [[ "''${LCM_WINESERVER_SHM:-}" =~ ^/proc/[0-9]+/root/dev/shm$ &&
            -d "''${LCM_WINESERVER_SHM:-}" ]]; then
        lcmShmArgs=(--bind "$LCM_WINESERVER_SHM" /dev/shm)
      fi
      lcmGpuArgs=()
      if [[ ! -e /run/opengl-driver/lib/libGLX_nvidia.so.0 &&
            -e /usr/lib/libGLX_nvidia.so.0 &&
            -f /usr/share/vulkan/icd.d/nvidia_icd.json ]]; then
        lcmGpuArgs=(
          --ro-bind /usr/lib /tmp/lcm-host-lib64
          --ro-bind-try /usr/lib32 /tmp/lcm-host-lib32
          --ro-bind /usr/share/vulkan/icd.d/nvidia_icd.json /tmp/lcm-nvidia-icd.json
        )
      fi
    '';
    extraProfile = builtins.readFile ./nvidia-profile.sh;
  };
in
pkgs.protontricks.override { inherit steam; }
