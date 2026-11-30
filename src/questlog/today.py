from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Digits, Label, ListItem, ListView, Sparkline, Static

from questlog.store import Store

PAGES = [
    ("today", "Today"),
    ("tasks", "Tasks"),
    ("goals", "Goals"),
    ("notes", "Notes"),
    ("shop", "Shop"),
    ("reports", "Reports"),
]


def bar(done: int, total: int, width: int = 24, fill: str = "", rest: str = "") -> Text:
    filled = round(width * done / total) if total else 0
    text = Text()
    text.append("█" * filled, style=fill)
    text.append("░" * (width - filled), style=rest)
    return text


class NavItem(Static):
    def __init__(self, page: str, label: str, number: int) -> None:
        super().__init__(f"{number} {label}")
        self.page = page

    def on_click(self) -> None:
        self.app.action_tab(self.page)


class NavBar(Horizontal):
    def compose(self) -> ComposeResult:
        with Horizontal(id="nav-pill"):
            for number, (page, label) in enumerate(PAGES, start=1):
                yield NavItem(page, label, number)

    def set_active(self, page: str) -> None:
        for item in self.query(NavItem):
            item.set_class(item.page == page, "-active")


class StatCard(Vertical):
    def __init__(self, caption: str, value_id: str, variant: str) -> None:
        super().__init__(classes=f"stat {variant}")
        self.caption = caption
        self.value_id = value_id

    def compose(self) -> ComposeResult:
        yield Label(self.caption, classes="caption")
        yield Digits("0", id=self.value_id)


class TodayPage(VerticalScroll):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.task_ids: list[int] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="hero"):
            yield Label(id="hero-title")
            yield Label(id="hero-sub")
            yield Static(id="hero-next")
        with Horizontal(id="stats"):
            yield StatCard("Done today", "stat-done", "done")
            yield StatCard("Points", "stat-points", "points")
            yield StatCard("Day streak", "stat-streak", "streak")
            yield StatCard("To do", "stat-todo", "todo")
        with Horizontal(id="today-main"):
            with Vertical(id="today-left", classes="card"):
                yield ListView(id="today-list")
            with Vertical(id="today-right"):
                with Horizontal(id="week", classes="card"):
                    for i in range(7):
                        yield Static(id=f"day-{i}", classes="day")
                yield Static(id="progress", classes="card")
                with Vertical(id="trend", classes="card"):
                    yield Sparkline([], id="spark")

    def on_mount(self) -> None:
        self.query_one("#today-left").border_title = "Today's tasks"
        self.query_one("#week").border_title = "This week"
        self.query_one("#progress").border_title = "Progress"
        self.query_one("#trend").border_title = "Last 14 days"

    @property
    def selected_task(self) -> int | None:
        index = self.query_one("#today-list", ListView).index
        if index is None or index >= len(self.task_ids):
            return None
        return self.task_ids[index]

    def update_from(self, store: Store, today: date) -> None:
        colors = self.app.get_css_variables()
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        left = len(tasks) - done
        balance = store.balance()

        hour = datetime.now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        self.query_one("#hero-title", Label).update(greeting)
        self.query_one("#hero-sub", Label).update(
            f"{left} task{'s' if left != 1 else ''} left  ·  {today:%A, %d %B}"
            if left
            else f"All clear for today  ·  {today:%A, %d %B}"
        )
        upcoming = next((t for t in tasks if not t["done"]), None)
        nxt = self.query_one("#hero-next", Static)
        nxt.display = upcoming is not None
        if upcoming:
            nxt.update(Text.assemble(("Next up  ", "dim"), (upcoming["title"], "bold"), f"   +{upcoming['points']}"))

        self.query_one("#stat-done", Digits).update(str(done))
        self.query_one("#stat-points", Digits).update(str(balance))
        self.query_one("#stat-streak", Digits).update(str(store.streak(today)))
        self.query_one("#stat-todo", Digits).update(str(left))

        self._fill_list(tasks, colors["ql-accent-text"])
        self._fill_week(store, today)
        total = len(tasks)
        pct = round(100 * done / total) if total else 0
        progress = Text.assemble((f"{pct}% complete\n", "bold"), bar(done, total, 30, colors["ql-accent"], colors["ql-soft"]))
        self.query_one("#progress", Static).update(progress)
        series = store.points_by_day(today - timedelta(days=13), today)
        self.query_one("#spark", Sparkline).data = [float(v) for _, v in series]

    def _fill_list(self, tasks: list[dict], accent: str) -> None:
        listing = self.query_one("#today-list", ListView)
        index = listing.index or 0
        listing.clear()
        self.task_ids = [t["id"] for t in tasks]
        if not tasks:
            listing.extend([ListItem(Label("Nothing planned. Press n to add a task."), classes="empty")])
            return
        items = []
        for t in tasks:
            title = Text(t["title"], style="strike dim" if t["done"] else "")
            row = [Label(Text("✔ " if t["done"] else "○ ", style=accent), classes="mark"), Label(title, classes="t-title")]
            if t["goal_title"]:
                row.append(Label(Text(t["goal_title"]), classes="t-goal"))
            row.append(Label(f"+{t['points']}", classes="t-pts"))
            items.append(ListItem(Horizontal(*row, classes="row")))
        listing.extend(items)
        self.call_after_refresh(setattr, listing, "index", min(index, len(items) - 1))

    def _fill_week(self, store: Store, today: date) -> None:
        monday = today - timedelta(days=today.weekday())
        earned = dict(store.points_by_day(monday, monday + timedelta(days=6)))
        for i in range(7):
            day = monday + timedelta(days=i)
            points = earned.get(day.isoformat(), 0)
            dots = "●" * min(3, math.ceil(points / 25)) if points else "·"
            cell = self.query_one(f"#day-{i}", Static)
            cell.update(f"{day:%a}\n[b]{day.day}[/b]\n{dots}")
            cell.set_class(day == today, "-today")
            cell.set_class(day > today, "-future")
