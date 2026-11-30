from __future__ import annotations

from datetime import date, timedelta

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    ContentSwitcher,
    DataTable,
    Footer,
    Label,
    ListView,
    Select,
    Static,
)
from textual_plotext import PlotextPlot

from questlog.forms import ConfirmScreen, Field, FormScreen
from questlog.store import QuestError, Store
from questlog.themes import DEFAULT, LABELS, THEMES
from questlog.today import PAGES, NavBar, TodayPage, bar

PERIODS = {"week": 7, "month": 30}


class QuestLogApp(App):
    TITLE = "QuestLog"
    CSS = """
    Screen { background: $background; }
    ContentSwitcher { height: 1fr; padding: 0 2; }
    DataTable { height: 1fr; }

    NavBar { dock: top; height: 3; margin: 1 0 0 0; align: center middle; }
    #nav-pill { width: auto; height: 3; background: $ql-soft; padding: 0 1; }
    NavItem { width: auto; height: 3; padding: 0 3; content-align: center middle; color: $ql-ink; }
    NavItem:hover { text-style: underline; }
    NavItem.-active { background: $ql-accent; color: $ql-on-accent; text-style: bold; }

    TodayPage { height: 1fr; padding-top: 1; }
    .card { background: $surface; border: round $ql-border; padding: 0 1; height: auto; }
    .card { border-title-color: $ql-accent-text; border-title-style: bold; }
    #hero { background: $ql-accent; color: $ql-on-accent; padding: 1 3; height: auto; margin-bottom: 1; }
    #hero-title { text-style: bold; }
    #hero-next { background: $ql-soft; color: $ql-ink; width: auto; padding: 0 2; margin-top: 0; }
    #stats { height: 6; margin-bottom: 1; }
    .stat { width: 1fr; height: 6; padding: 0 2; margin-right: 1; background: $ql-soft; color: $ql-ink; }
    .stat:last-child { margin-right: 0; }
    .stat .caption { text-style: bold; }
    .stat Digits { width: 1fr; }
    #today-main { height: auto; }
    #today-left { width: 2fr; height: auto; min-height: 12; }
    #today-right { width: 1fr; min-width: 36; margin-left: 2; height: auto; }
    #today-list { background: transparent; height: auto; max-height: 20; }
    #today-list > ListItem { background: transparent; color: $foreground; height: 3; padding: 0 1; }
    #today-list > ListItem.-highlight { background: $ql-soft; color: $ql-ink; }
    #today-list:focus > ListItem.-highlight { background: $ql-accent; color: $ql-on-accent; }
    #today-list:focus > ListItem.-highlight .t-pts { color: $ql-on-accent; }
    #today-list:focus > ListItem.-highlight .t-goal { background: $ql-soft; color: $ql-ink; }
    .row { height: 3; align-vertical: middle; }
    .row Label { height: 1; }
    .mark { width: 3; }
    .t-title { width: 1fr; }
    .t-goal { background: $ql-soft; color: $ql-ink; padding: 0 1; margin-right: 2; }
    .t-pts { color: $ql-accent-text; text-style: bold; width: 6; text-align: right; }
    #week { height: 6; padding: 0; }
    .day { width: 1fr; height: 4; content-align: center middle; text-align: center; margin: 0 0; }
    .day.-today { background: $ql-accent; color: $ql-on-accent; text-style: bold; }
    .day.-future { color: $ql-border; }
    #progress { height: 4; margin-top: 1; }
    #trend { margin-top: 1; height: 4; }
    Sparkline { height: 2; width: 1fr; }
    Sparkline > .sparkline--max-color { color: $ql-accent; }
    Sparkline > .sparkline--min-color { color: $ql-soft; }

    .heading { text-style: bold; color: $text-primary; padding: 1 2 0 2; }
    #history-title { margin-top: 1; }
    #history { height: 8; }
    #report-top { height: 3; padding: 0 2; }
    #report-top Label { padding: 1 2 0 0; }
    #report-top Select { width: 24; }
    #report-summary { padding: 0 2; height: auto; }
    PlotextPlot { height: 16; margin: 1 2; }
    """
    BINDINGS = [
        ("n", "new", "New"),
        ("c", "complete", "Complete"),
        ("b", "buy", "Buy"),
        ("x", "delete_task", "Delete task"),
        ("t", "cycle_theme", "Color"),
        Binding("1", "tab('today')", "Today", show=False),
        Binding("2", "tab('tasks')", "Tasks", show=False),
        Binding("3", "tab('goals')", "Goals", show=False),
        Binding("4", "tab('notes')", "Notes", show=False),
        Binding("5", "tab('shop')", "Shop", show=False),
        Binding("6", "tab('reports')", "Reports", show=False),
        ("left_square_bracket", "step(-1)", "Prev page"),
        ("right_square_bracket", "step(1)", "Next page"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store) -> None:
        super().__init__()
        self.store = store
        for theme in THEMES.values():
            self.register_theme(theme)
        saved = self.store.get_setting("theme", DEFAULT)
        self.color_key = saved if saved in THEMES else DEFAULT
        self.theme = THEMES[self.color_key].name

    @property
    def today(self) -> date:
        return date.today()

    def compose(self) -> ComposeResult:
        yield NavBar()
        with ContentSwitcher(initial="today", id="pages"):
            yield TodayPage(id="today")
            with Vertical(id="tasks"):
                yield DataTable(id="tasks-table", cursor_type="row", zebra_stripes=True)
            with Vertical(id="goals"):
                yield DataTable(id="goals-table", cursor_type="row", zebra_stripes=True)
            with Vertical(id="notes"):
                yield DataTable(id="notes-table", cursor_type="row", zebra_stripes=True)
            with Vertical(id="shop"):
                yield DataTable(id="shop-table", cursor_type="row", zebra_stripes=True)
                yield Label("Purchase history", classes="heading", id="history-title")
                yield DataTable(id="history", cursor_type="row")
            with Vertical(id="reports"):
                with VerticalScroll():
                    with Horizontal(id="report-top"):
                        yield Label("Period")
                        yield Select(
                            [("Weekly (7 days)", "week"), ("Monthly (30 days)", "month")],
                            value="week",
                            allow_blank=False,
                            id="period",
                        )
                    yield Static(id="report-summary")
                    yield PlotextPlot(id="points-plot")
                    yield PlotextPlot(id="balance-plot")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#tasks-table", DataTable).add_columns("Done", "Task", "Goal", "Pts", "Repeat", "Due")
        self.query_one("#goals-table", DataTable).add_columns("Goal", "Progress", "Target", "Status")
        self.query_one("#notes-table", DataTable).add_columns("When", "About", "Note")
        self.query_one("#shop-table", DataTable).add_columns("Prize", "Cost", "Stock", "Status")
        self.query_one("#history", DataTable).add_columns("Date", "Prize", "Cost")
        self.query_one(NavBar).set_active("today")
        self.refresh_all()

    # Refresh
    @property
    def page(self) -> str:
        return self.query_one(ContentSwitcher).current or "today"

    def refresh_all(self) -> None:
        self.sub_title = f"{self.store.balance()} pts"
        self.query_one(TodayPage).update_from(self.store, self.today)
        self.refresh_tasks()
        self.refresh_goals()
        self.refresh_notes()
        self.refresh_shop()
        self.refresh_reports()

    def _fill(self, table: DataTable, rows: list[tuple[str, tuple]]) -> None:
        row = table.cursor_row
        table.clear()
        for key, cells in rows:
            table.add_row(*cells, key=key)
        if table.row_count:
            table.move_cursor(row=min(row, table.row_count - 1))

    def _selected(self, table_id: str) -> int | None:
        table = self.query_one(table_id, DataTable)
        if not table.row_count:
            return None
        return int(table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value)

    def refresh_tasks(self) -> None:
        rows = [
            (
                str(t["id"]),
                (
                    Text("✔", style="green") if t["done"] else Text("○"),
                    t["title"],
                    t["goal_title"] or "-",
                    t["points"],
                    t["recurrence"],
                    t["due_date"] or "-",
                ),
            )
            for t in self.store.tasks(self.today)
        ]
        self._fill(self.query_one("#tasks-table", DataTable), rows)

    def refresh_goals(self) -> None:
        rows = []
        for g in self.store.goal_progress(self.today):
            pct = round(100 * g["done"] / g["total"]) if g["total"] else 0
            rows.append((str(g["id"]), (g["title"], f"{bar(g['done'], g['total'], 12)} {pct}%", g["target_date"] or "-", g["status"])))
        self._fill(self.query_one("#goals-table", DataTable), rows)

    def refresh_notes(self) -> None:
        rows = []
        for n in self.store.notes():
            about = n["task_title"] or n["goal_title"] or "-"
            rows.append((str(n["id"]), (n["created_at"][:16], about, n["body"])))
        self._fill(self.query_one("#notes-table", DataTable), rows)

    def refresh_shop(self) -> None:
        balance = self.store.balance()
        rows = []
        for p in self.store.prizes():
            if p["stock"] is not None and p["stock"] <= 0:
                status = "sold out"
            elif balance >= p["cost"]:
                status = "can buy"
            else:
                status = f"need {p['cost'] - balance} more"
            rows.append((str(p["id"]), (p["name"], p["cost"], "∞" if p["stock"] is None else p["stock"], status)))
        self._fill(self.query_one("#shop-table", DataTable), rows)
        history = [(str(p["id"]), (p["purchased_on"], p["prize_name"], p["cost"])) for p in self.store.purchases()]
        self._fill(self.query_one("#history", DataTable), history)

    def refresh_reports(self) -> None:
        period = self.query_one("#period", Select).value
        days = PERIODS.get(period, 7)
        end = self.today
        start = end - timedelta(days=days - 1)
        report = self.store.report(start, end)
        goals = "\n".join(
            f"  {g['goal']:<24} {g['points']:>5} pts  {g['tasks']} task(s)" for g in report["by_goal"]
        ) or "  No completed tasks in this period."
        self.query_one("#report-summary", Static).update(
            f"[b]Earned:[/b] {report['earned']}   [b]Spent:[/b] {report['spent']}   "
            f"[b]Completed:[/b] {report['completed']}   [b]Avg/day:[/b] {report['avg_per_day']}\n{goals}"
        )
        points = self.store.points_by_day(start, end)
        plot = self.query_one("#points-plot", PlotextPlot)
        plot.plt.clear_figure()
        xs = list(range(len(points)))
        plot.plt.bar(xs, [v for _, v in points])
        plot.plt.xticks(xs, [d[5:] for d, _ in points])
        plot.plt.title("Points earned per day")
        plot.refresh()
        balance = self.store.balance_by_day(start, end)
        plot = self.query_one("#balance-plot", PlotextPlot)
        plot.plt.clear_figure()
        xs = list(range(len(balance)))
        plot.plt.plot(xs, [v for _, v in balance], marker="braille")
        plot.plt.xticks(xs, [d[5:] for d, _ in balance])
        plot.plt.title("Point balance")
        plot.refresh()

    # Actions
    def action_tab(self, tab: str) -> None:
        self.query_one(ContentSwitcher).current = tab
        self.query_one(NavBar).set_active(tab)

    def action_step(self, delta: int) -> None:
        pages = [p for p, _ in PAGES]
        self.action_tab(pages[(pages.index(self.page) + delta) % len(pages)])

    def action_cycle_theme(self) -> None:
        keys = list(THEMES)
        self.color_key = keys[(keys.index(self.color_key) + 1) % len(keys)]
        self.theme = THEMES[self.color_key].name
        self.store.set_setting("theme", self.color_key)
        self.refresh_all()
        self.notify(LABELS[self.color_key], title="Color")

    def action_new(self) -> None:
        {
            "goals": self.new_goal,
            "notes": self.new_note,
            "shop": self.new_prize,
        }.get(self.page, self.new_task)()

    def _selected_task(self) -> int | None:
        if self.page == "today":
            return self.query_one(TodayPage).selected_task
        if self.page == "tasks":
            return self._selected("#tasks-table")
        return None

    def action_complete(self) -> None:
        task_id = self._selected_task()
        if task_id is None:
            return
        try:
            points = self.store.complete_task(task_id, self.today)
        except QuestError as err:
            self.notify(str(err), severity="warning")
            return
        self.notify(f"+{points} points", title="Task completed")
        self.refresh_all()

    def action_delete_task(self) -> None:
        task_id = self._selected_task()
        if task_id is None:
            return

        def after(confirmed: bool | None) -> None:
            if confirmed:
                self.store.delete_task(task_id)
                self.refresh_all()

        self.push_screen(ConfirmScreen("Delete this task?"), after)

    def action_buy(self) -> None:
        if self.page != "shop":
            return
        prize_id = self._selected("#shop-table")
        if prize_id is None:
            return
        prize = next(p for p in self.store.prizes() if p["id"] == prize_id)

        def after(confirmed: bool | None) -> None:
            if not confirmed:
                return
            try:
                name = self.store.buy_prize(prize_id, self.today)
            except QuestError as err:
                self.notify(str(err), severity="error")
                return
            self.notify(f"Enjoy your {name}!", title="Purchased")
            self.refresh_all()

        self.push_screen(ConfirmScreen(f"Buy {prize['name']} for {prize['cost']} pts?"), after)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id == "today-list":
            self.action_complete()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "tasks-table":
            self.action_complete()
        elif event.data_table.id == "shop-table":
            self.action_buy()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "period":
            self.refresh_reports()

    # Forms
    def _int(self, text: str, label: str, allow_empty: bool = False) -> int | None:
        text = text.strip()
        if not text and allow_empty:
            return None
        try:
            return int(text)
        except ValueError:
            raise QuestError(f"{label} must be a whole number.") from None

    def _date(self, text: str) -> str | None:
        text = text.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            raise QuestError("Dates must look like 2026-12-31.") from None

    def _submit(self, action) -> None:
        try:
            action()
        except QuestError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_all()

    def new_task(self) -> None:
        goals = [(g["title"], g["id"]) for g in self.store.goals()]
        fields = [
            Field("title", "Task"),
            Field("points", "Points", "10"),
            Field("goal", "Goal (optional)", options=goals, allow_blank=True),
            Field("recurrence", "Repeats", "none", options=[("Once", "none"), ("Daily", "daily"), ("Weekly", "weekly")]),
            Field("due", "Due date (YYYY-MM-DD, optional)"),
        ]

        def after(v: dict | None) -> None:
            if v:
                self._submit(
                    lambda: self.store.add_task(
                        v["title"], self._int(v["points"], "Points"), v["goal"], v["recurrence"], self._date(v["due"])
                    )
                )

        self.push_screen(FormScreen("New task", fields), after)

    def new_goal(self) -> None:
        fields = [Field("title", "Goal"), Field("description", "Description"), Field("target", "Target date (YYYY-MM-DD, optional)")]

        def after(v: dict | None) -> None:
            if v:
                self._submit(lambda: self.store.add_goal(v["title"], v["description"], self._date(v["target"])))

        self.push_screen(FormScreen("New goal", fields), after)

    def new_prize(self) -> None:
        fields = [Field("name", "Prize"), Field("cost", "Cost (points)", "50"), Field("stock", "Stock (blank = unlimited)")]

        def after(v: dict | None) -> None:
            if v:
                self._submit(
                    lambda: self.store.add_prize(
                        v["name"], self._int(v["cost"], "Cost"), self._int(v["stock"], "Stock", allow_empty=True)
                    )
                )

        self.push_screen(FormScreen("New prize", fields), after)

    def new_note(self) -> None:
        goals = [(g["title"], g["id"]) for g in self.store.goals()]
        tasks = [(t["title"], t["id"]) for t in self.store.tasks(self.today)]
        fields = [
            Field("body", "Note / comment"),
            Field("goal", "Goal (optional)", options=goals, allow_blank=True),
            Field("task", "Task (optional)", options=tasks, allow_blank=True),
        ]

        def after(v: dict | None) -> None:
            if v:
                self._submit(lambda: self.store.add_note(v["body"], v["goal"], v["task"]))

        self.push_screen(FormScreen("New note", fields), after)
