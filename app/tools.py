"""What the AI can do while it chats: find boats, add up a price, show photos, save the request for Sam."""

import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from . import boats, crm
from .models import Req

CHECK = "I'll check availability with our team and confirm shortly."


@dataclass
class Ctx:
    thread: str
    req_id: int
    cards: list = field(default_factory=list)


def definitions() -> list[dict]:
    n, s = {"type": "number"}, {"type": "string"}
    return [
        {"name": "find_boats", "description": "Boats that fit a group, with the price of each from the price list. Use it before you suggest a boat.",
         "properties": {"people": {"type": "integer"}, "hours": n, "budget_total": {"type": "integer", "description": "The most they want to pay in AED for the whole trip, if they said"},
                        "trip_type": {"type": "string", "enum": list(boats.TRIPS)}}, "required": ["people"]},
        {"name": "quote", "description": "The exact price of one boat for this group and these hours, and the 50% deposit. Always use it before you say a total.",
         "properties": {"boat": {**s, "description": "Boat code or name, e.g. Luxx 014"}, "people": {"type": "integer"}, "hours": n,
                        "area": {"type": "string", "enum": ["corniche", "islands"], "description": "Only for boats with two rates"},
                        "food": {**s, "description": "bbq, buffet or menu, when they want food"}}, "required": ["boat"]},
        {"name": "show_boats", "description": "Show photo cards of up to 3 boats in the chat.", "properties": {"boats": {"type": "array", "items": s}}, "required": ["boats"]},
        {"name": "save_request", "description": "Save what the customer told you, every time you learn something new. The team sees it at once. Send only what you know.",
         "properties": {"name": s, "phone": s, "people": {"type": "integer"}, "date": {**s, "description": "YYYY-MM-DD"}, "start_time": {**s, "description": "24h HH:MM"}, "hours": n,
                        "trip_type": {"type": "string", "enum": list(boats.TRIPS)}, "food": {**s, "description": "\"No food\", or what they want (Live BBQ, Buffet, Menu)"},
                        "boat": {**s, "description": "The boat they chose, code or name"}, "area": {"type": "string", "enum": ["corniche", "islands"]}, "notes": s}, "required": []},
    ]


def _find_boats(db: Session, a: dict) -> dict:
    people = int(a.get("people") or 0)
    rows = boats.suggest(db, people, float(a.get("hours") or 0), int(a.get("budget_total") or 0), str(a.get("trip_type") or ""))
    if not rows:
        return {"boats": [], "say": "No boat in the fleet takes a group this big. Tell them the team will look for a solution."}
    return {"boats": rows, "rule": "Say only these prices. Availability is not known: never say a boat is free."}


def _quote(db: Session, a: dict) -> dict:
    b = boats.find(db, str(a.get("boat") or ""))
    if b is None:
        return {"ok": False, "say": "No boat with that name. Use find_boats."}
    people = int(a.get("people") or 0)
    q = boats.quote(b, people, float(a.get("hours") or 0), str(a.get("area") or ""))
    food = boats.food_words(str(a.get("food") or ""), people)
    if food:
        q["food"] = food + ". Food is extra, on top of the boat."
    if q.get("ok"):
        q["deposit_rule"] = f"A 50% deposit ({boats.aed(q['deposit'])}) confirms the booking after the team has checked availability."
    return q


def _show(db: Session, ctx: Ctx, a: dict) -> dict:
    rows = [b for b in (boats.find(db, str(x)) for x in (a.get("boats") or [])[:3]) if b]
    if not rows:
        return {"shown": 0}
    ctx.cards.append({"kind": "boats", "data": {"boats": [boats.card(b) for b in rows]}})
    return {"shown": len(rows), "say": "The photos are in the chat. Do not describe them again."}


def _save(db: Session, ctx: Ctx, a: dict) -> dict:
    req = db.get(Req, ctx.req_id)
    if req is None:
        return {"saved": False}
    problems, old_boat = [], req.boat
    if a.get("name"):
        req.name = str(a["name"]).strip()[:80]
    if a.get("phone"):
        phone = re.sub(r"[^\d+]", "", str(a["phone"]))
        if len(re.sub(r"\D", "", phone)) >= 7:
            req.phone = phone[:30]
        else:
            problems.append("That phone number looks too short: ask again.")
    if a.get("people"):
        req.people = max(1, min(500, int(a["people"])))
    if a.get("date"):
        try:
            day = date.fromisoformat(str(a["date"]))
            if day < boats.now().date():
                problems.append("That date is in the past: ask again.")
            else:
                req.day = day.isoformat()
        except ValueError:
            problems.append("Send the date as YYYY-MM-DD.")
    if a.get("start_time"):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(a["start_time"]).strip())
        if m and int(m[1]) < 24 and int(m[2]) < 60:
            req.start = f"{int(m[1]):02d}:{m[2]}"
        else:
            problems.append("Send the start time as HH:MM.")
    if a.get("hours"):
        req.hours = max(0.5, min(48.0, float(a["hours"])))
    if a.get("trip_type") in boats.TRIPS:
        req.trip = a["trip_type"]
    if a.get("food"):
        req.food = str(a["food"]).strip()[:60]
    if a.get("area") in ("corniche", "islands"):
        req.area = a["area"]
    if a.get("notes"):
        req.notes = str(a["notes"]).strip()[:500]
    if a.get("boat"):
        b = boats.find(db, str(a["boat"]))
        if b is None:
            problems.append("No boat with that name: use find_boats.")
        elif req.people and req.people > b["guests"]:
            problems.append(f"{b['name']} takes up to {b['guests']} guests: suggest a bigger boat.")
        else:
            req.boat = b["slug"]
    crm.price(db, req)
    core = bool(req.people and req.day and req.hours)
    if core and not req.ready:
        req.ready = True
        crm.event(db, req, "request", "Booking request saved by the AI")
        crm.notify(db, req, "request", f"New booking request: {crm.who(req)}", f"{req.people} people on {req.day}, {req.hours:g} hours")
    elif req.ready and req.boat and req.boat != old_boat:
        crm.event(db, req, "request", "The customer chose a boat")
        crm.notify(db, req, "request", f"{crm.who(req)} chose a boat", "Check it with the owner.")
        if req.stage in ("waiting", "confirmed"):
            crm.move(db, req, "new", "the customer changed the boat")
    left = crm.missing(req)
    out = {"saved": True, "still_to_ask": left, "problems": problems}
    if req.price:
        out["estimated_price"], out["deposit_50_percent"] = boats.aed(req.price), boats.aed(req.deposit)
    if not left and req.boat:
        out["tell_the_customer"] = CHECK
    elif not left:
        out["next"] = "Suggest a boat with find_boats and let them choose."
    else:
        out["next"] = f"Ask for {left[0]} (one question only)."
    return out


def run(db: Session, ctx: Ctx, name: str, args: dict) -> dict:
    try:
        if name == "find_boats":
            return _find_boats(db, args)
        if name == "quote":
            return _quote(db, args)
        if name == "show_boats":
            return _show(db, ctx, args)
        if name == "save_request":
            return _save(db, ctx, args)
    except (TypeError, ValueError):
        return {"ok": False, "say": "Those details could not be read. Check them and try again."}
    return {"ok": False, "say": "No such tool."}
