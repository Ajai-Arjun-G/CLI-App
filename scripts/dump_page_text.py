"""Developer helper: dump a rendered page as plain text."""
import asyncio
import sys

from questlog.app import QuestLogApp
from questlog.db import connect
from questlog.store import Store


async def main(keys: str, size: tuple[int, int]) -> None:
    store = Store(connect(":memory:"))
    store.seed_if_empty()
    app = QuestLogApp(store)
    async with app.run_test(size=size) as pilot:
        for key in keys.split(","):
            if key and key != "-":
                await pilot.press(key)
                await pilot.pause(0.6)
        await pilot.pause(0.6)
        strips = app.screen._compositor.render_strips()
        with open("shot.txt", "w", encoding="utf-8") as out:
            out.write("\n".join(strip.text.rstrip() for strip in strips))


if __name__ == "__main__":
    keys = sys.argv[1] if len(sys.argv) > 1 else ""
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    height = int(sys.argv[3]) if len(sys.argv) > 3 else 34
    asyncio.run(main(keys, (width, height)))
