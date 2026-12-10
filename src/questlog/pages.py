from __future__ import annotations

from datetime import date, datetime, timedelta

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, ItemGrid, Vertical, VerticalScroll
from textual.widgets import ContentSwitcher, Static

from questlog.sprites import icon
from questlog.store import Store
from questlog.widgets import Card, CardData, CardHighlighted, KanbanBoard, RowButton, Segmented, bar, palette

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
    """Chunky digits drawn with half blocks: three smooth rows instead of five heavy ones."""
    rows = [" ".join(GLYPHS.get(ch, GLYPHS[" "])[r] for ch in text) for r in range(5)] + [""]
    rows[5] = " " * len(rows[0])
    lines = []
    for top, bottom in ((0, 1), (2, 3), (4, 5)):
        line = ""
        for t, b in zip(rows[top], rows[bottom]):
            line += "█" if t != " " and b != " " else "▀" if t != " " else "▄" if b != " " else " "
        lines.append(line)
    lines[2] += unit
    return Text("\n".join(lines), style="bold")


def _eyebrow(text: str, style: str = "") -> Text:
    return Text(text.upper(), style=f"bold {style}".strip())


class HomePage(VerticalScroll):
    def compose(self) -> ComposeResult:
        with Grid(id="bento"):
            with Vertical(id="hero", classes="tile"):
                with Horizontal(id="hero-top"):
                    with Vertical(id="hero-text"):
                        yield Static(id="hero-eyebrow")
                        yield Static(id="hero-head")
                        yield Static(id="hero-level")
                    yield Static(id="hero-sprite")
                with Vertical(id="hero-panel"):
                    yield Static(id="upnext-title")
                    yield Vertical(id="upnext")
            with Horizontal(id="tile-points", classes="tile"):
                yield Static(id="points-sprite", classes="tile-sprite")
                with Vertical(classes="tile-text"):
                    yield Static(_eyebrow("Points"), classes="eb")
                    yield Static(id="points-figure")
                    yield Static(id="points-sub")
            with Horizontal(id="tile-streak", classes="tile"):
                yield Static(id="streak-sprite", classes="tile-sprite")
                with Vertical(classes="tile-text"):
                    yield Static(_eyebrow("Streak"), classes="eb")
                    yield Static(id="streak-figure")
                    yield Static(id="streak-dots")
            with Horizontal(id="tile-saving", classes="tile"):
                yield Static(id="saving-art")
                yield Static(id="saving-info")
            with Vertical(id="tile-week", classes="tile"):
                yield Static(id="week-eyebrow", classes="eb")
                yield Static(id="week-chart")
            with Vertical(id="tile-goals", classes="tile"):
                yield Static(_eyebrow("Goals"), classes="eb")
                yield Static(id="goals-summary")
            with Vertical(id="tile-pack", classes="tile"):
                yield Static(_eyebrow("Ready to enjoy"), classes="eb")
                yield Vertical(id="pack-list")

    def on_resize(self) -> None:
        if getattr(self, "_last", None):
            self.call_after_refresh(self._draw_sized, *self._last)

    def _draw_sized(self, store: Store, today: date) -> None:
        c = palette(self)
        self._week(store, today, c)
        self._goals(store, c)
        narrow = (self.query_one("#tile-points").size.width or 99) < 30
        for sid in ("#points-sprite", "#streak-sprite"):
            self.query_one(sid).display = not narrow

    def _rows(self, container_id: str, rows: list[RowButton], empty: str) -> None:
        container = self.query_one(container_id, Vertical)
        focused = self.app.focused
        keep = (focused.board, focused.data.id) if isinstance(focused, RowButton) and focused.parent is container else None
        container.remove_children()
        container.mount(*(rows or [Static(empty)]))
        if keep:
            self.call_after_refresh(self._refocus, container_id, keep)

    def _refocus(self, container_id: str, keep: tuple[str, int]) -> None:
        for row in self.query_one(container_id).query(RowButton):
            if (row.board, row.data.id) == keep and row.can_focus:
                row.focus()
                return

    def update_from(self, store: Store, today: date) -> None:
        self._last = (store, today)
        c = palette(self)
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        left = len(tasks) - done
        hour = datetime.now().hour
        greeting = "Good morning." if hour < 12 else "Good afternoon." if hour < 18 else "Good evening."
        summary = store.summary(today)
        lv = summary["level"]

        self.query_one("#hero-eyebrow", Static).update(_eyebrow(f"{today:%A, %d %B}", c["ql-eyebrow"]))
        headline = f"{greeting}\n{_plural(left, 'task')} left today." if left else f"{greeting}\nAll clear today."
        self.query_one("#hero-head", Static).update(Text(headline, style="bold"))
        self.query_one("#hero-level", Static).update(
            Text.assemble(
                _eyebrow(f"Level {lv['level']} · {lv['title']}", c["ql-eyebrow"]),
                "  ",
                bar(lv["into"], lv["span"], 10, c["ql-yellow"], c["ql-track"]),
                f" {lv['next'] - lv['xp']} XP to go",
            )
        )
        self.query_one("#upnext-title", Static).update(
            _eyebrow("Up next · enter ticks a task off" if left else "Today")
        )
        pending = [t for t in tasks if t["stage"] != "done"][:5]
        finished = [t for t in tasks if t["stage"] == "done"][: max(0, 5 - len(pending))]
        rows = [RowButton(t["id"], t["title"], f"+{t['points']}", "tasks", "complete") for t in pending]
        rows += [RowButton(t["id"], t["title"], f"+{t['points']}", "tasks", "complete", done=True) for t in finished]
        self._rows("#upnext", rows, "Nothing planned. Add a task on the Today page." if not tasks else "All clear. Go spend some points.")

        self.query_one("#hero-sprite", Static).update(icon("star", c["ql-hero-fg"], c["ql-hero"]))
        self.query_one("#points-sprite", Static).update(icon("coin", c["ql-today-fg"], c["ql-today"]))
        self.query_one("#streak-sprite", Static).update(icon("flame", c["ql-streak-fg"], c["ql-streak"]))
        self.query_one("#points-figure", Static).update(big(str(summary["balance"])))
        self.query_one("#points-sub", Static).update(f"{summary['pace']} per day lately")
        streak = store.streak(today)
        self.query_one("#streak-figure", Static).update(big(str(streak), "  day" if streak == 1 else "  days"))
        monday = today - timedelta(days=today.weekday())
        dots = Text()
        for day, pts in store.points_by_day(monday, monday + timedelta(days=6)):
            dots.append("● " if pts else "○ ", style="bold" if day == today.isoformat() else "")
        self.query_one("#streak-dots", Static).update(Text.assemble(dots, "\nM T W T F S S"))

        self._saving(store, today)
        self._week(store, today, c)
        self._goals(store, c)
        pack = [
            RowButton(p["id"], p["prize_name"], "enjoy", "pack", "use", mark="◇")
            for p in store.purchases()
            if not p["used_on"]
        ][:5]
        self._rows("#pack-list", pack, "Nothing waiting.\nRewards you buy show up here.")

    def _saving(self, store: Store, today: date) -> None:
        c = palette(self)
        art_widget = self.query_one("#saving-art", Static)
        info = self.query_one("#saving-info", Static)
        nxt = store.next_prize()
        if nxt is None:
            art_widget.update("")
            info.update(Text.assemble(_eyebrow("Saving for"), "\n", ("Every prize is unlocked.\nTime to treat yourself." if store.prizes() else "Add a prize in the Shop.")))
            return
        balance = store.balance()
        days = store.eta_days(nxt["cost"], today)
        gap = nxt["cost"] - balance
        when = "You can buy it now." if gap <= 0 else f"{gap} to go" + (f" · ~{_plural(days, 'day')}" if days else "")
        art_widget.update(icon(nxt["icon"], c["ql-reward-fg"], c["ql-reward"]))
        width = max(10, (info.size.width or 30) - 2)
        info.update(
            Text.assemble(
                _eyebrow("Saving for" if nxt["saving"] else "Next reward"),
                "\n",
                (f"{nxt['name']} · {nxt['cost']} pts\n\n", "bold"),
                bar(balance, nxt["cost"], min(width, 34), c["ql-red"], c["ql-track"]),
                (f"\n{when}", "bold"),
            )
        )

    def _week(self, store: Store, today: date, c: dict) -> None:
        chart = self.query_one("#week-chart", Static)
        monday = today - timedelta(days=today.weekday())
        series = store.points_by_day(monday, monday + timedelta(days=6))
        goal = store.daily_goal()
        scale = max(goal, max((v for _, v in series), default=0), 1)
        cell = max(4, (chart.size.width or 49) // 7)
        levels = max(3, (chart.size.height or 8) - 3)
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
            day = monday + timedelta(days=i)
            labels.append(f"{day:%a}".upper().center(cell), style="bold underline" if day == today else "")
        values = Text()
        for _, v in series:
            values.append((str(v) if v else "·").center(cell), style=c["ql-muted"] if not v else "bold")
        self.query_one("#week-eyebrow", Static).update(_eyebrow("This week" + ("  ·  ╌╌ daily goal" if goal else "")))
        chart.update(Text("\n").join([*lines, labels, values]))

    def _goals(self, store: Store, c: dict) -> None:
        widget = self.query_one("#goals-summary", Static)
        width = max(10, widget.size.width or 22)
        goals = store.goals()
        text = Text()
        for key, label in GOAL_HORIZONS:
            mine = [g for g in goals if g["horizon"] == key]
            done = sum(g["stage"] == "done" for g in mine)
            text.append(f"{label}  ", style="")
            text.append(f"{done}/{len(mine)}\n", style="bold")
            if mine:
                text.append_text(bar(done, len(mine), width, c["ql-red"], c["ql-track"]))
            text.append("\n\n")
        widget.update(text)


class TodayPage(Vertical):
    def compose(self) -> ComposeResult:
        with Horizontal(id="today-tiles", classes="strip"):
            yield Static(id="tt-done", classes="stile")
            yield Static(id="tt-earn", classes="stile")
            yield Static(id="tt-level", classes="stile")
        yield KanbanBoard("tasks", TASK_STAGES, id="task-board")

    def update_from(self, store: Store, today: date) -> None:
        c = palette(self)
        tasks = store.todays_tasks(today)
        done = sum(t["done"] for t in tasks)
        earn = sum(t["points"] for t in tasks if not t["done"])
        lv = store.level()
        daily = [t for t in tasks if t["recurrence"] == "daily"]
        daily_left = sum(not t["done"] for t in daily)
        hint = f"+10 bonus if you clear the {daily_left} daily left" if daily_left and len(daily) >= 2 else "daily bonus claimed" if len(daily) >= 2 else ""
        self.query_one("#tt-done", Static).update(
            Text.assemble(
                _eyebrow(f"{today:%A, %d %B}"), "\n",
                (f"{done} / {len(tasks)}", "bold"), " done\n",
                bar(done, len(tasks), 22, c["ql-red"], c["ql-track"]),
            )
        )
        self.query_one("#tt-earn", Static).update(
            Text.assemble(_eyebrow("Still to earn"), "\n", (f"+{earn} pts", "bold"), "\n", hint)
        )
        self.query_one("#tt-level", Static).update(
            Text.assemble(
                _eyebrow(f"Level {lv['level']} · {lv['title']}", c["ql-eyebrow"]), "\n",
                bar(lv["into"], lv["span"], 22, c["ql-yellow"], c["ql-track"]), "\n",
                f"{lv['next'] - lv['xp']} XP to level {lv['level'] + 1}",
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
        with Horizontal(id="goals-tiles", classes="strip"):
            yield Static(id="gt-done", classes="stile")
            yield Static(id="gt-reward", classes="stile")
            yield Static(id="gt-due", classes="stile")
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
        c = palette(self)
        done = sum(g["stage"] == "done" for g in progress)
        open_goals = [g for g in progress if g["stage"] != "done"]
        waiting = sum(g["reward"] for g in open_goals if not g["rewarded"])
        due = sorted((g for g in open_goals if g["target_date"]), key=lambda g: g["target_date"])
        self.query_one("#gt-done", Static).update(
            Text.assemble(_eyebrow("Goals reached"), "\n", (f"{done} / {len(progress)}", "bold"), "\n", bar(done, len(progress), 22, c["ql-red"], c["ql-track"]))
        )
        self.query_one("#gt-reward", Static).update(
            Text.assemble(_eyebrow("Rewards waiting"), "\n", (f"+{waiting} pts", "bold"), "\n", f"across {_plural(len(open_goals), 'open goal')}")
        )
        self.query_one("#gt-due", Static).update(
            Text.assemble(
                _eyebrow("Next deadline", c["ql-eyebrow"]), "\n",
                (due[0]["title"] if due else "No deadlines set", "bold"), "\n",
                f"due {due[0]['target_date']}" if due else "Add a target date to a goal",
            )
        )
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
            with Horizontal(id="shop-banner-box"):
                yield Static(id="shop-banner-sprite")
                yield Static(id="shop-banner")
            yield Vertical(id="shop-groups")
        with Vertical(id="shop-detail"):
            yield Static(id="detail-info")
            yield Static(id="detail-comments")

    def _card(self, p, tone: str, balance: int, today: date, ready: int) -> Card:
        sold_out = p["stock"] is not None and p["stock"] <= 0
        can = not sold_out and balance >= p["cost"]
        eta = self.store.eta_days(p["cost"], today)
        gap = p["cost"] - balance
        note = "SOLD OUT" if sold_out else "READY TO BUY" if can else f"{gap} OFF" + (f" · ~{eta}d" if eta else "")
        if sold_out:
            cta, primary = "", ""
        elif can:
            cta, primary = f"BUY · {p['cost']}", "buy"
        else:
            cta, primary = ("★ SAVING" if p["saving"] else "☆ SAVE UP"), "save"
        actions = []
        if can:
            actions.append(("[$]", "buy", "Buy (b)"))
        if ready:
            actions.append(("[u]", "use", "Enjoy one (u)"))
        actions += [
            ("[*]", "save", "Save up for this (s)"),
            ("[e]", "edit", "Edit (e)"),
            ("[~]", "comment", "Comment (a)"),
            ("[x]", "delete", "Remove (x)"),
        ]
        stock = "unlimited" if p["stock"] is None else f"{p['stock']} left"
        return Card(
            CardData(
                id=p["id"],
                title=("★ " if p["saving"] else "") + p["name"],
                price=f"◆ {p['cost']}  ·  {stock}",
                art=p["icon"],
                progress=(min(balance, p["cost"]), p["cost"], note),
                tone=tone,
                footer=_plural(p["comments"], "comment") + (f" · {ready} to enjoy" if ready else ""),
                cta=cta,
                primary=primary,
                actions=actions,
            ),
            "shop",
        )

    def update_from(self, store: Store, today: date) -> None:
        self.store = store
        balance = store.balance()
        focused = self.app.focused
        keep = focused.data.id if isinstance(focused, Card) and focused.board == "shop" else None
        prizes = store.prizes()
        ready_counts = store.ready_counts()

        def sold(p) -> bool:
            return p["stock"] is not None and p["stock"] <= 0

        groups = [
            ("Ready to buy", "yellow", [p for p in prizes if not sold(p) and p["cost"] <= balance]),
            ("Almost there · over halfway", "sky", [p for p in prizes if not sold(p) and p["cost"] > balance and balance * 2 >= p["cost"]]),
            ("Later · keep earning", "khaki", [p for p in prizes if not sold(p) and balance * 2 < p["cost"]]),
            ("Sold out", "khaki", [p for p in prizes if sold(p)]),
        ]
        widgets = []
        for title, tone, mine in groups:
            if mine:
                widgets.append(Static(Text.assemble(_eyebrow(title), f"  ({len(mine)})"), classes="sec"))
                widgets.append(
                    ItemGrid(*[self._card(p, tone, balance, today, ready_counts.get(p["id"], 0)) for p in mine], min_column_width=26, classes="shop-grid")
                )
        if not prizes:
            widgets.append(Static("No prizes yet. Press n to add one.", classes="sec"))
        widgets.append(Static(Text.assemble(_eyebrow("Your rewards"), f"  ({sum(ready_counts.values())} waiting)"), classes="sec"))
        rewards = []
        for pch in store.purchases():
            if pch["used_on"]:
                rewards.append(RowButton(pch["id"], pch["prize_name"], f"enjoyed {pch['used_on']}", "pack", "use", done=True))
            else:
                rewards.append(RowButton(pch["id"], pch["prize_name"], f"bought {pch['purchased_on']} · enjoy", "pack", "use", mark="◇"))
        widgets.append(Vertical(*(rewards or [Static("Nothing yet. Buy a prize above.")]), classes="shop-rewards"))

        self._banner(store, today, palette(self))
        groups_box = self.query_one("#shop-groups", Vertical)
        groups_box.remove_children()
        groups_box.mount(*widgets)
        ids = {p["id"] for p in prizes}
        if self.selected not in ids:
            self.selected = prizes[0]["id"] if prizes else None
        self._detail(palette(self))
        if keep is not None:
            self.call_after_refresh(self._refocus, keep)

    def _banner(self, store: Store, today: date, c: dict) -> None:
        nxt = store.next_prize()
        banner = self.query_one("#shop-banner", Static)
        balance = store.balance()
        art_box = self.query_one("#shop-banner-sprite", Static)
        art_box.update(icon(nxt["icon"], c["ql-hero-fg"], c["ql-hero"]) if nxt else icon("trophy", c["ql-hero-fg"], c["ql-hero"]))
        head = Text.assemble(("◆ ", "bold"), (f"{balance} points to spend\n\n", "bold"))
        if nxt is None:
            banner.update(Text.assemble(head, _eyebrow("Rewards", c["ql-eyebrow"]), "\n", ("Every prize is unlocked. Treat yourself.", "bold")))
            return
        gap = nxt["cost"] - balance
        days = store.eta_days(nxt["cost"], today)
        when = "You can buy it now." if gap <= 0 else f"{gap} to go" + (f" · about {_plural(days, 'day')} at your pace" if days else "")
        banner.update(
            Text.assemble(
                head,
                _eyebrow("Saving for" if nxt["saving"] else "Next reward", c["ql-eyebrow"]),
                "\n",
                (f"{nxt['name']}  ", "bold"),
                f"{balance}/{nxt['cost']}  ",
                bar(balance, nxt["cost"], 24, c["ql-red"], c["ql-track"]),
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
