import pytest

from questlog.sprites import MODES, SPRITES, detect_mode, glyph, icon


def test_every_sprite_renders_in_every_mode():
    for name in SPRITES:
        for mode in MODES:
            icon(name, "#231F20", "#FDC25C", mode)  # must not raise
    assert icon("coffee", "#000000", "#ffffff", "off").plain == ""
    assert icon("coffee", "#000000", "#ffffff", "emoji").plain == "☕"
    assert "▀" in icon("coffee", "#000000", "#ffffff", "pixel").plain
    assert glyph("trophy") == "♛"


def test_detect_mode(monkeypatch):
    monkeypatch.delenv("QUESTLOG_ICONS", raising=False)
    assert detect_mode("truecolor") == "stamp"
    assert detect_mode("256") == "stamp"
    assert detect_mode("standard") == "stamp"
    assert detect_mode(None) == "ascii"
    monkeypatch.setenv("QUESTLOG_ICONS", "emoji")
    assert detect_mode(None) == "emoji"
    monkeypatch.setenv("QUESTLOG_ICONS", "nonsense")
    assert detect_mode("truecolor") == "stamp"
