from functools import partial
from pathlib import PurePath
from urllib.parse import quote, urlencode

from nicegui import events, ui

from admin.backend import classes
from admin.panel.components import (
    attempt,
    confirm,
    date,
    download,
    icon_button,
    item,
    new_tab,
    note,
    section,
    size,
)
from admin.panel.style import LINE

KEPT = {0: "None", 10: "Last 10", 20: "Last 20", 50: "Last 50", 100: "Last 100"}


@ui.refreshable
async def students_tab() -> None:
    async def delete(title: str, folder: str) -> None:
        if await confirm(f"Delete {title}?", "This cannot be undone.", "Delete"):
            await attempt(classes.delete, folder, done="Deleted")
            students_tab.refresh()

    async def keep(event: events.ValueChangeEventArguments) -> None:
        question = f"Keep the last {event.value} classes?" if event.value else "Keep no classes?"
        consequence = "Older classes are deleted now and after each class."
        if await confirm(question, consequence, "Save"):
            await attempt(classes.keep, event.value, done="Saved")
        students_tab.refresh()

    async def start() -> None:
        button.disable()
        moved = "move to Archived files" if classes.kept() else "are deleted"
        consequence = f"All files in the lab folder {moved}. Students get a new notebook."
        if await confirm("Start new class?", consequence, "Start"):
            await attempt(classes.start, done="New class started")
        students_tab.refresh()

    current = await attempt(classes.current) or []
    archived = await attempt(classes.archived) or {}
    ui.context.slot.parent.clear()
    with section("Current class", "Files in the student JupyterLab."):
        with ui.column().classes("w-full gap-0"):
            for name, length, changed in current:
                with item(name, f"{date(changed)}, {size(length)}"):
                    new_tab(icon_button("open_in_new", "Open"), f"/lab/tree/{quote(name)}")
                    icon_button("download", "Download", partial(download, name, classes.read, name))
            if not current:
                note("No files yet")
        button = ui.button("Start new class", on_click=start)
    with section("Archived files", "Student files from previous classes."):
        kept = ui.select(KEPT, value=classes.kept(), label="Keep classes", on_change=keep)
        kept.classes("w-40")
        with ui.column().classes("w-full gap-0"):
            for folder, files in archived.items():
                title = f"Class {int(folder[:4])}"
                ended = date(max(changed for _, _, changed in files))
                count = f"{len(files)} {'file' if len(files) == 1 else 'files'}"
                with ui.expansion(title, caption=f"{ended}, {count}").classes(f"{LINE} w-full"):
                    for name, length, _ in files:
                        path = f"{folder}/{name}"
                        with item(name, size(length)):
                            if name.endswith(".ipynb"):
                                view = f"/admin/view?{urlencode({'path': path})}"
                                new_tab(icon_button("visibility", "View"), view)
                            read = partial(classes.read_archived, path)
                            file = partial(download, PurePath(name).name, read)
                            icon_button("download", "Download", file)
                    remove = partial(delete, title.lower(), folder)
                    ui.button("Delete class", on_click=remove).props("flat color=negative")
            if not archived:
                note("No archived files")
