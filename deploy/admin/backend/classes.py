import shutil
from pathlib import Path

from admin.backend.system import LAB_PYTHON, STATE, STUDENT, Problem, run

CURRENT = Path("/home/guest/lab")
ARCHIVE = STATE / "archive"
FOLDERS = "[0-9][0-9][0-9][0-9]_*"
KEPT = STATE / "kept-classes"
LARGEST_FILE = 100 << 20
TOO_BIG = "This file is too big to open here. Copy it over SSH"


def files(folder: Path, pattern: str) -> list[tuple[str, int, float]]:
    found = []
    for path in sorted(folder.glob(pattern)):
        if str(path).isprintable() and path.is_file() and not path.is_symlink():
            details = path.lstat()
            found.append((str(path.relative_to(folder)), details.st_size, details.st_mtime))
    return found


def current() -> list[tuple[str, int, float]]:
    return sorted(files(CURRENT, "*.ipynb"), key=lambda file: file[2], reverse=True)


def archived() -> dict[str, list[tuple[str, int, float]]]:
    classes = {}
    for path, size, changed in reversed(files(ARCHIVE, f"{FOLDERS}/**/*")):
        folder, _, name = path.partition("/")
        classes.setdefault(folder, []).insert(0, (name, size, changed))
    return classes


def read(name: str) -> bytes:
    content = run("head", "-c", str(LARGEST_FILE + 1), "--", str(CURRENT / name), user=STUDENT)
    if len(content) > LARGEST_FILE:
        raise Problem(TOO_BIG)
    return content


def read_archived(name: str) -> bytes:
    path = (ARCHIVE / name).resolve()
    if ARCHIVE not in path.parents or not path.is_file():
        raise Problem("There is no such file")
    if path.stat().st_size > LARGEST_FILE:
        raise Problem(TOO_BIG)
    return path.read_bytes()


def view(name: str) -> bytes:
    command = ("-B", "-m", "nbconvert", "--stdin", "--stdout", "--to", "html", "--log-level=ERROR")
    home, content = f"HOME=/home/{STUDENT}", read_archived(name)
    return run("env", home, str(LAB_PYTHON), *command, stdin=content, user=STUDENT)


def delete(folder: str) -> None:
    if ARCHIVE / folder not in ARCHIVE.glob(FOLDERS):
        raise Problem("There is no such class")
    shutil.rmtree(ARCHIVE / folder)


def kept() -> int:
    count = KEPT.read_text() if KEPT.is_file() else ""
    return int(count) if count.isdecimal() else 50


def keep(count: int) -> None:
    KEPT.write_text(str(count))
    for folder in list(archived())[count:]:
        delete(folder)


def start() -> None:
    run("lab-start", user=STUDENT)
