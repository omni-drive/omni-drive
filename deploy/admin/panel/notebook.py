from functools import partial
from urllib.parse import urlencode

from nicegui import ui

from admin.backend import notebooks
from admin.panel.components import (
    attempt,
    confirm,
    date,
    download,
    icon_button,
    new_tab,
    note,
    section,
    upload,
)
from admin.panel.header import warnings
from admin.panel.style import LINE


@ui.refreshable
def notebook_list() -> None:
    async def select(name: str) -> None:
        await attempt(notebooks.select, name or None, done="Students will now get this notebook")
        notebook_list.refresh()

    async def delete(name: str) -> None:
        if await confirm(f"Delete {name}?", "This cannot be undone.", "Delete"):
            await attempt(notebooks.delete, name, done="Deleted")
            notebook_list.refresh()

    async def edit_copy() -> None:
        name = await attempt(notebooks.copy_original)
        if name:
            ui.navigate.to(f"/edit?{urlencode({'name': name})}", new_tab=True)
        notebook_list.refresh()

    warnings.refresh()
    selected = notebooks.selected() or ""
    for name in ("", *notebooks.names()):
        with ui.row(wrap=False).classes(f"{LINE} w-full items-center py-1"):
            option = {name: name or "Original notebook"}
            chosen = name if name == selected else None
            radio = ui.radio(option, value=chosen, on_change=partial(select, name))
            radio.classes("grow break-all")
            if name:
                changed = date(notebooks.template(name).stat().st_mtime)
                note(changed).classes("max-md:hidden")
            with ui.row(wrap=False).classes("gap-1"):
                if name:
                    new_tab(icon_button("edit", "Edit"), f"/admin/edit?{urlencode({'name': name})}")
                else:
                    icon_button("edit", "Edit a copy", edit_copy)
                read = notebooks.template(name or None).read_bytes
                file = partial(download, name or "notebook.ipynb", read)
                icon_button("download", "Download", file)
                if name:
                    icon_button("delete", "Delete", partial(delete, name))


def notebook_tab() -> None:
    async def save(files: dict[str, bytes]) -> None:
        checked = await attempt(notebooks.check, files) or {}
        replaced = ", ".join(name for name in notebooks.names() if name in checked)
        lost = "The version on the robot will be lost."
        if replaced and not await confirm(f"Replace {replaced}?", lost, "Replace"):
            return
        if checked:
            done = "Uploaded. Students will now get this notebook"
            await attempt(notebooks.save, checked, done=done)
        notebook_list.refresh()

    with section("Lab notebook", "Students get the selected notebook when they run lab-start."):
        with ui.column().classes("w-full gap-0"):
            notebook_list()
        upload("Drop .ipynb files here or click to choose", save)
