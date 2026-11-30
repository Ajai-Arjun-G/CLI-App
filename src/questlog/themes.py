from __future__ import annotations

from textual.theme import Theme

CREAM = "#F7F4E9"
NAVY = "#213540"

# key: (label, accent, accent_soft, on_accent, accent_text, dark)
_SPECS = {
    "indigo": ("Indigo", "#4A2CE8", "#DCD5FA", CREAM, "#4A2CE8", False),
    "red": ("Red", "#EC2227", "#FBD3D0", CREAM, "#C81A1F", False),
    "yellow": ("Sunflower", "#FDC25B", "#FDE9B8", NAVY, "#8A5A00", False),
    "blue": ("Blue", "#2F6DA8", "#CFE0EF", CREAM, "#2F6DA8", False),
    "forest": ("Forest", "#2C4A1F", "#DCE4CB", CREAM, "#2C4A1F", False),
    "night": ("Night", "#FDC25B", "#3B5667", NAVY, "#FDC25B", True),
}


def _build(key: str) -> Theme:
    _, accent, soft, on_accent, accent_text, dark = _SPECS[key]
    background, surface, foreground, border, ink = (
        (NAVY, "#2A424F", CREAM, "#4B6677", CREAM) if dark else (CREAM, "#FFFDF6", NAVY, "#B3AD94", NAVY)
    )
    return Theme(
        name=f"ql-{key}",
        primary=accent,
        secondary=accent,
        accent=accent,
        warning="#FDC25B",
        error="#EC2227",
        success="#2F7D5B",
        foreground=foreground,
        background=background,
        surface=surface,
        panel="#1B2B34" if dark else "#EDE8D6",
        dark=dark,
        variables={
            "ql-accent": accent,
            "ql-soft": soft,
            "ql-on-accent": on_accent,
            "ql-accent-text": accent_text,
            "ql-ink": ink,
            "ql-border": border,
            "block-cursor-foreground": on_accent,
            "block-cursor-background": accent,
            "footer-background": "#1B2B34" if dark else "#EDE8D6",
            "footer-key-foreground": accent_text,
            "footer-description-foreground": foreground,
        },
    )


THEMES = {key: _build(key) for key in _SPECS}
LABELS = {key: spec[0] for key, spec in _SPECS.items()}
DEFAULT = "indigo"
