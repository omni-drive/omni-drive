import subprocess
import time
from urllib.parse import quote

from fastapi import Request, Response
from nicegui import APIRouter, app, events, run, ui

from admin.backend import classes, notebooks, system
from admin.panel.components import attempt
from admin.panel.diagnostics import diagnostics_tab
from admin.panel.header import TABS, header, warnings
from admin.panel.login import logged_in, login_page
from admin.panel.notebook import notebook_tab
from admin.panel.settings import settings_tab
from admin.panel.students import students_tab
from admin.panel.style import CONTENT, theme

VIEW_POLICY = "sandbox allow-scripts; default-src 'unsafe-inline' 'unsafe-eval' data: blob:"

router = APIRouter()


async def sync_clock() -> None:
    now = await ui.run_javascript("Date.now()", timeout=5) / 1000
    if abs(now - time.time()) > 60:
        await attempt(system.set_clock, now, done="Robot clock set from this device")
        students_tab.refresh()


@router.page("/")
async def page(request: Request) -> None:
    def open_tab(event: events.ValueChangeEventArguments) -> None:
        app.storage.user["tab"] = event.value
        if event.value == TABS[1]:
            students_tab.refresh()

    theme()
    if not logged_in(request):
        login_page()
        return
    tabs = header()
    ui.context.client.content.classes("p-0 gap-0")
    with ui.column().classes(CONTENT):
        warnings()
    opened = app.storage.user.get("tab", TABS[0])
    with ui.tab_panels(tabs, value=opened, on_change=open_tab).classes("w-full bg-transparent"):
        with ui.tab_panel(TABS[0]).classes(CONTENT):
            notebook_tab()
        with ui.tab_panel(TABS[1]).classes(CONTENT):
            await students_tab()
        with ui.tab_panel(TABS[2]).classes(CONTENT):
            settings_tab()
        with ui.tab_panel(TABS[3]).classes(CONTENT):
            diagnostics_tab()
    ui.timer(0.5, sync_clock, once=True)
    ui.timer(30, warnings.refresh)


@router.page("/edit")
def edit_page(request: Request, name: str) -> None:
    async def open_editor() -> None:
        if await attempt(notebooks.start_editor):
            ui.run_javascript(f"location.replace('/admin/editor/lab/tree/{quote(name)}')")

    theme()
    if not logged_in(request):
        ui.navigate.to("/")
        return
    with ui.column().classes("absolute-center items-center"):
        ui.spinner(size="lg")
        ui.label("Opening the notebook")
    ui.timer(0.1, open_editor, once=True)


@router.get("/allowed")
def allowed(request: Request) -> Response:
    return Response(status_code=204 if logged_in(request) else 403)


@router.post("/clock")
def set_clock_once(now: int) -> None:
    if not system.CLOCK_SET.exists():
        system.set_clock(now / 1000)


@router.get("/view")
async def view_notebook(request: Request, path: str) -> Response:
    if not logged_in(request):
        return Response("Log in to the admin panel first.", 403)
    try:
        page = await run.io_bound(classes.view, path)
    except (system.Problem, subprocess.TimeoutExpired):
        return Response("This notebook cannot be shown. Download it instead.", 422)
    return Response(page, media_type="text/html", headers={"Content-Security-Policy": VIEW_POLICY})
