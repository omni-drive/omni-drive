import subprocess
import threading
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[2]
LAB = DEPLOY.parent / "lab"
LAB_PYTHON = LAB / ".venv" / "bin" / "python"
STATE = Path("/var/lib/omnidrive")
OWNER = DEPLOY.owner()
STUDENT = "guest"
CLOCK_SET = Path("/run/omnidrive-clock-set")
TEXT = r"[^\x00-\x1f\x7f]"


class Problem(Exception):
    pass


def run(*command: str, stdin: bytes | None = None, user: str | None = None) -> bytes:
    identity = {"user": user, "group": user, "extra_groups": [], "cwd": "/"} if user else {}
    result = subprocess.run(command, input=stdin, capture_output=True, timeout=60, **identity)
    if result.returncode:
        raise Problem(
            result.stderr.decode(errors="replace").strip()[-300:] or f"{command[0]} failed"
        )
    return result.stdout


def run_soon(*command: str) -> None:
    threading.Timer(1, subprocess.run, [command]).start()


def running(unit: str) -> bool:
    state = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True).stdout
    return state.strip() in ("active", "activating")


def set_clock(now: float) -> None:
    run("date", "-s", f"@{int(now)}")
    CLOCK_SET.touch()
