from __future__ import annotations

from textual.theme import Theme

# Colors taken from the reference boards: cream paper, indigo, signal red, sunflower yellow, sky blue.
CREAM = "#F7F4E9"
SURFACE = "#FFFDF6"
PANEL = "#EDE8D6"
NAVY = "#213540"
SAGE = "#B3AD94"
INDIGO = "#4A2CE8"
LAVENDER = "#DCD5FA"
RED = "#EC2227"
PINK = "#FBD3D0"
YELLOW = "#FDC25B"
BLUE = "#2F6DA8"
BLUE_SOFT = "#CFE0EF"
GREEN = "#2F7D5B"

QUESTLOG_THEME = Theme(
    name="questlog",
    primary=INDIGO,
    secondary=BLUE,
    accent=RED,
    warning=YELLOW,
    error=RED,
    success=GREEN,
    foreground=NAVY,
    background=CREAM,
    surface=SURFACE,
    panel=PANEL,
    dark=False,
    variables={
        "ql-cream": CREAM,
        "ql-navy": NAVY,
        "ql-sage": SAGE,
        "ql-indigo": INDIGO,
        "ql-lavender": LAVENDER,
        "ql-red": RED,
        "ql-pink": PINK,
        "ql-yellow": YELLOW,
        "ql-blue": BLUE,
        "ql-blue-soft": BLUE_SOFT,
        "ql-green": GREEN,
        "block-cursor-foreground": CREAM,
        "block-cursor-background": INDIGO,
        "footer-background": PANEL,
        "footer-key-foreground": INDIGO,
        "footer-description-foreground": NAVY,
    },
)
