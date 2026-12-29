import gzip
import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("questionary")

from pyfatfs.PyFatFS import PyFatFS  # noqa: E402

from imager import debian, disks, menu, releases  # noqa: E402
from imager.card import MIB, check_release, write_image  # noqa: E402
from imager.menu import SETTINGS  # noqa: E402


@pytest.mark.parametrize("name", SETTINGS)
def test_defaults_are_allowed(name):
    _, default, rule = SETTINGS[name]
    assert default in rule if isinstance(rule, list) else re.fullmatch(rule, default)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("WIFI_NAME", "x" * 33),
        ("WIFI_PASSWORD", "short"),
        ("WIFI_PASSWORD", "line\nbreak"),
        ("ROBOT_NAME", "-robot"),
        ("USER_NAME", "root"),
        ("SSH_KEY", "/home/me/key.pub"),
        ("PACKAGES", "vim; reboot"),
    ],
)
def test_bad_values_are_rejected(name, value):
    assert not re.fullmatch(SETTINGS[name][2], value)


def test_image_holds_the_files(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"from disk" * 1000)
    image = write_image(
        tmp_path / "card.img",
        {"config.txt": b"a=1\n", "omnidrive/debs/long_name+1.2~3.deb": source},
    )
    with PyFatFS(str(image), offset=MIB, read_only=True) as card:
        assert card.readbytes("config.txt") == b"a=1\n"
        assert card.readbytes("omnidrive/debs/long_name+1.2~3.deb") == source.read_bytes()


def test_write_copies_the_whole_image(tmp_path, monkeypatch):
    image, card = tmp_path / "image", tmp_path / "card"
    image.write_bytes(bytes(range(256)) * (5 * MIB // 256))
    card.write_bytes(bytes(6 * MIB))
    monkeypatch.setattr(disks, "list_disks", lambda: {"Card": str(card)})
    monkeypatch.setattr(disks.sys, "platform", "linux")
    monkeypatch.setattr(disks, "run", lambda *command: "")
    disks.write(image, "Card")
    assert card.read_bytes() == image.read_bytes() + bytes(MIB)


LSBLK = [
    {"path": "/dev/mmcblk0", "model": None, "size": 32e9, "rm": False, "hotplug": True},
    {"path": "/dev/sda", "model": "Boot stick", "size": 64e9, "rm": True, "hotplug": True},
    {"path": "/dev/sdb", "model": "Empty reader", "size": 0, "rm": True, "hotplug": True},
    {"path": "/dev/nvme0n1", "model": "SSD", "size": 512e9, "rm": False, "hotplug": False},
]
MAC = {
    "/": {"DeviceIdentifier": "disk3s1", "APFSPhysicalStores": ["disk0s2"]},
    "/dev/disk0": {"MediaName": "SSD", "Internal": True, "TotalSize": 512 * 10**9},
    "/dev/disk4": {
        "MediaName": "SD Reader",
        "Internal": True,
        "RemovableMedia": True,
        "TotalSize": 32 * 10**9,
    },
}


def fake_tools(*command):
    if command[0] == "lsblk":
        disks = [{"type": "disk", "mountpoints": [None], **disk} for disk in LSBLK]
        disks[1]["children"] = [{"mountpoints": ["/"]}]
        return json.dumps({"blockdevices": disks})
    if command[0] == "powershell":
        return "\\\\.\\PhysicalDrive2|Generic SD|32000000000\n"
    if command[1] == "list":
        return "/dev/disk0 (internal, physical):\n   0: x disk0\n/dev/disk4 (internal, physical):\n"
    return plistlib.dumps(MAC[command[-1]]).decode()


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        ("linux", {"SD card, 32 GB (/dev/mmcblk0)": "/dev/mmcblk0"}),
        ("darwin", {"SD Reader, 32 GB (/dev/disk4)": "/dev/disk4"}),
        ("win32", {r"Generic SD, 32 GB (\\.\PhysicalDrive2)": r"\\.\PhysicalDrive2"}),
    ],
)
def test_only_removable_disks_are_offered(platform, expected, monkeypatch):
    monkeypatch.setattr(disks.sys, "platform", platform)
    monkeypatch.setattr(disks, "run", fake_tools)
    assert disks.list_disks() == expected


def test_unplugged_card_is_refused(monkeypatch):
    monkeypatch.setattr(disks, "list_disks", dict)
    with pytest.raises(RuntimeError, match="no longer connected"):
        disks.write(Path("image"), "Card")


def test_initramfs_starts_the_install_script(tmp_path):
    import tarfile

    with tarfile.open(tmp_path / "base.tar.gz", "w:gz") as archive:
        archive.add(Path(__file__).parent, "bin")
    unpacked = gzip.decompress(debian.initramfs(tmp_path / "base.tar.gz", b"#!/bin/bash\n"))
    assert unpacked.startswith(b"070701")
    assert b"init\0" in unpacked and b"#!/bin/bash\n" in unpacked and b"TRAILER!!!" in unpacked


@pytest.mark.parametrize("ending", ["", "; sys.exit(1)", "; raise KeyboardInterrupt"])
def test_temporary_files_are_deleted_on_exit(ending, tmp_path):
    code = "import sys, imager; (imager.WORK / 'omnidrive.img').write_text('password')" + ending
    environment = {**os.environ, "TMPDIR": str(tmp_path), "TEMP": str(tmp_path)}
    subprocess.run([sys.executable, "-c", code], env=environment, capture_output=True)
    assert not list(tmp_path.iterdir())


def published(tag, firmware=True, **flags):
    name = f"omni-drive-firmware-{tag}.bin"
    asset = {"name": name, "browser_download_url": f"https://x/{name}", "digest": "sha256:ab"}
    return {
        "tag_name": tag,
        "draft": False,
        "prerelease": False,
        "assets": [asset] * firmware,
        **flags,
    }


def answer_with(monkeypatch, *found):
    class Response:
        raise_for_status = staticmethod(lambda: None)
        json = staticmethod(lambda: list(found))

    monkeypatch.setattr(releases.requests, "get", lambda *_, **__: Response)


def test_newest_supported_release_comes_first(monkeypatch):
    answer_with(
        monkeypatch,
        published("v0.9.1"),
        published("v0.10.0"),
        published("v0.10.2"),
        published("v0.10.10"),
        published("v0.11.0", prerelease=True),
        published("v0.12.0", draft=True),
        published("v0.13.0", firmware=False),
        published("nightly"),
    )
    found = releases.find_releases()
    assert list(found) == ["v0.10.10", "v0.10.2", "v0.10.0"]
    assert found["v0.10.0"].firmware_url == "https://x/omni-drive-firmware-v0.10.0.bin"
    assert found["v0.10.0"].firmware_sha256 == "ab"


def test_only_old_releases_are_an_error(monkeypatch):
    answer_with(monkeypatch, published("v0.9.1"))
    with pytest.raises(RuntimeError, match="no release 0.10.0 or newer"):
        releases.find_releases()


@pytest.mark.parametrize(
    ("library", "flasher", "problem"),
    [
        ("v0.10.0", True, None),
        ("v0.9.1", True, "another omni_drive version"),
        ("v0.10.0", False, "cannot flash"),
    ],
)
def test_release_must_match_its_library_and_firmware(library, flasher, problem, tmp_path):
    (tmp_path / "deploy" / "firmware").mkdir(parents=True)
    if flasher:
        (tmp_path / "deploy" / "firmware" / "flash.py").touch()
    for project in ("deploy", "lab"):
        url = f"omni-drive @ https://x/releases/download/{library}/omni_drive-1.whl"
        (tmp_path / f"{project}.txt").write_text(url)
    if problem is None:
        return check_release(tmp_path, tmp_path, "v0.10.0")
    with pytest.raises(RuntimeError, match=problem):
        check_release(tmp_path, tmp_path, "v0.10.0")


@pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
def test_administrator_step_keeps_the_arguments(platform, monkeypatch):
    calls = []

    def fake(command, env=None):
        calls.append((command, env))
        return subprocess.CompletedProcess(command, 3)

    monkeypatch.setattr(menu.sys, "platform", platform)
    monkeypatch.setattr(menu.subprocess, "run", fake)
    arguments = ["C:/Micha\u0142/python.exe", "omni-image.py", "a b.img", "Card, 32 GB"]
    assert menu.run_as_administrator(arguments) == 3
    command, environment = calls[0]
    if platform != "win32":
        assert command == ["sudo", *arguments]
    else:
        assert environment["PROGRAM"] == arguments[0]
        assert environment["ARGUMENTS"] == 'omni-image.py "a b.img" "Card, 32 GB"'
