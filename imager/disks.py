import json
import os
import plistlib
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from imager import run, say

CHUNK = 4 << 20
WINDOWS_DISKS = r"""
Get-Disk | Where-Object { $_.BusType -in 'USB','SD','MMC' -and -not ($_.IsBoot -or $_.IsSystem) } |
ForEach-Object { '\\.\PhysicalDrive{0}|{1}|{2}' -f $_.Number,$_.FriendlyName,$_.Size }"""


def list_disks() -> dict[str, str]:
    return {f"{name}, {int(size) / 1e9:.0f} GB ({path})": path for path, name, size in _find()}


def _find() -> Iterator[tuple[str, str, int | str]]:
    if sys.platform == "win32":
        for line in run("powershell", "-NoProfile", "-Command", WINDOWS_DISKS).splitlines():
            yield tuple(line.split("|"))
    elif sys.platform == "darwin":
        system = re.findall(r"disk\d+", str(_mac_info("/")))
        for path in re.findall(r"^/dev/disk\d+", run("diskutil", "list", "physical"), re.M):
            disk = _mac_info(path)
            removable = disk.get("RemovableMedia") or not disk.get("Internal", True)
            if removable and disk["TotalSize"] and path[5:] not in system:
                yield path, disk.get("MediaName") or "SD card", disk["TotalSize"]
    else:
        found = run("lsblk", "-Jbo", "PATH,MODEL,SIZE,RM,HOTPLUG,TYPE,MOUNTPOINTS")
        for disk in json.loads(found)["blockdevices"]:
            removable = disk["type"] == "disk" and (disk["rm"] or disk["hotplug"])
            if removable and disk["size"] and not re.search(r'"/(boot.*?)?"', json.dumps(disk)):
                yield disk["path"], disk["model"] or "SD card", disk["size"]


def _mac_info(disk: str) -> dict:
    return plistlib.loads(run("diskutil", "info", "-plist", disk).encode())


def write(image: Path, disk: str) -> None:
    path = list_disks().get(disk)
    if path is None:
        raise RuntimeError(f"{disk} is no longer connected")
    if sys.platform == "win32":
        run("diskpart", stdin=f"select disk {path.removeprefix(r'\\.\PhysicalDrive')}\nclean\n")
    elif sys.platform == "darwin":
        run("diskutil", "unmountDisk", "force", path)
        path = path.replace("/dev/disk", "/dev/rdisk")
    else:
        for line in run("lsblk", "-nro", "PATH,MOUNTPOINTS", path).splitlines():
            if " /" in line:
                run("umount", "--all-targets", line.split()[0])
    with image.open("rb") as source, open(path, "r+b", buffering=0) as card:
        partition_table = source.read(CHUNK)
        card.seek(CHUNK)
        while chunk := source.read(CHUNK):
            card.write(chunk)
            say(f"Writing the card: {100 * source.tell() // image.stat().st_size}%")
        card.seek(0)
        card.write(partition_table)
        os.fsync(card.fileno())
