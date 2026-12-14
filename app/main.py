"""Abu Dhabi Boats Rental demo: the website copy with the AI chat (public), and Sam's CRM at /crm (behind the demo login)."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from . import board, boats, chat, crm, desk, seed, site
from .config import settings
from .db import session
from .limits import Limiter, client_ip
from .models import STAGE_NAME, Boat, Message, Notice, Place, Req
from .security import COOKIE, DAYS, logged_in, need_login, new_cookie, password_ok
from .tools import CHECK

log = logging.getLogger("main")
WEB = Path(__file__).parent / "web"
login_limit, chat_limit, form_limit = Limiter(10, 600), Limiter(30, 300), Limiter(8, 600)
LIMITERS = (login_limit, chat_limit, form_limit)
TICK_SECONDS = 300


def tick() -> None:
    """Every five minutes: a new sample day, and the follow-ups and deposit reminders that are due."""
    for job in (seed.seed, desk.tick):
        try:
            with session() as db:
                job(db)
        except Exception:  # noqa: BLE001 - one job must not stop the other
            log.exception("background job %s failed", job.__name__)


async def clock() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        await asyncio.to_thread(tick)


@asynccontextmanager
async def lifespan(_: FastAPI):
    with session() as db:
        seed.seed(db)
    task = asyncio.create_task(clock())
    yield
    task.cancel()


app = FastAPI(title="Abu Dhabi Boats Rental demo", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


class Fresh(StaticFiles):
    """Scripts and styles are checked each time, so an update shows at once. Photos are kept for a day."""

    async def get_response(self, path, scope):  # noqa: ANN001
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "public, max-age=86400" if path.startswith("img/") else "no-cache"
        return r


app.mount("/assets", Fresh(directory=WEB / "assets"), name="assets")
api = Depends(need_login)


def page(html: str) -> HTMLResponse:
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/robots.txt")
def robots() -> PlainTextResponse:
    return PlainTextResponse("User-agent: *\nDisallow: /\n")


@app.get("/crm")
def crm_app() -> FileResponse:
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------ the website copy

@app.get("/")
def site_home() -> HTMLResponse:
    with session() as db:
        return page(site.home(db))


@app.get("/yachts/{slug}")
def site_yacht(slug: str) -> HTMLResponse:
    with session() as db:
        html = site.yacht(db, slug[:60])
    if html is None:
        raise HTTPException(404, "No such boat.")
    return page(html)


@app.get("/{name}")
def site_page(name: str) -> HTMLResponse:
    make = site.PAGES.get(name)
    if make is None or not name:
        raise HTTPException(404, "Page not found.")
    with session() as db:
        return page(make(db))


# ------------------------------------------------------------------ the customer's chat and enquiry form (public)

def _thread(visitor: str) -> str:
    thread = f"web:{visitor}"
    if not chat.THREAD.fullmatch(thread):
        raise HTTPException(400, "Please reload the page.")
    return thread


class Said(BaseModel):
    id: str = Field(max_length=40)
    text: str = Field(min_length=1, max_length=800)


@app.get("/site/chat")
def chat_read(id: str, after: int = 0) -> dict:  # noqa: A002
    thread = _thread(id)
    with session() as db:
        rows = db.scalars(select(Message).where(Message.thread == thread, Message.id > after).order_by(Message.id).limit(200))
        req = crm.by_thread(db, thread)
        status = {"ref": crm.ref(req), "stage": req.stage, "stage_name": STAGE_NAME[req.stage]} if req and req.ready else None
        return {"messages": [board.message(m) for m in rows], "status": status}


@app.post("/site/chat")
def chat_say(body: Said, request: Request) -> dict:
    thread = _thread(body.id)
    if not chat_limit.ok(client_ip(request)):
        raise HTTPException(429, "You are writing very fast. Please wait a minute.")
    with session() as db:
        return {"messages": [board.message(m) for m in chat.send(db, thread, body.text)]}


@app.get("/site/boats")
def site_boats() -> dict:
    with session() as db:
        return {"boats": [boats.card(b) for b in boats.fleet(db)]}


@app.get("/site/quote")
def site_quote(boat: str = "", people: int = 0, hours: float = 0, area: str = "", food: str = "") -> dict:
    """The live estimate on the booking form: the same sums the AI and the CRM use."""
    with session() as db:
        b = boats.find(db, boat[:40]) if boat else None
        if b is None:
            return {"ok": False, "say": "Choose a boat to see the estimate, or let our team suggest one."}
        q = boats.quote(b, max(0, min(people, 500)), max(0.0, min(hours, 48.0)), area if area in ("corniche", "islands") else "")
        out = {"ok": q["ok"], "boat": b["name"], "say": q.get("say", ""), "note": q.get("note", ""), "food": boats.food_words(food[:40], people)}
        if q["ok"]:
            out |= {"total": q["total"], "deposit": q["deposit"], "words": q["words"]}
        return out


class Enquiry(BaseModel):
    id: str = Field(max_length=40)
    name: str = Field(min_length=1, max_length=80)
    phone: str = Field(min_length=7, max_length=30)
    date: str = Field(max_length=10)
    start: str = Field(default="", max_length=5)
    people: int = Field(ge=1, le=500)
    hours: float = Field(default=0, ge=0, le=48)
    boat: str = Field(default="", max_length=40)
    trip: str = Field(default="", max_length=20)
    food: str = Field(default="", max_length=60)
    area: str = Field(default="", max_length=12)
    notes: str = Field(default="", max_length=500)


@app.post("/site/enquiry")
def enquiry(body: Enquiry, request: Request) -> dict:
    thread = _thread(body.id)
    if not form_limit.ok(client_ip(request)):
        raise HTTPException(429, "Too many enquiries. Please wait a few minutes.")
    try:
        day = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(400, "Please choose a date.") from None
    if day < boats.now().date():
        raise HTTPException(400, "That date is in the past.")
    with session() as db:
        req = chat.req_for(db, thread, "Enquiry form")
        b = boats.find(db, body.boat) if body.boat else None
        if b and body.people > b["guests"]:
            raise HTTPException(400, f"{b['name']} takes up to {b['guests']} guests. Choose a bigger boat or \"Help me choose\".")
        req.name, req.phone, req.day, req.people = body.name.strip(), body.phone.strip(), day.isoformat(), body.people
        req.start, req.hours, req.boat = body.start, body.hours or req.hours, (b["slug"] if b else req.boat)
        req.trip, req.notes = (body.trip if body.trip in boats.TRIPS else req.trip), body.notes.strip() or req.notes
        req.food, req.area = body.food.strip() or req.food, (body.area if body.area in ("corniche", "islands") else req.area)
        crm.price(db, req)
        req.ready = True
        if req.stage in ("lost", "done"):
            crm.move(db, req, "new", "new enquiry")
        crm.event(db, req, "request", "Enquiry form on the website")
        crm.notify(db, req, "request", f"New enquiry: {req.name}", f"{req.people} people on {req.day}" + (f", {b['name']}" if b else ""))
        first = req.name.split()[0]
        price = f" For {b['name']} the estimate is {boats.aed(req.price)}, and a 50% deposit of {boats.aed(req.deposit)} confirms the booking." if b and req.price else ""
        crm.say(db, thread, "customer", f"Enquiry: {req.people} people on {desk.day_words(req.day)}" + (f", {b['name']}" if b else "") + (f". {req.notes}" if req.notes else ""))
        m = crm.say(db, thread, "ai", f"Thank you, {first}. We have your enquiry for {desk.day_words(req.day)} (reference {crm.ref(req)}).{price} {CHECK}")
        return {"ok": True, "ref": crm.ref(req), "price": req.price, "deposit": req.deposit, "message": board.message(m)}


# ------------------------------------------------------------------ login

class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/login")
def login(body: Login, request: Request) -> JSONResponse:
    if not login_limit.ok(client_ip(request)):
        raise HTTPException(429, "Too many tries. Please wait ten minutes.")
    if not password_ok(body.email, body.password):
        raise HTTPException(401, "That email or password is not right.")
    r = JSONResponse({"ok": True})
    r.set_cookie(COOKIE, new_cookie(), max_age=DAYS * 86400, httponly=True, samesite="lax", secure=settings().public_base_url.startswith("https://"))
    return r


@app.post("/api/logout")
def logout() -> JSONResponse:
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE)
    return r


@app.get("/api/me")
def me(request: Request) -> dict:
    s = settings()
    return {"in": logged_in(request), "greatodeal_url": s.greatodeal_url, "greatodeal_whatsapp": s.greatodeal_whatsapp}


# ------------------------------------------------------------------ the CRM

@app.get("/api/dashboard", dependencies=[api])
def dashboard() -> dict:
    with session() as db:
        return board.dashboard(db)


@app.get("/api/requests", dependencies=[api])
def requests() -> dict:
    with session() as db:
        return board.requests(db)


def _req(db, rid: int) -> Req:  # noqa: ANN001
    req = db.get(Req, rid)
    if req is None:
        raise HTTPException(404, "That request is gone. Reload the page.")
    return req


@app.get("/api/requests/{rid}", dependencies=[api])
def request_one(rid: int) -> dict:
    with session() as db:
        return board.card(db, _req(db, rid), full=True)


class Action(BaseModel):
    action: str = Field(max_length=20)


@app.post("/api/requests/{rid}/action", dependencies=[api])
def request_action(rid: int, body: Action) -> dict:
    """Sam's buttons. The three main ones make the AI send the customer the right message."""
    with session() as db:
        req, a = _req(db, rid), body.action
        try:
            if a == "asked":
                desk.asked_owner(db, req)
            elif a == "confirmed":
                desk.confirmed(db, req)
            elif a == "not_available":
                desk.not_available(db, req)
            elif a == "deposit":
                if req.stage != "confirmed":
                    raise ValueError("Press \"Confirmed with owner\" first.")
                desk.deposit_received(db, req)
            elif a == "followup":
                if req.followups >= len(desk.FOLLOW_AFTER):
                    raise ValueError("Both follow-ups were already sent.")
                desk.follow_up(db, req)
            elif a == "reminder":
                if req.stage != "confirmed":
                    raise ValueError("A deposit reminder is for a confirmed booking.")
                desk.deposit_reminder(db, req)
            elif a in ("done", "lost", "new"):
                crm.move(db, req, a, "set by Sam")
            else:
                raise ValueError("Unknown button.")
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return board.card(db, req, full=True)


class Stage(BaseModel):
    stage: str = Field(max_length=14)


@app.post("/api/requests/{rid}/stage", dependencies=[api])
def request_stage(rid: int, body: Stage) -> dict:
    """A card dragged to another column of the pipeline. No message is sent: the three buttons do that."""
    if body.stage not in STAGE_NAME:
        raise HTTPException(400, "No such step.")
    with session() as db:
        req = _req(db, rid)
        if crm.move(db, req, body.stage, "moved by Sam") and body.stage == "confirmed":
            req.confirmed_at, req.reminders = crm.utcnow(), 0
        return board.card(db, req)


@app.get("/api/requests.csv", dependencies=[api])
def requests_csv() -> Response:
    with session() as db:
        return Response("\ufeff" + board.export(db), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="boat-requests.csv"'})


class Edit(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=30)
    people: int | None = Field(default=None, ge=0, le=500)
    day: str | None = Field(default=None, max_length=10)
    start: str | None = Field(default=None, max_length=5)
    hours: float | None = Field(default=None, ge=0, le=48)
    trip: str | None = Field(default=None, max_length=20)
    food: str | None = Field(default=None, max_length=60)
    boat: str | None = Field(default=None, max_length=40)
    area: str | None = Field(default=None, max_length=12)
    notes: str | None = Field(default=None, max_length=500)


@app.post("/api/requests/{rid}/edit", dependencies=[api])
def request_edit(rid: int, body: Edit) -> dict:
    with session() as db:
        req = _req(db, rid)
        data = body.model_dump(exclude_none=True)
        if "boat" in data and data["boat"]:
            b = boats.find(db, data["boat"], only_on=False)
            if b is None:
                raise HTTPException(400, "No such boat.")
            data["boat"] = b["slug"]
        if data.get("day"):
            try:
                date.fromisoformat(data["day"])
            except ValueError:
                raise HTTPException(400, "The date is not right.") from None
        for k, v in data.items():
            setattr(req, k, v.strip() if isinstance(v, str) else v)
        crm.price(db, req)
        req.ready = req.ready or bool(req.people and req.day)
        crm.event(db, req, "edit", "Details changed by Sam")
        return board.card(db, req, full=True)


class Words(BaseModel):
    text: str = Field(min_length=1, max_length=800)


@app.post("/api/requests/{rid}/say", dependencies=[api])
def request_say(rid: int, body: Words) -> dict:
    """Sam writes to the customer himself."""
    with session() as db:
        req = _req(db, rid)
        crm.say(db, req.thread, "team", body.text.strip())
        return board.card(db, req, full=True)


@app.get("/api/chats", dependencies=[api])
def chats() -> dict:
    with session() as db:
        return {"chats": board.chats(db)}


@app.get("/api/followups", dependencies=[api])
def followups() -> dict:
    with session() as db:
        return board.followups(db)


@app.get("/api/notices", dependencies=[api])
def notices() -> dict:
    with session() as db:
        return board.notices(db)


@app.post("/api/notices/read", dependencies=[api])
def notices_read() -> dict:
    with session() as db:
        db.execute(update(Notice).where(Notice.read.is_(False)).values(read=True))
        return board.notices(db)


@app.get("/api/fleet", dependencies=[api])
def fleet() -> dict:
    with session() as db:
        return board.fleet(db)


@app.get("/api/settings", dependencies=[api])
def settings_page() -> dict:
    with session() as db:
        return board.settings_page(db) | {"stages": STAGE_NAME}


class PlaceOn(BaseModel):
    key: str = Field(max_length=30)
    on: bool


@app.post("/api/settings/place", dependencies=[api])
def place_on(body: PlaceOn) -> dict:
    with session() as db:
        boats.places(db)
        p = db.get(Place, body.key)
        if p is None:
            raise HTTPException(404, "No such location.")
        if body.on and p.key != "abu-dhabi" and not db.scalar(select(Boat.id).where(Boat.place == p.key).limit(1)):
            raise HTTPException(400, f"Add at least one {p.name} boat first.")
        p.on = body.on
        db.flush()
        return board.settings_page(db)


class NewBoat(BaseModel):
    place: str = Field(max_length=30)
    name: str = Field(min_length=2, max_length=80)
    guests: int = Field(ge=1, le=500)
    length_ft: int = Field(default=0, ge=0, le=500)
    per_hour: int = Field(ge=1, le=1_000_000)
    min_hours: int = Field(default=2, ge=1, le=24)


@app.post("/api/settings/boat", dependencies=[api])
def boat_add(body: NewBoat) -> dict:
    with session() as db:
        boats.places(db)
        if db.get(Place, body.place) is None:
            raise HTTPException(404, "No such location.")
        db.add(Boat(**body.model_dump()))
        db.flush()
        return board.settings_page(db)


@app.post("/api/settings/boat/{bid}/delete", dependencies=[api])
def boat_delete(bid: int) -> dict:
    with session() as db:
        b = db.get(Boat, bid)
        if b is not None:
            db.delete(b)
            db.flush()
        return board.settings_page(db)


@app.post("/api/settings/samples", dependencies=[api])
def samples() -> dict:
    with session() as db:
        seed.seed(db, force=True)
        return {"ok": True}
