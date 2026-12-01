from __future__ import annotations

from dataclasses import dataclass

from textual.theme import Theme


@dataclass(frozen=True)
class Palette:
    label: str
    bg: str
    surface: str
    t1: str
    t2: str
    t3: str
    accent: str
    on_accent: str
    accent_text: str
    ink: str
    muted: str
    border: str
    rose: str
    dark: bool = False


# One hue family per theme: three tonal tiles, a mid accent and a sharp dark ink.
PALETTES = {
    "periwinkle": Palette("Periwinkle", "#F3F4FB", "#FFFFFF", "#DDE1F8", "#ECEEFB", "#DDEFF0", "#4F5BD5", "#FFFFFF", "#4450C4", "#1F2547", "#6B7194", "#C5CBEA", "#C9566B"),
    "aqua": Palette("Aqua", "#F0F8F7", "#FFFFFF", "#CDEBE7", "#E3F4F2", "#E2E9F8", "#1F8A86", "#FFFFFF", "#17716E", "#12302F", "#5B7F7C", "#B5D8D3", "#C9566B"),
    "sky": Palette("Sky", "#F1F6FB", "#FFFFFF", "#CFE0F1", "#E5EEF8", "#E3F1F3", "#2F6DA8", "#FFFFFF", "#265B8F", "#172B40", "#60788F", "#BBD0E4", "#C9566B"),
    "sunflower": Palette("Sunflower", "#FBF8EE", "#FFFFFF", "#F9E3AE", "#FCF0CF", "#F4EBC8", "#E9A91A", "#2B2208", "#8A5C00", "#2B2208", "#8A7B4A", "#E6D7A5", "#C9566B"),
    "night": Palette("Night", "#1B2140", "#232A4F", "#2E3768", "#272F5A", "#1F3C4E", "#8E9BFF", "#12163A", "#A9B3FF", "#E8EAFB", "#99A0D0", "#3A4380", "#F08AA0", True),
}


def _build(key: str, p: Palette) -> Theme:
    return Theme(
        name=f"ql-{key}",
        primary=p.accent,
        secondary=p.accent,
        accent=p.accent,
        warning="#E9A91A",
        error=p.rose,
        success="#2F7D5B",
        foreground=p.ink,
        background=p.bg,
        surface=p.surface,
        panel=p.t2,
        dark=p.dark,
        variables={
            "ql-accent": p.accent,
            "ql-on-accent": p.on_accent,
            "ql-accent-text": p.accent_text,
            "ql-ink": p.ink,
            "ql-muted": p.muted,
            "ql-border": p.border,
            "ql-t1": p.t1,
            "ql-t2": p.t2,
            "ql-t3": p.t3,
            "ql-rose": p.rose,
            "block-cursor-foreground": p.on_accent,
            "block-cursor-background": p.accent,
            "footer-background": p.t2,
            "footer-key-foreground": p.accent_text,
            "footer-description-foreground": p.ink,
        },
    )


THEMES = {key: _build(key, p) for key, p in PALETTES.items()}
LABELS = {key: p.label for key, p in PALETTES.items()}
DEFAULT = "periwinkle"
