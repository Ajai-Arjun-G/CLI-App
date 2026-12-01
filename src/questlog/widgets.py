from __future__ import annotations

from dataclasses import dataclass, field

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Static

from questlog.art import art
from questlog.store import Store


def palette(widget) -> dict[str, str]:
    return widget.app.get_css_variables()


def bar(done: int, total: int, width: int = 20, fill: str = "", rest: str = "") -> Text:
    filled = round(width * min(done, total) / total) if total else 0
    text = Text()
    text.append("█" * filled, style=fill)
    text.append("░" * (width - filled), style=rest)
    return text


# Segmented switcher with a sliding thumb
class SegItem(Static):
    def __init__(self, value: str, label: str) -> None:
        super().__init__(label, classes="seg-item")
        self.value = value

    def on_click(self) -> None:
        next(a for a in self.ancestors if isinstance(a, Segmented)).select(self.value)


class Segmented(Horizontal):
    DEFAULT_CSS = """
    Segmented { height: 3; width: 100%; align-horizontal: center; }
    Segmented .seg-track { width: auto; height: 3; background: $ql-t1; layers: thumb items; }
    Segmented .seg-thumb { layer: thumb; width: 8; height: 3; background: $surface; border: round $ql-border; }
    Segmented .seg-item { layer: items; width: auto; height: 3; padding: 0 3; content-align: center middle; color: $ql-muted; }
    Segmented .seg-item:hover { color: $ql-ink; }
    Segmented .seg-item.-active { color: $ql-accent-text; text-style: bold; }
    """

    class Changed(Message):
        def __init__(self, segmented: Segmented, value: str) -> None:
            super().__init__()
            self.segmented = segmented
            self.value = value

    thumb_x = reactive(0.0, init=False)
    thumb_w = reactive(8.0, init=False)

    def __init__(self, items: list[tuple[str, str]], value: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.items = items
        self.value = value or items[0][0]

    def compose(self) -> ComposeResult:
        with Horizontal(classes="seg-track"):
            yield Static("", classes="seg-thumb")
            for value, label in self.items:
                yield SegItem(value, label)

    def on_mount(self) -> None:
        self._sync(animate=False)

    def on_resize(self) -> None:
        self.call_after_refresh(self._place, False)

    def select(self, value: str, notify: bool = True) -> None:
        if value == self.value:
            return
        self.value = value
        self._sync(animate=True)
        if notify:
            self.post_message(self.Changed(self, value))

    def _sync(self, animate: bool) -> None:
        for item in self.query(SegItem):
            item.set_class(item.value == self.value, "-active")
        self.call_after_refresh(self._place, animate)

    def _place(self, animate: bool = True) -> None:
        item = next((i for i in self.query(SegItem) if i.value == self.value), None)
        if item is None or not item.region.width:
            return
        track = self.query_one(".seg-track")
        x = item.region.x - track.region.x
        if animate:
            self.animate("thumb_x", float(x), duration=0.3, easing="out_cubic")
            self.animate("thumb_w", float(item.region.width), duration=0.3, easing="out_cubic")
        else:
            self.thumb_x = float(x)
            self.thumb_w = float(item.region.width)

    def watch_thumb_x(self, value: float) -> None:
        self.query_one(".seg-thumb").styles.offset = (round(value), 0)

    def watch_thumb_w(self, value: float) -> None:
        self.query_one(".seg-thumb").styles.width = max(1, round(value))


# Points HUD
class Hud(Horizontal):
    DEFAULT_CSS = """
    Hud { height: 1; margin: 1 2 0 2; }
    Hud .chip { width: auto; height: 1; padding: 0 2; margin-right: 1; background: $ql-t1; color: $ql-ink; }
    Hud .chip.-main { background: $ql-accent; color: $ql-on-accent; text-style: bold; }
    """

    def compose(self) -> ComposeResult:
        yield Static(id="hud-points", classes="chip -main")
        yield Static(id="hud-streak", classes="chip")
        yield Static(id="hud-next", classes="chip")

    def update_from(self, store: Store, today) -> None:
        c = palette(self)
        balance = store.balance()
        self.query_one("#hud-points", Static).update(f"◆ {balance} points")
        self.query_one("#hud-streak", Static).update(f"▲ {store.streak(today)} day streak")
        nxt = store.next_prize()
        chip = self.query_one("#hud-next", Static)
        if nxt is None:
            chip.update("★ Every prize unlocked")
            return
        gap = nxt["cost"] - balance
        chip.update(Text.assemble(f"{nxt['name']}  ", bar(balance, nxt["cost"], 10, c["ql-accent"], c["ql-border"]), f"  {gap} to go"))


# Cards and boards
@dataclass
class CardData:
    id: int
    stage: str = ""
    title: str = ""
    meta: str = ""
    body: str = ""
    art: str | None = None
    progress: tuple[int, int, str] | None = None
    footer: str = ""
    done: bool = False
    primary: str = ""
    actions: list[tuple[str, str, str]] = field(default_factory=list)  # icon, action, tooltip


class CardAction(Message):
    def __init__(self, card_id: int, action: str, board: str) -> None:
        super().__init__()
        self.card_id = card_id
        self.action = action
        self.board = board


class CardHighlighted(Message):
    def __init__(self, card: Card) -> None:
        super().__init__()
        self.card = card


class ActionIcon(Static):
    def __init__(self, icon: str, action: str, tooltip: str) -> None:
        super().__init__(icon, classes=f"icon -{action}")
        self.action = action
        self.tooltip = tooltip

    def on_click(self, event) -> None:
        event.stop()
        card = next(a for a in self.ancestors if isinstance(a, Card))
        self.post_message(CardAction(card.data.id, self.action, card.board))


class Card(Vertical, can_focus=True):
    DEFAULT_CSS = """
    Card { height: auto; padding: 0 1; margin-bottom: 1; background: $surface; border: round $ql-border; }
    Card:focus { border: round $ql-accent; }
    Card .art { color: $ql-accent; margin-bottom: 1; width: 1fr; content-align: center middle; }
    Card .title { text-style: bold; color: $ql-ink; }
    Card .meta, Card .footer { color: $ql-muted; }
    Card .body { color: $ql-ink; margin-top: 1; }
    Card .progress { margin-top: 1; }
    Card .actions { height: 1; margin-top: 1; display: none; }
    Card:focus .actions { display: block; }
    Card .icon { width: 5; height: 1; margin-right: 1; content-align: center middle; background: $ql-t1; color: $ql-ink; }
    Card .icon:hover { background: $ql-accent; color: $ql-on-accent; }
    Card .icon.-delete:hover { background: $ql-rose; color: $surface; }
    Card.-done .title { color: $ql-muted; text-style: strike; }
    """
    BINDINGS = [
        Binding("up", "nav('up')", show=False),
        Binding("down", "nav('down')", show=False),
        Binding("left", "nav('left')", show=False),
        Binding("right", "nav('right')", show=False),
        Binding("enter", "primary", show=False),
    ]

    def __init__(self, data: CardData, board: str) -> None:
        super().__init__(classes="-done" if data.done else "")
        self.data = data
        self.board = board

    @property
    def action_names(self) -> set[str]:
        return {a[1] for a in self.data.actions}

    def compose(self) -> ComposeResult:
        c, d = palette(self), self.data
        if d.art:
            yield Static(art(d.art, c["ql-accent"]), classes="art")
        yield Static(Text(d.title), classes="title")
        if d.meta:
            yield Static(Text(d.meta), classes="meta")
        if d.progress:
            done, total, label = d.progress
            yield Static(Text.assemble(bar(done, total, 16, c["ql-accent"], c["ql-border"]), f"  {label}"), classes="progress")
        if d.body:
            yield Static(Text(d.body), classes="body")
        if d.footer:
            yield Static(Text(d.footer), classes="footer")
        with Horizontal(classes="actions"):
            for icon, action, tip in d.actions:
                yield ActionIcon(icon, action, tip)

    def on_focus(self) -> None:
        self.post_message(CardHighlighted(self))

    def action_primary(self) -> None:
        if self.data.primary:
            self.post_message(CardAction(self.data.id, self.data.primary, self.board))

    def action_nav(self, direction: str) -> None:
        siblings = [c for c in (self.parent.children if self.parent else []) if isinstance(c, Card)]
        in_column = self.parent is not None and self.parent.has_class("kbody")
        if direction in ("up", "down") and in_column:
            index = siblings.index(self) + (1 if direction == "down" else -1)
            if 0 <= index < len(siblings):
                siblings[index].focus()
            return
        cx, cy = self.region.center
        best, best_score = None, None
        for other in self.screen.query(Card):
            if other is self or not other.region.area:
                continue
            ox, oy = other.region.center
            dx, dy = ox - cx, oy - cy
            if direction == "right" and dx > 0:
                score = dx + 3 * abs(dy)
            elif direction == "left" and dx < 0:
                score = -dx + 3 * abs(dy)
            elif direction == "down" and dy > 0:
                score = dy + 3 * abs(dx)
            elif direction == "up" and dy < 0:
                score = -dy + 3 * abs(dx)
            else:
                continue
            if best_score is None or score < best_score:
                best, best_score = other, score
        if best is not None:
            best.focus()


class KanbanColumn(Vertical):
    def __init__(self, stage: str, label: str) -> None:
        super().__init__(classes="kcol")
        self.stage = stage
        self.label = label

    def compose(self) -> ComposeResult:
        yield VerticalScroll(classes="kbody")


class KanbanBoard(Horizontal):
    DEFAULT_CSS = """
    KanbanBoard { height: 1fr; }
    KanbanBoard .kcol { width: 1fr; height: 1fr; margin-right: 1; background: $ql-t2; border: round $ql-t2; border-title-color: $ql-accent-text; border-title-style: bold; }
    KanbanBoard .kcol:last-of-type { margin-right: 0; }
    KanbanBoard .kbody { padding: 0 1; }
    KanbanBoard .empty { color: $ql-muted; padding: 1 1; }
    """

    def __init__(self, key: str, columns: list[tuple[str, str]], **kwargs) -> None:
        super().__init__(**kwargs)
        self.key = key
        self.columns = columns

    def compose(self) -> ComposeResult:
        for stage, label in self.columns:
            yield KanbanColumn(stage, label)

    def set_cards(self, cards: list[CardData]) -> None:
        focused = self.app.focused
        keep = focused.data.id if isinstance(focused, Card) and focused.board == self.key else None
        for column in self.query(KanbanColumn):
            mine = [c for c in cards if c.stage == column.stage]
            column.border_title = f"{column.label.upper()}  {len(mine)}"
            body = column.query_one(".kbody")
            body.remove_children()
            body.mount(*([Card(c, self.key) for c in mine] or [Static("Nothing here yet", classes="empty")]))
        if keep is not None:
            self.call_after_refresh(self._refocus, keep)

    def _refocus(self, card_id: int) -> None:
        for card in self.query(Card):
            if card.data.id == card_id:
                card.focus()
                return
