from nicegui import app, ui

TITLE = "OmniDrive admin"
CONTENT = "w-full max-w-4xl mx-auto px-4 py-0 gap-0"
MUTED = "text-gray-600 dark:text-gray-400"
LINE = "border-b border-gray-500/25 last:border-0"
HEADER = "bg-[white] dark:bg-[#121212] text-[black] dark:text-[white] border-b border-gray-500/25"
GRID = "w-full grid md:grid-cols-3 gap-x-10 py-8"
CSS = """
body.body--dark { --q-primary: #4f83f5 !important; color-scheme: dark; }
.q-tab-panels .q-panel { overflow: hidden; }
.q-uploader__header { position: relative; }
.q-uploader__header .q-btn { position: static; }
.q-uploader__title { font-weight: 400; }
.q-uploader__subtitle, .q-uploader__list { display: none; }
"""

ui.button.default_props("no-caps unelevated")
ui.tabs.default_props("no-caps")


def theme() -> None:
    app.storage.user.setdefault("dark", None)
    ui.colors(primary="#2563eb")
    ui.add_css(CSS)
    ui.dark_mode().bind_value(app.storage.user, "dark")
