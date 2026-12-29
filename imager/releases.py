from typing import NamedTuple

import requests
from packaging.version import InvalidVersion, Version

RELEASES = "https://api.github.com/repos/omni-drive/omni-drive/releases?per_page=100"
OLDEST = Version("0.10.0")


class Release(NamedTuple):
    tag: str
    firmware_url: str
    firmware_sha256: str


def find_releases() -> dict[str, Release]:
    response = requests.get(RELEASES, timeout=30)
    response.raise_for_status()
    found = {}
    for release in response.json():
        try:
            version = Version(release["tag_name"])
        except InvalidVersion:
            continue
        if release["draft"] or release["prerelease"] or version < OLDEST:
            continue
        for asset in release["assets"]:
            if asset["name"] == f"omni-drive-firmware-{release['tag_name']}.bin":
                sha256 = (asset.get("digest") or "").removeprefix("sha256:")
                url = asset["browser_download_url"]
                found[version] = Release(release["tag_name"], url, sha256)
    if not found:
        raise RuntimeError(f"OmniDrive has no release {OLDEST} or newer with ESP32 firmware yet")
    return {found[version].tag: found[version] for version in sorted(found, reverse=True)}
