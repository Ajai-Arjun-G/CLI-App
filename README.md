# QuestLog

Do tasks, earn points, level up, spend points in the shop. Terminal app and web app share one database and one look (the Halfsize palette, bento home, kanban boards, shop cards, three themes).

```
pip install -e .
questlog            # full-screen terminal app
questlog web        # same thing in the browser at http://127.0.0.1:8765
questlog status | tasks | complete ID | shop | buy ID | report
```

- **Levels**: lifetime points are XP (level 2 at 100, 3 at 300, 4 at 600, ...), shown in the HUD and on the home hero.
- **Bonuses**: +10 for clearing all daily tasks in a day, plus streak bonuses at 3, 7, 14, 30, 60 and 100 days. Goals still pay their own reward when finished.
- **Shop**: star a prize (`s`) to save up for it (it replaces "Next reward"), enjoy bought rewards (`u`), comment on prizes.
- **Achievements** are on the Reports page.
- Data lives in `~/.questlog/questlog.db` (override with `QUESTLOG_DB`). The web server binds to localhost only by default.
