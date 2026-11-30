from __future__ import annotations

from datetime import date, timedelta

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import (
    DataTable,
    Footer,
    Header,
    Label,
    Select,
    Sparkline,
    Static,
    TabbedContent,
    TabPane,
)
from textual_plotext import PlotextPlot

from questlog.forms import ConfirmScreen, Field, FormScreen
from questlog.store import QuestError, Store

PERIODS = {"week": 7, "month": 30}


def bar(done: int, total: int, width: int = 24) -> str:
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


class QuestLogApp(App):
    TITLE = "QuestLog"
    CSS = """
    TabbedContent { height: 1fr; }
    DataTable { height: 1fr; }
    #summary { padding: 1 2; background: $boost; margin-bottom: 1; }
    #goalbars { padding: 1 2; }
    Sparkline { height: 5; margin: 0 2; }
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
        ("1", "tab('dashboard')", "Dashboard"),
        ("2", "tab('tasks')", "Tasks"),
        ("3", "tab('goals')", "Goals"),
        ("4", "tab('notes')", "Notes"),
        ("5", "tab('shop')", "Shop"),
        ("6", "tab('reports')", "Reports"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store) -> None:
        super().__init__()
        self.store = store

    @property
    def today(self) -> date:
        return date.today()

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(id="tabs"):
            with TabPane("Dashboard", id="dashboard"):
                with VerticalScroll():
                    yield Static(id="summary")
                    yield Label("Points earned, last 14 days", classes="heading")
                    yield Sparkline([], id="spark")
                    yield Label("Goal progress", classes="heading")
                    yield Static(id="goalbars")
            with TabPane("Tasks", id="tasks"):
                yield DataTable(id="tasks-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Goals", id="goals"):
                yield DataTable(id="goals-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Notes", id="notes"):
                yield DataTable(id="notes-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Shop", id="shop"):
                yield DataTable(id="shop-table", cursor_type="row", zebra_stripes=True)
                yield Label("Purchase history", classes="heading", id="history-title")
                yield DataTable(id="history", cursor_type="row")
            with TabPane("Reports", id="reports"):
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
        self.refresh_all()

    # Refresh
    def refresh_all(self) -> None:
        self.refresh_dashboard()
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

    def refresh_dashboard(self) -> None:
        today = self.today
        balance = self.store.balance()
        streak = self.store.streak(today)
        tasks = self.store.tasks(today)
        done = sum(t["done"] for t in tasks)
        self.sub_title = f"{balance} pts  |  streak {streak} d"
        self.query_one("#summary", Static).update(
            f"[b]Balance:[/b] {balance} pts    [b]Streak:[/b] {streak} day(s)    "
            f"[b]Tasks done:[/b] {done}/{len(tasks)}\n[dim]{bar(done, len(tasks), 40)}[/dim]"
        )
        series = self.store.points_by_day(today - timedelta(days=13), today)
        self.query_one("#spark", Sparkline).data = [float(v) for _, v in series]
        lines = Text()
        for g in self.store.goal_progress(today):
            pct = round(100 * g["done"] / g["total"]) if g["total"] else 0
            lines.append(f"{g['title']:<24} {bar(g['done'], g['total'])} {pct:>3}%\n")
        self.query_one("#goalbars", Static).update(lines if lines.plain else "No goals yet. Press n on the Goals tab.")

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
        self.query_one(TabbedContent).active = tab

    def action_new(self) -> None:
        {
            "goals": self.new_goal,
            "notes": self.new_note,
            "shop": self.new_prize,
        }.get(self.query_one(TabbedContent).active, self.new_task)()

    def action_complete(self) -> None:
        task_id = self._selected("#tasks-table")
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
        task_id = self._selected("#tasks-table")
        if task_id is None or self.query_one(TabbedContent).active != "tasks":
            return

        def after(confirmed: bool | None) -> None:
            if confirmed:
                self.store.delete_task(task_id)
                self.refresh_all()

        self.push_screen(ConfirmScreen("Delete this task?"), after)

    def action_buy(self) -> None:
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
