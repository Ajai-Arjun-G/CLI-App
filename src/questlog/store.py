from __future__ import annotations

import sqlite3
from datetime import date, timedelta


class QuestError(Exception):
    """A user-facing rule violation (already done, not enough points, ...)."""


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # Goals
    def add_goal(
        self,
        title: str,
        description: str = "",
        target_date: str | None = None,
        horizon: str = "long",
        reward: int = 0,
    ) -> int:
        if not title.strip():
            raise QuestError("Goal title is required.")
        if horizon not in ("long", "month", "week"):
            raise QuestError("Horizon must be long, month or week.")
        if reward < 0:
            raise QuestError("Reward cannot be negative.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO goals (title, description, target_date, horizon, reward) VALUES (?, ?, ?, ?, ?)",
                (title.strip(), description.strip(), target_date or None, horizon, reward),
            )
        return cur.lastrowid

    def goals(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM goals ORDER BY id").fetchall()

    def move_goal(self, goal_id: int, stage: str, today: date) -> int:
        """Move a goal between board columns; returns bonus points when it is first finished."""
        if stage not in ("todo", "doing", "done"):
            raise QuestError("Unknown stage.")
        goal = self.conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        if goal is None:
            raise QuestError("Goal not found.")
        bonus = 0
        with self.conn:
            self.conn.execute(
                "UPDATE goals SET stage = ?, status = ? WHERE id = ?",
                (stage, "done" if stage == "done" else "active", goal_id),
            )
            if stage == "done" and not goal["rewarded"] and goal["reward"] > 0:
                bonus = goal["reward"]
                self.conn.execute("UPDATE goals SET rewarded = 1 WHERE id = ?", (goal_id,))
                self.conn.execute(
                    "INSERT INTO ledger (day, kind, delta, reason, goal_id) VALUES (?, 'bonus', ?, ?, ?)",
                    (today.isoformat(), bonus, f"Goal reached: {goal['title']}", goal_id),
                )
        return bonus

    def delete_goal(self, goal_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM goals WHERE id = ?", (goal_id,))

    def goal_progress(self, today: date) -> list[dict]:
        """Share of each goal's tasks that are done in their current period."""
        stats: dict[int, list[int]] = {}
        for task in self.tasks(today):
            if task["goal_id"] is None:
                continue
            entry = stats.setdefault(task["goal_id"], [0, 0])
            entry[1] += 1
            entry[0] += task["done"]
        result = []
        for goal in self.goals():
            done, total = stats.get(goal["id"], [0, 0])
            result.append({**dict(goal), "done": done, "total": total})
        return result

    # Tasks
    def add_task(
        self,
        title: str,
        points: int,
        goal_id: int | None = None,
        recurrence: str = "none",
        due_date: str | None = None,
    ) -> int:
        if not title.strip():
            raise QuestError("Task title is required.")
        if points < 0:
            raise QuestError("Points cannot be negative.")
        if recurrence not in ("none", "daily", "weekly"):
            raise QuestError("Recurrence must be none, daily or weekly.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO tasks (goal_id, title, points, recurrence, due_date) VALUES (?, ?, ?, ?, ?)",
                (goal_id, title.strip(), points, recurrence, due_date or None),
            )
        return cur.lastrowid

    def tasks(self, today: date) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT t.*, g.title AS goal_title,
                   EXISTS (
                       SELECT 1 FROM completions c
                       WHERE c.task_id = t.id AND c.completed_on >= CASE t.recurrence
                           WHEN 'daily' THEN :today
                           WHEN 'weekly' THEN :week_start
                           ELSE '0000-00-00' END
                   ) AS done
            FROM tasks t LEFT JOIN goals g ON g.id = t.goal_id
            WHERE t.active = 1
            ORDER BY done, t.id
            """,
            {"today": today.isoformat(), "week_start": _week_start(today).isoformat()},
        ).fetchall()
        tasks = []
        for r in rows:
            task = dict(r)
            task["stage"] = "done" if task["done"] else "doing" if task["doing_on"] == today.isoformat() else "todo"
            tasks.append(task)
        return tasks

    def set_doing(self, task_id: int, doing: bool, today: date) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE tasks SET doing_on = ? WHERE id = ?", (today.isoformat() if doing else None, task_id)
            )

    def todays_tasks(self, today: date) -> list[dict]:
        """Tasks relevant today: repeating ones, and one-offs that are due, open, or finished today."""
        iso = today.isoformat()
        finished_today = {
            r[0] for r in self.conn.execute("SELECT task_id FROM completions WHERE completed_on = ?", (iso,))
        }
        result = []
        for task in self.tasks(today):
            if task["recurrence"] == "none":
                if task["done"] and task["id"] not in finished_today:
                    continue
                if task["due_date"] and task["due_date"] > iso:
                    continue
            result.append(task)
        return result

    def complete_task(self, task_id: int, today: date) -> int:
        """Mark a task done for the current period and award its points."""
        task = next((t for t in self.tasks(today) if t["id"] == task_id), None)
        if task is None:
            raise QuestError("Task not found.")
        if task["done"]:
            raise QuestError("Task is already completed for this period.")
        day = today.isoformat()
        with self.conn:
            self.conn.execute(
                "INSERT INTO completions (task_id, completed_on) VALUES (?, ?)", (task_id, day)
            )
            self.conn.execute(
                "INSERT INTO ledger (day, kind, delta, reason, goal_id) VALUES (?, 'task', ?, ?, ?)",
                (day, task["points"], task["title"], task["goal_id"]),
            )
        return task["points"]

    def delete_task(self, task_id: int) -> None:
        with self.conn:
            self.conn.execute("UPDATE tasks SET active = 0 WHERE id = ?", (task_id,))

    # Notes
    def add_note(self, body: str, goal_id: int | None = None, task_id: int | None = None) -> int:
        if not body.strip():
            raise QuestError("Note text is required.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO notes (goal_id, task_id, body) VALUES (?, ?, ?)",
                (goal_id, task_id, body.strip()),
            )
        return cur.lastrowid

    def notes(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT n.*, g.title AS goal_title, t.title AS task_title
            FROM notes n
            LEFT JOIN goals g ON g.id = n.goal_id
            LEFT JOIN tasks t ON t.id = n.task_id
            ORDER BY n.id DESC
            """
        ).fetchall()

    # Points and shop
    def balance(self) -> int:
        return self.conn.execute("SELECT COALESCE(SUM(delta), 0) FROM ledger").fetchone()[0]

    def add_prize(
        self, name: str, cost: int, stock: int | None = None, description: str = "", icon: str = "gift"
    ) -> int:
        if not name.strip():
            raise QuestError("Prize name is required.")
        if cost <= 0:
            raise QuestError("Cost must be greater than zero.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO prizes (name, cost, stock, description, icon) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), cost, stock, description.strip(), icon),
            )
        return cur.lastrowid

    def prizes(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT p.*, (SELECT COUNT(*) FROM prize_comments c WHERE c.prize_id = p.id) AS comments
            FROM prizes p ORDER BY p.cost, p.id
            """
        ).fetchall()

    def delete_prize(self, prize_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM prizes WHERE id = ?", (prize_id,))

    def add_prize_comment(self, prize_id: int, body: str) -> int:
        if not body.strip():
            raise QuestError("Comment text is required.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO prize_comments (prize_id, body) VALUES (?, ?)", (prize_id, body.strip())
            )
        return cur.lastrowid

    def prize_comments(self, prize_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM prize_comments WHERE prize_id = ? ORDER BY id DESC", (prize_id,)
        ).fetchall()

    def next_prize(self) -> sqlite3.Row | None:
        """Cheapest in-stock prize the balance can't cover yet."""
        return self.conn.execute(
            "SELECT * FROM prizes WHERE cost > ? AND (stock IS NULL OR stock > 0) ORDER BY cost LIMIT 1",
            (self.balance(),),
        ).fetchone()

    def purchases(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM purchases ORDER BY id DESC").fetchall()

    def buy_prize(self, prize_id: int, today: date) -> str:
        prize = self.conn.execute("SELECT * FROM prizes WHERE id = ?", (prize_id,)).fetchone()
        if prize is None:
            raise QuestError("Prize not found.")
        if prize["stock"] is not None and prize["stock"] <= 0:
            raise QuestError(f"{prize['name']} is out of stock.")
        if self.balance() < prize["cost"]:
            raise QuestError(f"Not enough points ({self.balance()} / {prize['cost']}).")
        day = today.isoformat()
        with self.conn:
            self.conn.execute(
                "INSERT INTO purchases (prize_id, prize_name, cost, purchased_on) VALUES (?, ?, ?, ?)",
                (prize_id, prize["name"], prize["cost"], day),
            )
            self.conn.execute(
                "INSERT INTO ledger (day, kind, delta, reason) VALUES (?, 'purchase', ?, ?)",
                (day, -prize["cost"], prize["name"]),
            )
            if prize["stock"] is not None:
                self.conn.execute("UPDATE prizes SET stock = stock - 1 WHERE id = ?", (prize_id,))
        return prize["name"]

    # Stats and reports
    def daily_goal(self) -> int:
        """Points available per day from active daily tasks."""
        return self.conn.execute(
            "SELECT COALESCE(SUM(points), 0) FROM tasks WHERE active = 1 AND recurrence = 'daily'"
        ).fetchone()[0]

    def streak(self, today: date) -> int:
        days = {
            r[0] for r in self.conn.execute("SELECT DISTINCT completed_on FROM completions")
        }
        cursor = today if today.isoformat() in days else today - timedelta(days=1)
        count = 0
        while cursor.isoformat() in days:
            count += 1
            cursor -= timedelta(days=1)
        return count

    def points_by_day(self, start: date, end: date) -> list[tuple[str, int]]:
        """Points earned per day, including zero days, from start to end inclusive."""
        earned = dict(
            self.conn.execute(
                "SELECT day, SUM(delta) FROM ledger WHERE delta > 0 AND day BETWEEN ? AND ? GROUP BY day",
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        )
        series = []
        cursor = start
        while cursor <= end:
            series.append((cursor.isoformat(), earned.get(cursor.isoformat(), 0)))
            cursor += timedelta(days=1)
        return series

    def balance_by_day(self, start: date, end: date) -> list[tuple[str, int]]:
        running = self.conn.execute(
            "SELECT COALESCE(SUM(delta), 0) FROM ledger WHERE day < ?", (start.isoformat(),)
        ).fetchone()[0]
        changes = dict(
            self.conn.execute(
                "SELECT day, SUM(delta) FROM ledger WHERE day BETWEEN ? AND ? GROUP BY day",
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        )
        series = []
        cursor = start
        while cursor <= end:
            running += changes.get(cursor.isoformat(), 0)
            series.append((cursor.isoformat(), running))
            cursor += timedelta(days=1)
        return series

    def report(self, start: date, end: date) -> dict:
        s, e = start.isoformat(), end.isoformat()
        earned, completed = self.conn.execute(
            "SELECT COALESCE(SUM(delta), 0), COUNT(*) FROM ledger WHERE kind = 'task' AND day BETWEEN ? AND ?",
            (s, e),
        ).fetchone()
        spent = self.conn.execute(
            "SELECT COALESCE(-SUM(delta), 0) FROM ledger WHERE kind = 'purchase' AND day BETWEEN ? AND ?",
            (s, e),
        ).fetchone()[0]
        by_goal = self.conn.execute(
            """
            SELECT COALESCE(g.title, 'No goal') AS goal, SUM(l.delta) AS points, COUNT(*) AS tasks
            FROM ledger l LEFT JOIN goals g ON g.id = l.goal_id
            WHERE l.kind = 'task' AND l.day BETWEEN ? AND ?
            GROUP BY goal ORDER BY points DESC
            """,
            (s, e),
        ).fetchall()
        days = (end - start).days + 1
        return {
            "earned": earned,
            "spent": spent,
            "completed": completed,
            "avg_per_day": round(earned / days, 1),
            "by_goal": [dict(r) for r in by_goal],
        }

    # Settings
    def get_setting(self, key: str, default: str) -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    # First-run sample data
    def seed_if_empty(self) -> None:
        if self.conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0] or self.prizes():
            return
        fitness = self.add_goal("Get fit", "Build a steady exercise habit", horizon="month", reward=120)
        learn = self.add_goal("Learn Python", "Finish a small project", horizon="long", reward=300)
        ship = self.add_goal("Ship the CLI app", "Polish and demo it", horizon="week", reward=60)
        self.add_goal("Run a 10k", "Train up to ten kilometres", horizon="long", reward=400)
        self.add_goal("Read two books", "One fiction, one non-fiction", horizon="month", reward=100)
        self.add_goal("Meal prep Sunday", "Lunches sorted for the week", horizon="week", reward=30)
        self.move_goal(fitness, "doing", date.today())
        self.move_goal(ship, "doing", date.today())
        self.add_task("Morning walk", 10, fitness, "daily")
        self.add_task("Gym session", 30, fitness, "weekly")
        self.add_task("Study 30 minutes", 20, learn, "daily")
        self.add_task("Build a CLI app", 100, ship)
        self.add_prize("Coffee break", 50, description="A proper cafe coffee. Sit down, no laptop.", icon="coffee")
        self.add_prize("Game hour", 80, description="One guilt-free hour of your favourite game.", icon="game")
        self.add_prize("Pizza night", 120, 4, "Order the good pizza. Extra cheese is allowed.", "pizza")
        self.add_prize("Movie night", 150, 5, "Pick any film, make snacks, phone on silent.", "movie")
        movie_book = self.add_prize("New book", 300, 3, "One new book from the shelf you keep eyeing.", "book")
        self.add_prize("Big treat", 600, 1, "Something you have wanted for a while.", "trophy")
        self.add_prize_comment(movie_book, "Saving this one for the long weekend.")
