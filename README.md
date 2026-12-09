# QuestLog

Do tasks, earn points, level up, spend points in the shop.

```
pip install -e .
questlog            # full-screen terminal app
questlog web        # same thing in the browser at http://127.0.0.1:8765
questlog status | tasks | complete ID | shop | buy ID | report
```

- **Points and levels**: every completed task pays points; lifetime points are XP (level 2 at 100, 3 at 300, 4 at 600, ...).
- **Bonuses**: +10 for clearing all daily tasks in a day, plus streak bonuses at 3, 7, 14, 30, 60 and 100 days.
- **Shop**: prizes have an icon, category, description and optional stock. Star one to track it on the dashboard, edit or remove prizes, and mark bought rewards as enjoyed.
- Data lives in `~/.questlog/questlog.db` (override with `QUESTLOG_DB`). The web app binds to localhost only by default and uses the same database.
