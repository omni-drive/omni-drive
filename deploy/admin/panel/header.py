from functools import partial

from nicegui import app, ui

from admin.backend import status
from admin.backend.robot import robot
from admin.backend.system import run_soon
from admin.panel.components import attempt, confirm, new_tab
from admin.panel.style import HEADER, TITLE

TABS = ("Notebook", "Students", "Settings", "Diagnostics")


def robot_menu() -> None:
    def log_out() -> None:
        app.storage.user.pop("admin", None)
        ui.navigate.reload()

    async def power(command: str, action: str, done: str) -> None:
        if await confirm(f"{action} robot?", "Student programs stop.", action):
            run_soon("systemctl", command)
            ui.notify(done)

    restart = partial(power, "reboot", "Restart", "The robot is restarting")
    off = "The robot is turning off. Flick the power switch after 15 seconds"
    with ui.button(icon="more_vert").props('flat round color=none aria-label="Menu"'), ui.menu():
        themes = ui.toggle({None: "Auto", False: "Light", True: "Dark"})
        themes.bind_value(app.storage.user, "dark").props("flat no-caps").classes("m-2")
        new_tab(ui.menu_item("Open JupyterLab"), "/lab")
        ui.separator()
        ui.menu_item("Restart robot", restart)
        ui.menu_item("Turn off robot", partial(power, "poweroff", "Turn off", off))
        ui.separator()
        ui.menu_item("Log out", log_out)


def header() -> ui.tabs:
    async def stop() -> None:
        await attempt(robot.stop, done="Wheels and student programs stopped")

    def update() -> None:
        telemetry = robot.telemetry()
        battery.set_visibility(telemetry is not None)
        if telemetry:
            power = telemetry.diagnostics.power
            low = power.is_critical or power.percentage < 20
            charge.text = f"{power.percentage:.0f}%"
            charge.classes(replace="text-negative" if low else "")

    with ui.header().classes(f"{HEADER} items-center gap-x-3 md:gap-x-6 gap-y-0 py-0 px-4"):
        ui.label(TITLE).classes("text-base font-medium py-3 max-md:grow")
        with ui.tabs().classes("max-md:order-last max-md:w-full") as tabs:
            for name in TABS:
                ui.tab(name).classes("px-3")
        ui.space().classes("max-md:hidden")
        with ui.row(wrap=False).classes("items-center gap-3"):
            with ui.row(wrap=False).classes("items-center gap-1") as battery:
                ui.icon("battery_full", size="xs")
                charge = ui.label()
            ui.button("Stop robot", on_click=stop, color="negative")
            robot_menu()
    update()
    ui.timer(3, update)
    return tabs


@ui.refreshable
def warnings() -> None:
    for message in status.warnings():
        with ui.row(wrap=False).classes("w-full items-center p-3 mt-4 rounded bg-gray-500/10"):
            ui.icon("warning", color="warning", size="sm")
            ui.label(message)
