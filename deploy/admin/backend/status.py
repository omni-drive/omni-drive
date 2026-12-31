import contextlib
import shutil
import subprocess
from pathlib import Path

import psutil

from admin.backend import notebooks, updates, wifi
from admin.backend.system import STATE, Problem, run

SERVICES = {
    "esp-proxy": "ESP32 connection",
    "lidar-proxy": "LiDAR",
    "joystick-server": "Joystick",
    "jupyter-lab": "JupyterLab",
    "nginx": "Web server",
    "hostapd": "Wi-Fi",
}


def log(service: str, previous: bool, lines: int = 300) -> str:
    units = [f"--unit={unit}" for unit in ([service] if service else [*SERVICES, "admin-panel"])]
    boot = "--boot=-1" if previous else "--boot"
    try:
        text = run("journalctl", *units, boot, "-n", str(lines), "--no-pager", "-o", "short")
    except Problem as problem:
        return str(problem)
    return text.decode(errors="replace")


def stopped_services() -> list[str]:
    units = [unit for unit in SERVICES if unit != "hostapd" or wifi.CONFIG.is_file()]
    command = ("systemctl", "is-active", *units)
    states = subprocess.run(command, capture_output=True, text=True).stdout.split()
    return [SERVICES[unit] for unit, state in zip(units, states) if state != "active"]


def temperature() -> float:
    with contextlib.suppress(OSError, ValueError):
        return float(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    return 0.0


def warnings() -> list[str]:
    disk = shutil.disk_usage(STATE)
    alarms = Path("/sys/class/hwmon").glob("hwmon*/in0_lcrit_alarm")
    messages = []
    if notebooks.SELECTED.is_symlink() and not notebooks.SELECTED.exists():
        messages.append("The selected notebook was renamed or deleted. Select a notebook again.")
    if any(alarm.read_text().strip() == "1" for alarm in alarms):
        messages.append(
            "The Raspberry Pi needs more power. Charge the battery or check the cables."
        )
    if temperature() > 80:
        messages.append("The Raspberry Pi is overheating. Turn the robot off and let it cool down.")
    if disk.free < disk.used / 10:
        messages.append("The memory card is almost full. Delete old student files.")
    if psutil.virtual_memory().percent > 90:
        messages.append("The robot is almost out of RAM. Close unused notebooks in JupyterLab.")
    if not updates.running():
        for name in stopped_services():
            messages.append(f"{name} service is not running. Restart it in Diagnostics.")
    return messages
