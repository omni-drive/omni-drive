import json
import re
import shutil
import socket
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from admin.backend.system import LAB, LAB_PYTHON, OWNER, STATE, Problem, run, running

ORIGINAL = LAB / "notebook.ipynb"
FOLDER = STATE / "notebooks"
SELECTED = STATE / "active.ipynb"
NAME = re.compile(r"[\w][\w .()-]{0,80}\.ipynb")
EDITOR = "omnidrive-editor"
EDITOR_SOCKET = f"/run/{EDITOR}/sock"
EDITOR_COMMAND = f"""
    systemd-run --unit={EDITOR} --collect --uid={OWNER} --gid=www-data
    --property=RuntimeDirectory={EDITOR} --property=RuntimeDirectoryMode=0750
    --working-directory={FOLDER} --setenv=BOKEH_RESOURCES=inline
    {LAB_PYTHON} -m jupyterlab --no-browser
    --ServerApp.sock={EDITOR_SOCKET} --ServerApp.sock_mode=0660
    --IdentityProvider.token= --PasswordIdentityProvider.hashed_password=
    --ServerApp.root_dir={FOLDER} --ServerApp.base_url=/admin/editor/
    --ServerApp.allow_remote_access=True --ServerApp.shutdown_no_activity_timeout=3600
    --MappingKernelManager.cull_idle_timeout=3600
"""


def names() -> list[str]:
    return sorted(path.name for path in FOLDER.glob("[!.]*.ipynb") if path.is_file())


def template(name: str | None) -> Path:
    if name is None:
        return ORIGINAL
    if name not in names():
        raise Problem("There is no such notebook")
    return FOLDER / name


def selected() -> str | None:
    return SELECTED.readlink().name if SELECTED.is_symlink() else None


def select(name: str | None) -> None:
    path = template(name)
    SELECTED.unlink(missing_ok=True)
    if name is not None:
        SELECTED.symlink_to(path)


def check(files: dict[str, bytes]) -> dict[str, bytes]:
    checked = {}
    for uploaded, content in files.items():
        name = unicodedata.normalize("NFC", uploaded)
        name = re.sub(r"(\.ipynb)?(\.json|\.txt)?$", "", name, count=1) + ".ipynb"
        if not NAME.fullmatch(name):
            raise Problem("The file name can have letters, digits, spaces, dots, brackets, _ and -")
        try:
            notebook = json.loads(content)
            valid = notebook["nbformat"] >= 4 and isinstance(notebook["cells"], list)
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise Problem(f"{uploaded} is not a valid notebook file")
        checked[name] = content
    return checked


def write(name: str, content: bytes) -> None:
    temporary = FOLDER / f".{name}.new"
    try:
        temporary.write_bytes(content)
        shutil.chown(temporary, OWNER, OWNER)
        temporary.replace(FOLDER / name)
    finally:
        temporary.unlink(missing_ok=True)


def save(files: dict[str, bytes]) -> None:
    for name, content in files.items():
        write(name, content)
        select(name)


def copy_original() -> str:
    name = f"notebook_{datetime.now():%m%d%H%M%S}.ipynb"
    write(name, ORIGINAL.read_bytes())
    select(name)
    return name


def delete(name: str) -> None:
    path = template(name)
    if selected() == name:
        select(None)
    path.unlink()


def start_editor() -> bool:
    if not running(EDITOR):
        run(*EDITOR_COMMAND.split())
    for _ in range(120):
        with socket.socket(socket.AF_UNIX) as connection:
            if connection.connect_ex(EDITOR_SOCKET) == 0:
                return True
        time.sleep(0.5)
    raise Problem("The notebook editor did not start")


def stop_editor() -> None:
    if running(EDITOR):
        run("systemctl", "stop", EDITOR)
