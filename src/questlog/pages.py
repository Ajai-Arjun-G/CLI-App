from __future__ import annotations

from datetime import date, datetime, timedelta

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, ItemGrid, Vertical, VerticalScroll
from textual.widgets import ContentSwitcher, Static

from questlog.store import Store
from questlog.widgets import Card, CardData, CardHighlighted, KanbanBoard, Segmented, bar, palette

TASK_STAGES = [("todo", "To do"), ("doing", "In progress"), ("done", "Done")]
GOAL_HORIZONS = [("long", "Long term"), ("month", "Monthly"), ("week", "Weekly")]
SHOP_TONES = ["yellow", "sky", "khaki"]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


GLYPHS = {
    "0": ["███", "█ █", "█ █", "█ █", "███"],
    "1": [" █ ", "██ ", " █ ", " █ ", "███"],
    "2": ["███", "  █", "███", "█  ", "███"],
    "3": ["███", "  █", "███", "  █", "███"],
    "4": ["█ █", "█ █", "███", "  █", "  █"],
    "5": ["███", "█  ", "███", "  █", "███"],
    "6": ["███", "█  ", "███", "█ █", "███"],
    "7": ["███", "  █", "  █", "  █", "  █"],
    "8": ["███", "█ █", "███", "█ █", "███"],
    "9": ["███", "█ █", "███", "  █", "███"],
    "/": ["  █", "  █", " █ ", "█  ", "█  "],
    " ": ["  ", "  ", "  ", "  ", "  "],
}


def big(text: str, unit: str = "") -> Text:
    """Five-row block lettering; an optional unit sits on the bottom row."""
    rows = [" ".join(GLYPHS.get(ch, GLYPHS[" "])[r] for ch in text) for r in range(5)]
    rows[4] += unit
    return Text("\n".join(rows), style="bold")


def _eyebrow(text: str, style: str = "") -> Text:
    return Text(text.upper(), style=f"bold {style}".strip())


class HomePage(VerticalScroll):
    def compose(self) -> ComposeResult:
        with Grid(id="bento"):
            with Horizontal(id="hero", classes="tile"):
                with Vertical(id="hero-left"):
                    yield Static(id="hero-eyebrow")
                    yield Static(id="hero-head")
                    yield Static(id="hero-level")
                yield Static(id="hero-panel")
            with Vertical(id="tile-today", classes="tile"):
                yield Static(_eyebrow("Today"), classes="eb")
                yield Static(id="today-figure")
                yield Static("tasks done")
            with Vertical(id="tile-streak", classes="tile"):
                yield Static(_eyebrow("Streak"), classes="eb")
                yield Static(id="streak-figure")
                yield Static(id="streak-dots")
            with Vertical(id="tile-week", classes="tile"):
                yield Static(id="week-eyebrow", classes="eb")
                yield Static(id="week-chart")
            with Vertical(id="tile-goals", classes="tile"):
                yield Static(_eyebrow("Goals"), classes="eb")
                yield Static(id="goals-summary")
            with Vertical(id="tile-reward", classes="tile"):
                yield Static(id="reward-eyebrow", classes="eb")
                yield Static(id="reward-info")
                yield Static(id="reward-strip")

    def on_resize(self) -> None:
        if getattr(self, "_last", None):
            self.call_after_refresh(self.update_from, *self._last)

    def update_from(self, store: Store, today: date) -> None:
        self._last = (store, today)
        c = palette(self)
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        left = len(tasks) - done
        hour = datetime.now().hour
        greeting = "Good morning." if hour < 12 else "Good afternoon." if hour < 18 else "Good evening."

        self.query_one("#hero-eyebrow", Static).update(_eyebrow(f"{today:%A, %d %B}", c["ql-eyebrow"]))
        headline = f"{greeting}\n{_plural(left, 'task')} left." if left else f"{greeting}\nAll clear today."
        self.query_one("#hero-head", Static).update(Text(headline, style="bold"))

        lv = store.level()
        self.query_one("#hero-level", Static).update(
            Text.assemble(
                _eyebrow(f"Level {lv['level']} · {lv['title']}", c["ql-eyebrow"]),
                "  ",
                bar(lv["into"], lv["span"], 8, c["ql-yellow"], c["ql-track"]),
                f" {lv['next'] - lv['xp']} XP to go",
            )
        )

        pending = [t for t in tasks if t["stage"] != "done"][:4]
        table = Table.grid(expand=True)
        table.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        table.add_column(justify="right", no_wrap=True)
        for t in pending:
            table.add_row(f"□ {t['title']}", Text(f"+{t['points']}", style="bold"))
        if not pending:
            table.add_row("Nothing pending.", "")
        self.query_one("#hero-panel", Static).update(Group(_eyebrow("Next up"), table))

        self.query_one("#today-figure", Static).update(big(f"{done} / {len(tasks)}"))
        streak = store.streak(today)
        self.query_one("#streak-figure", Static).update(big(str(streak), "  day" if streak == 1 else "  days"))

        monday = today - timedelta(days=today.weekday())
        dots = Text()
        for day, pts in store.points_by_day(monday, monday + timedelta(days=6)):
            dots.append("●" if pts else "○", style="bold" if day == today.isoformat() else "")
            dots.append(" ")
        dots.append("\nM T W T F S S")
        self.query_one("#streak-dots", Static).update(Text.assemble("keep it going\n", dots))

        self._week(store, today, c)
        self._goals(store, c)
        self._reward(store, c, today)

    def _week(self, store: Store, today: date, c: dict) -> None:
        chart = self.query_one("#week-chart", Static)
        monday = today - timedelta(days=today.weekday())
        series = store.points_by_day(monday, monday + timedelta(days=6))
        goal = store.daily_goal()
        scale = max(goal, max((v for _, v in series), default=0), 1)
        cell = max(7, (chart.size.width or 49) // 7)
        levels = max(3, (chart.size.height or 6) - 1)
        goal_row = max(1, min(levels, round(levels * goal / scale))) if goal else 0
        heights = [max(1, round(levels * v / scale)) if v else 0 for _, v in series]
        lines = []
        for level in range(levels, 0, -1):
            line = Text()
            for (_, v), h in zip(series, heights):
                if h >= level:
                    style = c["ql-red"] if not goal or v >= goal else c["ql-ink"]
                    line.append(("█" * (cell - 2)).center(cell), style=style)
                elif level == 1 and not v:
                    line.append(("▄" * (cell - 2)).center(cell), style=c["ql-ink"])
                elif level == goal_row:
                    line.append("╌" * cell, style=c["ql-ink"])
                else:
                    line.append(" " * cell)
            lines.append(line)
        labels = Text()
        for i in range(7):
            labels.append(f"{monday + timedelta(days=i):%a}".upper().center(cell))
        self.query_one("#week-eyebrow", Static).update(_eyebrow("This week" + ("  ·  goal line ╌╌╌" if goal else "")))
        chart.update(Text("\n").join([*lines, labels]))

    def _goals(self, store: Store, c: dict) -> None:
        widget = self.query_one("#goals-summary", Static)
        width = max(10, widget.size.width or 22)
        goals = store.goals()
        text = Text()
        for key, label in GOAL_HORIZONS:
            mine = [g for g in goals if g["horizon"] == key]
            done = sum(g["stage"] == "done" for g in mine)
            text.append(f"{label}  {done}/{len(mine)}\n")
            if mine:
                text.append_text(bar(done, len(mine), width, c["ql-red"], c["ql-track"]))
            text.append("\n")
        widget.update(text)

    @staticmethod
    def _eta(store: Store, prize, today: date) -> str:
        days = store.eta_days(prize["cost"], today)
        return f"\n~{_plural(days, 'day')} at your pace" if days else ""

    def _reward(self, store: Store, c: dict, today: date) -> None:
        widget = self.query_one("#reward-info", Static)
        width = max(10, widget.size.width or 22)
        nxt = store.next_prize()
        self.query_one("#reward-eyebrow", Static).update(_eyebrow("Saving for" if nxt and nxt["saving"] else "Next reward"))
        if nxt is None:
            widget.update(Text("Every prize is unlocked.\nTime to treat yourself." if store.prizes() else "Add a prize in the Shop."))
            return
        balance = store.balance()
        widget.update(
            Text.assemble(
                (f"{nxt['name']}\n", "bold"),
                f"{nxt['cost']} pts\n\n",
                bar(balance, nxt["cost"], width, c["ql-red"], c["ql-track"]),
                (f"\n{nxt['cost'] - balance} more to go", "bold"),
                self._eta(store, nxt, today),
            )
        )


class TodayPage(Vertical):
    def compose(self) -> ComposeResult:
        yield Static(id="today-head")
        yield KanbanBoard("tasks", TASK_STAGES, id="task-board")

    def update_from(self, store: Store, today: date) -> None:
        c = palette(self)
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        self.query_one("#today-head", Static).update(
            Text.assemble(
                _eyebrow(f"{today:%A, %d %B}"),
                "   ",
                bar(done, len(tasks), 10, c["ql-red"], c["ql-track"]),
                (f"   {done}/{len(tasks)} done", "bold"),
            )
        )
        cards = []
        for t in tasks:
            if t["stage"] == "todo":
                actions = [("[>]", "start", "Start (s)"), ("[v]", "complete", "Done (c)"), ("[~]", "note", "Note (a)"), ("[x]", "delete", "Delete (x)")]
            elif t["stage"] == "doing":
                actions = [("[<]", "back", "Back to To do"), ("[v]", "complete", "Done (c)"), ("[~]", "note", "Note (a)"), ("[x]", "delete", "Delete (x)")]
            else:
                actions = [("[~]", "note", "Note (a)")]
            repeat = "" if t["recurrence"] == "none" else f" · {t['recurrence']}"
            due = f" · due {t['due_date']}" if t["due_date"] else ""
            cards.append(
                CardData(
                    id=t["id"],
                    stage=t["stage"],
                    title=t["title"],
                    meta=f"{t['goal_title'] or 'No goal'}{repeat} · +{t['points']} pts{due}",
                    done=t["stage"] == "done",
                    primary="" if t["stage"] == "done" else "complete",
                    actions=actions,
                )
            )
        self.query_one(KanbanBoard).set_cards(cards)


class GoalsPage(Vertical):
    def compose(self) -> ComposeResult:
        yield Segmented(GOAL_HORIZONS, id="horizon")
        with ContentSwitcher(initial="goals-long", id="horizon-boards"):
            for key, _ in GOAL_HORIZONS:
                yield KanbanBoard("goals", TASK_STAGES, id=f"goals-{key}")

    @property
    def horizon(self) -> str:
        return self.query_one(Segmented).value

    def on_segmented_changed(self, event: Segmented.Changed) -> None:
        event.stop()
        self.query_one(ContentSwitcher).current = f"goals-{event.value}"

    def update_from(self, store: Store, today: date) -> None:
        progress = store.goal_progress(today)
        for key, _ in GOAL_HORIZONS:
            cards = []
            for g in (p for p in progress if p["horizon"] == key):
                stage = g["stage"]
                actions = []
                if stage != "todo":
                    actions.append(("[<]", "left", "Move back (,)"))
                if stage != "done":
                    actions.append(("[>]", "right", "Move forward (.)"))
                actions += [("[~]", "note", "Note (a)"), ("[x]", "delete", "Delete (x)")]
                reward = f"+{g['reward']} pts when finished" if g["reward"] and not g["rewarded"] else "reward claimed" if g["rewarded"] else ""
                due = f"due {g['target_date']}" if g["target_date"] else ""
                cards.append(
                    CardData(
                        id=g["id"],
                        stage=stage,
                        title=g["title"],
                        meta="  ·  ".join(x for x in (reward, due) if x),
                        body=g["description"],
                        progress=(g["done"], g["total"], f"{g['done']}/{g['total']}") if g["total"] else None,
                        done=stage == "done",
                        primary="right" if stage != "done" else "",
                        actions=actions,
                    )
                )
            self.query_one(f"#goals-{key}", KanbanBoard).set_cards(cards)


class ShopPage(Horizontal):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.selected: int | None = None
        self.store: Store | None = None

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="shop-scroll"):
            yield Static(id="shop-banner")
            yield ItemGrid(id="shop-grid", min_column_width=28)
        with Vertical(id="shop-detail"):
            yield Static(id="detail-info")
            yield Static(id="detail-comments")

    def update_from(self, store: Store, today: date) -> None:
        self.store = store
        balance = store.balance()
        grid = self.query_one("#shop-grid", ItemGrid)
        focused = self.app.focused
        keep = focused.data.id if isinstance(focused, Card) and focused.board == "shop" else None
        cards = []
        prizes = store.prizes()
        ready_counts = store.ready_counts()
        for index, p in enumerate(prizes):
            sold_out = p["stock"] is not None and p["stock"] <= 0
            stock = "" if p["stock"] is None else f" · {p['stock']} left"
            eta = store.eta_days(p["cost"], today)
            off = f"{p['cost'] - balance} OFF" + (f" · ~{eta}d" if eta else "")
            label = "SOLD OUT" if sold_out else "READY TO BUY" if balance >= p["cost"] else off
            tone = "khaki" if sold_out else "yellow" if balance >= p["cost"] else "sky" if balance * 2 >= p["cost"] else "khaki"
            ready = ready_counts.get(p["id"], 0)
            actions = [] if sold_out else [("[$]", "buy", "Buy (b)")]
            if ready:
                actions.append(("[u]", "use", "Enjoy one (u)"))
            actions += [("[*]", "save", "Save up for this (s)"), ("[~]", "comment", "Comment (a)"), ("[x]", "delete", "Remove (x)")]
            cards.append(
                Card(
                    CardData(
                        id=p["id"],
                        title=("★ " if p["saving"] else "") + p["name"],
                        meta=f"◆ {p['cost']} points{stock}",
                        art=p["icon"],
                        progress=(min(balance, p["cost"]), p["cost"], label),
                        tone=tone,
                        footer=f"{_plural(p['comments'], 'comment')}"
                        + (f" · {ready_counts[p['id']]} ready to enjoy" if ready_counts.get(p["id"]) else ""),
                        primary="" if sold_out else "buy",
                        actions=actions,
                    ),
                    "shop",
                )
            )
        self._banner(store, today, palette(self))
        grid.remove_children()
        grid.mount(*cards)
        ids = {p["id"] for p in prizes}
        if self.selected not in ids:
            self.selected = prizes[0]["id"] if prizes else None
        self._detail(palette(self))
        if keep is not None:
            self.call_after_refresh(self._refocus, keep)

    def _banner(self, store: Store, today: date, c: dict) -> None:
        nxt = store.next_prize()
        banner = self.query_one("#shop-banner", Static)
        if nxt is None:
            banner.update(Text.assemble(_eyebrow("Rewards", c["ql-eyebrow"]), "\n", ("Every prize is unlocked. Treat yourself.", "bold")))
            return
        balance = store.balance()
        gap = nxt["cost"] - balance
        days = store.eta_days(nxt["cost"], today)
        when = "You can buy it now." if gap <= 0 else f"{gap} to go" + (f" · about {_plural(days, 'day')} at your pace" if days else "")
        banner.update(
            Text.assemble(
                _eyebrow("Saving for" if nxt["saving"] else "Next reward", c["ql-eyebrow"]),
                "\n",
                (f"{nxt['name']}  ", "bold"),
                f"{balance}/{nxt['cost']}  ",
                bar(balance, nxt["cost"], 24, c["ql-yellow"], c["ql-track"]),
                f"\n{when}",
            )
        )

    def _refocus(self, prize_id: int) -> None:
        for card in self.query(Card):
            if card.data.id == prize_id:
                card.focus()
                return

    def on_card_highlighted(self, event: CardHighlighted) -> None:
        if event.card.board == "shop":
            self.selected = event.card.data.id
            self._detail(palette(self))

    def _detail(self, c: dict) -> None:
        info = self.query_one("#detail-info", Static)
        comments = self.query_one("#detail-comments", Static)
        prize = next((p for p in (self.store.prizes() if self.store else []) if p["id"] == self.selected), None)
        if prize is None:
            info.update("No prizes yet.\nPress n to add one.")
            comments.update("")
            return
        gap = prize["cost"] - self.store.balance()
        stock = "unlimited stock" if prize["stock"] is None else f"{prize['stock']} in stock"
        info.update(
            Text.assemble(
                _eyebrow("Details", c["ql-yellow"]),
                ("\n" + prize["name"] + "\n", "bold"),
                f"◆ {prize['cost']} · {stock}\n\n",
                f"{prize['description'] or 'No description yet.'}\n\n",
                ("You can afford this." if gap <= 0 else f"You are {gap} points off.", f"bold {c['ql-yellow']}"),
                ("\n★ You are saving up for this." if prize["saving"] else ""),
            )
        )
        lines = Text.assemble(_eyebrow("Comments"), "\n")
        rows = self.store.prize_comments(prize["id"])
        if not rows:
            lines.append("None yet. Press ")
            lines.append("a", style="bold")
            lines.append(".")
        for row in rows[:5]:
            lines.append(f"{row['created_at'][:10]}  ")
            lines.append(f"{row['body']}\n")
        comments.update(lines)
