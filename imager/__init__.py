import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pooch

TEMPORARY = TemporaryDirectory(prefix="omni-image-")
WORK = Path(TEMPORARY.name)
pooch.get_logger().setLevel("WARNING")


def say(message: str) -> None:
    print(f"\r{message:<78}", end="", flush=True)


def run(*command: str, stdin: str | None = None) -> str:
    result = subprocess.run(command, input=stdin, capture_output=True, errors="replace")
    if result.returncode:
        raise RuntimeError(f"{' '.join(command[:4])}: {result.stderr.strip()[-500:]}")
    return result.stdout


def fetch(url: str, sha256: str | None = None) -> Path:
    name = url.partition("://")[2].replace("/", "_")
    say(f"Downloading {name.rpartition('_main_')[2][-60:]}")
    return Path(pooch.retrieve(url, sha256 and f"sha256:{sha256}", name, WORK))
