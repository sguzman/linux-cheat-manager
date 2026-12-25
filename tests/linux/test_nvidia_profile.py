import os
from pathlib import Path
import subprocess


PROFILE = Path(__file__).resolve().parents[2] / "nix/nvidia-profile.sh"


def test_host_nvidia_profile_uses_only_driver_libraries(tmp_path):
    script = tmp_path / "profile.sh"
    script.write_text(PROFILE.read_text().replace("/tmp/", str(tmp_path) + "/"))
    (tmp_path / "lcm-nvidia-icd.json").write_text("{}")
    for arch in ("64", "32"):
        directory = tmp_path / ("lcm-host-lib" + arch)
        directory.mkdir()
        (directory / "libGLX_nvidia.so.0").write_text("driver")
        (directory / "libnvidia-glcore.so.1").write_text("driver")
        (directory / "libc.so.6").write_text("host libc")
    env = dict(os.environ, LD_LIBRARY_PATH="/existing")
    output = subprocess.check_output(
        ["bash", "-c", 'source "$1"; printf "%s\\n%s\\n" "$LD_LIBRARY_PATH" "$VK_DRIVER_FILES"', "_", str(script)],
        env=env, text=True,
    ).splitlines()
    paths = output[0].split(":")
    assert paths[-1] == "/existing"
    assert output[1] == str(tmp_path / "lcm-nvidia-icd.json")
    assert all((Path(path) / "libGLX_nvidia.so.0").is_symlink() for path in paths[:2])
    assert all(not (Path(path) / "libc.so.6").exists() for path in paths[:2])


def test_profile_leaves_other_hosts_alone(tmp_path):
    script = tmp_path / "profile.sh"
    script.write_text(PROFILE.read_text().replace("/tmp/", str(tmp_path) + "/"))
    output = subprocess.check_output(
        ["bash", "-c", 'source "$1"; printf "%s" "$LD_LIBRARY_PATH"', "_", str(script)],
        env=dict(os.environ, LD_LIBRARY_PATH="/existing"), text=True,
    )
    assert output == "/existing"
