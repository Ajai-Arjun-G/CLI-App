"""Local web UI for QuestLog: a small JSON API plus a single-page app, stdlib only."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

from questlog.db import connect
from questlog.sprites import PRIZE_ICONS, SPRITES
from questlog.store import QuestError, Store
from questlog.themes import DEFAULT, LOOKS

ROUTE = re.compile(r"^/api/(?P<kind>[a-z]+)(?:/(?P<id>\d+))?(?:/(?P<action>[a-z]+))?$")


def _int(value, label: str, allow_empty: bool = False):
    if value in (None, "") and allow_empty:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise QuestError(f"{label} must be a whole number.") from None


def _date(value) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise QuestError("Dates must look like 2026-12-31.") from None


def build_state(store: Store, days: int = 7, today: date | None = None) -> dict:
    today = today or date.today()
    days = max(1, min(days, 365))
    start = today - timedelta(days=days - 1)
    monday = today - timedelta(days=today.weekday())
    prizes = [dict(p) for p in store.prizes()]
    ready = store.ready_counts()
    for p in prizes:
        p["ready"] = ready.get(p["id"], 0)
        p["eta"] = store.eta_days(p["cost"], today)
        p["comment_list"] = [dict(c) for c in store.prize_comments(p["id"])[:5]]
    saved = store.get_setting("theme", DEFAULT)
    nxt = store.next_prize()
    return {
        "today": today.isoformat(),
        "summary": store.summary(today),
        "daily_goal": store.daily_goal(),
        "tasks": store.todays_tasks(today),
        "goals": store.goal_progress(today),
        "notes": [dict(n) for n in store.notes()],
        "prizes": prizes,
        "next_prize": {**dict(nxt), "eta": store.eta_days(nxt["cost"], today)} if nxt else None,
        "purchases": [dict(p) for p in store.purchases()],
        "achievements": store.achievements(today),
        "week": store.points_by_day(monday, monday + timedelta(days=6)),
        "report": {
            "days": days,
            **store.report(start, today),
            "points": store.points_by_day(start, today),
            "balance": store.balance_by_day(start, today),
        },
        "theme": saved if saved in LOOKS else DEFAULT,
        "looks": {k: {f: getattr(v, f) for f in v.__dataclass_fields__} for k, v in LOOKS.items()},
        "sprites": SPRITES,
        "prize_icons": PRIZE_ICONS,
    }


def handle(store: Store, method: str, path: str, body: dict, today: date | None = None) -> dict:
    """Apply one API call and return the new state (plus a message). Raises QuestError on rule violations."""
    today = today or date.today()
    m = ROUTE.match(path.split("?")[0])
    if not m:
        raise QuestError("Unknown endpoint.")
    kind, ident, action = m["kind"], m["id"] and int(m["id"]), m["action"]
    message, extra = "", {}
    key = (method, kind, action)
    if key == ("POST", "tasks", None):
        store.add_task(
            body.get("title", ""), _int(body.get("points", 10), "Points"), _int(body.get("goal_id"), "Goal", True),
            body.get("recurrence") or "none", _date(body.get("due_date")),
        )
        message = "Task added."
    elif key == ("POST", "tasks", "complete") and ident:
        extra["reward"] = store.complete(ident, today)
    elif key == ("POST", "tasks", "start") and ident:
        store.set_doing(ident, True, today)
    elif key == ("POST", "tasks", "back") and ident:
        store.set_doing(ident, False, today)
    elif key == ("DELETE", "tasks", None) and ident:
        store.delete_task(ident)
        message = "Task deleted."
    elif key == ("POST", "goals", None):
        store.add_goal(
            body.get("title", ""), body.get("description", ""), _date(body.get("target_date")),
            body.get("horizon") or "long", _int(body.get("reward", 0) or 0, "Reward"),
        )
        message = "Goal added."
    elif key == ("POST", "goals", "move") and ident:
        bonus = store.move_goal(ident, body.get("stage", ""), today)
        message = f"+{bonus} bonus points for reaching a goal!" if bonus else ""
    elif key == ("DELETE", "goals", None) and ident:
        store.delete_goal(ident)
        message = "Goal deleted."
    elif key == ("POST", "notes", None):
        store.add_note(body.get("body", ""), _int(body.get("goal_id"), "Goal", True), _int(body.get("task_id"), "Task", True))
        message = "Note saved."
    elif key == ("POST", "prizes", None):
        store.add_prize(
            body.get("name", ""), _int(body.get("cost"), "Cost"), _int(body.get("stock"), "Stock", True),
            body.get("description", ""), body.get("icon") or "gift",
        )
        message = "Prize added."
    elif key == ("PUT", "prizes", None) and ident:
        fields = {k: body[k] for k in ("name", "description") if k in body}
        if "icon" in body:
            fields["icon"] = body["icon"] or "gift"
        if "cost" in body:
            fields["cost"] = _int(body["cost"], "Cost")
        if "stock" in body:
            fields["stock"] = _int(body["stock"], "Stock", True)
        store.update_prize(ident, **fields)
        message = "Prize updated."
    elif key == ("DELETE", "prizes", None) and ident:
        store.delete_prize(ident)
        message = "Prize removed."
    elif key == ("POST", "prizes", "buy") and ident:
        message = f"Enjoy your {store.buy_prize(ident, today)}!"
    elif key == ("POST", "prizes", "save") and ident:
        current = store.saving_for()
        store.set_saving(None if current and current["id"] == ident else ident)
    elif key == ("POST", "prizes", "use") and ident:
        message = f"Enjoy your {store.use_prize(ident, today)}!"
    elif key == ("POST", "prizes", "comments") and ident:
        store.add_prize_comment(ident, body.get("body", ""))
    elif key == ("POST", "settings", None):
        if body.get("theme") not in LOOKS:
            raise QuestError("Unknown theme.")
        store.set_setting("theme", body["theme"])
    elif method == "GET" and kind == "state":
        pass
    else:
        raise QuestError("Unknown endpoint.")
    days = _int(body.get("days", 7), "Days")
    return {"message": message, **extra, "state": build_state(store, days, today)}


class Handler(BaseHTTPRequestHandler):
    server_version = "QuestLogWeb"
    db_path: str | Path | None = None
    allowed_hosts: set[str] = set()

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    def _send(self, status: int, payload: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in self.allowed_hosts

    def _api(self, method: str) -> None:
        if not self._host_ok():
            return self._json(403, {"error": "Forbidden host."})
        body: dict = {}
        if method != "GET":
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._json(415, {"error": "JSON required."})
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "Invalid JSON."})
        elif "?" in self.path:
            query = dict(p.split("=", 1) for p in self.path.split("?", 1)[1].split("&") if "=" in p)
            body = {"days": query.get("days", 7)}
        store = Store(connect(self.db_path))
        try:
            self._json(200, handle(store, method, self.path, body))
        except QuestError as err:
            self._json(400, {"error": str(err)})
        finally:
            store.conn.close()

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._api("GET")
        if self.path in ("/", "/index.html"):
            html = resources.files("questlog.static").joinpath("index.html").read_bytes()
            return self._send(200, html, "text/html; charset=utf-8")
        self._json(404, {"error": "Not found."})

    def do_POST(self):
        self._api("POST")

    def do_PUT(self):
        self._api("PUT")

    def do_DELETE(self):
        self._api("DELETE")


def make_server(host: str = "127.0.0.1", port: int = 8765, db_path: str | Path | None = None) -> ThreadingHTTPServer:
    store = Store(connect(db_path))
    store.seed_if_empty()
    store.conn.close()
    handler = type("BoundHandler", (Handler,), {"db_path": db_path, "allowed_hosts": {host, "localhost", "127.0.0.1", "::1"}})
    return ThreadingHTTPServer((host, port), handler)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = make_server(host, port)
    print(f"QuestLog web running at http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
