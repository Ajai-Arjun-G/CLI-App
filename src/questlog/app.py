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
from questlog.store import CATEGORIES, QuestError, Store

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
    #shop-head { padding: 1 2; background: $boost; }
    #shop-detail { padding: 1 2; height: auto; border: round $primary; margin: 1 2; }
    #shop-table { height: 12; }
    #inventory { height: 8; }
    #achievements { padding: 1 2; }
    """
    BINDINGS = [
        ("n", "new", "New"),
        ("c", "complete", "Complete"),
        ("b", "buy", "Buy"),
        ("x", "delete", "Delete"),
        ("s", "save_for", "Save for"),
        ("u", "use", "Use reward"),
        ("e", "edit_prize", "Edit prize"),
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
                    yield Label("Achievements", classes="heading")
                    yield Static(id="achievements")
            with TabPane("Tasks", id="tasks"):
                yield DataTable(id="tasks-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Goals", id="goals"):
                yield DataTable(id="goals-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Notes", id="notes"):
                yield DataTable(id="notes-table", cursor_type="row", zebra_stripes=True)
            with TabPane("Shop", id="shop"):
                with VerticalScroll():
                    yield Static(id="shop-head")
                    yield DataTable(id="shop-table", cursor_type="row", zebra_stripes=True)
                    yield Static(id="shop-detail")
                    yield Label("Your rewards (u to enjoy one)", classes="heading", id="history-title")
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
        self.query_one("#shop-table", DataTable).add_columns("", "Prize", "Type", "Cost", "Stock", "Progress", "Status")
        self.query_one("#history", DataTable).add_columns("", "Prize", "Cost", "Bought", "State")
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
        lv = self.store.level()
        self.sub_title = f"Lv {lv['level']} {lv['title']}  |  {balance} pts  |  streak {streak} d"
        saving = self.store.saving_for()
        goal_line = ""
        if saving:
            goal_line = f"\n[b]Saving for:[/b] {saving['icon']} {saving['name']}  {bar(min(balance, saving['cost']), saving['cost'], 20)}  {balance}/{saving['cost']}"
        self.query_one("#summary", Static).update(
            f"[b]Level {lv['level']} {lv['title']}[/b]  {bar(lv['into'], lv['span'], 30)}  {lv['next'] - lv['xp']} XP to next\n"
            f"[b]Balance:[/b] [yellow]{balance} pts[/yellow]    [b]Streak:[/b] {streak} day(s)    "
            f"[b]Tasks done:[/b] {done}/{len(tasks)}\n[dim]{bar(done, len(tasks), 40)}[/dim]{goal_line}"
        )
        ach = Text()
        for a in self.store.achievements(today):
            ach.append(("🏆 " if a["unlocked"] else "🔒 ") + f"{a['name']:<16}", style="" if a["unlocked"] else "dim")
            ach.append(f" {a['desc']}\n", style="dim")
        self.query_one("#achievements", Static).update(ach)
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
        self.query_one("#shop-head", Static).update(
            f"[b]Your points:[/b] [yellow]{balance}[/yellow]    "
            "[dim]enter buy · s save up for · e edit · x remove · n new prize[/dim]"
        )
        rows = []
        for p in self.store.prizes():
            out = p["stock"] is not None and p["stock"] <= 0
            if out:
                status = Text("sold out", style="red")
            elif balance >= p["cost"]:
                status = Text("can buy", style="bold green")
            else:
                status = Text(f"need {p['cost'] - balance} more", style="dim")
            name = ("★ " if p["saving"] else "") + p["name"]
            rows.append((
                str(p["id"]),
                (p["icon"], name, p["category"], Text(str(p["cost"]), style="yellow"),
                 "∞" if p["stock"] is None else p["stock"], bar(min(balance, p["cost"]), p["cost"], 10), status),
            ))
        self._fill(self.query_one("#shop-table", DataTable), rows)
        self._shop_detail()
        history = []
        for p in self.store.purchases():
            state = Text("enjoyed", style="dim") if p["used_on"] else Text("ready", style="bold green")
            history.append((str(p["id"]), (p["icon"], p["prize_name"], p["cost"], p["purchased_on"], state)))
        self._fill(self.query_one("#history", DataTable), history)

    def _shop_detail(self) -> None:
        prize_id = self._selected("#shop-table")
        prize = next((p for p in self.store.prizes() if p["id"] == prize_id), None)
        detail = self.query_one("#shop-detail", Static)
        if prize is None:
            detail.update("No prizes yet. Press n to add one.")
            return
        saving = "  [yellow]★ saving up for this[/yellow]" if prize["saving"] else ""
        detail.update(f"[b]{prize['icon']} {prize['name']}[/b]  [dim]{prize['category']}[/dim]{saving}\n{prize['description'] or '[dim]No description.[/dim]'}")

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "shop-table":
            self._shop_detail()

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
            result = self.store.complete(task_id, self.today)
        except QuestError as err:
            self.notify(str(err), severity="warning")
            return
        self.notify(f"+{result['points']} points", title="Task completed")
        for bonus in result["bonuses"]:
            self.notify(f"+{bonus['points']}  {bonus['reason']}", title="Bonus!")
        if result["level_up"]:
            self.notify(f"You reached level {result['level_up']}: {result['title']}", title="Level up!")
        self.refresh_all()

    def action_delete(self) -> None:
        tab = self.query_one(TabbedContent).active
        if tab == "shop":
            prize_id = self._selected("#shop-table")
            if prize_id is None:
                return

            def gone(confirmed: bool | None) -> None:
                if confirmed:
                    self.store.delete_prize(prize_id)
                    self.refresh_all()

            self.push_screen(ConfirmScreen("Remove this prize from the shop?"), gone)
            return
        task_id = self._selected("#tasks-table")
        if task_id is None or tab != "tasks":
            return

        def after(confirmed: bool | None) -> None:
            if confirmed:
                self.store.delete_task(task_id)
                self.refresh_all()

        self.push_screen(ConfirmScreen("Delete this task?"), after)

    def _on_shop(self) -> bool:
        return self.query_one(TabbedContent).active == "shop"

    def action_save_for(self) -> None:
        prize_id = self._selected("#shop-table")
        if prize_id is None or not self._on_shop():
            return
        current = self.store.saving_for()
        self.store.set_saving(None if current and current["id"] == prize_id else prize_id)
        self.refresh_all()

    def action_use(self) -> None:
        purchase_id = self._selected("#history")
        if purchase_id is None or not self._on_shop():
            return
        self._submit(lambda: self.notify(f"Enjoy your {self.store.use_purchase(purchase_id, self.today)}!"))

    def action_edit_prize(self) -> None:
        prize_id = self._selected("#shop-table")
        if prize_id is None or not self._on_shop():
            return
        p = next(p for p in self.store.prizes() if p["id"] == prize_id)
        fields = self._prize_fields(p)

        def after(v: dict | None) -> None:
            if v:
                self._submit(
                    lambda: self.store.update_prize(
                        prize_id, name=v["name"], icon=v["icon"] or "🎁", category=v["category"] or "Treat",
                        cost=self._int(v["cost"], "Cost"), stock=self._int(v["stock"], "Stock", allow_empty=True),
                        description=v["description"],
                    )
                )

        self.push_screen(FormScreen("Edit prize", fields), after)

    def _prize_fields(self, p=None) -> list[Field]:
        return [
            Field("name", "Prize", p["name"] if p else ""),
            Field("icon", "Icon (emoji)", p["icon"] if p else "🎁"),
            Field("category", "Category", p["category"] if p else "Treat", options=[(c, c) for c in CATEGORIES]),
            Field("cost", "Cost (points)", str(p["cost"]) if p else "50"),
            Field("stock", "Stock (blank = unlimited)", "" if not p or p["stock"] is None else str(p["stock"])),
            Field("description", "Description", p["description"] if p else ""),
        ]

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
        def after(v: dict | None) -> None:
            if v:
                self._submit(
                    lambda: self.store.add_prize(
                        v["name"], self._int(v["cost"], "Cost"), self._int(v["stock"], "Stock", allow_empty=True),
                        v["icon"], v["category"] or "Treat", v["description"],
                    )
                )

        self.push_screen(FormScreen("New prize", self._prize_fields()), after)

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
