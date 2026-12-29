import os
import re
import subprocess
import sys
from importlib.resources import files
from pathlib import Path
from zoneinfo import available_timezones

from questionary import Choice, confirm, press_any_key_to_continue, select, text

from imager.card import build
from imager.disks import list_disks, write
from imager.releases import find_releases

COUNTRY_TABLE = (files("tzdata") / "zoneinfo" / "iso3166.tab").read_text(encoding="utf-8")
COUNTRIES = [line.replace("\t", " ") for line in COUNTRY_TABLE.splitlines() if line[0] != "#"]
CHANNELS = "1 2 3 4 5 6 7 8 9 10 11 12 13 36 40 44 48".split()
TEXT = r"[^\x00-\x1f\x7f]"
USER = r"(?!(root|daemon|bin|sys|sync|games|man|lp|mail|news|proxy|backup|list|irc|nobody|sshd|sudo|guest)$)[a-z][a-z0-9_-]{0,31}"
RESTART = "from imager.menu import main; main()"
ELEVATE = (
    "$ErrorActionPreference = 'Stop'; exit (Start-Process -FilePath $env:PROGRAM "
    "-ArgumentList $env:ARGUMENTS -Verb RunAs -Wait -PassThru).ExitCode"
)
SETTINGS: dict[str, tuple[str, str, str | list[str]]] = {
    "WIFI_NAME": ("Wi-Fi name", "OmniDrive", TEXT + "{1,32}"),
    "WIFI_PASSWORD": ("Wi-Fi password (8 to 63 characters)", "omnidrive", TEXT + "{8,63}"),
    "JUPYTER_PASSWORD": ("Jupyter password (empty: none)", "", TEXT + "*"),
    "ROBOT_NAME": ("Robot name, for http://NAME.local", "omnidrive", "[a-z0-9](-?[a-z0-9]){0,31}"),
    "USER_NAME": ("User name (lowercase)", "omni", USER),
    "USER_PASSWORD": ("User password (empty: same as Wi-Fi)", "", TEXT + "*"),
    "TIMEZONE": ("Timezone", "Europe/Warsaw", sorted(available_timezones())),
    "WIFI_CHANNEL": ("Wi-Fi channel (from 36: 5 GHz)", "6", CHANNELS),
    "WIFI_COUNTRY": ("Wi-Fi country", "PL Poland", COUNTRIES),
    "WIFI_HIDDEN": ("Hide the Wi-Fi name", "no", ["no", "yes"]),
    "SSH": ("Allow SSH", "yes", ["yes", "no"]),
    "SSH_KEY": ("SSH public key (paste it)", "", r"((ssh|ecdsa|sk)-\S+ \S+.*)?"),
    "COMPRESSED_SWAP": ("Compressed swap, for more memory", "yes", ["yes", "no"]),
    "PACKAGES": ("Extra Debian packages", "", "[a-z0-9+. -]*"),
    "CONFIG_TXT": ("Extra config.txt line", "", TEXT + "*"),
}


def ask_settings(versions: list[str]) -> dict[str, str]:
    settings = {**SETTINGS, "VERSION": ("OmniDrive release", versions[0], versions)}
    values = {name: default for name, (_, default, _) in settings.items()}
    name = None
    while name != "":
        rows = [Choice(f"{title:<38}{values[key]}", key) for key, (title, _, _) in settings.items()]
        rows.insert(0, Choice("Write the card", ""))
        name = select("OmniDrive SD card", rows, name, erase_when_done=True).unsafe_ask()
        if name:
            values[name] = ask(*settings[name], values[name])
    return values


def ask(title: str, _: str, rule: str | list[str], value: str) -> str:
    if isinstance(rule, list):
        return select(title, rule, value, use_search_filter=True, use_jk_keys=False).unsafe_ask()
    allowed = re.compile(rule).fullmatch
    return text(title, value, lambda answer: bool(allowed(answer)) or "Not allowed").unsafe_ask()


def ask_disk() -> str:
    while not (disks := list_disks()):
        press_any_key_to_continue("Insert an SD card and press any key").unsafe_ask()
    disk = select("SD card", list(disks)).unsafe_ask()
    if not confirm(f"Erase everything on {disk}?", default=False).unsafe_ask():
        raise KeyboardInterrupt
    return disk


def run_as_administrator(arguments: list[str]) -> int:
    if sys.platform != "win32":
        return subprocess.run(["sudo", *arguments]).returncode
    program, *rest = arguments
    environment = {**os.environ, "PROGRAM": program, "ARGUMENTS": subprocess.list2cmdline(rest)}
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", ELEVATE], env=environment
    ).returncode


def main() -> None:
    as_administrator = len(sys.argv) > 1
    try:
        if not as_administrator:
            releases = find_releases()
            values, disk = ask_settings(list(releases)), ask_disk()
            image = build(values, releases[values["VERSION"]])
            print("\nWriting the card needs administrator rights.")
            sys.exit(run_as_administrator([sys.executable, "-I", "-c", RESTART, str(image), disk]))
        write(Path(sys.argv[1]), sys.argv[2])
        print("\nThe card is ready. Insert it into the Pi and start the robot.")
        print("The first boot may take up to 15 minutes.")
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")
    except (OSError, RuntimeError) as error:
        sys.exit(f"\nFailed: {error}")
    finally:
        if sys.platform == "win32" and as_administrator:
            input("Press Enter to close")
