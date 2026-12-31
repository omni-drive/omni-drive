from importlib.metadata import version

from nicegui import app, run, ui

from admin.backend import passwords, updates, wifi
from admin.panel.components import attempt, confirm, new_tab, note, section, show, upload
from admin.panel.login import access

RELEASES = "https://github.com/omni-drive/omni-drive/releases/"
CHANNELS = {str(n): str(n) if n < 36 else f"{n} (5 GHz)" for n in (*range(1, 14), 36, 40, 44, 48)}
PASSWORDS = {
    passwords.set_robot: "Robot (this panel and SSH)",
    passwords.set_jupyter: "JupyterLab (empty for none)",
}


def wifi_section() -> None:
    settings = wifi.settings()

    async def save() -> None:
        values = (name.value, password.value, channel.value, hidden.value)
        await attempt(wifi.save, *values, done="Saved. Connect to the robot Wi-Fi again")

    with section("Wi-Fi", "Saving restarts the network, so this device has to reconnect."):
        if not settings:
            note("This robot has no hotspot from omni-image")
            return
        name = ui.input("Name", value=settings["ssid"]).classes("w-full")
        password = ui.input(
            "New password", placeholder="unchanged", password=True, password_toggle_button=True
        ).classes("w-full")
        channel = ui.select(CHANNELS, value=settings["channel"], label="Channel").classes("w-full")
        hidden = ui.checkbox(
            "Hide network name", value=settings.get("ignore_broadcast_ssid") == "1"
        )
        ui.button("Save Wi-Fi", on_click=save)


def password_section() -> None:
    async def save() -> None:
        action, done = ("Change", "changed") if password.value else ("Remove", "removed")
        if kind.value == passwords.set_jupyter:
            question = f"{action} the JupyterLab password?"
            if not await confirm(question, "Student programs stop.", action):
                return
        await attempt(kind.value, password.value, done=f"Password {done}")
        app.storage.user["admin"] = access(ui.context.client.request)
        password.value = ""

    with section("Passwords", "For this panel, the student JupyterLab and SSH."):
        kind = ui.select(PASSWORDS, value=passwords.set_robot, label="Used for").classes("w-full")
        password = ui.input("New password", password=True, password_toggle_button=True)
        password.classes("w-full")
        ui.button("Change password", on_click=save)


def update_section() -> None:
    received: dict[str, tuple[str, bytes]] = {}

    async def receive(files: dict[str, bytes]) -> None:
        for name, content in files.items():
            kind = await attempt(updates.recognise, content)
            if kind:
                received[kind] = name, content
        waiting.text = ""
        if len(received) == 1:
            other = ".bin" if ".whl" in received else ".whl"
            waiting.text = f"Got {next(iter(received.values()))[0]}. Now drop the {other} file."
        if len(received) < 2:
            return
        (library, wheel), (firmware, image) = received.pop(".whl"), received.pop(".bin")
        consequence = (
            "Student programs stop. Do not turn the robot off until the log says completed."
        )
        if await confirm(f"Install {library} and {firmware}?", consequence, "Install"):
            await attempt(updates.install, wheel, image)

    async def follow() -> None:
        text = await run.io_bound(updates.log)
        log.set_visibility(bool(text))
        show(log, text)

    with section("Update", f"Version {version('omni-drive')} is installed."):
        ui.label(
            "While connected to the internet, download the .whl and .bin files of the same release."
            " Then reconnect to the robot and drop them here."
        )
        new_tab(ui.button("Releases on GitHub", icon="open_in_new").props("outline"), RELEASES)
        upload("Drop the .whl and .bin files here or click to choose", receive)
        waiting = ui.label()
        log = ui.log().classes("w-full h-48")
        ui.timer(1.5, follow)


def settings_tab() -> None:
    wifi_section()
    password_section()
    update_section()
