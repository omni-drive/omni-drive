import logging
import os
import shutil

from nicegui import app, ui
from nicegui.storage import Storage

from admin.backend import notebooks, passwords, system
from admin.backend.robot import robot
from admin.panel import pages
from admin.panel.drawing import ICON
from admin.panel.style import TITLE

SOCKET = "/run/omnidrive-admin/sock"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    os.umask(0o022)
    notebooks.FOLDER.mkdir(parents=True, exist_ok=True)
    shutil.chown(notebooks.FOLDER, system.OWNER, system.OWNER)
    Storage.path = system.STATE / "sessions"
    Storage.path.mkdir(mode=0o700, exist_ok=True)
    app.include_router(pages.router)
    app.on_startup(robot.listen)
    app.on_startup(robot.listen_lidar)
    ui.run(
        uds=SOCKET,
        title=TITLE,
        favicon=ICON,
        reload=False,
        show=False,
        show_welcome_message=False,
        storage_secret=passwords.shadow_line(),
        session_middleware_kwargs={"path": "/admin", "same_site": "strict", "max_age": None},
        timeout_graceful_shutdown=3,
    )


if __name__ == "__main__":
    main()
