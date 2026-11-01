"""
How this file works
-------------------
Regenerates the README screenshots from a real round of the web demo.

1. Starts the web server on a spare port.
2. Starts headless Google Chrome with a throwaway profile (your normal
   Chrome profile is never touched) and drives it over the Chrome DevTools
   Protocol: a WebSocket that lets a script click, run JavaScript and take
   screenshots.
3. Opens the demo on a fixed deal (?seed=), plays a full 1-minute round with
   one real trade by "You", and saves docs/img/table.jpg (mid-round) and
   docs/img/reveal.jpg (after the bell).

Run:  uv run python scripts/screenshots.py
"""

from __future__ import annotations

import base64
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

from websockets.sync.client import connect

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SERVER_PORT = 8765
DEBUG_PORT = 9333
SEED = 2026
OUT = Path("docs/img")


class Tab:
    def __init__(self, ws_url: str) -> None:
        self._conn = connect(ws_url, max_size=50_000_000)
        self.ws = self._conn.__enter__()
        self.ids = itertools.count(1)

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        msg_id = next(self.ids)
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
        while True:
            reply = json.loads(self.ws.recv())
            if reply.get("id") == msg_id:
                if "error" in reply:
                    raise RuntimeError(reply["error"])
                return dict(reply.get("result", {}))

    def js(self, expression: str) -> Any:
        r = self.call(
            "Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True
        )
        return r.get("result", {}).get("value")

    def shot(self, path: Path) -> None:
        data = self.call("Page.captureScreenshot", format="jpeg", quality=85)["data"]
        path.write_bytes(base64.b64decode(data))
        print(f"saved {path}")


def wait_for(url: str, timeout: float = 20) -> Any:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url) as r:
                return json.loads(r.read() or b"null")
        except (OSError, json.JSONDecodeError):
            time.sleep(0.2)
    raise TimeoutError(url)


def main() -> None:
    if not Path(CHROME).exists():
        sys.exit("Google Chrome not found; screenshots need it")
    OUT.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="figgie-shots-")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "web.server:app", "--port", str(SERVER_PORT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    chrome = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            f"--remote-debugging-port={DEBUG_PORT}",
            f"--user-data-dir={profile}",
            "--hide-scrollbars",
            "--no-first-run",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(2)  # server start-up
        pages = wait_for(f"http://127.0.0.1:{DEBUG_PORT}/json/list")
        page = next(p for p in pages if p.get("type") == "page")
        tab = Tab(page["webSocketDebuggerUrl"])
        tab.call(
            "Emulation.setDeviceMetricsOverride",
            width=1440,
            height=900,
            deviceScaleFactor=2,
            mobile=False,
        )
        tab.call("Page.navigate", url=f"http://127.0.0.1:{SERVER_PORT}/?seed={SEED}")
        time.sleep(3)  # page + fonts
        tab.js(
            "document.getElementById('length').value = '240,0.25';"
            "document.getElementById('start').click(); 1"
        )
        time.sleep(14)
        # One real action by "You": hit the best bid in the suit we hold most of.
        tab.js(
            """(() => { const order = state.hand.map((n, i) => [n, i]).sort((a, b) => b[0] - a[0]);
                 for (const [n, i] of order) { const b = state.book[i].bid;
                   if (n > 0 && b && b.player !== 0) {
                     send({action: 'sell', suit: i}); return i; } }
                 return -1; })()"""
        )
        time.sleep(1.5)
        tab.js("document.getElementById('in2').value = '4'; 1")
        tab.shot(OUT / "table.jpg")
        tab.js(
            """new Promise(res => { const iv = setInterval(() => {
                 if (!document.getElementById('reveal').classList.contains('hidden')) {
                   clearInterval(iv); res(1); } }, 250); })"""
        )
        time.sleep(4.5)  # let the flip and chart animations finish
        height = tab.js(
            "Math.ceil(document.querySelector('#reveal .sheet')"
            ".getBoundingClientRect().height + 64)"
        )
        tab.call(
            "Emulation.setDeviceMetricsOverride",
            width=1440,
            height=max(900, int(height)),
            deviceScaleFactor=2,
            mobile=False,
        )
        time.sleep(1)
        tab.shot(OUT / "reveal.jpg")
    finally:
        chrome.terminate()
        server.terminate()
        chrome.wait(10)
        server.wait(10)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
