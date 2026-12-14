"""What the CRM pages show: the request cards, the dashboard numbers, the chats, the follow-ups, the settings."""

import json
from collections import Counter
import csv
import io
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai, boats, crm, desk
from .models import STAGE_NAME, STAGES, Boat, Event, Message, Notice, Req, aware, iso, utcnow


def message(m: Message) -> dict:
    return {"id": m.id, "role": m.role, "kind": m.kind, "text": m.text, "data": json.loads(m.data) if m.data else None, "why": m.why, "at": iso(m.created_at)}


def card(db: Session, r: Req, full: bool = False) -> dict:
    b = boats.find(db, r.boat, only_on=False) if r.boat else None
    last = db.scalar(select(Message).where(Message.thread == r.thread, Message.kind == "text").order_by(Message.id.desc()).limit(1))
    out = {"id": r.id, "ref": crm.ref(r), "sample": r.sample, "source": r.source, "lang": r.lang, "name": r.name, "phone": r.phone, "people": r.people, "day": r.day, "day_words": desk.day_words(r.day) if r.day else "",
           "start": r.start, "hours": r.hours, "trip": r.trip, "food": r.food, "food_words": boats.food_words(r.food, r.people), "boat": r.boat, "boat_name": b["name"] if b else "",
           "boat_code": b["code"] if b else "", "boat_photo": boats.card(b)["photo"] if b else "", "boat_guests": b["guests"] if b else 0, "area": r.area, "notes": r.notes,
           "price": r.price, "deposit": r.deposit, "price_note": r.price_note, "stage": r.stage, "stage_name": STAGE_NAME[r.stage], "ready": r.ready, "missing": crm.missing(r),
           "followups": r.followups, "reminders": r.reminders, "at": iso(r.created_at), "updated": iso(r.updated_at), "thread": r.thread,
           "last": {"role": last.role, "text": last.text[:140], "at": iso(last.created_at)} if last else None}
    if full:
        out["events"] = [{"kind": e.kind, "text": e.text, "at": iso(e.created_at)} for e in db.scalars(select(Event).where(Event.req_id == r.id).order_by(Event.id.desc()).limit(40))]
        out["messages"] = [message(m) for m in db.scalars(select(Message).where(Message.thread == r.thread).order_by(Message.id))]
    return out


def requests(db: Session) -> dict:
    rows = list(db.scalars(select(Req).order_by(Req.updated_at.desc()).limit(300)))
    return {"stages": [{"key": k, "name": n} for k, n in STAGES], "requests": [card(db, r) for r in rows if r.ready or r.name or r.people or r.sample or r.last_customer_at]}


def dashboard(db: Session) -> dict:
    rows = list(db.scalars(select(Req)))
    start = datetime.combine(boats.now().date(), time.min, tzinfo=boats.ZONE).astimezone(timezone.utc)
    count = Counter(r.stage for r in rows)
    asked = Counter()
    for r in rows:
        for slug in [r.boat] + [x for x in r.tried.split(",") if x]:
            if slug:
                asked[slug] += 1
    top = []
    for slug, n in asked.most_common(6):
        b = boats.find(db, slug, only_on=False)
        if b:
            top.append({"name": b["name"], "code": b["code"], "count": n, "photo": boats.card(b)["photo"]})
    todo = [r for r in rows if r.stage == "new" and r.ready and r.boat]
    today = boats.now().date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    per_day = Counter(aware(r.created_at).astimezone(boats.ZONE).date() for r in rows)
    coming = sorted((r for r in rows if r.stage in ("confirmed", "deposit_paid") and r.day >= today.isoformat()), key=lambda r: (r.day, r.start))[:6]
    names = {r.id: r for r in rows}
    feed = [{"id": e.req_id, "name": crm.who(names[e.req_id]), "text": e.text, "at": iso(e.created_at)}
            for e in db.scalars(select(Event).order_by(Event.created_at.desc()).limit(10)) if e.req_id in names]
    return {"numbers": {"today": sum(1 for r in rows if aware(r.created_at) >= start), "confirmed": count["confirmed"] + count["deposit_paid"], "waiting": count["waiting"], "lost": count["lost"],
                        "value": sum(r.price for r in rows if r.stage in ("confirmed", "deposit_paid", "done")), "deposits_due": sum(r.deposit for r in rows if r.stage == "confirmed"),
                        "all": len(rows), "to_check": len(todo)},
            "stages": [{"key": k, "name": n, "count": count[k]} for k, n in STAGES], "boats": top,
            "todo": [card(db, r) for r in sorted(todo, key=lambda r: r.day or "9")[:6]], "ai": ai.on(),
            "week": [{"day": d.strftime("%a"), "date": f"{d.day} {d.strftime('%b')}", "count": per_day[d]} for d in days],
            "coming": [card(db, r) for r in coming], "feed": feed}


def export(db: Session) -> str:
    """Every request as a spreadsheet file."""
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Reference", "Status", "Name", "Phone", "People", "Date", "Start", "Hours", "Boat", "Trip", "Food", "Estimated price (AED)", "Deposit (AED)", "Source", "Sample", "Created"])
    for r in db.scalars(select(Req).order_by(Req.id)):
        c = card(db, r)
        w.writerow([c["ref"], c["stage_name"], r.name, r.phone, r.people or "", r.day, r.start, f"{r.hours:g}" if r.hours else "", c["boat_name"], r.trip, r.food, r.price or "", r.deposit or "",
                    r.source, "yes" if r.sample else "", iso(r.created_at)[:16].replace("T", " ")])
    return out.getvalue()


def chats(db: Session) -> list[dict]:
    last = {t: i for t, i in db.execute(select(Message.thread, func.max(Message.id)).group_by(Message.thread))}
    rows = {m.id: m for m in db.scalars(select(Message).where(Message.id.in_(last.values())))} if last else {}
    out = []
    for r in db.scalars(select(Req).where(Req.thread.in_(last.keys()))):
        m = rows[last[r.thread]]
        out.append({"id": r.id, "name": r.name or "New visitor", "sample": r.sample, "stage_name": STAGE_NAME[r.stage], "lang": r.lang, "text": m.text[:90] or "Photos", "role": m.role, "at": iso(m.created_at)})
    return sorted(out, key=lambda x: x["at"], reverse=True)[:100]


def _left(delta) -> str:  # noqa: ANN001
    mins = int(delta.total_seconds() // 60)
    return "due now" if mins <= 0 else (f"in {mins} min" if mins < 60 else f"in {mins // 60} h {mins % 60} min")


def followups(db: Session) -> dict:
    now, due = utcnow(), []
    for r in db.scalars(select(Req).where(Req.stage.in_(("new", "confirmed"))).order_by(Req.updated_at.desc())):
        if r.stage == "confirmed" and r.reminders < len(desk.REMIND_AFTER) and r.confirmed_at:
            due.append({"id": r.id, "name": crm.who(r), "sample": r.sample, "what": f"Deposit reminder {r.reminders + 1}", "when": _left(aware(r.confirmed_at) + desk.REMIND_AFTER[r.reminders] - now)})
        elif r.stage == "new" and r.followups < len(desk.FOLLOW_AFTER) and r.last_customer_at:
            last = db.scalar(select(Message).where(Message.thread == r.thread, Message.kind == "text").order_by(Message.id.desc()).limit(1))
            if last is not None and last.role != "customer":
                due.append({"id": r.id, "name": crm.who(r), "sample": r.sample, "what": f"Follow-up {r.followups + 1}", "when": _left(aware(r.last_customer_at) + desk.FOLLOW_AFTER[r.followups] - now)})
    sent = []
    names = {r.thread: r for r in db.scalars(select(Req))}
    for m in db.scalars(select(Message).where(Message.why.in_(("followup", "reminder"))).order_by(Message.created_at.desc()).limit(40)):
        r = names.get(m.thread)
        sent.append({"id": r.id if r else 0, "name": crm.who(r) if r else "", "sample": bool(r and r.sample), "what": "Deposit reminder" if m.why == "reminder" else "Follow-up", "text": m.text, "at": iso(m.created_at)})
    return {"due": due, "sent": sent}


def notices(db: Session) -> dict:
    rows = list(db.scalars(select(Notice).order_by(Notice.id.desc()).limit(30)))
    unread = db.scalar(select(func.count(Notice.id)).where(Notice.read.is_(False))) or 0
    return {"unread": unread, "last": rows[0].id if rows else 0, "items": [{"id": n.id, "req": n.req_id, "kind": n.kind, "title": n.title, "text": n.text, "read": n.read, "at": iso(n.created_at)} for n in rows]}


def fleet(db: Session) -> dict:
    return {"places": [{"key": p.key, "name": p.name, "on": p.on} for p in boats.places(db)], "boats": [boats.card(b) for b in boats.fleet(db, only_on=False)]}


def settings_page(db: Session) -> dict:
    web = len(boats.website_boats())
    places = []
    for p in boats.places(db):
        added = db.scalar(select(func.count(Boat.id)).where(Boat.place == p.key)) or 0
        places.append({"key": p.key, "name": p.name, "on": p.on, "boats": added + (web if p.key == "abu-dhabi" else 0)})
    return {"places": places, "added": [{"id": b.id, "place": b.place, "name": b.name, "guests": b.guests, "length_ft": b.length_ft, "per_hour": b.per_hour, "min_hours": b.min_hours} for b in db.scalars(select(Boat).order_by(Boat.id))],
            "ai": ai.on(), "follow": [2, 24], "remind": [3, 24]}
