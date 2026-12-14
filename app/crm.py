"""Small pieces the whole CRM uses: messages, history, the bell, the pipeline, the price on a request."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import boats
from .models import STAGE_NAME, Event, Message, Notice, Req, Setting, utcnow

ORDER = ("new", "waiting", "confirmed", "deposit_paid", "done")


def stored(db: Session, key: str) -> str:
    row = db.get(Setting, key)
    return row.value if row else ""


def store(db: Session, key: str, value: str) -> None:
    row = db.get(Setting, key)
    if row:
        row.value = value
    else:
        db.add(Setting(key=key, value=value))
    db.flush()


def say(db: Session, thread: str, role: str, text: str, kind: str = "text", data: dict | None = None, why: str = "") -> Message:
    m = Message(thread=thread, role=role, kind=kind, text=text, data=json.dumps(data, ensure_ascii=False) if data else "", why=why)
    db.add(m)
    db.flush()
    return m


def event(db: Session, req: Req, kind: str, text: str) -> None:
    db.add(Event(req_id=req.id, kind=kind, text=text))
    req.updated_at = utcnow()


def notify(db: Session, req: Req | None, kind: str, title: str, text: str = "") -> None:
    db.add(Notice(req_id=req.id if req else 0, kind=kind, title=title[:120], text=text[:300], sample=bool(req and req.sample)))


def move(db: Session, req: Req, stage: str, why: str = "") -> bool:
    if req.stage == stage or stage not in STAGE_NAME:
        return False
    req.stage = stage
    event(db, req, "stage", f"Moved to {STAGE_NAME[stage]}" + (f": {why}" if why else ""))
    return True


def by_thread(db: Session, thread: str) -> Req | None:
    return db.scalar(select(Req).where(Req.thread == thread))


def ref(req: Req) -> str:
    """The booking reference the customer and Sam both see."""
    return f"ADB-{1000 + req.id}"


def who(req: Req) -> str:
    return req.name or "A customer"


def price(db: Session, req: Req) -> None:
    """Put the estimated price and the 50% deposit on a request, from the boat's own prices."""
    b = boats.find(db, req.boat, only_on=False) if req.boat else None
    if b is None:
        req.price, req.deposit, req.price_note = 0, 0, ""
        return
    q = boats.quote(b, req.people, req.hours, req.area)
    if q["ok"]:
        req.price, req.deposit, req.price_note = q["total"], q["deposit"], (q["words"] + (". " + q["note"] if q["note"] else ""))[:200]
    else:
        req.price, req.deposit, req.price_note = 0, 0, q["say"][:200]


def missing(req: Req) -> list[str]:
    """Sam's questions that are still open, in his order."""
    ask = [("people", "how many people"), ("day", "the date"), ("start", "the start time"), ("hours", "how many hours"), ("trip", "the trip type (party, family, fishing or sunset)"),
           ("food", "food or no food"), ("name", "their name"), ("phone", "their phone number")]
    return [words for field, words in ask if not getattr(req, field)]
