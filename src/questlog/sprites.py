"""Pixel-art icons shared by the terminal and web apps.

Each sprite is 12x12. Letters pick a palette colour; '.' is transparent. In the terminal two pixel rows
share one text row (half blocks), so a sprite takes 12 columns by 6 rows.
"""
from __future__ import annotations

import os
import sys

from rich.style import Style
from rich.text import Text

# K ink outline (theme), W cream, R red, Y yellow, N navy, S sky, B khaki
SPRITES: dict[str, list[str]] = {
    "coffee": [
        "...R..R.....",
        "....R..R....",
        "............",
        ".KKKKKKKKK..",
        ".KWWWWWWWK..",
        ".KWRRRRRWKKK",
        ".KWWWWWWWK.K",
        ".KWNNNNNWK.K",
        "..KWWWWWKKKK",
        "..KKKKKKK...",
        ".KKKKKKKKK..",
        "............",
    ],
    "game": [
        "............",
        "............",
        "..KKKKKKKK..",
        ".KNNNNNNNNK.",
        "KNNKNNNNRNNK",
        "KNKKKNNNNRNK",
        "KNNKNNNNRNNK",
        "KNNNNNNNNNNK",
        ".KNNNNNNNNK.",
        ".KKK....KKK.",
        "............",
        "............",
    ],
    "pizza": [
        "............",
        ".KKKKKKKKKK.",
        ".KYYYYYYYYK.",
        "..KYRYYYRYK.",
        "..KYYYYYYK..",
        "...KYYRYYK..",
        "...KYYYYK...",
        "....KRYYK...",
        "....KYYK....",
        ".....KYK....",
        ".....KK.....",
        "............",
    ],
    "movie": [
        "............",
        ".KKKKKKKKKK.",
        ".KWKWKWKWKK.",
        ".KKKKKKKKKK.",
        ".KNNNNNNNNK.",
        ".KNNNKNNNNK.",
        ".KNNNKKNNNK.",
        ".KNNNKNNNNK.",
        ".KNNNNNNNNK.",
        ".KKKKKKKKKK.",
        "............",
        "............",
    ],
    "book": [
        "............",
        "..KKKKKKKK..",
        ".KRRRRRRRRK.",
        ".KRWWWWWWRK.",
        ".KRWKKKKWRK.",
        ".KRWWWWWWRK.",
        ".KRRRRRRRRK.",
        ".KKKKKKKKKK.",
        ".KWWWWWWWWK.",
        ".KKKKKKKKKK.",
        "............",
        "............",
    ],
    "trophy": [
        "............",
        "..KKKKKKKK..",
        "KKKYYYYYYKKK",
        "K.KYYWYYYK.K",
        "K.KYYWYYYK.K",
        "KKKYYYYYYKKK",
        "..KKYYYYKK..",
        "....KYYK....",
        ".....KK.....",
        "...KKKKKK...",
        "...KNNNNK...",
        "...KKKKKK...",
    ],
    "gift": [
        "...KKK.KKK..",
        "..KRRRKRRRK.",
        "..KRRRKRRRK.",
        "...KKKRKKK..",
        ".KKKKKRKKKK.",
        ".KWWWWRWWWK.",
        ".KWWWWRWWWK.",
        ".KRRRRRRRRK.",
        ".KWWWWRWWWK.",
        ".KWWWWRWWWK.",
        ".KKKKKKKKKK.",
        "............",
    ],
    "coin": [
        "............",
        "...KKKKKK...",
        "..KYYYYYYK..",
        ".KYYYKKYYYK.",
        ".KYYKYYKYYK.",
        ".KYYKYYKYYK.",
        ".KYYKYYKYYK.",
        ".KYYYKKYYYK.",
        "..KYYYYYYK..",
        "...KKKKKK...",
        "............",
        "............",
    ],
    "flame": [
        ".....R......",
        ".....RR.....",
        "....RRR..R..",
        "...RRRRR.RR.",
        "..RRRYRRRRR.",
        "..RRYYYRRRR.",
        ".RRRYYYYRRR.",
        ".RRYYYYYYRR.",
        ".RRYYWWYYRR.",
        "..RYYWWYYR..",
        "...RRYYRR...",
        "....RRRR....",
    ],
    "star": [
        ".....KK.....",
        ".....KK.....",
        "....KYYK....",
        "KKKKKYYKKKKK",
        ".KYYYYYYYYK.",
        "..KYYYYYYK..",
        "...KYYYYK...",
        "..KYYKKYYK..",
        "..KYK..KYK..",
        ".KYK....KYK.",
        ".KK......KK.",
        "............",
    ],
    "target": [
        "............",
        "...KKKKKK...",
        "..KRRRRRRK..",
        ".KRWWWWWWRK.",
        ".KRWRRRRWRK.",
        ".KRWRKKRWRK.",
        ".KRWRKKRWRK.",
        ".KRWRRRRWRK.",
        ".KRWWWWWWRK.",
        "..KRRRRRRK..",
        "...KKKKKK...",
        "............",
    ],
    "bag": [
        "............",
        "....KKKK....",
        "...K....K...",
        "..KKKKKKKK..",
        ".KRRRRRRRRK.",
        ".KRRRRRRRRK.",
        ".KRRWWWWRRK.",
        ".KRRWKKWRRK.",
        ".KRRWWWWRRK.",
        ".KRRRRRRRRK.",
        ".KKKKKKKKKK.",
        "............",
    ],
}

for _name, _rows in SPRITES.items():
    assert len(_rows) == 12 and all(len(r) == 12 for r in _rows), _name

FIXED = {"R": "#EC2227", "Y": "#FDC25C", "N": "#213640", "S": "#CFE1EF", "B": "#B3AC94", "W": "#F6F2E8"}


def sprite_colors(ink: str) -> dict[str, str]:
    return {**FIXED, "K": ink}


def sprite(name: str, ink: str, bg: str) -> Text:
    """Render a sprite as half-block text on the given background colour."""
    rows = SPRITES.get(name, SPRITES["gift"])
    colors = sprite_colors(ink)
    text = Text(no_wrap=True)
    for y in range(0, 12, 2):
        for x in range(12):
            top = colors.get(rows[y][x], bg)
            bottom = colors.get(rows[y + 1][x], bg)
            text.append("▀", style=Style(color=top, bgcolor=bottom))
        if y < 10:
            text.append("\n")
    return text


# Fallback line art for terminals that cannot show the pixel icons.
ART: dict[str, list[str]] = {
    "coffee": [
        "   ) )  ",
        " ╭─────╮ ",
        " │ ~~~ │╮",
        " ╰─────╯╯",
        "  ╰───╯  ",
    ],
    "game": [
        " ╭━━━━━━━╮ ",
        "╭╯ +   o  ╰╮",
        "│  +  o o  │",
        "╰━╯       ╰━╯",
    ],
    "pizza": [
        " ╭───────╮ ",
        "  ╲ o   o╱  ",
        "   ╲  o ╱   ",
        "    ╲  ╱    ",
        "     ╲╱     ",
    ],
    "movie": [
        " ▛▀▄▀▄▀▄▀▜ ",
        "╭─────────╮",
        "│    ▶    │",
        "│  MOVIE  │",
        "╰─────────╯",
    ],
    "book": [
        " ╭───╮╭───╮ ",
        " │ ≡ ││ ≡ │ ",
        " │ ≡ ││ ≡ │ ",
        " ╰───╯╰───╯ ",
    ],
    "trophy": [
        " ╭───────╮ ",
        "╭│ * * * │╮",
        "╰╲───────╱╯",
        "   │   │   ",
        "  ╭┴───┴╮  ",
    ],
    "gift": [
        "  ╭─╮ ╭─╮  ",
        " ╭╯ ╰┬╯ ╰╮ ",
        " ├───┼───┤ ",
        " │   │   │ ",
        " ╰───┴───╯ ",
    ],
    "flame": [
        "   (   ",
        "  ) \\  ",
        " / ) ( ",
        " \\(_)/ ",
    ],
    "target": [
        "  ╭─────╮  ",
        " ╭╯ ╭─╮ ╰╮ ",
        " │  │●│  │ ",
        " ╰╮ ╰─╯ ╭╯ ",
        "  ╰─────╯  ",
    ],
    "coin": [
        "  ╭───╮  ",
        " ╭╯ $ ╰╮ ",
        " │  $  │ ",
        " ╰╮ $ ╭╯ ",
        "  ╰───╯  ",
    ],
    "star": [
        "    *    ",
        "  *****  ",
        " ******* ",
        "  *   *  ",
        " *     * ",
    ],
    "bag": [
        "   ╭─╮   ",
        " ╭─┴─┴─╮ ",
        " │ ▄▄▄ │ ",
        " │ ▀▀▀ │ ",
        " ╰─────╯ ",
    ],
}

EMOJI = {
    "coffee": "☕", "game": "🎮", "pizza": "🍕", "movie": "🎬", "book": "📚", "trophy": "🏆",
    "gift": "🎁", "coin": "🪙", "flame": "🔥", "star": "⭐", "target": "🎯", "bag": "🎒",
}

MODES = ("pixel", "emoji", "ascii", "off")
_mode = "pixel"


def detect_mode(color_system: str | None = None) -> str:
    """Pick how to draw icons. Override with QUESTLOG_ICONS=pixel|emoji|ascii|off."""
    forced = os.environ.get("QUESTLOG_ICONS", "auto").strip().lower()
    if forced in MODES:
        return forced
    encoding = (getattr(sys.stdout, "encoding", None) or "").lower()
    if "utf" not in encoding:
        return "ascii"
    if color_system in ("truecolor", "256"):
        return "pixel"
    return "ascii"


def set_mode(mode: str) -> None:
    global _mode
    _mode = mode if mode in MODES else "pixel"


def current_mode() -> str:
    return _mode


def ascii_art(name: str, ink: str, bg: str) -> Text:
    lines = ART.get(name, ART["gift"])
    width = max(len(line) for line in lines)
    return Text("\n".join(line.ljust(width) for line in lines), style=Style(color=ink, bgcolor=bg))


def icon(name: str, ink: str, bg: str, mode: str | None = None) -> Text:
    """Draw an icon in the active mode (pixel art, emoji, line art, or nothing)."""
    mode = mode or _mode
    if mode == "off":
        return Text("")
    if mode == "emoji":
        return Text(EMOJI.get(name, "🎁"), justify="center")
    if mode == "ascii":
        return ascii_art(name, ink, bg)
    return sprite(name, ink, bg)


PRIZE_ICONS = ["coffee", "game", "pizza", "movie", "book", "trophy", "gift"]
ICON_CHOICES = [(name.title(), name) for name in PRIZE_ICONS]
