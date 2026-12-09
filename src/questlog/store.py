from __future__ import annotations

import sqlite3
from datetime import date, timedelta


class QuestError(Exception):
    """A user-facing rule violation (already done, not enough points, ...)."""


# Streak milestones (days) and the bonus points they pay out.
STREAK_BONUSES = {3: 15, 7: 40, 14: 100, 30: 250, 60: 500, 100: 1000}
ALL_CLEAR_BONUS = 10
CATEGORIES = ["Treat", "Food", "Fun", "Rest", "Gear", "Big"]
LEVEL_TITLES = [
    "Rookie", "Apprentice", "Adventurer", "Challenger", "Veteran",
    "Champion", "Master", "Grandmaster", "Legend", "Mythic",
]


def level_for(xp: int) -> dict:
    """Level L starts at 50*L*(L-1) lifetime points: 0, 100, 300, 600, 1000, ..."""
    level = 1
    while 50 * (level + 1) * level <= xp:
        level += 1
    floor, ceiling = 50 * level * (level - 1), 50 * (level + 1) * level
    return {
        "level": level,
        "title": LEVEL_TITLES[min(level - 1, len(LEVEL_TITLES) - 1)],
        "xp": xp,
        "floor": floor,
        "next": ceiling,
        "into": xp - floor,
        "span": ceiling - floor,
    }


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # Goals
    def add_goal(self, title: str, description: str = "", target_date: str | None = None) -> int:
        if not title.strip():
            raise QuestError("Goal title is required.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO goals (title, description, target_date) VALUES (?, ?, ?)",
                (title.strip(), description.strip(), target_date or None),
            )
        return cur.lastrowid

    def goals(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM goals ORDER BY status, id").fetchall()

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
        return [dict(r) for r in rows]

    def complete(self, task_id: int, today: date) -> dict:
        """Complete a task for the current period; returns points, bonuses and level-up info."""
        task = next((t for t in self.tasks(today) if t["id"] == task_id), None)
        if task is None:
            raise QuestError("Task not found.")
        if task["done"]:
            raise QuestError("Task is already completed for this period.")
        day = today.isoformat()
        before = level_for(self.lifetime_points())["level"]
        with self.conn:
            self.conn.execute(
                "INSERT INTO completions (task_id, completed_on) VALUES (?, ?)", (task_id, day)
            )
            self.conn.execute(
                "INSERT INTO ledger (day, kind, delta, reason, goal_id) VALUES (?, 'task', ?, ?, ?)",
                (day, task["points"], task["title"], task["goal_id"]),
            )
            bonuses = self._award_bonuses(today)
        after = level_for(self.lifetime_points())
        return {
            "points": task["points"],
            "bonuses": bonuses,
            "total": task["points"] + sum(b["points"] for b in bonuses),
            "level_up": after["level"] if after["level"] > before else None,
            "title": after["title"],
        }

    def complete_task(self, task_id: int, today: date) -> int:
        """Like complete() but returns only the task's own points."""
        return self.complete(task_id, today)["points"]

    def _bonus(self, day: str, key: str, points: int, reason: str) -> dict | None:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO ledger (day, kind, delta, reason, bonus_key) VALUES (?, 'bonus', ?, ?, ?)",
            (day, points, reason, key),
        )
        return {"points": points, "reason": reason} if cur.rowcount else None

    def _award_bonuses(self, today: date) -> list[dict]:
        day = today.isoformat()
        found = []
        daily = [t for t in self.tasks(today) if t["recurrence"] == "daily"]
        if len(daily) >= 2 and all(t["done"] for t in daily):
            found.append(self._bonus(day, f"allclear:{day}", ALL_CLEAR_BONUS, "All daily tasks cleared"))
        streak = self.streak(today)
        if streak in STREAK_BONUSES:
            found.append(self._bonus(day, f"streak:{streak}:{day}", STREAK_BONUSES[streak], f"{streak}-day streak"))
        return [b for b in found if b]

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

    def lifetime_points(self) -> int:
        return self.conn.execute("SELECT COALESCE(SUM(delta), 0) FROM ledger WHERE delta > 0").fetchone()[0]

    def level(self) -> dict:
        return level_for(self.lifetime_points())

    def add_prize(
        self,
        name: str,
        cost: int,
        stock: int | None = None,
        icon: str = "🎁",
        category: str = "Treat",
        description: str = "",
    ) -> int:
        if not name.strip():
            raise QuestError("Prize name is required.")
        if cost <= 0:
            raise QuestError("Cost must be greater than zero.")
        if stock is not None and stock < 0:
            raise QuestError("Stock cannot be negative.")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO prizes (name, cost, stock, icon, category, description) VALUES (?, ?, ?, ?, ?, ?)",
                (name.strip(), cost, stock, icon.strip() or "🎁", category.strip() or "Treat", description.strip()),
            )
        return cur.lastrowid

    def update_prize(self, prize_id: int, **fields) -> None:
        allowed = {"name", "cost", "stock", "icon", "category", "description"}
        unknown = set(fields) - allowed
        if unknown:
            raise QuestError(f"Cannot edit {', '.join(sorted(unknown))}.")
        if "name" in fields and not str(fields["name"]).strip():
            raise QuestError("Prize name is required.")
        if "cost" in fields and fields["cost"] <= 0:
            raise QuestError("Cost must be greater than zero.")
        if fields.get("stock") is not None and fields["stock"] < 0:
            raise QuestError("Stock cannot be negative.")
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.conn:
            cur = self.conn.execute(
                f"UPDATE prizes SET {cols} WHERE id = ? AND active = 1", [*fields.values(), prize_id]
            )
        if not cur.rowcount:
            raise QuestError("Prize not found.")

    def delete_prize(self, prize_id: int) -> None:
        with self.conn:
            self.conn.execute("UPDATE prizes SET active = 0, saving = 0 WHERE id = ?", (prize_id,))

    def set_saving(self, prize_id: int | None) -> None:
        """Pick the one prize you are saving up for (None clears it)."""
        with self.conn:
            self.conn.execute("UPDATE prizes SET saving = 0")
            if prize_id is not None:
                cur = self.conn.execute("UPDATE prizes SET saving = 1 WHERE id = ? AND active = 1", (prize_id,))
                if not cur.rowcount:
                    raise QuestError("Prize not found.")

    def saving_for(self) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM prizes WHERE saving = 1 AND active = 1").fetchone()

    def prizes(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM prizes WHERE active = 1 ORDER BY cost, id").fetchall()

    def purchases(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT p.*, COALESCE(z.icon, '🎁') AS icon
            FROM purchases p LEFT JOIN prizes z ON z.id = p.prize_id
            ORDER BY (p.used_on IS NOT NULL), p.id DESC
            """
        ).fetchall()

    def buy_prize(self, prize_id: int, today: date) -> str:
        prize = self.conn.execute("SELECT * FROM prizes WHERE id = ? AND active = 1", (prize_id,)).fetchone()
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

    def use_purchase(self, purchase_id: int, today: date) -> str:
        """Mark a bought reward as enjoyed."""
        row = self.conn.execute("SELECT * FROM purchases WHERE id = ?", (purchase_id,)).fetchone()
        if row is None:
            raise QuestError("Purchase not found.")
        if row["used_on"]:
            raise QuestError("Already used.")
        with self.conn:
            self.conn.execute("UPDATE purchases SET used_on = ? WHERE id = ?", (today.isoformat(), purchase_id))
        return row["prize_name"]

    def achievements(self, today: date) -> list[dict]:
        done = self.conn.execute("SELECT COUNT(*) FROM completions").fetchone()[0]
        bought = self.conn.execute("SELECT COUNT(*) FROM purchases").fetchone()[0]
        life = self.lifetime_points()
        best = self._best_streak()
        defs = [
            ("First step", "Complete a task", done >= 1),
            ("Getting going", "Complete 10 tasks", done >= 10),
            ("Machine", "Complete 100 tasks", done >= 100),
            ("On a roll", "Reach a 3-day streak", best >= 3),
            ("Week warrior", "Reach a 7-day streak", best >= 7),
            ("Unstoppable", "Reach a 30-day streak", best >= 30),
            ("Treat yourself", "Buy a prize", bought >= 1),
            ("Four digits", "Earn 1,000 points", life >= 1000),
        ]
        return [{"name": n, "desc": d, "unlocked": u} for n, d, u in defs]

    def _best_streak(self) -> int:
        days = sorted(r[0] for r in self.conn.execute("SELECT DISTINCT completed_on FROM completions"))
        best = run = 0
        prev = None
        for d in days:
            cur = date.fromisoformat(d)
            run = run + 1 if prev and (cur - prev).days == 1 else 1
            best = max(best, run)
            prev = cur
        return best

    def summary(self, today: date) -> dict:
        tasks = self.tasks(today)
        saving = self.saving_for()
        return {
            "balance": self.balance(),
            "streak": self.streak(today),
            "level": self.level(),
            "done": sum(t["done"] for t in tasks),
            "total": len(tasks),
            "saving": dict(saving) if saving else None,
        }

    # Stats and reports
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

    # First-run sample data
    def seed_if_empty(self) -> None:
        if self.conn.execute("SELECT COUNT(*) FROM goals").fetchone()[0] or self.prizes():
            return
        fitness = self.add_goal("Get fit", "Build a steady exercise habit")
        learn = self.add_goal("Learn Python", "Finish a small project")
        self.add_task("Morning walk", 10, fitness, "daily")
        self.add_task("Gym session", 30, fitness, "weekly")
        self.add_task("Study 30 minutes", 20, learn, "daily")
        self.add_task("Build a CLI app", 100, learn)
        self.add_prize("Coffee break", 50, icon="☕", category="Food", description="A proper café coffee, no guilt.")
        self.add_prize("Gaming hour", 80, icon="🎮", category="Fun", description="One guilt-free hour of games.")
        self.add_prize("Movie night", 150, 5, icon="🎬", category="Fun", description="Pick anything, snacks included.")
        self.add_prize("Lazy morning", 200, 4, icon="🛌", category="Rest", description="Sleep in, no alarm.")
        self.add_prize("New book", 300, 3, icon="📚", category="Gear", description="Any book you like.")
        self.add_prize("Dinner out", 500, 2, icon="🍝", category="Big", description="Your favourite restaurant.")
