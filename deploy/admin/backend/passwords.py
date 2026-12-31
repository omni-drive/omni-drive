import hashlib
import json
import re
import secrets
from pathlib import Path

import pamela

from admin.backend.system import OWNER, TEXT, Problem, run

SHADOW = Path("/etc/shadow")
JUPYTER_CONFIG = Path("/etc/jupyter/jupyter_server_config.json")


def check(password: str) -> bool:
    try:
        pamela.authenticate(OWNER, password, service="sshd")
    except pamela.PAMError:
        return False
    return True


def shadow_line() -> str:
    lines = SHADOW.read_text().splitlines()
    return next(line for line in lines if line.startswith(f"{OWNER}:"))


def set_robot(password: str) -> None:
    if not re.fullmatch(TEXT + "{1,72}", password):
        raise Problem("The password must have 1 to 72 characters")
    run("chpasswd", stdin=f"{OWNER}:{password}\n".encode())


def set_jupyter(password: str) -> None:
    if password:
        salt = secrets.token_hex(8)
        digest = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
        content = {"PasswordIdentityProvider": {"hashed_password": f"sha256:{salt}:{digest}"}}
        JUPYTER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        JUPYTER_CONFIG.write_text(json.dumps(content))
    else:
        JUPYTER_CONFIG.unlink(missing_ok=True)
    run("systemctl", "restart", "jupyter-lab")
