{ pkgs }:
let
  # Keep the host GPU libraries read-only and scoped to the FHS runtime.
  # NixOS continues to use its /run/opengl-driver setup.
  steam = pkgs.steam.override {
    buildFHSEnv = args: pkgs.buildFHSEnv (args // {
      extraBwrapArgs = map
        (arg:
          if arg == "--bind /etc/zoneinfo /usr/share/zoneinfo"
          then "--ro-bind ${pkgs.tzdata}/share/zoneinfo /usr/share/zoneinfo"
          else arg)
        (args.extraBwrapArgs or [ ]) ++ [ "\"\${lcmGpuArgs[@]}\"" ];
    });
    extraPreBwrapCmds = ''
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
