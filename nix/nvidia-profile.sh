# Sourced inside the Steam FHS environment on non-NixOS NVIDIA hosts.
if [[ -f /tmp/lcm-nvidia-icd.json && -e /tmp/lcm-host-lib64/libGLX_nvidia.so.0 ]]; then
  lcm_gpu_dir="$(mktemp -d /tmp/lcm-nvidia.XXXXXXXX)"
  mkdir -p "$lcm_gpu_dir/lib64" "$lcm_gpu_dir/lib32"
  for lcm_arch in 64 32; do
    for lcm_lib in /tmp/lcm-host-lib"$lcm_arch"/libGLX_nvidia.so* \
                   /tmp/lcm-host-lib"$lcm_arch"/libEGL_nvidia.so* \
                   /tmp/lcm-host-lib"$lcm_arch"/libGLES*_nvidia.so* \
                   /tmp/lcm-host-lib"$lcm_arch"/libnvidia*; do
      [[ -e "$lcm_lib" ]] || continue
      ln -s "$lcm_lib" "$lcm_gpu_dir/lib$lcm_arch/"
    done
  done
  export LD_LIBRARY_PATH="$lcm_gpu_dir/lib64:$lcm_gpu_dir/lib32${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export VK_ICD_FILENAMES=/tmp/lcm-nvidia-icd.json
  export VK_DRIVER_FILES=/tmp/lcm-nvidia-icd.json
  unset lcm_gpu_dir lcm_arch lcm_lib
fi
