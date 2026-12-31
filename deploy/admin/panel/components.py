import asyncio
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime

from nicegui import events, run, ui

from admin.backend.system import Problem
from admin.panel.style import GRID, LINE, MUTED

MAX_UPLOAD = 50 << 20


async def attempt(work: Callable, *arguments, done: str = ""):
    try:
        if asyncio.iscoroutinefunction(work):
            result = await work(*arguments)
        else:
            result = await run.io_bound(work, *arguments)
    except (Problem, subprocess.TimeoutExpired, OSError) as problem:
        ui.notify(str(problem), type="warning")
        return None
    if done:
        ui.notify(done, type="positive")
    return result


async def confirm(question: str, consequence: str, action: str) -> bool:
    with ui.dialog() as dialog, ui.card().classes("w-96"):
        ui.label(question).classes("text-base font-medium break-words")
        ui.label(consequence).classes(MUTED)
        with ui.row().classes("w-full justify-end"):
            ui.button("Cancel", on_click=lambda: dialog.submit(False)).props("flat")
            ui.button(action, on_click=lambda: dialog.submit(True))
    return bool(await dialog)


def icon_button(icon: str, hint: str, handler: Callable | None = None) -> ui.button:
    button = ui.button(icon=icon, on_click=handler)
    return button.props(f'flat round size=sm aria-label="{hint}"').tooltip(hint)


def new_tab(element: ui.element, url: str) -> None:
    element.props(f'href="{url}" target=_blank')


def note(text: str) -> ui.label:
    return ui.label(text).classes(f"text-sm {MUTED}")


def upload(text: str, handler: Callable) -> None:
    async def receive(event: events.MultiUploadEventArguments) -> None:
        files = {file.name: await file.read() for file in event.files}
        await handler(files)

    def failed() -> None:
        ui.notify("The upload failed, try again", type="warning")

    def rejected() -> None:
        ui.notify("The files are over 50 MB in total", type="warning")

    area = ui.upload(label=text, multiple=True, auto_upload=True, max_total_size=MAX_UPLOAD)
    area.on_rejected(rejected).on("failed", failed, args=[]).on("finish", area.reset, args=[])
    area.on_multi_upload(receive).props("flat color=transparent text-color=primary")
    area.classes("w-full bg-transparent rounded border border-dashed border-gray-500")


@contextmanager
def section(title: str, text: str) -> Iterator[None]:
    with ui.element("section").classes(f"{LINE} {GRID} gap-y-4"):
        with ui.column().classes("gap-1"):
            ui.label(title).classes("text-base font-medium")
            note(text)
        with ui.column().classes("md:col-span-2 min-w-0 gap-4"):
            yield


@contextmanager
def item(name: str, details: str) -> Iterator[None]:
    with ui.row(wrap=False).classes(f"{LINE} w-full items-center py-2"):
        with ui.column().classes("grow gap-0 min-w-0"):
            ui.label(name).classes("break-all")
            note(details)
        with ui.row(wrap=False).classes("gap-1"):
            yield


def date(changed: float) -> str:
    try:
        moment = datetime.fromtimestamp(changed)
    except (ValueError, OverflowError, OSError):
        return "Unknown date"
    today = moment.date() == datetime.now().date()
    return f"Today, {moment:%H:%M}" if today else f"{moment:%-d %B %Y, %H:%M}"


def size(count: int) -> str:
    return f"{count / 1e6:.1f} MB" if count >= 1e6 else f"{count / 1e3:.0f} kB"


async def download(name: str, work: Callable, *arguments) -> None:
    content = await attempt(work, *arguments)
    if content is not None:
        ui.download.content(content, name)


def show(log: ui.log, text: str) -> None:
    if getattr(log, "shown", None) != text:
        log.shown = text
        log.clear()
        log.push(text)
