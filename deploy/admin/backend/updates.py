import io
import re
import shutil
import subprocess
import zipfile

from esptool.bin_image import LoadFirmwareImage
from packaging.version import Version

from admin.backend import notebooks, system
from admin.backend.system import DEPLOY, OWNER, STATE, Problem

JOB = "omnidrive-job"
LOG = STATE / "job.log"
FILES = STATE / "update"
LIBRARY_VERSION = re.compile(r"^Name: omni-drive\nVersion: ([\w.]+)$", re.MULTILINE)
FIRMWARE_VERSION = re.compile(rb"omni-drive-firmware-v([\w.]+)\Z")
OLDEST = "0.10.0"
COLOR = re.compile(r"\x1b\[\d+m")
FLASH_SIZE = 4 << 20
BOOTLOADER = 0x1000
PARTITIONS = 0x8000
APPLICATION = 0x10000


def running() -> bool:
    return system.running(JOB)


def log() -> str:
    text = LOG.read_text(errors="replace")[-20000:] if LOG.is_file() else ""
    text = COLOR.sub("", text)
    return f"{text}..." if running() else text


def undamaged(image: bytes) -> bool:
    try:
        loaded = LoadFirmwareImage("esp32", image)
    except Exception:
        return False
    return loaded.checksum == loaded.calculate_checksum() and (
        not loaded.append_digest or loaded.stored_digest == loaded.calc_digest
    )


def check_firmware(content: bytes) -> None:
    complete = (
        len(content) <= FLASH_SIZE
        and undamaged(content[BOOTLOADER:])
        and content[PARTITIONS:].startswith(b"\xaa\x50")
        and undamaged(content[APPLICATION:])
    )
    if not complete:
        raise Problem(
            "The .bin file is not a complete robot firmware. Download it again from GitHub"
        )


def library_version(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as wheel:
            metadata = next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))
            found = LIBRARY_VERSION.search(wheel.read(metadata).decode())
    except (zipfile.BadZipFile, StopIteration, UnicodeDecodeError):
        found = None
    if found is None:
        raise Problem("The .whl file is not the robot library. Download it again from GitHub")
    return found[1]


def recognise(content: bytes) -> str:
    if content.startswith(b"PK"):
        library_version(content)
        return ".whl"
    check_firmware(content)
    return ".bin"


def install(library: bytes, firmware: bytes) -> None:
    installed = library_version(library)
    flashed = FIRMWARE_VERSION.search(firmware)
    if flashed and flashed[1].decode() != installed:
        raise Problem(
            f"The files are from different releases: {installed} and {flashed[1].decode()}"
        )
    if Version(installed) < Version(OLDEST):
        raise Problem(f"The robot needs version {OLDEST} or newer")
    if running():
        raise Problem("Another update is still running")
    shutil.rmtree(FILES, ignore_errors=True)
    FILES.mkdir()
    (FILES / f"omni_drive-{installed}-py3-none-any.whl").write_bytes(library)
    (FILES / f"omni-drive-firmware-v{installed}.bin").write_bytes(firmware)
    notebooks.stop_editor()
    LOG.write_text("")
    subprocess.run(["systemctl", "reset-failed", JOB], capture_output=True)
    output = ("-p", f"StandardOutput=append:{LOG}", "-p", f"StandardError=append:{LOG}")
    environment = ("--setenv=HOME=/root", f"--setenv=SUDO_USER={OWNER}")
    script = ("bash", str(DEPLOY / "install.sh"), "--from", str(FILES))
    system.run("systemd-run", f"--unit={JOB}", "--collect", *output, *environment, *script)
