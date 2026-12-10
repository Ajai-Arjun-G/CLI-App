from __future__ import annotations

from dataclasses import dataclass

from textual.theme import Theme

# The Halfsize palette: cream paper, ink, signal red, sunflower, navy, sky and khaki.
CREAM = "#EDE8DC"
INK = "#231F20"
RED = "#EC2227"
YELLOW = "#FDC25C"
NAVY = "#213640"
SKY = "#CFE1EF"
KHAKI = "#B3AC94"


@dataclass(frozen=True)
class Look:
    label: str
    bg: str
    ink: str
    line: str
    muted: str
    track: str
    hatch: str
    hero: str
    hero_fg: str
    eyebrow: str
    panel: str
    panel_fg: str
    today: str
    today_fg: str
    streak: str
    streak_fg: str
    reward: str
    reward_fg: str
    chip1: str
    chip1_fg: str
    chip2: str
    chip2_fg: str
    chip3: str
    chip3_fg: str
    nav: str
    nav_fg: str
    nav_on: str
    nav_on_fg: str
    key: str
    key_fg: str
    col_todo: str
    col_doing: str
    col_done: str
    card: str
    detail: str
    detail_fg: str
    dark: bool = False


LOOKS = {
    "halfsize": Look(
        "Halfsize", CREAM, INK, INK, "#6B655C", "#C5C0B6", INK,
        NAVY, CREAM, YELLOW, CREAM, INK, YELLOW, INK, SKY, INK, KHAKI, INK,
        YELLOW, INK, INK, CREAM, NAVY, CREAM, INK, CREAM, CREAM, INK, INK, CREAM,
        YELLOW, SKY, KHAKI, CREAM, NAVY, CREAM,
    ),
    "pure": Look(
        "Pure", CREAM, INK, INK, "#6B655C", "#C5C0B6", INK,
        INK, CREAM, CREAM, CREAM, INK, CREAM, INK, CREAM, INK, CREAM, INK,
        RED, INK, "#DDD7C9", INK, "#DDD7C9", INK, CREAM, INK, RED, INK, INK, CREAM,
        CREAM, CREAM, CREAM, "#F4F0E6", INK, CREAM,
    ),
    "night": Look(
        "Night", INK, CREAM, CREAM, "#A39E93", "#4B4647", CREAM,
        NAVY, CREAM, YELLOW, INK, CREAM, YELLOW, INK, SKY, INK, INK, CREAM,
        RED, INK, "#2E2A2B", CREAM, "#2E2A2B", CREAM, "#2E2A2B", CREAM, RED, INK, CREAM, INK,
        "#2E2A2B", "#2E2A2B", "#2E2A2B", INK, NAVY, CREAM, True,
    ),
}


def _mix(front: str, back: str, amount: float) -> str:
    a, b = (tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in (front, back))
    return "#" + "".join(f"{round(x * amount + y * (1 - amount)):02X}" for x, y in zip(a, b))


def _build(key: str, look: Look) -> Theme:
    v = {
        "bg": look.bg, "ink": look.ink, "line": look.line, "muted": look.muted, "track": look.track,
        "hatch": look.hatch, "hero": look.hero, "hero-fg": look.hero_fg, "eyebrow": look.eyebrow,
        "panel": look.panel, "panel-fg": look.panel_fg, "today": look.today, "today-fg": look.today_fg,
        "streak": look.streak, "streak-fg": look.streak_fg, "reward": look.reward, "reward-fg": look.reward_fg,
        "chip1": look.chip1, "chip1-fg": look.chip1_fg, "chip2": look.chip2, "chip2-fg": look.chip2_fg,
        "chip3": look.chip3, "chip3-fg": look.chip3_fg, "nav": look.nav, "nav-fg": look.nav_fg,
        "nav-on": look.nav_on, "nav-on-fg": look.nav_on_fg, "key": look.key, "key-fg": look.key_fg,
        "col-todo": look.col_todo, "col-doing": look.col_doing, "col-done": look.col_done,
        "card": look.card, "detail": look.detail, "detail-fg": look.detail_fg,
        "red": RED, "yellow": YELLOW, "navy": NAVY, "sky": SKY, "khaki": KHAKI,
    }
    variables = {f"ql-{name}": value for name, value in v.items()}
    variables.update(
        {
            "ql-tint-todo": _mix(look.col_todo, look.bg, 0.22),
            "ql-tint-doing": _mix(look.col_doing, look.bg, 0.22),
            "ql-tint-done": _mix(look.col_done, look.bg, 0.22),
            "ql-paper": _mix(look.ink, look.bg, 0.07),
            "ql-chip-track": _mix(look.chip3_fg, look.chip3, 0.3),
            "block-cursor-foreground": look.bg,
            "block-cursor-background": look.ink,
            "footer-background": look.bg,
            "footer-key-foreground": look.key_fg,
            "footer-description-foreground": look.ink,
        }
    )
    return Theme(
        name=f"ql-{key}",
        primary=look.ink,
        secondary=NAVY,
        accent=RED,
        warning=YELLOW,
        error=RED,
        success=NAVY,
        foreground=look.ink,
        background=look.bg,
        surface=look.card,
        panel=look.bg,
        dark=look.dark,
        variables=variables,
    )


THEMES = {key: _build(key, look) for key, look in LOOKS.items()}
LABELS = {key: look.label for key, look in LOOKS.items()}
DEFAULT = "halfsize"
