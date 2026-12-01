from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, ItemGrid, Vertical, VerticalScroll
from textual.widgets import ContentSwitcher, Digits, Label, Static

from questlog.art import art
from questlog.store import Store
from questlog.widgets import Card, CardData, CardHighlighted, KanbanBoard, Segmented, bar, palette

TASK_STAGES = [("todo", "To do"), ("doing", "In progress"), ("done", "Done")]
GOAL_HORIZONS = [("long", "Long term"), ("month", "Monthly"), ("week", "Weekly")]


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


class Tile(Vertical):
    def __init__(self, title: str, variant: str = "t2", **kwargs) -> None:
        super().__init__(classes=f"tile {variant}", **kwargs)
        self.border_title = title


class HomePage(VerticalScroll):
    def compose(self) -> ComposeResult:
        with Grid(id="bento"):
            with Horizontal(id="hero", classes="tile t1"):
                with Vertical(id="hero-text"):
                    yield Label(id="hero-title")
                    yield Label(id="hero-sub")
                    yield Static(id="hero-next")
                yield Static(id="hero-art")
            with Tile("TODAY", id="tile-today"):
                yield Digits("0", id="digits-today")
                yield Label(id="label-today")
            with Tile("POINTS", "t3", id="tile-points"):
                yield Digits("0", id="digits-points")
                yield Label(id="label-points")
            with Tile("STREAK", "t3", id="tile-streak"):
                yield Digits("0", id="digits-streak")
                yield Label("days in a row")
            with Tile("GOALS", "white", id="tile-goals"):
                yield Static(id="goals-summary")
            with Tile("THIS WEEK", "white", id="tile-week"):
                yield Static(id="week-chart")
            with Tile("NEXT REWARD", "t1", id="tile-reward"):
                with Horizontal():
                    yield Static(id="reward-art")
                    yield Static(id="reward-info")

    def update_from(self, store: Store, today: date) -> None:
        c = palette(self)
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        left = len(tasks) - done
        balance = store.balance()
        hour = datetime.now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"

        self.query_one("#hero-title", Label).update(Text(f"{greeting}.", style="bold"))
        self.query_one("#hero-sub", Label).update(
            f"{today:%A, %d %B}\n{_plural(left, 'task')} left today" if left else f"{today:%A, %d %B}\nAll clear today"
        )
        pending = [t for t in tasks if t["stage"] != "done"][:4]
        nxt = self.query_one("#hero-next", Static)
        nxt.display = bool(pending)
        focus = Text("NEXT UP\n", style=f"bold {c['ql-accent-text']}")
        for t in pending:
            focus.append("○  ", style=c["ql-accent-text"])
            focus.append(f"{t['title'][:26]:<28}")
            focus.append(f"+{t['points']}\n", style=f"bold {c['ql-accent-text']}")
        nxt.update(focus)
        self.query_one("#hero-art", Static).update(art("flame", c["ql-accent"]))

        self.query_one("#digits-today", Digits).update(f"{done}/{len(tasks)}")
        self.query_one("#label-today", Label).update("tasks done")
        self.query_one("#digits-points", Digits).update(str(balance))
        earned_today = dict(store.points_by_day(today, today)).get(today.isoformat(), 0)
        self.query_one("#label-points", Label).update(f"+{earned_today} earned today")
        self.query_one("#digits-streak", Digits).update(str(store.streak(today)))

        self._goals(store, today, c)
        self._week(store, today, c)
        self._reward(store, balance, c)

    def _goals(self, store: Store, today: date, c: dict) -> None:
        goals = store.goals()
        text = Text()
        for key, label in GOAL_HORIZONS:
            mine = [g for g in goals if g["horizon"] == key]
            done = sum(g["stage"] == "done" for g in mine)
            text.append(f"{label:<10}", style="bold")
            text.append_text(bar(done, len(mine), 8, c["ql-accent"], c["ql-border"]))
            text.append(f"  {done}/{len(mine)}\n")
        self.query_one("#goals-summary", Static).update(text)

    def _week(self, store: Store, today: date, c: dict) -> None:
        monday = today - timedelta(days=today.weekday())
        series = store.points_by_day(monday, monday + timedelta(days=6))
        top = max((v for _, v in series), default=0)
        rows, height = [], 4
        for level in range(height, 0, -1):
            line = Text()
            for _, v in series:
                filled = round(height * v / top) if top else 0
                line.append(("█" * 5 if filled >= level else " " * 5).center(7), style=c["ql-accent"])
            rows.append(line)
        base, labels = Text(), Text()
        for i, (_, v) in enumerate(series):
            day = monday + timedelta(days=i)
            base.append(("▁" * 5).center(7), style=c["ql-border"])
            style = f"bold {c['ql-accent-text']}" if day == today else c["ql-muted"]
            labels.append(f"{day:%a}".center(7), style=style)
        self.query_one("#week-chart", Static).update(Text("\n").join([*rows, base, labels]))

    def _reward(self, store: Store, balance: int, c: dict) -> None:
        nxt = store.next_prize()
        if nxt is None:
            prizes = store.prizes()
            self.query_one("#reward-art", Static).update(art("trophy", c["ql-accent"]))
            self.query_one("#reward-info", Static).update("Every prize is unlocked.\nTime to treat yourself." if prizes else "Add a prize in the Shop.")
            return
        self.query_one("#reward-art", Static).update(art(nxt["icon"], c["ql-accent"]))
        gap = nxt["cost"] - balance
        self.query_one("#reward-info", Static).update(
            Text.assemble(
                (nxt["name"] + "\n", "bold"),
                (f"{nxt['description']}\n\n" if nxt["description"] else "\n", c["ql-muted"]),
                bar(balance, nxt["cost"], 22, c["ql-accent"], c["ql-border"]),
                f"\n{gap} more points to go",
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
            Text.assemble((f"{today:%A, %d %B}", "bold"), "   ", bar(done, len(tasks), 20, c["ql-accent"], c["ql-border"]), f"  {done}/{len(tasks)} done")
        )
        cards = []
        for t in tasks:
            if t["stage"] == "todo":
                actions = [("▶", "start", "Start (s)"), ("✓", "complete", "Complete (c)"), ("✎", "note", "Add note (a)"), ("✕", "delete", "Delete (x)")]
            elif t["stage"] == "doing":
                actions = [("◀", "back", "Back to To do"), ("✓", "complete", "Complete (c)"), ("✎", "note", "Add note (a)"), ("✕", "delete", "Delete (x)")]
            else:
                actions = [("✎", "note", "Add note (a)")]
            repeat = "" if t["recurrence"] == "none" else f" · {t['recurrence']}"
            cards.append(
                CardData(
                    id=t["id"],
                    stage=t["stage"],
                    title=t["title"],
                    meta=f"{t['goal_title'] or 'No goal'}{repeat}",
                    footer=f"+{t['points']} pts" + (f"  ·  due {t['due_date']}" if t["due_date"] else ""),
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
                yield KanbanBoard(f"goals", TASK_STAGES, id=f"goals-{key}")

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
                    actions.append(("◀", "left", "Move back (,)"))
                if stage != "done":
                    actions.append(("▶", "right", "Move forward (.)"))
                actions += [("✎", "note", "Add note (a)"), ("✕", "delete", "Delete (x)")]
                reward = f"+{g['reward']} pts when finished" if g["reward"] and not g["rewarded"] else "reward claimed" if g["rewarded"] else ""
                due = f"due {g['target_date']}" if g["target_date"] else ""
                cards.append(
                    CardData(
                        id=g["id"],
                        stage=stage,
                        title=g["title"],
                        meta="  ·  ".join(x for x in (reward, due) if x),
                        body=g["description"],
                        progress=(g["done"], g["total"], f"{g['done']}/{g['total']} tasks") if g["total"] else None,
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
            yield ItemGrid(id="shop-grid", min_column_width=30)
        with Vertical(id="shop-detail", classes="tile t2"):
            yield Static(id="detail-art")
            yield Static(id="detail-info")
            yield Static(id="detail-comments")

    def on_mount(self) -> None:
        self.query_one("#shop-detail").border_title = "DETAILS"

    def update_from(self, store: Store, today: date) -> None:
        self.store = store
        c = palette(self)
        balance = store.balance()
        grid = self.query_one("#shop-grid", ItemGrid)
        focused = self.app.focused
        keep = focused.data.id if isinstance(focused, Card) and focused.board == "shop" else None
        cards = []
        prizes = store.prizes()
        for p in prizes:
            sold_out = p["stock"] is not None and p["stock"] <= 0
            stock = "" if p["stock"] is None else f"  ·  {p['stock']} left"
            if sold_out:
                label = "sold out"
            elif balance >= p["cost"]:
                label = "ready to buy"
            else:
                label = f"{p['cost'] - balance} off"
            actions = [] if sold_out else [("◆", "buy", "Buy (b)")]
            actions += [("✎", "comment", "Comment (a)"), ("✕", "delete", "Remove (x)")]
            cards.append(
                Card(
                    CardData(
                        id=p["id"],
                        title=p["name"],
                        meta=f"◆ {p['cost']} points{stock}",
                        art=p["icon"],
                        progress=(min(balance, p["cost"]), p["cost"], label),
                        body=p["description"],
                        footer=f"✎ {_plural(p['comments'], 'comment')}",
                        primary="" if sold_out else "buy",
                        actions=actions,
                    ),
                    "shop",
                )
            )
        grid.remove_children()
        grid.mount(*cards)
        ids = {p["id"] for p in prizes}
        if self.selected not in ids:
            self.selected = prizes[0]["id"] if prizes else None
        self._detail(c)
        if keep is not None:
            self.call_after_refresh(self._refocus, keep)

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
        art_widget = self.query_one("#detail-art", Static)
        info = self.query_one("#detail-info", Static)
        comments = self.query_one("#detail-comments", Static)
        prize = next((p for p in (self.store.prizes() if self.store else []) if p["id"] == self.selected), None)
        if prize is None:
            art_widget.update("")
            info.update("No prizes yet.\nPress n to add one.")
            comments.update("")
            return
        balance = self.store.balance()
        art_widget.update(art(prize["icon"], c["ql-accent"]))
        gap = prize["cost"] - balance
        status = "You can afford this." if gap <= 0 else f"You are {gap} points off."
        stock = "Unlimited stock" if prize["stock"] is None else f"{prize['stock']} in stock"
        info.update(
            Text.assemble(
                (f"{prize['name']}\n", "bold"),
                (f"◆ {prize['cost']} points  ·  {stock}\n\n", c["ql-muted"]),
                f"{prize['description'] or 'No description yet.'}\n\n",
                (status, f"bold {c['ql-accent-text']}"),
            )
        )
        lines = Text("COMMENTS\n", style=f"bold {c['ql-accent-text']}")
        rows = self.store.prize_comments(prize["id"])
        if not rows:
            lines.append("No comments yet. Press a to add one.", style=c["ql-muted"])
        for row in rows[:5]:
            lines.append(f"{row['created_at'][:10]}  ", style=c["ql-muted"])
            lines.append(f"{row['body']}\n")
        comments.update(lines)
