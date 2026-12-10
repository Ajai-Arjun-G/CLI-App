from __future__ import annotations

from datetime import date, timedelta

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import ContentSwitcher, DataTable, Label, Select, Static
from textual_plotext import PlotextPlot

from questlog.sprites import ICON_CHOICES, detect_mode, set_mode, uses_art
from questlog.forms import ConfirmScreen, Field, FormScreen
from questlog.pages import GOAL_HORIZONS, GoalsPage, HomePage, ShopPage, TodayPage
from questlog.store import QuestError, Store
from questlog.themes import DEFAULT, LABELS, THEMES
from questlog.widgets import Card, CardAction, Hud, KeyBar, RowButton, Segmented

PAGES = [
    ("home", "Home"),
    ("today", "Today"),
    ("goals", "Goals"),
    ("shop", "Shop"),
    ("notes", "Notes"),
    ("reports", "Reports"),
]
PERIODS = {"week": 7, "month": 30}
FOOTER_KEYS = {
    "home": [("↑↓", "Pick"), ("enter", "Tick off"), ("1-6", "Pages"), ("t", "Theme"), ("q", "Quit")],
    "today": [("n", "New"), ("s", "Start"), ("c", "Complete"), ("a", "Note"), ("x", "Delete")],
    "goals": [("n", "New"), ("←↑↓→", "Move")],
    "shop": [("←↑↓→", "Browse"), ("b", "Buy"), ("enter", "Buy / save"), ("s", "Star"), ("u", "Enjoy"), ("e", "Edit"), ("x", "Remove"), ("n", "New")],
    "notes": [("n", "New")],
    "reports": [("1-6", "Pages")],
}
STAGES = ["todo", "doing", "done"]


def _rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[i : i + 2], 16) for i in (1, 3, 5))


class QuestLogApp(App):
    TITLE = "QuestLog"
    CSS = """
    * { scrollbar-size-vertical: 1; }
    Screen { background: $ql-bg; color: $ql-ink; scrollbar-size-vertical: 1; scrollbar-background: $ql-bg; scrollbar-corner-color: $ql-bg; scrollbar-background-hover: $ql-bg; scrollbar-background-active: $ql-bg; scrollbar-color: $ql-track; scrollbar-color-hover: $ql-muted; scrollbar-color-active: $ql-red; }
    #nav { margin-top: 1; }
    #pages { height: 1fr; padding: 1 2 0 2; }
    #pages > * { height: 1fr; }
    DataTable { height: 1fr; background: $ql-card; color: $ql-ink; }
    DataTable > .datatable--header { background: $ql-nav; color: $ql-nav-fg; text-style: bold; }
    DataTable > .datatable--cursor { background: $ql-red; color: $ql-ink; }

    .tile { background: $ql-paper; padding: 1 2; height: 1fr; }
    .eb { height: 1; }
    #bento { grid-size: 4; grid-columns: 3fr 3fr 4fr 4fr; grid-rows: 12 12 14; grid-gutter: 1 2; height: auto; }
    #hero { column-span: 2; row-span: 2; background: $ql-hero; color: $ql-hero-fg; padding: 1 3; height: 100%; }
    #hero-top { height: auto; }
    #hero-text { width: 1fr; height: auto; }
    #hero-sprite { width: 14; height: 6; margin-left: 2; }
    #hero-head { margin-top: 1; height: auto; }
    #hero-level { margin-top: 1; height: auto; }
    #hero-panel { background: $ql-panel; color: $ql-panel-fg; padding: 0 2; height: 1fr; margin-top: 1; }
    #upnext-title { height: 1; margin-bottom: 1; }
    #upnext { height: auto; }
    #tile-points { background: $ql-paper; }
    #tile-streak { background: $ql-streak; color: $ql-streak-fg; }
    #tile-saving { column-span: 2; background: $ql-today; color: $ql-today-fg; padding: 1 2; }
    #saving-art { width: auto; height: auto; margin-top: 1; }
    #saving-info { width: 1fr; height: auto; }
    #tile-week { column-span: 2; }
    #week-chart { height: 1fr; }
    #tile-pack { background: $ql-paper; }
    #pack-list { height: auto; }
    #points-sub { margin-top: 0; }
    .tile-sprite { width: 14; height: 6; margin: 1 1 0 0; }
    .-noart #hero-sprite, .-noart .tile-sprite, .-noart #saving-art, .-noart #shop-banner-sprite { display: none; }
    .tile-text { width: 1fr; height: 100%; }
    .strip { height: 6; margin-bottom: 1; }
    .stile { width: 1fr; height: 100%; margin-right: 2; padding: 1 2; background: $ql-paper; }
    .strip .stile:last-of-type { margin-right: 0; }
    #tt-done, #gt-done { background: $ql-paper; }
    #tt-earn, #gt-reward { background: $ql-today; color: $ql-today-fg; }
    #tt-level, #gt-due { background: $ql-hero; color: $ql-hero-fg; }
    GoalsPage > Segmented { margin-bottom: 1; }
    #horizon-boards { height: 1fr; }

    #shop-scroll { width: 1fr; }
    #shop-banner-box { height: auto; background: $ql-today; color: $ql-today-fg; padding: 1 3; }
    #shop-banner-sprite { width: 14; height: 6; margin-right: 3; }
    #shop-banner { width: 1fr; height: auto; }
    .shop-grid { height: auto; grid-gutter: 0 1; }
    #shop-groups { height: auto; }
    .shop-rewards { height: auto; }
    .sec { height: auto; margin: 1 0; }
    #shop-detail { width: 42; margin-left: 2; height: 1fr; background: $ql-detail; color: $ql-detail-fg; border: tall $ql-detail; padding: 1 2; }
    #detail-info { height: auto; }
    #detail-comments { height: auto; margin-top: 1; }

    #report-top { height: 3; }
    #report-top Label { padding: 1 2 0 0; color: $ql-muted; }
    #report-top Select { width: 24; }
    #report-summary { height: auto; color: $ql-ink; }
    #achievements { height: auto; margin-top: 1; }
    #hero-level { height: auto; margin-top: 1; }
    PlotextPlot { height: 16; margin-top: 1; }
    """
    BINDINGS = [
        Binding("n", "new", "New"),
        Binding("c", "card('complete')", "Complete"),
        Binding("s", "card_s", "Start"),
        Binding("u", "card('use')", "Enjoy", show=False),
        Binding("a", "card_note", "Note"),
        Binding("x", "card('delete')", "Delete"),
        Binding("b", "card('buy')", "Buy", show=False),
        Binding("e", "card('edit')", "Edit", show=False),
        Binding("comma", "card('left')", "Back", show=False),
        Binding("full_stop", "card('right')", "Forward", show=False),
        Binding("t", "cycle_theme", "Theme"),
        Binding("left_square_bracket", "step(-1)", "Prev", show=False),
        Binding("right_square_bracket", "step(1)", "Next", show=False),
        Binding("1", "tab('home')", "Pages", key_display="1-6"),
        Binding("2", "tab('today')", show=False),
        Binding("3", "tab('goals')", show=False),
        Binding("4", "tab('shop')", show=False),
        Binding("5", "tab('notes')", show=False),
        Binding("6", "tab('reports')", show=False),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, store: Store) -> None:
        super().__init__()
        self.store = store
        set_mode(detect_mode(self.console.color_system))
        self.set_class(not uses_art(), "-noart")
        for theme in THEMES.values():
            self.register_theme(theme)
        saved = self.store.get_setting("theme", DEFAULT)
        self.color_key = saved if saved in THEMES else DEFAULT
        self.theme = THEMES[self.color_key].name

    @property
    def today(self) -> date:
        return date.today()

    @property
    def page(self) -> str:
        return self.query_one("#pages", ContentSwitcher).current or "home"

    def compose(self) -> ComposeResult:
        yield Hud()
        yield Segmented(PAGES, id="nav")
        with ContentSwitcher(initial="home", id="pages"):
            yield HomePage(id="home")
            yield TodayPage(id="today")
            yield GoalsPage(id="goals")
            yield ShopPage(id="shop")
            with Vertical(id="notes"):
                yield DataTable(id="notes-table", cursor_type="row", zebra_stripes=True)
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
                    yield Static(id="achievements")
                    yield PlotextPlot(id="points-plot")
                    yield PlotextPlot(id="balance-plot")
        yield KeyBar()

    def on_mount(self) -> None:
        self.query_one("#notes-table", DataTable).add_columns("When", "About", "Note")
        self.refresh_all()
        self._show_keys("home")
        self.set_timer(0.3, lambda: self._focus_first("home"))

    def _show_keys(self, page: str) -> None:
        self.query_one(KeyBar).show(FOOTER_KEYS[page])

    # Refresh
    def refresh_all(self) -> None:
        today = self.today
        self.query_one(Hud).update_from(self.store, today)
        self.query_one(HomePage).update_from(self.store, today)
        self.query_one(TodayPage).update_from(self.store, today)
        self.query_one(GoalsPage).update_from(self.store, today)
        self.query_one(ShopPage).update_from(self.store, today)
        self.refresh_notes()
        self.refresh_reports()

    def refresh_notes(self) -> None:
        table = self.query_one("#notes-table", DataTable)
        table.clear()
        for n in self.store.notes():
            about = n["task_title"] or n["goal_title"] or "-"
            table.add_row(n["created_at"][:16], about, n["body"])

    def refresh_reports(self) -> None:
        c = self.get_css_variables()
        days = PERIODS.get(self.query_one("#period", Select).value, 7)
        end = self.today
        start = end - timedelta(days=days - 1)
        report = self.store.report(start, end)
        goals = "\n".join(
            f"  {g['goal']:<24} {g['points']:>5} pts  {g['tasks']} task(s)" for g in report["by_goal"]
        ) or "  No completed tasks in this period."
        self.query_one("#report-summary", Static).update(
            Text.assemble(
                ("Earned ", c["ql-muted"]), (f"{report['earned']}   ", "bold"),
                ("Spent ", c["ql-muted"]), (f"{report['spent']}   ", "bold"),
                ("Completed ", c["ql-muted"]), (f"{report['completed']}   ", "bold"),
                ("Avg/day ", c["ql-muted"]), (f"{report['avg_per_day']}\n", "bold"),
                goals,
            )
        )
        ach = Text.assemble(("ACHIEVEMENTS\n", "bold"))
        for a in self.store.achievements(end):
            ach.append(("◆ " if a["unlocked"] else "◇ ") + f"{a['name']:<16}", style="bold" if a["unlocked"] else c["ql-muted"])
            ach.append(f" {a['desc']}\n", style=c["ql-muted"])
        self.query_one("#achievements", Static).update(ach)
        self._chart("#points-plot", "Points earned per day", self.store.points_by_day(start, end), bars=True, c=c)
        self._chart("#balance-plot", "Point balance", self.store.balance_by_day(start, end), bars=False, c=c)

    def _chart(self, selector: str, title: str, series: list[tuple[str, int]], bars: bool, c: dict) -> None:
        plot = self.query_one(selector, PlotextPlot)
        plt = plot.plt
        plt.clear_figure()
        xs = list(range(len(series)))
        if bars:
            plt.bar(xs, [v for _, v in series], color=_rgb(c["ql-red"]))
        else:
            plt.plot(xs, [v for _, v in series], marker="braille", color=_rgb(c["ql-red"]))
        plt.xticks(xs, [d[5:] for d, _ in series])
        plt.title(title)
        plt.canvas_color(_rgb(c["surface"]))
        plt.axes_color(_rgb(c["surface"]))
        plt.ticks_color(_rgb(c["ql-muted"]))
        plot.refresh()

    # Navigation
    def action_tab(self, page: str) -> None:
        self.query_one("#nav", Segmented).select(page, notify=False)
        self.query_one("#pages", ContentSwitcher).current = page
        self._show_keys(page)
        self.call_after_refresh(self._focus_first, page)

    def action_step(self, delta: int) -> None:
        pages = [p for p, _ in PAGES]
        self.action_tab(pages[(pages.index(self.page) + delta) % len(pages)])

    def _focus_first(self, page: str) -> None:
        for card in self.query_one(f"#{page}").query("Card, RowButton"):
            if card.region.area and card.can_focus:
                card.focus()
                return

    def on_segmented_changed(self, event: Segmented.Changed) -> None:
        if event.segmented.id == "nav":
            self.query_one("#pages", ContentSwitcher).current = event.value
            self._show_keys(event.value)
            self.call_after_refresh(self._focus_first, event.value)

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "period":
            self.refresh_reports()

    def action_cycle_theme(self) -> None:
        keys = list(THEMES)
        self.color_key = keys[(keys.index(self.color_key) + 1) % len(keys)]
        self.theme = THEMES[self.color_key].name
        self.store.set_setting("theme", self.color_key)
        self.refresh_all()
        self._show_keys(self.page)
        self.notify(LABELS[self.color_key], title="Theme")

    # Card actions
    def action_card(self, name: str) -> None:
        card = self.focused
        if isinstance(card, (Card, RowButton)) and name in card.action_names:
            self._handle(card.board, card.data.id, name)

    def action_card_s(self) -> None:
        card = self.focused
        if isinstance(card, Card):
            self.action_card("save" if card.board == "shop" else "start")

    def action_card_note(self) -> None:
        card = self.focused
        if isinstance(card, Card):
            self._handle(card.board, card.data.id, "comment" if card.board == "shop" else "note")

    def on_card_action(self, message: CardAction) -> None:
        self._handle(message.board, message.card_id, message.action)

    def _confirm(self, question: str, do) -> None:
        def after(yes: bool | None) -> None:
            if yes:
                self._run(do)

        self.push_screen(ConfirmScreen(question), after)

    def _run(self, do) -> None:
        try:
            do()
        except QuestError as err:
            self.notify(str(err), severity="warning")
            return
        self.refresh_all()

    def _handle(self, board: str, card_id: int, action: str) -> None:
        today, store = self.today, self.store
        if board == "tasks":
            if action == "start":
                self._run(lambda: store.set_doing(card_id, True, today))
            elif action == "back":
                self._run(lambda: store.set_doing(card_id, False, today))
            elif action == "complete":
                self._run(lambda: self._reward(store.complete(card_id, today)))
            elif action == "note":
                self.new_note(task_id=card_id)
            elif action == "delete":
                self._confirm("Delete this task?", lambda: store.delete_task(card_id))
        elif board == "goals":
            if action in ("left", "right"):
                goal = next(g for g in store.goals() if g["id"] == card_id)
                stage = STAGES[max(0, min(2, STAGES.index(goal["stage"]) + (1 if action == "right" else -1)))]

                def move() -> None:
                    bonus = store.move_goal(card_id, stage, today)
                    if bonus:
                        self.notify(f"+{bonus} bonus points", title="Goal reached")

                self._run(move)
            elif action == "note":
                self.new_note(goal_id=card_id)
            elif action == "delete":
                self._confirm("Delete this goal?", lambda: store.delete_goal(card_id))
        elif board == "pack":
            self._run(lambda: self.notify(f"Enjoy your {store.use_purchase(card_id, today)}!", title="Reward"))
        elif board == "shop":
            prize = next(p for p in store.prizes() if p["id"] == card_id)
            if action == "edit":
                self.edit_prize(prize)
                return
            if action == "buy":
                self._confirm(
                    f"Buy {prize['name']} for {prize['cost']} pts?",
                    lambda: self.notify(f"Enjoy your {store.buy_prize(card_id, today)}!", title="Purchased"),
                )
            elif action == "save":
                current = store.saving_for()
                self._run(lambda: store.set_saving(None if current and current["id"] == card_id else card_id))
            elif action == "use":
                self._run(lambda: self.notify(f"Enjoy your {store.use_prize(card_id, today)}!", title="Reward"))
            elif action == "comment":
                self.new_comment(card_id)
            elif action == "delete":
                self._confirm(f"Remove {prize['name']} from the shop?", lambda: store.delete_prize(card_id))

    def _reward(self, result: dict) -> None:
        self.notify(f"+{result['points']} points", title="Task completed")
        for bonus in result["bonuses"]:
            self.notify(f"+{bonus['points']}  {bonus['reason']}", title="Bonus!")
        if result["level_up"]:
            self.notify(f"You reached level {result['level_up']}: {result['title']}", title="Level up!")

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

    def _form(self, title: str, fields: list[Field], submit) -> None:
        def after(values: dict | None) -> None:
            if values:
                self._run(lambda: submit(values))

        self.push_screen(FormScreen(title, fields), after)

    def action_new(self) -> None:
        {"goals": self.new_goal, "shop": self.new_prize, "notes": self.new_note}.get(self.page, self.new_task)()

    def new_task(self) -> None:
        goals = [(g["title"], g["id"]) for g in self.store.goals()]
        fields = [
            Field("title", "Task"),
            Field("points", "Points", "10"),
            Field("goal", "Goal (optional)", options=goals, allow_blank=True),
            Field("recurrence", "Repeats", "none", options=[("Once", "none"), ("Daily", "daily"), ("Weekly", "weekly")]),
            Field("due", "Due date (YYYY-MM-DD, optional)"),
        ]
        self._form(
            "New task",
            fields,
            lambda v: self.store.add_task(v["title"], self._int(v["points"], "Points"), v["goal"], v["recurrence"], self._date(v["due"])),
        )

    def new_goal(self) -> None:
        horizon = self.query_one(GoalsPage).horizon
        fields = [
            Field("title", "Goal"),
            Field("horizon", "Board", horizon, options=[(label, key) for key, label in GOAL_HORIZONS]),
            Field("reward", "Reward points when finished", "50"),
            Field("description", "Description"),
            Field("target", "Target date (YYYY-MM-DD, optional)"),
        ]
        self._form(
            "New goal",
            fields,
            lambda v: self.store.add_goal(v["title"], v["description"], self._date(v["target"]), v["horizon"], self._int(v["reward"], "Reward")),
        )

    def _prize_fields(self, p=None) -> list[Field]:
        return [
            Field("name", "Prize", p["name"] if p else ""),
            Field("cost", "Cost (points)", str(p["cost"]) if p else "50"),
            Field("description", "Description", p["description"] if p else ""),
            Field("icon", "Picture", p["icon"] if p else "gift", options=ICON_CHOICES),
            Field("stock", "Stock (blank = unlimited)", "" if not p or p["stock"] is None else str(p["stock"])),
        ]

    def new_prize(self) -> None:
        self._form(
            "New prize",
            self._prize_fields(),
            lambda v: self.store.add_prize(v["name"], self._int(v["cost"], "Cost"), self._int(v["stock"], "Stock", True), v["description"], v["icon"]),
        )

    def edit_prize(self, prize) -> None:
        self._form(
            "Edit prize",
            self._prize_fields(prize),
            lambda v: self.store.update_prize(
                prize["id"], name=v["name"], cost=self._int(v["cost"], "Cost"),
                stock=self._int(v["stock"], "Stock", True), description=v["description"], icon=v["icon"],
            ),
        )

    def new_comment(self, prize_id: int) -> None:
        self._form("New comment", [Field("body", "Comment")], lambda v: self.store.add_prize_comment(prize_id, v["body"]))

    def new_note(self, task_id: int | None = None, goal_id: int | None = None) -> None:
        goals = [(g["title"], g["id"]) for g in self.store.goals()]
        tasks = [(t["title"], t["id"]) for t in self.store.tasks(self.today)]
        fields = [Field("body", "Note / comment")]
        if task_id is None and goal_id is None:
            fields += [
                Field("goal", "Goal (optional)", options=goals, allow_blank=True),
                Field("task", "Task (optional)", options=tasks, allow_blank=True),
            ]
        self._form(
            "New note",
            fields,
            lambda v: self.store.add_note(v["body"], v.get("goal", goal_id), v.get("task", task_id)),
        )
