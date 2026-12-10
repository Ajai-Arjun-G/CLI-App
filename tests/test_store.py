from datetime import date, timedelta

import pytest

from questlog.db import connect
from questlog.store import QuestError, Store

TODAY = date(2026, 11, 30)  # a Monday


@pytest.fixture
def store():
    return Store(connect(":memory:"))


def test_complete_task_awards_points(store):
    task = store.add_task("Walk", 10, recurrence="daily")
    assert store.complete_task(task, TODAY) == 10
    assert store.balance() == 10


def test_double_completion_rejected(store):
    task = store.add_task("Walk", 10, recurrence="daily")
    store.complete_task(task, TODAY)
    with pytest.raises(QuestError):
        store.complete_task(task, TODAY)
    assert store.balance() == 10


def test_daily_task_resets_next_day(store):
    task = store.add_task("Walk", 10, recurrence="daily")
    store.complete_task(task, TODAY)
    store.complete_task(task, TODAY + timedelta(days=1))
    assert store.balance() == 20


def test_weekly_task_blocks_until_next_week(store):
    task = store.add_task("Gym", 30, recurrence="weekly")
    store.complete_task(task, TODAY)
    with pytest.raises(QuestError):
        store.complete_task(task, TODAY + timedelta(days=3))
    store.complete_task(task, TODAY + timedelta(days=7))
    assert store.balance() == 60


def test_buy_prize_deducts_points_and_stock(store):
    task = store.add_task("Big", 100)
    prize = store.add_prize("Movie", 60, stock=1)
    store.complete_task(task, TODAY)
    store.buy_prize(prize, TODAY)
    assert store.balance() == 40
    assert store.prizes()[0]["stock"] == 0
    with pytest.raises(QuestError):
        store.buy_prize(prize, TODAY)


def test_buy_rejected_without_points(store):
    prize = store.add_prize("Movie", 60)
    with pytest.raises(QuestError):
        store.buy_prize(prize, TODAY)
    assert store.balance() == 0
    assert store.purchases() == []


def test_todays_tasks_hides_old_and_future_one_offs(store):
    old = store.add_task("Old", 5)
    store.complete_task(old, TODAY - timedelta(days=2))
    store.add_task("Future", 5, due_date=(TODAY + timedelta(days=3)).isoformat())
    now = store.add_task("Now", 5)
    store.add_task("Daily", 5, recurrence="daily")
    store.complete_task(now, TODAY)
    assert {t["title"] for t in store.todays_tasks(TODAY)} == {"Now", "Daily"}


def test_move_goal_awards_bonus_once(store):
    goal = store.add_goal("Run", horizon="week", reward=50)
    assert store.move_goal(goal, "done", TODAY) == 50
    store.move_goal(goal, "doing", TODAY)
    assert store.move_goal(goal, "done", TODAY) == 0
    assert store.balance() == 50


def test_task_stage_follows_doing_and_done(store):
    task = store.add_task("Write", 10, recurrence="daily")
    assert store.tasks(TODAY)[0]["stage"] == "todo"
    store.set_doing(task, True, TODAY)
    assert store.tasks(TODAY)[0]["stage"] == "doing"
    assert store.tasks(TODAY + timedelta(days=1))[0]["stage"] == "todo"
    store.complete_task(task, TODAY)
    assert store.tasks(TODAY)[0]["stage"] == "done"


def test_prize_comments_and_next_prize(store):
    cheap = store.add_prize("Tea", 20, description="Green")
    store.add_prize("Trip", 500)
    store.add_prize_comment(cheap, "Soon")
    assert store.prizes()[0]["comments"] == 1
    assert store.next_prize()["name"] == "Tea"
    store.complete_task(store.add_task("Big", 100), TODAY)
    assert store.next_prize()["name"] == "Trip"


def test_goal_progress_and_streak(store):
    goal = store.add_goal("Fit")
    a = store.add_task("A", 5, goal, "daily")
    store.add_task("B", 5, goal, "daily")
    store.complete_task(a, TODAY - timedelta(days=1))
    store.complete_task(a, TODAY)
    progress = store.goal_progress(TODAY)[0]
    assert (progress["done"], progress["total"]) == (1, 2)
    assert store.streak(TODAY) == 2


def test_report_and_series(store):
    goal = store.add_goal("Fit")
    a = store.add_task("A", 10, goal, "daily")
    store.complete_task(a, TODAY - timedelta(days=1))
    store.complete_task(a, TODAY)
    start = TODAY - timedelta(days=6)
    report = store.report(start, TODAY)
    assert report["earned"] == 20 and report["completed"] == 2
    assert report["by_goal"][0]["goal"] == "Fit"
    series = store.points_by_day(start, TODAY)
    assert len(series) == 7 and series[-1][1] == 10
    assert store.balance_by_day(start, TODAY)[-1][1] == 20


def test_all_clear_and_streak_bonuses(store):
    a = store.add_task("A", 10, recurrence="daily")
    b = store.add_task("B", 10, recurrence="daily")
    for offset in (2, 1):
        day = TODAY - timedelta(days=offset)
        store.complete(a, day)
        store.complete(b, day)
    first = store.complete(a, TODAY)
    assert [x["reason"] for x in first["bonuses"]] == ["3-day streak"]
    result = store.complete(b, TODAY)
    assert [x["reason"] for x in result["bonuses"]] == ["All daily tasks cleared"]
    assert store.balance() == 6 * 10 + 3 * 10 + 15  # tasks + three all-clears + streak bonus


def test_bonus_not_paid_twice(store):
    a = store.add_task("A", 10, recurrence="daily")
    store.add_task("B", 10, recurrence="daily")
    store._award_bonuses(TODAY)
    assert store.complete(a, TODAY)["bonuses"] == []


def test_levels():
    from questlog.store import level_for

    assert level_for(0)["level"] == 1
    assert level_for(99)["level"] == 1
    assert level_for(100)["level"] == 2
    assert level_for(300)["level"] == 3


def test_level_up_reported(store):
    task = store.add_task("Big", 120)
    assert store.complete(task, TODAY)["level_up"] == 2


def test_prize_edit_remove_saving_and_use(store):
    p = store.add_prize("Movie", 60, icon="movie")
    store.update_prize(p, cost=80, stock=2)
    assert store.prizes()[0]["cost"] == 80
    store.set_saving(p)
    assert store.saving_for()["id"] == p
    assert store.next_prize()["id"] == p
    task = store.add_task("Big", 100)
    store.complete(task, TODAY)
    store.buy_prize(p, TODAY)
    assert store.ready_counts() == {p: 1}
    assert store.use_prize(p, TODAY) == "Movie"
    with pytest.raises(QuestError):
        store.use_prize(p, TODAY)
    store.delete_prize(p)
    assert store.prizes() == [] and store.saving_for() is None


def test_achievements_unlock(store):
    task = store.add_task("A", 5)
    assert not store.achievements(TODAY)[0]["unlocked"]
    store.complete(task, TODAY)
    assert store.achievements(TODAY)[0]["unlocked"]


def test_pace_and_eta(store):
    assert store.eta_days(50, TODAY) is None
    task = store.add_task("A", 70)
    store.complete(task, TODAY)
    assert store.pace(TODAY) == 5.0  # 70 points over 14 days
    assert store.eta_days(60, TODAY) == 0
    assert store.eta_days(100, TODAY) == 6  # gap 30 at 5/day
