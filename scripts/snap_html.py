"""Developer helper: render pages to HTML (colors from the compositor) so they can be screenshotted.

Usage: snap.py <outdir> [--theme name] [keys...]   keys: 1..6 pages, plus any pilot key names.
"""
import asyncio
import html
import sys
from pathlib import Path

from questlog.app import QuestLogApp
from questlog.db import connect
from questlog.store import Store

NAMES = {"1": "home", "2": "today", "3": "goals", "4": "shop", "5": "notes", "6": "reports"}
CELL_W, CELL_H = 10, 22


def _hex(color, default: str) -> str:
    if color is None:
        return default
    triplet = color.get_truecolor()
    return f"#{triplet.red:02x}{triplet.green:02x}{triplet.blue:02x}"


def strips_to_html(strips, default_bg: str, default_fg: str) -> str:
    rows = []
    for strip in strips:
        spans = []
        for seg in strip:
            style = seg.style
            fg = _hex(style.color if style else None, default_fg)
            bg = _hex(style.bgcolor if style else None, default_bg)
            if style and style.reverse:
                fg, bg = bg, fg
            css = [f"color:{fg}", f"background:{bg}"]
            if style and style.bold:
                css.append("font-weight:700")
            if style and style.dim:
                css.append("opacity:.6")
            if style and style.underline:
                css.append("text-decoration:underline")
            if style and style.strike:
                css.append("text-decoration:line-through")
            spans.append(f"<span style='{';'.join(css)}'>{html.escape(seg.text)}</span>")
        rows.append("<div class='r'>" + "".join(spans) + "</div>")
    return (
        "<html><head><meta charset='utf-8'><style>"
        f"body{{margin:0;background:{default_bg}}}"
        f".t{{font-family:'Cascadia Mono',Consolas,monospace;font-size:18px;line-height:{CELL_H}px;white-space:pre;}}"
        f".r{{display:flex;height:{CELL_H}px}}span{{display:block;height:{CELL_H}px;white-space:pre}}"
        "</style></head><body><div class='t'>" + "".join(rows) + "</div></body></html>"
    )


async def main(outdir: Path, keys: list[str], theme: str | None) -> None:
    outdir.mkdir(exist_ok=True)
    store = Store(connect(":memory:"))
    store.seed_if_empty()
    if theme:
        store.set_setting("theme", theme)
    app = QuestLogApp(store)
    async with app.run_test(size=(120, 36)) as pilot:
        for key in keys:
            await pilot.press(key)
            await pilot.pause(0.8)
            c = app.get_css_variables()
            page = strips_to_html(app.screen._compositor.render_strips(), c["ql-bg"], c["ql-ink"])
            (outdir / f"{NAMES.get(key, key)}.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv[1:]
    theme = None
    if "--theme" in args:
        i = args.index("--theme")
        theme = args[i + 1]
        del args[i : i + 2]
    asyncio.run(main(Path(args[0]), args[1:] or list(NAMES), theme))
