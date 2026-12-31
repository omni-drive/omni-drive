import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor

from fastapi import Request
from nicegui import app, ui

from admin.backend import passwords
from admin.panel.drawing import ICON
from admin.panel.style import TITLE

login_checks = ThreadPoolExecutor(4)
logging_in: set[str] = set()


def access(request: Request) -> list:
    password = hashlib.sha256(passwords.shadow_line().encode()).hexdigest()
    return [request.headers["x-real-ip"], password]


def logged_in(request: Request) -> bool:
    return app.storage.user.get("admin") == access(request)


def login_page() -> None:
    async def log_in() -> None:
        session = access(ui.context.client.request)
        address = session[0]
        if address in logging_in:
            return
        logging_in.add(address)
        try:
            check = passwords.check, password.value
            correct = await asyncio.get_running_loop().run_in_executor(login_checks, *check)
        finally:
            logging_in.discard(address)
        if correct:
            app.storage.user["admin"] = session
            ui.navigate.reload()
        else:
            ui.notify("Wrong password", type="warning")

    with ui.column().classes("absolute-center items-stretch w-72"):
        ui.html(ICON, sanitize=False).classes("w-40 self-center")
        ui.label(TITLE).classes("text-xl font-medium text-center")
        password = (
            ui.input("Password", password=True).props("autofocus").on("keydown.enter", log_in)
        )
        ui.button("Log in", on_click=log_in)
