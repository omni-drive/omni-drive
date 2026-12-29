import gzip
import io
import lzma
import re
import stat
import tarfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from debian.deb822 import Packages
from debian.debfile import DebFile
from debian.debian_support import Version

from imager import fetch, say

INDEXES = (
    "https://deb.debian.org/debian/dists/trixie/main/binary-arm64/Packages.xz",
    "https://deb.debian.org/debian/dists/trixie-updates/main/binary-arm64/Packages.xz",
    "https://deb.debian.org/debian-security/dists/trixie-security/main/binary-arm64/Packages.xz",
    "https://archive.raspberrypi.com/debian/dists/trixie/main/binary-arm64/Packages.gz",
)
PACKAGES = (
    "ca-certificates curl dbus dosfstools e2fsprogs fdisk firmware-brcm80211 gcc hostapd iproute2 "
    "kmod libc6-dev libpam-systemd linux-image-rpi-v8 nginx openssh-server raspi-firmware "
    "raspberrypi-archive-keyring sudo systemd systemd-resolved systemd-sysv systemd-timesyncd "
    "systemd-zram-generator tzdata udev wireless-regdb"
).split()
KINDS = {tarfile.DIRTYPE: stat.S_IFDIR, tarfile.SYMTYPE: stat.S_IFLNK}
paragraphs = partial(Packages.iter_paragraphs, use_apt_pkg=False)
BOOT_FILE = re.compile(
    r"raspi-firmware/(bootcode\.bin|start4?\.elf|fixup4?\.dat)$|boot/(vmlinuz)-"
    r"|dtb/(overlays/.+)$|dtb/broadcom/(bcm271[01].+)$"
)


def find_packages(extra: list[str], base: Path) -> dict[str, Path]:
    with tarfile.open(base) as archive:
        status = archive.extractfile("var/lib/dpkg/status").read()
    installed = {package["Package"]: package["Version"] for package in paragraphs(status)}
    newest, providers = {}, defaultdict(list)
    for index in INDEXES:
        data = fetch(index).read_bytes()
        say("Looking up the Debian packages")
        for package in paragraphs((lzma if index.endswith("xz") else gzip).decompress(data)):
            name = package["Package"]
            if name in newest and Version(newest[name]["Version"]) >= Version(package["Version"]):
                continue
            package["Url"] = f"{index.partition('/dists/')[0]}/{package['Filename']}"
            newest[name] = package
            for provided in filter(None, package.get("Provides", "").split(",")):
                providers[provided.split()[0]].append(name)

    def candidates(name: str) -> list[str]:
        return [name] if name in newest else providers[name]

    if unknown := [name for name in extra if not candidates(name)]:
        raise RuntimeError(f"Debian has no package {', '.join(unknown)}")
    chosen = [candidates(name)[0] for name in [*PACKAGES, *extra]]
    chosen += [name for name in installed if name in newest]
    for name in chosen:
        relations = newest[name].relations
        for alternatives in relations["pre-depends"] + relations["depends"]:
            options = [found for one in alternatives for found in candidates(one["name"])]
            if options and not set(options) & set(chosen):
                chosen.append(options[0])
    wanted = [newest[name] for name in chosen if installed.get(name) != newest[name]["Version"]]
    with ThreadPoolExecutor(8) as pool:
        paths = pool.map(lambda package: fetch(package["Url"], package["SHA256"]), wanted)
        return {package["Package"]: path for package, path in zip(wanted, paths, strict=True)}


def boot_files(debs: dict[str, Path]) -> dict[str, bytes]:
    files = {}
    for package, deb in debs.items():
        if package.startswith(("raspi-firmware", "linux-image-")):
            with DebFile(str(deb)).data.tgz() as archive:
                for member in filter(tarfile.TarInfo.isfile, archive):
                    if match := BOOT_FILE.search(member.name):
                        name = match[match.lastindex].replace("vmlinuz", "kernel8.img")
                        files[name] = archive.extractfile(member).read()
    if not {"start.elf", "start4.elf", "kernel8.img", "bcm2710-rpi-3-b.dtb"} <= files.keys():
        raise RuntimeError("The Raspberry Pi packages have an unexpected layout")
    return files


def initramfs(base: Path, init: bytes) -> bytes:
    output = io.BytesIO()

    def add(name: str, mode: int, data: bytes = b"") -> None:
        path = name.encode() + b"\0"
        fields = (output.tell(), mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(path), 0)
        for part in (b"070701" + b"".join(b"%08X" % field for field in fields) + path, data):
            output.write(part + bytes(-len(part) % 4))

    with tarfile.open(base) as archive:
        for member in archive:
            file = None if member.issym() else archive.extractfile(member)
            data = file.read() if file else member.linkname.encode()
            add(member.name, KINDS.get(member.type, stat.S_IFREG) | member.mode, data)
    add("init", stat.S_IFREG | 0o755, init)
    add("TRAILER!!!", 0)
    return gzip.compress(output.getvalue(), 6)
