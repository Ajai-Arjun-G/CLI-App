from __future__ import annotations

from dataclasses import dataclass, field

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static

from questlog.sprites import glyph, icon, uses_art
from questlog.store import Store


def palette(widget) -> dict[str, str]:
    return widget.app.get_css_variables()


ACTION_WORDS = {
    "start": "Start", "complete": "Done", "note": "Note", "delete": "Delete", "back": "Back",
    "left": "←", "right": "→", "comment": "Comment", "edit": "Edit", "buy": "Buy", "use": "Enjoy", "save": "Save up",
}


def bar(done: int, total: int, width: int = 20, fill: str = "", rest: str = "") -> Text:
    """A smooth progress bar with eighth-block precision."""
    eighths = round(width * 8 * min(done, total) / total) if total else 0
    full, part = divmod(eighths, 8)
    text = Text(no_wrap=True)
    text.append("█" * full, style=fill)
    used = full
    if part and used < width:
        text.append(" ▏▎▍▌▋▊▉"[part], style=f"{fill} on {rest}")
        used += 1
    text.append("█" * (width - used), style=rest)
    return text


# Segmented switcher: one rendered bar; a cream thumb with a red underline slides to the active item
class Segmented(Widget):
    DEFAULT_CSS = """
    Segmented { height: 2; width: 100%; }
    """
    PAD = 3

    class Changed(Message):
        def __init__(self, segmented: Segmented, value: str) -> None:
            super().__init__()
            self.segmented = segmented
            self.value = value

    thumb_x = reactive(0.0, init=False)
    thumb_w = reactive(0.0, init=False)

    def __init__(self, items: list[tuple[str, str]], value: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.items = items
        self.value = value or items[0][0]

    def _spans(self) -> list[tuple[str, int, int]]:
        spans, start = [], 0
        for value, label in self.items:
            width = len(label) + 2 * self.PAD
            spans.append((value, start, width))
            start += width
        return spans

    def _target(self, value: str) -> tuple[int, int]:
        _, start, width = next(s for s in self._spans() if s[0] == value)
        return start, width

    def _offset(self) -> int:
        total = sum(w for _, _, w in self._spans())
        return max(0, (self.size.width - total) // 2)

    def on_mount(self) -> None:
        start, width = self._target(self.value)
        self.thumb_x, self.thumb_w = float(start), float(width)

    def select(self, value: str, notify: bool = True) -> None:
        if value == self.value:
            return
        self.value = value
        start, width = self._target(value)
        self.animate("thumb_x", float(start), duration=0.25, easing="out_cubic")
        self.animate("thumb_w", float(width), duration=0.25, easing="out_cubic")
        if notify:
            self.post_message(self.Changed(self, value))

    def on_click(self, event) -> None:
        x = event.x - self._offset()
        for value, start, width in self._spans():
            if start <= x < start + width:
                self.select(value)
                return

    def render(self) -> Text:
        c = palette(self)
        bar_text = "".join(" " * self.PAD + label + " " * self.PAD for _, label in self.items)
        lo, hi = round(self.thumb_x), round(self.thumb_x + self.thumb_w)
        base = f"{c['ql-nav-fg']} on {c['ql-nav']}"
        thumb = f"bold {c['ql-nav-on-fg']} on {c['ql-nav-on']}"
        underline = f"{c['ql-red']} on {c['ql-nav']}"
        label_row, rule_row = Text(" " * self._offset()), Text(" " * self._offset())
        for i, char in enumerate(bar_text):
            inside = lo <= i < hi
            label_row.append(char, style=thumb if inside else base)
            rule_row.append("━" if inside else " ", style=underline if inside else base)
        return Text("\n").join([label_row, rule_row])


# Points HUD: three solid chips
class Hud(Horizontal):
    DEFAULT_CSS = """
    Hud { height: 1; margin: 1 2 0 2; }
    Hud .chip { width: auto; height: 1; padding: 0 1; margin-right: 1; text-style: bold; }
    Hud .chip { background: $ql-paper; color: $ql-ink; text-style: none; padding: 0 2; margin-right: 2; }
    Hud #hud-points { background: $ql-yellow; color: $ql-ink; text-style: bold; }
    """

    def compose(self) -> ComposeResult:
        yield Static(id="hud-points", classes="chip")
        yield Static(id="hud-level", classes="chip")
        yield Static(id="hud-streak", classes="chip")
        yield Static(id="hud-next", classes="chip")

    def update_from(self, store: Store, today) -> None:
        c = palette(self)
        balance = store.balance()
        self.query_one("#hud-points", Static).update(f"◆ {balance} points")
        lv = store.level()
        self.query_one("#hud-level", Static).update(
            Text.assemble(
                f"Lv {lv['level']} {lv['title']}  ",
                bar(lv["into"], lv["span"], 5, c["ql-yellow"], c["ql-chip-track"]),
            )
        )
        self.query_one("#hud-streak", Static).update(f"▲ {store.streak(today)} day streak")
        nxt = store.next_prize()
        chip = self.query_one("#hud-next", Static)
        if nxt is None:
            chip.update("★ Every prize unlocked")
            return
        gap = nxt["cost"] - balance
        chip.update(
            Text.assemble(
                f"{'★ Saving' if nxt['saving'] else 'Next'}: {nxt['name']}  ",
                bar(balance, nxt["cost"], 7, c["ql-yellow"], c["ql-chip-track"]),
                f"  {gap} to go",
            )
        )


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
    price: str = ""
    cta: str = ""
    done: bool = False
    tone: str = ""
    primary: str = ""
    actions: list[tuple[str, str, str]] = field(default_factory=list)  # label, action, tooltip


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
    def __init__(self, label: str, action: str, tooltip: str) -> None:
        super().__init__(Text(label), classes=f"icon -{action}")
        self.action = action
        self.tooltip = tooltip

    def on_click(self, event) -> None:
        event.stop()
        card = next(a for a in self.ancestors if isinstance(a, Card))
        self.post_message(CardAction(card.data.id, self.action, card.board))


class Card(Vertical, can_focus=True):
    DEFAULT_CSS = """
    Card { height: auto; padding: 0 1; margin-bottom: 1; background: $ql-card; color: $ql-ink; border: tall $ql-card; }
    Card:focus { border: tall $ql-red; }
    Card.-boxed { border: tall $ql-card; }
    Card.-boxed:focus { border: tall $ql-red; }
    Card.-yellow { background: $ql-yellow; border: tall $ql-yellow; }
    Card.-sky { background: $ql-sky; border: tall $ql-sky; }
    Card.-khaki { background: $ql-khaki; border: tall $ql-khaki; }
    Card.-yellow:focus, Card.-sky:focus, Card.-khaki:focus { border: tall $ql-red; }
    Card .art { color: $ql-ink; margin-bottom: 1; width: 1fr; content-align: center middle; }
    Card .title { text-style: bold; }
    Card .price { text-style: bold; }
    Card .cta { height: 1; margin-top: 1; background: $ql-key; color: $ql-key-fg; text-style: bold; content-align: center middle; }
    Card:focus .cta { background: $ql-red; color: $ql-ink; }
    Card .meta, Card .footer { color: $ql-muted; }
    Card.-yellow .meta, Card.-yellow .footer, Card.-sky .meta, Card.-sky .footer, Card.-khaki .meta, Card.-khaki .footer { color: $ql-ink; }
    Card .body { margin-top: 1; }
    Card .progress { margin-top: 1; }
    Card .actions { height: 1; margin-top: 1; display: none; }
    Card:focus .actions { display: block; }
    Card .icon { width: auto; height: 1; padding: 0 1; margin-right: 1; background: $ql-key; color: $ql-key-fg; text-style: bold; }
    Card .icon:hover { background: $ql-red; color: $ql-ink; }
    Card.-done .title { text-style: strike; }
    """
    BINDINGS = [
        Binding("up", "nav('up')", show=False),
        Binding("down", "nav('down')", show=False),
        Binding("left", "nav('left')", show=False),
        Binding("right", "nav('right')", show=False),
        Binding("enter", "primary", show=False),
    ]

    def __init__(self, data: CardData, board: str) -> None:
        classes = ("-done " if data.done else "") + (f"-{data.tone} -boxed" if data.tone else "")
        super().__init__(classes=classes.strip())
        self.data = data
        self.board = board

    @property
    def action_names(self) -> set[str]:
        return {a[1] for a in self.data.actions}

    def compose(self) -> ComposeResult:
        c, d = palette(self), self.data
        if d.art and uses_art():
            tone_bg = {"yellow": c["ql-yellow"], "sky": c["ql-sky"], "khaki": c["ql-khaki"]}.get(d.tone, c["ql-card"])
            yield Static(icon(d.art, c["ql-ink"], tone_bg), classes="art")
        yield Static(Text(f"{glyph(d.art)}  {d.title}" if d.art and not uses_art() else d.title), classes="title")
        if d.price:
            yield Static(Text(d.price), classes="price")
        if d.meta:
            yield Static(Text(d.meta), classes="meta")
        if d.progress:
            done, total, label = d.progress
            fill = c["ql-ink"] if d.tone else c["ql-red"]
            yield Static(Text.assemble(bar(done, total, 14, fill, c["ql-track"]), "  ", (label, "bold")), classes="progress")
        if d.body:
            yield Static(Text(d.body), classes="body")
        if d.footer:
            yield Static(Text(d.footer), classes="footer")
        if d.cta:
            yield Static(Text(d.cta), classes="cta")
        with Horizontal(classes="actions"):
            for label, action, tip in d.actions:
                yield ActionIcon(ACTION_WORDS.get(action, label), action, tip)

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


class RowButton(Static, can_focus=True):
    """One focusable line (a tickable task, a reward to enjoy). Enter, space or a click triggers its action."""

    DEFAULT_CSS = """
    RowButton { height: 1; }
    RowButton:focus { background: $ql-key; color: $ql-key-fg; text-style: bold; }
    RowButton.-done { text-style: strike; opacity: 60%; }
    """
    BINDINGS = [
        Binding("up", "nav(-1)", show=False),
        Binding("down", "nav(1)", show=False),
        Binding("enter", "trigger", show=False),
        Binding("space", "trigger", show=False),
    ]

    def __init__(self, row_id: int, left: str, right: str, board: str, action: str, mark: str = "○", done: bool = False) -> None:
        super().__init__(classes="-done" if done else "")
        self.data = CardData(id=row_id)
        self.board = board
        self.action = action
        self.action_names = {action} if not done else set()
        self.left, self.right, self.mark = left, right, ("✓" if done else mark)
        self.can_focus = not done

    def render(self) -> Text:
        width = self.size.width or 30
        gap = max(1, width - len(self.mark) - len(self.left) - len(self.right) - 2)
        return Text(f"{self.mark} {self.left}{' ' * gap}{self.right}", no_wrap=True, overflow="ellipsis")

    def on_click(self, event) -> None:
        event.stop()
        self.trigger()

    def trigger(self) -> None:
        if self.action_names:
            self.post_message(CardAction(self.data.id, self.action, self.board))

    def action_trigger(self) -> None:
        self.trigger()

    def action_nav(self, step: int) -> None:
        rows = [r for r in (self.parent.children if self.parent else []) if isinstance(r, RowButton) and r.can_focus]
        if self in rows:
            index = rows.index(self) + step
            if 0 <= index < len(rows):
                rows[index].focus()


class KanbanColumn(Vertical):
    def __init__(self, stage: str, label: str) -> None:
        super().__init__(classes=f"kcol stage-{stage}")
        self.stage = stage
        self.label = label

    def compose(self) -> ComposeResult:
        with Horizontal(classes="khead"):
            yield Static(classes="khead-label")
            yield Static(classes="khead-fill")
        yield VerticalScroll(classes="kbody")


class KanbanBoard(Horizontal):
    DEFAULT_CSS = """
    KanbanBoard { height: 1fr; }
    KanbanBoard .kcol { width: 1fr; height: 1fr; margin-right: 2; }
    KanbanBoard .kcol:last-of-type { margin-right: 0; }
    KanbanBoard .khead { height: 1; }
    KanbanBoard .khead-label { width: auto; padding: 0 1; text-style: bold; color: $ql-ink; }
    KanbanBoard .khead-fill { width: 1fr; }
    KanbanBoard .stage-todo { }
    KanbanBoard .stage-todo .khead-label, KanbanBoard .stage-todo .khead-fill { background: $ql-col-todo; }
    KanbanBoard .stage-todo .kbody { background: $ql-tint-todo; }
    KanbanBoard .stage-doing { }
    KanbanBoard .stage-doing .khead-label, KanbanBoard .stage-doing .khead-fill { background: $ql-col-doing; }
    KanbanBoard .stage-doing .kbody { background: $ql-tint-doing; }
    KanbanBoard .stage-done { }
    KanbanBoard .stage-done .khead-label { background: $ql-col-done; }
    KanbanBoard .stage-done .khead-fill { background: $ql-col-done; }
    KanbanBoard .stage-done .kbody { background: $ql-tint-done; }
    KanbanBoard .kbody { height: 1fr; padding: 1 2 0 2; }
    KanbanBoard .empty { color: $ql-ink; }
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
            column.query_one(".khead-label", Static).update(Text(f"● {column.label} · {len(mine)}"))
            body = column.query_one(".kbody")
            body.remove_children()
            body.mount(*([Card(c, self.key) for c in mine] or [Static("Nothing here yet.", classes="empty")]))
        if keep is not None:
            self.call_after_refresh(self._refocus, keep)

    def _refocus(self, card_id: int) -> None:
        for card in self.query(Card):
            if card.data.id == card_id:
                card.focus()
                return


class KeyBar(Static):
    """Footer that lists only the keys that work on the current page."""

    DEFAULT_CSS = """
    KeyBar { dock: bottom; height: 2; padding: 0 1; margin-top: 1; }
    """

    def show(self, keys: list[tuple[str, str]]) -> None:
        c = palette(self)
        text = Text()
        for key, label in keys:
            text.append(f" {key} ", style=f"bold {c['ql-key-fg']} on {c['ql-key']}")
            text.append(f" {label}   ")
        self.update(text)
