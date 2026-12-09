import json
import threading
import urllib.error
import urllib.request

import pytest

from questlog.web import make_server


@pytest.fixture
def server(tmp_path):
    srv = make_server("127.0.0.1", 0, tmp_path / "q.db")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def call(base, method, path, body=None, headers=None):
    data = json.dumps(body or {}).encode() if method != "GET" else None
    h = {"Content-Type": "application/json", **(headers or {})} if data else dict(headers or {})
    req = urllib.request.Request(base + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_index_served(server):
    with urllib.request.urlopen(server + "/") as r:
        assert b"QuestLog" in r.read()


def test_complete_and_buy_flow(server):
    status, j = call(server, "GET", "/api/state")
    assert status == 200 and len(j["state"]["prizes"]) == 6 and j["state"]["theme"] == "halfsize"
    task = j["state"]["tasks"][0]["id"]
    status, j = call(server, "POST", f"/api/tasks/{task}/complete")
    assert status == 200 and j["reward"]["points"] > 0
    status, j = call(server, "POST", f"/api/tasks/{task}/complete")
    assert status == 400 and "already" in j["error"]
    cheap = j and call(server, "GET", "/api/state")[1]["state"]["prizes"][0]["id"]
    status, j = call(server, "POST", f"/api/prizes/{cheap}/buy")
    assert status == 400 and "Not enough" in j["error"]


def test_prize_crud(server):
    _, j = call(server, "POST", "/api/prizes", {"name": "Nap", "cost": "20", "stock": "", "icon": "gift"})
    prize = next(p for p in j["state"]["prizes"] if p["name"] == "Nap")
    assert prize["stock"] is None
    _, j = call(server, "PUT", f"/api/prizes/{prize['id']}", {"cost": "25"})
    assert next(p for p in j["state"]["prizes"] if p["id"] == prize["id"])["cost"] == 25
    _, j = call(server, "DELETE", f"/api/prizes/{prize['id']}")
    assert all(p["name"] != "Nap" for p in j["state"]["prizes"])
    status, j = call(server, "POST", "/api/prizes", {"name": "x", "cost": "abc"})
    assert status == 400


def test_rejects_foreign_host_and_non_json(server):
    status, _ = call(server, "GET", "/api/state", headers={"Host": "evil.example"})
    assert status == 403
    req = urllib.request.Request(server + "/api/goals", data=b"title=x", method="POST")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req)
    assert err.value.code == 415


def test_boards_comments_theme_and_levels(server):
    state = call(server, "GET", "/api/state")[1]["state"]
    task = next(t for t in state["tasks"] if t["stage"] == "todo")["id"]
    _, j = call(server, "POST", f"/api/tasks/{task}/start")
    assert next(t for t in j["state"]["tasks"] if t["id"] == task)["stage"] == "doing"
    goal = state["goals"][0]["id"]
    _, j = call(server, "POST", f"/api/goals/{goal}/move", {"stage": "done"})
    assert next(g for g in j["state"]["goals"] if g["id"] == goal)["stage"] == "done"
    prize = state["prizes"][0]["id"]
    _, j = call(server, "POST", f"/api/prizes/{prize}/comments", {"body": "yum"})
    assert j["state"]["prizes"][0]["comment_list"][0]["body"] == "yum"
    _, j = call(server, "POST", f"/api/prizes/{prize}/save")
    assert j["state"]["next_prize"]["id"] == prize and j["state"]["next_prize"]["saving"] == 1
    _, j = call(server, "POST", "/api/settings", {"theme": "night"})
    assert j["state"]["theme"] == "night"
    assert call(server, "POST", "/api/settings", {"theme": "nope"})[0] == 400
    assert j["state"]["summary"]["level"]["level"] >= 1
