from __future__ import annotations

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
def launch(ctx: typer.Context) -> None:
    """Launch the full-screen app when no subcommand is given."""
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
        points = _store().complete_task(task_id, date.today())
    except QuestError as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(1) from None
    typer.echo(f"+{points} points")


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


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
