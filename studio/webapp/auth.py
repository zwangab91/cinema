"""Who may do what on the studio site: passwords, signed session cookies and the read token.

The scheme is zwangab91/storyvid's (paperwing/webapp/hosted.py), with this site's own names:

    STUDIO_PASSWORD       signs in for edits. Unset: the site is read-only.
    STUDIO_VIEW_PASSWORD  optional; a sign-in that views only. Once either password is set, every read needs a
                          sign-in too (middleware.ts asks for one on every page); with neither set everything is open,
                          read-only unless the site runs on this machine (python -m studio.webapp --edit). On
                          Vercel a site with no password at all opens to nobody.
    STUDIO_SESSION_SECRET optional extra key for the session cookie (the cookie is also keyed on the passwords, so
                          changing a password signs everyone out).
    STUDIO_READ_TOKEN     optional; a token for machines (a Claude Code session) that read without signing in: sent as
                          "Authorization: Bearer <token>" on a GET, it gives the view role. Never edits.

A session cookie is "<role>.<expiry>.<hmac>", the HMAC-SHA256 of "<role>.<expiry>" under
sha256("cinema-studio-session\\0<secret>\\0<edit>\\0<view>"), hex; middleware.ts checks the same (tests/test_site.py
runs it against tokens made here). Passwords are compared in constant time and failed sign-ins are rate limited per
client and per instance.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time
from collections import deque
from http.cookies import SimpleCookie

COOKIE = "cinema_studio"
SESSION_SECONDS = 14 * 24 * 3600
FAIL_WINDOW = 15 * 60
FAILS_PER_CLIENT = 5
FAILS_PER_INSTANCE = 30
FAIL_DELAY = 0.75  # seconds added to every failed sign-in


class Settings:
    def __init__(self, env=None, local_edit: bool = False):
        env = os.environ if env is None else env

        def get(name, default=""):
            return (env.get(name) or default).strip()
        self.edit_password = env.get("STUDIO_PASSWORD") or ""
        self.view_password = env.get("STUDIO_VIEW_PASSWORD") or ""
        self.session_secret = env.get("STUDIO_SESSION_SECRET") or ""
        self.read_token = env.get("STUDIO_READ_TOKEN") or ""
        self.folders = [p.strip() for p in get("STUDIO_FOLDERS").split(",") if p.strip()]
        self.on_vercel = bool(env.get("VERCEL"))
        # with no password at all: edits only on this machine, and only when asked for (python -m studio.webapp --edit)
        self.local_edit = local_edit and not self.on_vercel

    @property
    def open(self) -> bool:
        return not self.edit_password and not self.view_password


def _digest(s: str) -> bytes:
    return hashlib.sha256(s.encode("utf-8")).digest()


class Auth:
    """Passwords, signed session cookies and the failed-sign-in limiter."""

    def __init__(self, s: Settings):
        self.s = s
        self.edit = s.edit_password
        self.view = s.view_password
        self.read_token = s.read_token
        self.key = hashlib.sha256("\0".join(["cinema-studio-session", s.session_secret, self.edit, self.view])
                                  .encode("utf-8")).digest()
        self.fails: dict[str, deque] = {}
        self.all_fails: deque = deque()
        self.lock = threading.Lock()

    def check(self, password: str) -> str | None:
        """The role a password gives, compared in constant time (both comparisons always run)."""
        given = _digest(password)
        is_edit = bool(self.edit) and hmac.compare_digest(given, _digest(self.edit))
        is_view = bool(self.view) and hmac.compare_digest(given, _digest(self.view))
        return "edit" if is_edit else "view" if is_view else None

    def bearer(self, header: str | None) -> bool | None:
        """An "Authorization: Bearer" header: True if it carries STUDIO_READ_TOKEN, False if it carries anything else,
        None if there is none."""
        if not header:
            return None
        kind, _, value = header.strip().partition(" ")
        if kind.lower() != "bearer" or not value.strip():
            return False
        return bool(self.read_token) and hmac.compare_digest(_digest(value.strip()), _digest(self.read_token))

    def _sign(self, payload: str) -> str:
        return hmac.new(self.key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def token(self, role: str, now: float | None = None) -> str:
        payload = f"{role}.{int((now or time.time()) + SESSION_SECONDS)}"
        return f"{payload}.{self._sign(payload)}"

    def role(self, cookie_header: str | None) -> str | None:
        """The role a session cookie carries, if it is valid and current."""
        if not cookie_header:
            return None
        try:
            c = SimpleCookie()
            c.load(cookie_header)
        except Exception:
            return None
        morsel = c.get(COOKIE)
        if not morsel:
            return None
        parts = morsel.value.split(".")
        if len(parts) != 3 or parts[0] not in ("edit", "view") or not parts[1].isdigit():
            return None
        if not hmac.compare_digest(parts[2], self._sign(f"{parts[0]}.{parts[1]}")):
            return None
        if int(parts[1]) < time.time():
            return None
        if parts[0] == "edit" and not self.edit:
            return None
        return parts[0]

    def role_of(self, cookie_header: str | None, authorization: str | None, method: str) -> str | None:
        """Everything a request may do: "edit", "view", "read" (the token, GET only), or None (nothing)."""
        role = self.role(cookie_header)
        if role:
            return role
        if method in ("GET", "HEAD") and self.bearer(authorization):
            return "read"
        if self.s.open and not self.s.on_vercel:  # on Vercel a site with no password shows nothing (middleware.ts)
            return "edit" if self.s.local_edit else "view"
        return None

    @staticmethod
    def can_read(role: str | None) -> bool:
        return role in ("edit", "view", "read")

    @staticmethod
    def can_edit(role: str | None) -> bool:
        return role == "edit"

    def read_only_reason(self, role: str | None) -> str | None:
        if role == "edit":
            return None
        if self.s.open and self.s.on_vercel:
            return "This site has no password yet: set STUDIO_PASSWORD in the Vercel project (docs/SITE.md)."
        if self.s.open:
            return ("Read-only: no studio password is set here (STUDIO_PASSWORD). On this machine, "
                    "python -m studio.webapp --edit allows changes.")
        return "Read-only: signed in to view. Sign in with the studio password to change anything."

    # ---- failed sign-ins
    def wait_for(self, client: str) -> int:
        """Seconds this client must wait before another try (0: go ahead)."""
        now = time.time()
        with self.lock:
            for q in [self.all_fails, *self.fails.values()]:
                while q and q[0] < now - FAIL_WINDOW:
                    q.popleft()
            for k in [k for k, q in self.fails.items() if not q]:
                del self.fails[k]
            mine = self.fails.get(client) or deque()
            if len(mine) >= FAILS_PER_CLIENT:
                return int(mine[0] + FAIL_WINDOW - now) + 1
            if len(self.all_fails) >= FAILS_PER_INSTANCE:
                return int(self.all_fails[0] + FAIL_WINDOW - now) + 1
            return 0

    def failed(self, client: str):
        now = time.time()
        with self.lock:
            self.fails.setdefault(client, deque()).append(now)
            self.all_fails.append(now)

    def succeeded(self, client: str):
        with self.lock:
            self.fails.pop(client, None)
