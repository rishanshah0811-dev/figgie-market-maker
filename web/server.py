"""
How this file works
-------------------
The web server. Run it with `make web`, then open http://localhost:8000.

- GET /        serves the page (web/static/index.html plus its CSS and JS).
- WS  /ws      one live round per connection. Query options:
               ?seed=123  replay a particular deal
               ?ticks=240&speed=0.5  round length and seconds per tick
               ?bots=my,counting,noise  who you play against

Two coroutines share one Session behind a lock:
  - the clock: every tick, bots act, the clock moves, and we push the new state
  - the listener: each browser message is applied at once and the state pushed
When time runs out we push the reveal. {"action": "new_round"} starts again.
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from figgie.agents import REGISTRY
from web.session import Session

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="Figgie vs MyAgent")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


def _options(ws: WebSocket) -> dict[str, Any]:
    q = ws.query_params
    bots = tuple(q.get("bots", "my,counting,noise").split(","))
    if len(bots) != 3 or any(b.split(":")[0] not in REGISTRY for b in bots):
        bots = ("my", "counting", "noise")
    return {
        "bots": bots,
        "ticks": max(10, min(int(q.get("ticks", 240)), 2400)),
        "tick_seconds": max(0.02, min(float(q.get("speed", 0.5)), 5.0)),
    }


@app.websocket("/ws")
async def play(ws: WebSocket) -> None:
    await ws.accept()
    opts = _options(ws)
    seed_param = ws.query_params.get("seed")
    lock = asyncio.Lock()
    session = Session(int(seed_param) if seed_param else secrets.randbits(31), **opts)

    async def clock() -> None:
        nonlocal session
        await ws.send_json(session.view())
        while not session.over:
            await asyncio.sleep(session.tick_seconds)
            async with lock:
                session.bots_act()
                session.advance()
                await ws.send_json(session.view())
        await ws.send_json(session.reveal())

    ticker = asyncio.create_task(clock())
    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("action") == "new_round":
                ticker.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await ticker
                session = Session(secrets.randbits(31), **opts)
                ticker = asyncio.create_task(clock())
                continue
            async with lock:
                if session.over:
                    continue
                session.human(msg)
                await ws.send_json(session.view())
    except WebSocketDisconnect:
        pass
    finally:
        ticker.cancel()
