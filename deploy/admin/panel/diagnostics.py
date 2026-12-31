from nicegui import run, ui

from admin.backend import status
from admin.backend.robot import robot
from admin.backend.system import run_soon
from admin.panel.components import download, show
from admin.panel.drawing import drawing
from admin.panel.style import GRID, LINE, MUTED


def robot_section() -> None:
    def update() -> None:
        picture.set_content(drawing(robot.telemetry()))
        for name, text in robot.state().items():
            cells[name].text = text

    cells = {}
    with ui.element("section").classes(f"{LINE} {GRID} gap-y-6"):
        picture = ui.html(sanitize=False).classes("md:col-span-2 w-full max-w-lg mx-auto")
        with ui.column().classes("w-full gap-0 self-center"):
            for name in robot.state():
                with ui.row().classes(f"{LINE} w-full justify-between py-2"):
                    ui.label(name).classes(MUTED)
                    cells[name] = ui.label()
    ui.timer(0.5, update)


def log_section() -> None:
    async def follow() -> None:
        text = await run.io_bound(status.log, service.value, previous.value)
        show(log, text or "Empty log")

    def restart() -> None:
        run_soon("systemctl", "restart", service.value)
        ui.notify(f"Restarting: {status.SERVICES[service.value]}")

    async def save() -> None:
        await download("robot-log.txt", status.log, service.value, previous.value, 10000)

    with ui.column().classes("w-full gap-4 py-8"):
        with ui.row().classes("w-full items-center"):
            service = ui.select({"": "All services", **status.SERVICES}, value="", label="Logs")
            service.classes("w-52")
            previous = ui.checkbox("Before the last restart", on_change=follow)
            ui.space()
            restarting = ui.button("Restart service", on_click=restart).props("outline")
            restarting.bind_visibility_from(service, "value", bool)
            ui.button("Download log", on_click=save).props("outline")
        log = ui.log(max_lines=300).classes("w-full h-80")
        service.on_value_change(follow)
        ui.timer(3, follow)


def diagnostics_tab() -> None:
    robot_section()
    log_section()
