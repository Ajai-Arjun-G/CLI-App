from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from typing import Optional

import typer

from questlog.db import connect
from questlog.store import QuestError, Store

cli = typer.Typer(help="QuestLog: goals, daily tasks, points and a prize shop.", no_args_is_help=False)


def _store() -> Store:
    store = Store(connect())
    store.seed_if_empty()
    return store


@cli.callback(invoke_without_command=True)
def launch(
    ctx: typer.Context,
    icons: Optional[str] = typer.Option(
        None, "--icons", help="How to draw icons: auto, pixel, emoji, ascii or off (default auto)."
    ),
) -> None:
    """Launch the full-screen app when no subcommand is given."""
    if icons:
        if icons.lower() not in ("auto", "pixel", "emoji", "ascii", "off"):
            raise typer.BadParameter("Use auto, pixel, emoji, ascii or off.", param_hint="--icons")
        os.environ["QUESTLOG_ICONS"] = icons.lower()
    if ctx.invoked_subcommand is None:
        from questlog.app import QuestLogApp

        QuestLogApp(_store()).run()


@cli.command("add-task")
def add_task(
    title: str,
    points: int = typer.Option(10, help="Points awarded on completion."),
    repeat: str = typer.Option("none", help="none, daily or weekly."),
    goal: Optional[int] = typer.Option(None, help="Goal id."),
) -> None:
    """Add a task."""
    try:
        task_id = _store().add_task(title, points, goal, repeat)
    except QuestError as err:
        raise typer.BadParameter(str(err)) from None
    typer.echo(f"Added task #{task_id}")


@cli.command()
def complete(task_id: int) -> None:
    """Complete a task and earn its points."""
    try:
        result = _store().complete(task_id, date.today())
    except QuestError as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(1) from None
    typer.echo(f"+{result['points']} points")
    for bonus in result["bonuses"]:
        typer.echo(f"+{bonus['points']} bonus: {bonus['reason']}")
    if result["level_up"]:
        typer.echo(f"Level up! You are now level {result['level_up']}: {result['title']}")


@cli.command()
def balance() -> None:
    """Show the current point balance."""
    typer.echo(_store().balance())


@cli.command()
def report(days: int = typer.Option(7, min=1, help="Days to include.")) -> None:
    """Print a points summary."""
    end = date.today()
    result = _store().report(end - timedelta(days=days - 1), end)
    typer.echo(
        f"Earned {result['earned']}, spent {result['spent']}, "
        f"completed {result['completed']}, avg/day {result['avg_per_day']}"
    )
    for row in result["by_goal"]:
        typer.echo(f"  {row['goal']}: {row['points']} pts ({row['tasks']} tasks)")


@cli.command()
def status() -> None:
    """Show level, balance, streak and today's progress."""
    store = _store()
    info = store.summary(date.today())
    lv = info["level"]
    typer.echo(f"Level {lv['level']} {lv['title']}  ({lv['xp']} XP, {lv['next'] - lv['xp']} to next)")
    typer.echo(f"Balance {info['balance']} pts  |  streak {info['streak']} d  |  today {info['done']}/{info['total']}")
    saving = store.next_prize()
    if saving:
        label = "Saving for" if saving["saving"] else "Next reward"
        typer.echo(f"{label}: {saving['name']} ({saving['cost']} pts)")


@cli.command()
def tasks() -> None:
    """List tasks with their ids."""
    for t in _store().tasks(date.today()):
        mark = "x" if t["done"] else " "
        typer.echo(f"#{t['id']:<3} [{mark}] {t['title']}  (+{t['points']}, {t['recurrence']})")


@cli.command()
def shop() -> None:
    """List prizes with their ids."""
    store = _store()
    bal = store.balance()
    typer.echo(f"Balance: {bal} pts")
    for p in store.prizes():
        out = p["stock"] is not None and p["stock"] <= 0
        note = "sold out" if out else "can buy" if bal >= p["cost"] else f"need {p['cost'] - bal} more"
        typer.echo(f"#{p['id']:<3} {'★' if p['saving'] else ' '} {p['name']:<18} {p['cost']:>5} pts  {note}")


@cli.command()
def buy(prize_id: int) -> None:
    """Buy a prize from the shop."""
    try:
        name = _store().buy_prize(prize_id, date.today())
    except QuestError as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(1) from None
    typer.echo(f"Bought {name}. Enjoy!")


@cli.command()
def web(
    port: int = typer.Option(8765, help="Port to listen on."),
    host: str = typer.Option("127.0.0.1", help="Address to bind (local only by default)."),
) -> None:
    """Serve the web version of QuestLog."""
    from questlog.web import serve

    _store()  # create and seed the database up front
    serve(host, port)


@cli.command()
def icons() -> None:
    """Show which icon styles your terminal can draw (and what questlog picked)."""
    from rich.console import Console
    from rich.text import Text

    from questlog.sprites import MODES, detect_mode, glyph, icon

    console = Console()
    mode = detect_mode(console.color_system)
    console.print(f"Terminal: {os.environ.get('WT_SESSION') and 'Windows Terminal' or os.environ.get('TERM_PROGRAM') or os.environ.get('TERM') or 'unknown'}")
    console.print(f"Colours: {console.color_system or 'none'}   Encoding: {getattr(sys.stdout, 'encoding', '?')}   Width: {console.width} columns")
    console.print(f"Chosen style: [bold]{mode}[/bold]  (override with --icons or QUESTLOG_ICONS)\n")
    console.print("[bold]stamp[/bold] (clean, default): one small symbol beside names, no pictures")
    console.print("   " + "   ".join(f"{glyph(n)} {n}" for n in ("coffee", "game", "pizza", "movie", "book", "trophy", "gift")) + "\n")
    for style in MODES[1:4]:
        console.print(f"[bold]{style}[/bold]: if this looks right, run  questlog --icons {style}")
        row = [icon(name, "#231F20", "#FDC25C", style) for name in ("coffee", "trophy", "flame")]
        for line in range(6):
            out = Text()
            for cell in row:
                lines = cell.split("\n")
                out.append_text(lines[line] if line < len(lines) else Text(""))
                out.append("   ")
            console.print(out)
        console.print()


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
