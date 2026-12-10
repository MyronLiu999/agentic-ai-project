"""Drive the real app in a visible Chrome window, for the scenario video (scripts/record_video.py).

It starts Chrome with its own temporary profile on the right half of the screen and controls it over
Chrome's DevTools protocol: it opens the app and clicks its links (Run traces, the run, Requests, the
request, Threads, Queue, Approvals) the way a person would, with each click highlighted first. Only the
standard library is used: a minimal websocket client is enough for the protocol.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def find_chrome() -> str | None:
    for path in CHROMES:
        if Path(path).exists():
            return path
    return shutil.which("google-chrome") or shutil.which("chromium")


class WebSocket:
    """Just enough of RFC 6455 for DevTools: masked text frames out, text frames in, ping answered."""

    def __init__(self, url: str):
        u = urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1)
            if not chunk:
                raise ConnectionError("DevTools closed the connection")
            head += chunk
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise ConnectionError(head.split(b"\r\n", 1)[0].decode(errors="replace"))

    def _exact(self, n: int) -> bytes:
        data = b""
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise ConnectionError("DevTools closed the connection")
            data += chunk
        return data

    def _frame(self, opcode: int, payload: bytes) -> None:
        mask = os.urandom(4)
        n = len(payload)
        head = bytes([0x80 | opcode])
        head += bytes([0x80 | n]) if n < 126 else (bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                                    else bytes([0x80 | 127]) + struct.pack(">Q", n))
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def send(self, text: str) -> None:
        self._frame(0x1, text.encode())

    def recv(self) -> str:
        message = b""
        while True:
            b1, b2 = self._exact(2)
            opcode, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._exact(8))[0]
            mask = self._exact(4) if b2 & 0x80 else None
            payload = self._exact(n)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self._frame(0xA, payload)
                continue
            if opcode == 0x8:
                raise ConnectionError("DevTools closed the connection")
            message += payload
            if b1 & 0x80:
                return message.decode(errors="replace")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


# The page-side helper: highlight an element, scroll it into view, then click it (or just scroll to it).
HELPER = r"""
window.__video = window.__video || {
  find(kind, value) {
    if (kind === 'nav') return [...document.querySelectorAll('nav a')].find(a => a.textContent.trim() === value);
    if (kind === 'href') return document.querySelector(`a[href="${value}"]`);
    if (kind === 'heading') return [...document.querySelectorAll('h1,h2,h3')].find(h => h.textContent.trim().startsWith(value));
    return null;
  },
  act(kind, value, click) {
    const el = this.find(kind, value);
    if (!el) return false;
    if (click) el.scrollIntoView({behavior: 'smooth', block: 'center'});
    else window.scrollTo({top: el.getBoundingClientRect().top + scrollY - 110, behavior: 'smooth'});
    if (click) {
      const old = el.style.outline, bg = el.style.background;
      el.style.outline = '3px solid #e8590c'; el.style.background = '#fff3bf'; el.style.borderRadius = '4px';
      setTimeout(() => { el.style.outline = old; el.style.background = bg; el.click(); }, 900);
    }
    return true;
  }
};
"""


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class AppDriver:
    """One Chrome window, opened once, that the recording drives page by page."""

    def __init__(self, chrome: str, profile: Path, port: int | None = None, position=(720, 0), size=(720, 875)):
        self.chrome, self.profile, self.port = chrome, profile, port or _free_port()
        self.position, self.size = position, size
        self.proc: subprocess.Popen | None = None
        self.ws: WebSocket | None = None
        self._id = 0

    # -- Chrome and the protocol --------------------------------------------------------------------
    def start(self) -> None:
        shutil.rmtree(self.profile, ignore_errors=True)
        self.profile.mkdir(parents=True, exist_ok=True)
        args = [self.chrome, f"--remote-debugging-port={self.port}", f"--user-data-dir={self.profile}",
                "--no-first-run", "--no-default-browser-check", "--disable-session-crashed-bubble",
                "--disable-features=Translate", f"--window-position={self.position[0]},{self.position[1]}",
                f"--window-size={self.size[0]},{self.size[1]}", "--new-window", "about:blank"]
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL)
        target = None
        for _ in range(80):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=1) as r:
                    target = next((t for t in json.load(r) if t.get("type") == "page"), None)
                if target:
                    break
            except OSError:
                pass
            time.sleep(0.25)
        if not target:
            self.stop()
            raise RuntimeError("Chrome did not open its remote-control port")
        self.ws = WebSocket(target["webSocketDebuggerUrl"])
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument", {"source": HELPER})

    def stop(self) -> None:
        if self.ws:
            self.ws.close()
            self.ws = None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def call(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": method, "params": params or {}}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == self._id:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error'].get('message')}")
                return message.get("result", {})

    def js(self, expression: str):
        result = self.call("Runtime.evaluate", {"expression": HELPER + expression, "returnByValue": True,
                                                "awaitPromise": True})
        return result.get("result", {}).get("value")

    # -- what the recording does ----------------------------------------------------------------------
    def _wait_for(self, old_href: str, timeout: float = 15) -> None:
        end = time.time() + timeout
        while time.time() < end:
            try:
                state = self.js("[location.href, document.readyState]")
                if state and state[0] != old_href and state[1] == "complete":
                    time.sleep(0.3)
                    return
            except (RuntimeError, ConnectionError):
                pass
            time.sleep(0.2)

    def goto(self, url: str) -> None:
        old = self.js("location.href") or ""
        self.call("Page.navigate", {"url": url})
        self._wait_for(old)

    def click(self, kind: str, value: str, fallback_url: str | None = None) -> bool:
        """Highlight and click a link (kind: 'nav' by its text, or 'href'), then wait for the next page.
        If the link is not on the page, go to `fallback_url` instead."""
        old = self.js("location.href") or ""
        if self.js(f"window.__video.act({json.dumps(kind)}, {json.dumps(value)}, true)"):
            self._wait_for(old)
            return True
        if fallback_url:
            self.goto(fallback_url)
        return False

    def scroll_to(self, heading: str) -> bool:
        return bool(self.js(f"window.__video.act('heading', {json.dumps(heading)}, false)"))

    def message(self, html: str) -> None:
        self.goto("data:text/html;charset=utf-8," + urllib.request.quote(
            "<body style='font:20px -apple-system,Segoe UI,sans-serif;padding:40px;color:#444'>" + html + "</body>"))


def screen_right_half() -> tuple[tuple[int, int], tuple[int, int]]:
    """The right half of the main screen (macOS: from Finder; elsewhere a common default)."""
    width, height = 1440, 900
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["osascript", "-e", 'tell application "Finder" to get bounds of window of desktop'],
                                 capture_output=True, text=True, timeout=10).stdout
            _, _, width, height = (int(v) for v in out.strip().split(", "))
        except Exception:
            pass
    return (width // 2, 0), (width - width // 2, height - 25)
