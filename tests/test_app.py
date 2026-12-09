import pytest
from textual.widgets import DataTable

from questlog.app import QuestLogApp
from questlog.db import connect
from questlog.store import Store


@pytest.mark.asyncio
async def test_complete_and_buy_flow():
    store = Store(connect(":memory:"))
    store.seed_if_empty()
    app = QuestLogApp(store)
    async with app.run_test() as pilot:
        await pilot.press("2")
        await pilot.press("c")
        assert store.balance() > 0
        await pilot.press("5")
        table = app.query_one("#shop-table", DataTable)
        assert table.row_count == 6
        await pilot.press("n")
        await pilot.pause()
        await pilot.press("escape")
