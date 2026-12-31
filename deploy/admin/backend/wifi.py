import re
from pathlib import Path

from admin.backend.system import TEXT, Problem, run_soon

CONFIG = Path("/etc/hostapd/hostapd.conf")


def settings() -> dict[str, str]:
    lines = CONFIG.read_text().splitlines() if CONFIG.is_file() else []
    return dict(line.split("=", 1) for line in lines if "=" in line and line[0] != "#")


def save(name: str, password: str, channel: str, hidden: bool) -> None:
    if not re.fullmatch(TEXT + "{1,32}", name) or len(name.encode()) > 32:
        raise Problem("The Wi-Fi name must have 1 to 32 characters")
    if password and not re.fullmatch(r"[\x20-\x7e]{8,63}", password):
        raise Problem("The Wi-Fi password must have 8 to 63 characters, without accented letters")
    changed = {
        "ssid": name,
        "channel": channel,
        "hw_mode": "g" if int(channel) < 36 else "a",
        "ignore_broadcast_ssid": "1" if hidden else "0",
    }
    if password:
        changed["wpa_passphrase"] = password
    temporary = CONFIG.with_suffix(".new")
    temporary.touch(mode=0o600)
    temporary.write_text(
        "".join(f"{key}={value}\n" for key, value in {**settings(), **changed}.items())
    )
    temporary.replace(CONFIG)
    run_soon("systemctl", "restart", "hostapd")
