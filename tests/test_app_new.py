import pytest
from textual.widgets import ContentSwitcher

from questlog.app import QuestLogApp
from questlog.db import connect
from questlog.store import Store
from questlog.widgets import Card


@pytest.fixture
def store():
    s = Store(connect(":memory:"))
    s.seed_if_empty()
    return s


async def test_every_page_renders_and_theme_cycles(store):
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 40)) as pilot:
        for key in "123456":
            await pilot.press(key)
            await pilot.pause()
        for _ in range(6):
            await pilot.press("t")
            await pilot.pause()


async def test_complete_task_from_today_board(store):
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.press("2")
        await pilot.pause()
        assert isinstance(app.focused, Card)
        await pilot.press("c")
        await pilot.pause()
        assert store.balance() > 0


async def test_start_moves_task_to_doing(store):
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.press("2")
        await pilot.pause()
        task_id = app.focused.data.id
        await pilot.press("s")
        await pilot.pause()
        assert next(t for t in store.tasks(app.today) if t["id"] == task_id)["stage"] == "doing"


async def test_goal_board_move_and_shop_buy(store):
    store.add_task("Big", 500)
    store.complete_task(store.tasks(__import__("datetime").date.today())[-1]["id"], __import__("datetime").date.today())
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        goal_id = app.focused.data.id
        await pilot.press("full_stop")
        await pilot.pause()
        assert next(g for g in store.goals() if g["id"] == goal_id)["stage"] in ("doing", "done")
        await pilot.press("4")
        await pilot.pause()
        assert isinstance(app.focused, Card)
        before = store.balance()
        await pilot.press("b")
        await pilot.pause()
        await pilot.press("y")
        await pilot.pause()
        assert store.balance() < before
        assert app.query_one("#pages", ContentSwitcher).current == "shop"


async def test_save_up_and_hud_level(store):
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.press("4")
        await pilot.pause()
        prize_id = app.focused.data.id
        await pilot.press("s")
        await pilot.pause()
        assert store.saving_for()["id"] == prize_id
        assert "LV 1" in str(app.query_one("#hud-level").render())


async def test_tick_task_from_home_and_enjoy_reward(store):
    from datetime import date

    app = QuestLogApp(store)
    async with app.run_test(size=(130, 44)) as pilot:
        await pilot.pause(0.5)
        assert getattr(app.focused, "board", None) == "tasks"
        await pilot.press("enter")
        await pilot.pause()
        assert store.balance() > 0
    big = store.add_task("Big", 500)
    store.complete(big, date.today())
    prize = store.prizes()[0]["id"]
    store.buy_prize(prize, date.today())
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 44)) as pilot:
        await pilot.press("4")
        await pilot.pause()
        assert store.ready_counts() == {prize: 1}
        await pilot.press("u")
        await pilot.pause()
        assert store.ready_counts() == {}


async def test_edit_prize_form(store):
    app = QuestLogApp(store)
    async with app.run_test(size=(130, 44)) as pilot:
        await pilot.press("4")
        await pilot.pause()
        prize_id = app.focused.data.id
        await pilot.press("e")
        await pilot.pause()
        app.screen.query_one("#name").value = "Renamed"
        await pilot.press("enter")
        await pilot.pause()
        assert next(p for p in store.prizes() if p["id"] == prize_id)["name"] == "Renamed"
