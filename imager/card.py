import os
import shlex
import shutil
import struct
import sys
from pathlib import Path

from pyfatfs.PyFat import PyFat
from pyfatfs.PyFatFS import PyFatFS

from imager import WORK, fetch, run, say
from imager.debian import boot_files, find_packages, initramfs
from imager.releases import Release

GITHUB = "https://codeload.github.com/omni-drive/omni-drive/tar.gz"
BASE = "https://raw.githubusercontent.com/debuerreotype/docker-debian-artifacts/dist-arm64v8/trixie/slim/oci/blobs/rootfs.tar.gz"
PYTHON = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-aarch64-unknown-linux-gnu-install_only_stripped.tar.gz"
PYTHON_SHA256 = "377068f63325422b75679c9c1b3f9a73d5630ea545b289cfe4bc6b969dfd1c20"
UV = os.environ.get("UV", "uv")
PIP = "-m pip download --no-cache-dir --quiet --no-deps --python-version=3.12"
EXPORT = "export --no-cache --locked --no-emit-project --project"
COMPILE = "pip compile --no-cache --no-deps --generate-hashes --python-version=3.12 --python-platform=aarch64-manylinux_2_28"
PLATFORMS = [f"--platform=manylinux_2_{minor}_aarch64" for minor in range(41, 16, -1)]
CONFIG = "arm_64bit=1\ndisable_splash=1\nenable_uart=1\ndtoverlay=disable-bt\n"
MIB = 1 << 20


def fetch_python_packages(source: Path, target: Path) -> None:
    say("Downloading the Python packages")
    pip = (
        sys.executable,
        *PIP.split(),
        *PLATFORMS,
        "--platform=manylinux2014_aarch64",
        "--dest",
        str(target),
    )
    run(*pip, "setuptools", "uv")
    for project in ("deploy", "lab"):
        exact = str(target / f"{project}.txt")
        locked = run(UV, *EXPORT.split(), str(source / project))
        run(UV, *COMPILE.split(), "--output-file", exact, "-", stdin=locked)
        run(*pip, "--requirement", exact)


def check_release(source: Path, wheels: Path, tag: str) -> None:
    if not (source / "deploy" / "firmware" / "flash.py").is_file():
        raise RuntimeError(f"Release {tag} cannot flash the ESP32")
    for project in ("deploy", "lab"):
        if f"/releases/download/{tag}/omni_drive-" not in (wheels / f"{project}.txt").read_text():
            raise RuntimeError(f"Release {tag} uses another omni_drive version in {project}")


def build(values: dict[str, str], release: Release) -> Path:
    base = fetch(BASE)
    debs = find_packages(values["PACKAGES"].split(), base)
    source = fetch(f"{GITHUB}/refs/tags/{release.tag}")
    script = Path(__file__).with_name("install.sh").read_bytes().replace(b"\r\n", b"\n")
    settings = "".join(f"{name}={shlex.quote(value)}\n" for name, value in values.items())
    project, wheels = WORK / "source", WORK / "wheels"
    shutil.unpack_archive(source, project, "gztar", filter="data")
    unpacked = next(project.iterdir())
    fetch_python_packages(unpacked, wheels)
    check_release(unpacked, wheels, release.tag)
    files = {
        **boot_files(debs),
        "installer.img": initramfs(base, script),
        "cmdline.txt": b"console=tty1 net.ifnames=0\n",
        "config.txt": f"{CONFIG}initramfs installer.img followkernel\n".encode(),
        "omnidrive/config.txt": f"{CONFIG}dtparam=act_led_trigger=heartbeat\n{values['CONFIG_TXT']}\n".encode(),
        "omnidrive/settings.env": settings.encode(),
        "omnidrive/base.tar.gz": base,
        "omnidrive/omni-drive.tar.gz": source,
        "omnidrive/python.tar.gz": fetch(PYTHON, PYTHON_SHA256),
        "omnidrive/firmware.bin": fetch(release.firmware_url, release.firmware_sha256 or None),
        **{f"omnidrive/debs/{name}.deb": path for name, path in debs.items()},
        **{f"omnidrive/wheels/{path.name}": path for path in wheels.iterdir()},
    }
    say("Assembling the card")
    return write_image(WORK / "omnidrive.img", files)


def write_image(image: Path, files: dict[str, bytes | Path]) -> Path:
    contents = {name: x if isinstance(x, bytes) else x.read_bytes() for name, x in files.items()}
    size = sum(map(len, contents.values())) // MIB * MIB + 64 * MIB
    end = b"\xfe\xff\xff"
    entry = struct.pack("<B3sB3sII", 0x80, end, 0x0C, end, MIB // 512, size // 512)
    with image.open("wb") as disk:
        disk.write(bytes(440) + os.urandom(4) + bytes(2) + entry + bytes(48) + b"\x55\xaa")
        disk.truncate(MIB + size)
    partition = PyFat(offset=MIB)
    partition.mkfs(str(image), PyFat.FAT_TYPE_FAT32, size, label="OMNI")
    partition.close()
    with PyFatFS(str(image), offset=MIB) as card:
        for name, content in contents.items():
            card.makedirs(name.rpartition("/")[0], recreate=True)
            card.writebytes(name, content)
    return image
