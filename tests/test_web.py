from fastapi.testclient import TestClient

from figgie.engine import PostBid, Suit
from web.server import app
from web.session import Session, parse_action


def test_session_human_actions_go_through_engine() -> None:
    s = Session(seed=3, ticks=20, tick_seconds=0.01)
    assert s.human({"action": "bid", "suit": 1, "price": 4})
    assert s.view()["book"][1]["bid"] == {"price": 4, "player": 0}
    assert not s.human({"action": "bid", "suit": 1, "price": 10_000})  # more than my cash
    assert s.view()["error"] == "not enough cash"
    assert not s.human({"action": "nonsense"})
    assert s.last_error.startswith("bad message")


def test_view_hides_hidden_information() -> None:
    v = Session(seed=1).view()
    for key in ("layout", "goal", "hands", "dealt", "counts"):
        assert key not in v
    assert len(v["hand"]) == 4 and sum(v["hand"]) == 10


def test_full_round_and_reveal() -> None:
    s = Session(seed=7, ticks=60, tick_seconds=0.0)
    while not s.over:
        s.bots_act()
        s.advance()
    r = s.reveal()
    assert r["type"] == "reveal"
    assert abs(sum(r["profit"])) < 1e-9
    assert sum(r["counts"]) == 40 and r["counts"][r["goal"]] in (8, 10)
    (agent,) = r["agents"]
    assert agent["name"] == "MyAgent"
    assert agent["history"][-1][0] == 60
    assert all(abs(sum(p) - 1) < 1e-9 for _, p in agent["history"])


def test_parse_action() -> None:
    assert parse_action({"action": "bid", "suit": 2, "price": "7"}) == PostBid(Suit.HEARTS, 7)


def test_websocket_round_trip() -> None:
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    with client.websocket_connect("/ws?seed=5&ticks=10&speed=0.02") as ws:
        first = ws.receive_json()
        assert first["type"] == "state" and first["names"][0] == "You"
        ws.send_json({"action": "bid", "suit": 0, "price": 2})
        reveal = None
        for _ in range(200):
            msg = ws.receive_json()
            if msg["type"] == "reveal":
                reveal = msg
                break
        assert reveal is not None
        assert reveal["seed"] == 5
