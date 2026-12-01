from __future__ import annotations

from rich.text import Text

# Small line-art illustrations; each is padded to a common width when rendered.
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
}

ICON_CHOICES = [(name.title(), name) for name in ART if name not in ("flame", "target")]


def art(name: str, style: str = "") -> Text:
    lines = ART.get(name, ART["gift"])
    width = max(len(line) for line in lines)
    return Text("\n".join(line.ljust(width) for line in lines), style=style)
