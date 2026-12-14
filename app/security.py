"""The demo login for the CRM: a signed cookie."""

import hashlib
import hmac
import time

from fastapi import HTTPException, Request

from .config import settings

COOKIE = "boats_session"
DAYS = 30


def _sign(text: str) -> str:
    return hmac.new((settings().secret_key or "local-only-key").encode(), text.encode(), hashlib.sha256).hexdigest()


def password_ok(email: str, password: str) -> bool:
    s = settings()
    if not s.demo_password:
        return False
    return hmac.compare_digest(email.strip().lower().encode(), s.demo_email.encode()) and hmac.compare_digest(password.encode(), s.demo_password.encode())


def new_cookie() -> str:
    until = int(time.time()) + DAYS * 86400
    return f"{until}.{_sign(f'login|{until}|{settings().demo_password}')}"


def logged_in(request: Request) -> bool:
    until, _, sig = (request.cookies.get(COOKIE) or "").partition(".")
    return until.isdigit() and int(until) > time.time() and hmac.compare_digest(sig, _sign(f"login|{until}|{settings().demo_password}"))


def need_login(request: Request) -> None:
    if not logged_in(request):
        raise HTTPException(status_code=401, detail="Please sign in.")
