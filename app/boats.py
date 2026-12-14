"""The fleet and its prices. Every price the AI or the CRM shows is added up here from knowledge/boats.json: nothing is guessed."""

import json
import re
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import ROOT
from .models import Boat, Place

KNOW = ROOT / "knowledge"
ZONE = ZoneInfo("Asia/Dubai")
FOOD = {"bbq": ("Live BBQ", 120, 150), "buffet": ("Buffet", 150, 250), "menu": ("Menu", 120, 250)}
TRIPS = ("party", "family", "fishing", "sunset", "other")
PLACES = (("abu-dhabi", "Abu Dhabi", True), ("dubai", "Dubai", False))


def now() -> datetime:
    return datetime.now(ZONE)


def aed(n: float) -> str:
    return f"AED {int(round(n)):,}"


@lru_cache(maxsize=1)
def website_boats() -> tuple[dict, ...]:
    return tuple(json.loads((KNOW / "boats.json").read_text(encoding="utf-8"))["boats"])


@lru_cache(maxsize=1)
def faq() -> str:
    return (KNOW / "faq.md").read_text(encoding="utf-8")


def places(db: Session) -> list[Place]:
    rows = {p.key: p for p in db.scalars(select(Place))}
    for key, name, on in PLACES:
        if key not in rows:
            rows[key] = Place(key=key, name=name, on=on)
            db.add(rows[key])
    db.flush()
    return sorted(rows.values(), key=lambda p: (p.key != "abu-dhabi", p.name))


def _added(b: Boat) -> dict:
    return {"code": f"Boat {b.id}", "slug": f"boat-{b.id}", "name": b.name, "type": "boat", "location": b.place, "length_ft": b.length_ft, "guests": b.guests, "cabins": 0,
            "price_text": f"{aed(b.per_hour)} / hour", "min_text": f"Minimum {b.min_hours} hours", "rate": {"kind": "hour", "per_hour": b.per_hour, "min_hours": b.min_hours},
            "about": "", "notes": [], "photos": [], "photo_count": 0, "added": b.id}


def fleet(db: Session, only_on: bool = True) -> list[dict]:
    """Every boat: the website fleet plus boats added in Settings. only_on leaves out locations that are switched off."""
    rows = list(website_boats()) + [_added(b) for b in db.scalars(select(Boat).order_by(Boat.id))]
    if only_on:
        on = {p.key for p in places(db) if p.on}
        rows = [b for b in rows if b["location"] in on]
    return rows


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def find(db: Session, word: str, only_on: bool = True) -> dict | None:
    """A boat by its code ("Luxx 014", "014"), its slug or its name."""
    k = _key(word)
    if not k:
        return None
    rows = fleet(db, only_on)
    for b in rows:
        if k in (_key(b["slug"]), _key(b["code"]), _key(b["name"])) or (k.isdigit() and b["code"].endswith(k.zfill(3))):
            return b
    hits = [b for b in rows if k in _key(b["name"]) or _key(b["name"]) in k]
    return hits[0] if len(hits) == 1 else None


def _tier(tiers: list, people: int) -> int | None:
    for upto, price in tiers:
        if people <= upto:
            return price
    return None


def quote(b: dict, people: int = 0, hours: float = 0, area: str = "") -> dict:
    """The price of one boat for a group, from its own rate. ok is False when the website gives no fixed price."""
    r, name = b["rate"], b["name"]
    base = {"boat": name, "code": b["code"], "slug": b["slug"], "guests_max": b["guests"], "price_on_website": b["price_text"], "minimum_on_website": b["min_text"]}
    if people and people > b["guests"]:
        return base | {"ok": False, "why": "too_many_people", "say": f"{name} takes up to {b['guests']} guests. Choose a bigger boat."}
    kind = r["kind"]
    if kind == "request":
        return base | {"ok": False, "why": "price_on_request", "say": f"The website gives no price for {name}: it is on request. The team sends the price."}
    if kind == "range":
        return base | {"ok": False, "why": "price_range", "say": f"{name} is from {aed(r['low'])} to {aed(r['high'])} per hour. The team confirms the exact price."}
    note = ""
    if kind == "package":
        if not people and len(r["tiers"]) > 1:
            return base | {"ok": False, "why": "need_people", "say": "Ask how many people first: the package price depends on the group size."}
        price = _tier(r["tiers"], people or 1)
        h = float(r["hours"])
        total = price
        if hours and hours > h:
            if r.get("extra_hour"):
                total += int((hours - h) * r["extra_hour"])
                h = hours
            else:
                note = f"The package is {r['hours']} hours. Extra hours are priced by the team."
        elif hours and hours < h:
            note = f"This boat is sold as a {r['hours']}-hour package."
        return base | {"ok": True, "kind": "package", "hours": h, "total": total, "deposit": round(total / 2), "note": note, "words": f"{r['hours']}-hour package: {aed(total)}"}
    if kind == "area":
        a = area if area in r["per_hour"] else "corniche"
        per, least = r["per_hour"][a], r["min_hours"][a]
        note = "Corniche and Lulu rate. " if a == "corniche" else "Islands rate. "
        if not area:
            note += f"The islands cost {aed(r['per_hour']['islands'])} per hour with a minimum of {r['min_hours']['islands']} hours. "
    elif kind == "guests":
        if not people:
            return base | {"ok": False, "why": "need_people", "say": "Ask how many people first: the hourly price depends on the group size."}
        per, least = _tier(r["tiers"], people), r["min_hours"]
    else:
        per, least = r["per_hour"], r["min_hours"]
    h = max(float(hours or least), float(least))
    if hours and hours < least:
        note += f"The minimum is {least} hours, so the price is for {least} hours."
    total = int(per * h)
    return base | {"ok": True, "kind": "hourly", "per_hour": per, "hours": h, "total": total, "deposit": round(total / 2), "note": note.strip(),
                   "words": f"{aed(per)} per hour x {h:g} hours = {aed(total)}"}


def food_words(food: str, people: int) -> str:
    """"Live BBQ: AED 1,800 to AED 2,250 for 15 people", from the website's per person prices."""
    k = _key(food)
    for key, (name, low, high) in FOOD.items():
        if key in k:
            return f"{name}: {aed(low)} to {aed(high)} per person" + (f", so {aed(low * people)} to {aed(high * people)} for {people} people" if people else "")
    return ""


def suggest(db: Session, people: int, hours: float = 0, budget: int = 0, trip: str = "", skip: tuple = ()) -> list[dict]:
    """Boats that fit the group, the closest size first, with their price. Boats over the budget come last."""
    out = []
    for b in fleet(db):
        if b["slug"] in skip or (people and b["guests"] < people):
            continue
        q = quote(b, people, hours)
        over = bool(budget and q.get("total", 0) > budget)
        fish = trip == "fishing" and b["type"] not in ("yacht", "speedboat", "boat")
        out.append((not q["ok"], over, fish, b["guests"] - people if people else b["guests"], q.get("total", 0), q))
    out.sort(key=lambda x: x[:5])
    return [x[5] for x in out[:4]]


def card(b: dict) -> dict:
    """A boat as the pages show it."""
    return {"slug": b["slug"], "code": b["code"], "name": b["name"], "type": b["type"], "location": b["location"], "length_ft": b["length_ft"], "guests": b["guests"], "cabins": b["cabins"],
            "price_text": b["price_text"], "min_text": b["min_text"], "photo": f"/assets/img/{b['photos'][0]}" if b["photos"] else "", "added": b.get("added", 0)}


def fleet_text(db: Session) -> str:
    """The fleet as the AI reads it."""
    lines = []
    for b in fleet(db):
        size = f"{b['length_ft']} ft, " if b["length_ft"] else ""
        notes = (" Notes on its page: " + " | ".join(b["notes"])) if b["notes"] else ""
        lines.append(f"- {b['code'] or b['name']} | {b['name']} | {b['type']} | {size}up to {b['guests']} guests | Price: {b['price_text']} | {b['min_text'] or 'no minimum given'}.{notes}")
    return "\n".join(lines)
