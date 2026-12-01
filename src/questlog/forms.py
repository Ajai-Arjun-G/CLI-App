from __future__ import annotations

from dataclasses import dataclass

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select


@dataclass
class Field:
    key: str
    label: str
    default: str = ""
    options: list[tuple[str, object]] | None = None
    allow_blank: bool = False


class FormScreen(ModalScreen["dict | None"]):
    DEFAULT_CSS = """
    FormScreen { align: center middle; }
    FormScreen > Vertical {
        width: 60; height: auto; padding: 1 2;
        border: heavy $ql-line; background: $ql-bg; color: $ql-ink;
    }
    FormScreen .title { text-style: bold; margin-bottom: 1; }
    FormScreen Label.field { margin-top: 1; color: $ql-muted; }
    FormScreen Horizontal { height: auto; margin-top: 1; align-horizontal: right; }
    FormScreen Button { margin-left: 1; }
    """
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, title: str, fields: list[Field]) -> None:
        super().__init__()
        self.form_title = title
        self.fields = fields

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(self.form_title, classes="title")
            for f in self.fields:
                yield Label(f.label, classes="field")
                if f.options is not None:
                    yield Select(
                        f.options,
                        value=f.default if f.default != "" else Select.BLANK,
                        allow_blank=f.allow_blank,
                        id=f.key,
                    )
                else:
                    yield Input(value=f.default, id=f.key)
            with Horizontal():
                yield Button("Cancel", id="cancel")
                yield Button("Save", variant="primary", id="save")

    def on_mount(self) -> None:
        self.query("Input, Select").first().focus()

    def _collect(self) -> dict:
        values = {}
        for f in self.fields:
            widget = self.query_one(f"#{f.key}")
            if isinstance(widget, Select):
                values[f.key] = None if widget.is_blank() else widget.value
            else:
                values[f.key] = widget.value
        return values

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(self._collect() if event.button.id == "save" else None)

    def on_input_submitted(self) -> None:
        self.dismiss(self._collect())

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmScreen(ModalScreen[bool]):
    DEFAULT_CSS = """
    ConfirmScreen { align: center middle; }
    ConfirmScreen > Vertical {
        width: 50; height: auto; padding: 1 2;
        border: heavy $ql-red; background: $ql-bg; color: $ql-ink;
    }
    ConfirmScreen Horizontal { height: auto; margin-top: 1; align-horizontal: right; }
    ConfirmScreen Button { margin-left: 1; }
    """
    BINDINGS = [("escape", "no", "No"), ("y", "yes", "Yes"), ("n", "no", "No")]

    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(self.message)
            with Horizontal():
                yield Button("No", id="no")
                yield Button("Yes", variant="success", id="yes")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)
