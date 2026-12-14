"""Checks that run without any outside service. The AI is played by a small fake that follows a script."""

import os
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

EMAIL, PASSWORD = "sam@abudhabiboats.demo", "test-pass-123"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'demo.db').as_posix()}")
    monkeypatch.setenv("DEMO_EMAIL", EMAIL)
    monkeypatch.setenv("DEMO_PASSWORD", PASSWORD)
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("PUBLIC_BASE_URL", "")
    from app import main
    for lim in main.LIMITERS:
        lim.hits.clear()


@pytest.fixture
def web():
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def user(web):
    assert web.post("/api/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 200
    return web


class Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def words(text):
    return ([Block(type="text", text=text)], "end_turn")


def tool(name, **args):
    return ([Block(type="tool_use", id=f"t-{name}", name=name, input=args)], "tool_use")


class Fake:
    """Plays the AI: gives back the scripted turns in order."""

    def __init__(self, *turns):
        self.turns, self.asked, self.messages = list(turns), [], self

    def create(self, **kw):
        self.asked.append({**kw, "messages": list(kw["messages"])})
        content, stop = self.turns.pop(0)
        return Block(content=content, stop_reason=stop)


def day(n=5):
    from app import boats
    return (boats.now().date() + timedelta(days=n)).isoformat()


def new_request(db, thread="web:customer0001", **f):
    from app import chat, crm
    req = chat.req_for(db, thread)
    for k, v in ({"name": "Omar Test", "phone": "+971501112222", "people": 12, "day": day(), "start": "16:00", "hours": 3, "trip": "sunset", "food": "No food", "boat": "luxx-014", "area": "corniche", "ready": True} | f).items():
        setattr(req, k, v)
    crm.price(db, req)
    db.flush()
    return req


# ------------------------------------------------------------------ his data

def test_the_fleet_is_his_website_fleet_and_every_photo_is_there():
    from app import boats
    fleet = boats.website_boats()
    assert len(fleet) == 25
    names = {b["name"] for b in fleet}
    assert {"Luxx 55ft Yacht", "Luxx Catamaran 48", "Luxx Black Houseboat", "Traditional Dhow 85"} <= names
    img = Path(__file__).parent.parent / "app" / "web" / "assets" / "img"
    for b in fleet:
        assert b["rate"]["kind"] in ("hour", "area", "guests", "package", "range", "request")
        assert b["guests"] > 0 and b["price_text"]
        for p in b["photos"]:
            assert (img / p).is_file(), p
    assert "50%" in boats.faq() and "Live BBQ: AED 120 to 150" in boats.faq()


def test_prices_are_added_up_from_his_price_list():
    from app import boats
    by = {b["slug"]: b for b in boats.website_boats()}
    q = boats.quote(by["luxx-014"], 12, 3, "corniche")
    assert (q["total"], q["deposit"], q["per_hour"]) == (2700, 1350, 900)
    q = boats.quote(by["luxx-014"], 12, 2, "islands")                    # islands: AED 1,100, minimum 4 hours
    assert (q["total"], q["hours"]) == (4400, 4) and "minimum" in q["note"].lower()
    assert boats.quote(by["luxx-018"], 30, 4)["total"] == 1850 * 4       # price by group size
    assert boats.quote(by["luxx-022"], 45, 3)["total"] == 1450 * 3
    assert boats.quote(by["luxx-013"], 12)["total"] == 8000              # 5-hour package, 10 to 15 people
    assert boats.quote(by["luxx-019"], 20, 8)["total"] == 10000 + 2 * 1200
    assert boats.quote(by["luxx-024"], 8, 1)["total"] == 1200            # 1 hour asked, minimum 2
    for slug, why in (("luxx-006", "price_on_request"), ("luxx-027", "price_range")):
        q = boats.quote(by[slug], 20, 4)
        assert q["ok"] is False and q["why"] == why and "total" not in q   # never a made up price
    assert boats.quote(by["luxx-025"], 14, 2)["why"] == "too_many_people"
    assert boats.quote(by["luxx-018"])["why"] == "need_people"
    assert "AED 1,800 to AED 2,250" in boats.food_words("Live BBQ", 15)


def test_suggestions_fit_the_group(web):
    from app import boats
    from app.db import session
    with session() as db:
        rows = boats.suggest(db, 25, 4)
        assert rows and all(q["guests_max"] >= 25 for q in rows) and rows[0]["ok"]
        cheap = boats.suggest(db, 8, 2, budget=1300)
        assert cheap[0]["total"] <= 1300
        assert boats.find(db, "Luxx 014")["slug"] == boats.find(db, "014")["slug"] == boats.find(db, "luxx 55ft yacht")["slug"] == "luxx-014"
        assert boats.find(db, "no such boat") is None


# ------------------------------------------------------------------ the website copy

def test_website_pages_show_his_boats_prices_and_the_chat(web):
    for path, must in (("/", "Where Luxury Becomes"), ("/yachts", "Luxx Black 100ft Yacht"), ("/services", "Onboard Chef Experience"), ("/f1", "Grand Prix"), ("/contact", "+971 56 220 6230"),
                       ("/terms", "Indemnification"), ("/yachts-for-sale", "Private Acquisition"), ("/chat", "page-msgs"), ("/yachts/luxx-014", "AED 900/hour for Corniche")):
        r = web.get(path)
        assert r.status_code == 200 and must in r.text, path
        assert 'id="chat-open"' in r.text and "noindex" in r.text and "Demo copy" in r.text
    fleet = web.get("/yachts").text
    assert fleet.count('class="yacht"') == 25 and "AED 14,500 / hour" in fleet and "5h package" in fleet
    assert web.get("/yachts/nothing").status_code == 404 and web.get("/nope").status_code == 404
    assert web.get("/crm").status_code == 200 and web.get("/health").json() == {"ok": True}
    assert "Disallow: /" in web.get("/robots.txt").text


def test_the_crm_needs_the_login(web):
    for path in ("/api/dashboard", "/api/requests", "/api/chats", "/api/followups", "/api/notices", "/api/fleet", "/api/settings"):
        assert web.get(path).status_code == 401, path
    assert web.post("/api/requests/1/action", json={"action": "confirmed"}).status_code == 401
    assert web.post("/api/login", json={"email": EMAIL, "password": "wrong"}).status_code == 401
    assert web.get("/api/me").json()["in"] is False
    assert web.post("/api/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 200
    assert web.get("/api/me").json()["in"] is True and web.get("/api/dashboard").status_code == 200


# ------------------------------------------------------------------ the AI chat

def test_the_ai_saves_the_request_with_the_real_price_and_rings_the_bell(web):
    from app import chat
    from app.db import session
    from app.models import Notice, Req
    from app.tools import CHECK
    model = Fake(tool("save_request", people=12, date=day(), hours=3, boat="Luxx 014", area="corniche", trip_type="sunset"),
                 tool("quote", boat="Luxx 014", people=12, hours=3, area="corniche"),
                 words(f"Luxx 55ft Yacht is AED 2,700 for 3 hours. {CHECK} What time would you like to start?"))
    seen = []
    with session() as db:
        out = chat.send(db, "web:customer0001", "Is the 55ft yacht available? 12 people, 3 hours", model=model, seen=seen)
        assert [m.role for m in out] == ["customer", "ai"] and CHECK in out[1].text
        req = db.scalar(select(Req).where(Req.thread == "web:customer0001"))
        assert (req.people, req.hours, req.boat, req.price, req.deposit, req.stage, req.ready) == (12, 3, "luxx-014", 2700, 1350, "new", True)
        assert seen[1]["total"] == 2700 and "1,350" in seen[1]["deposit_rule"]
        assert "start time" in seen[0]["next"]                       # Sam's questions, one at a time
        note = db.scalar(select(Notice).where(Notice.req_id == req.id))
        assert note.title.startswith("New booking request") and note.read is False
        system = model.asked[0]["system"]
        assert "Luxx Catamaran 48" in system and "AED 900/hour for Corniche" in system and "Only Sam checks availability" in system and "Live BBQ" in system
    # a photo card is shown and the conversation is readable from the website
    model = Fake(tool("show_boats", boats=["Luxx 014", "Luxx 016"]), words("Here they are."))
    with session() as db:
        out = chat.send(db, "web:customer0001", "show me photos", model=model)
        assert out[-1].kind == "boats"
    got = web.get("/site/chat", params={"id": "customer0001"}).json()["messages"]
    assert [m["kind"] for m in got].count("boats") == 1 and got[-1]["data"]["boats"][0]["photo"].endswith("luxx-014-0.jpg")
    assert web.get("/site/chat", params={"id": "bad id"}).status_code == 400


def test_the_ai_can_never_confirm_availability_before_sam():
    from app.chat import guard
    from app.prompts import CHECK_AR
    from app.tools import CHECK
    bad = "Yes, the yacht is available on Friday. How many people will join?"
    out = guard(bad, "new")
    assert "is available" not in out and "How many people" in out and CHECK in out
    assert guard("Great news, your booking is confirmed!", "waiting") == CHECK
    assert guard("I've reserved Luxx Blue for you. See you Friday.", "new").endswith(CHECK)
    assert CHECK_AR in guard("نعم اليخت متاح يوم الجمعة. كم عدد الأشخاص؟", "new", "ar")
    for fine in (f"The price is AED 2,700 for 3 hours. {CHECK}", "I'll check if it is available with our team.", "A 50% deposit confirms the booking once the team has checked availability.",
                 "The boat is not available for more than 15 guests.", "سأتحقق من التوفر مع فريقنا وأؤكد لك قريباً."):
        assert guard(fine, "new") == fine
    assert guard(bad, "confirmed") == bad                                # after Sam pressed the button it is true


def test_a_wrong_claim_from_the_model_is_cut_before_the_customer_sees_it(web):
    from app import chat
    from app.db import session
    from app.tools import CHECK
    with session() as db:
        out = chat.send(db, "web:customer0002", "is it available tomorrow?", model=Fake(words("Yes, it is available tomorrow! How many people?")))
        assert "is available" not in out[1].text and CHECK in out[1].text


def test_no_key_means_a_polite_notice_not_a_crash(web):
    r = web.post("/site/chat", json={"id": "customer0003", "text": "hello"})
    assert r.status_code == 200
    kinds = [(m["role"], m["kind"]) for m in r.json()["messages"]]
    assert kinds == [("customer", "text"), ("ai", "notice")]


# ------------------------------------------------------------------ Sam's buttons

def test_confirmed_then_deposit_send_the_right_messages(user):
    from app.db import session
    with session() as db:
        rid = new_request(db).id
    assert user.post(f"/api/requests/{rid}/action", json={"action": "deposit"}).status_code == 400      # not before the owner said yes
    x = user.post(f"/api/requests/{rid}/action", json={"action": "asked"}).json()
    assert x["stage"] == "waiting"
    x = user.post(f"/api/requests/{rid}/action", json={"action": "confirmed"}).json()
    last = x["messages"][-1]
    assert x["stage"] == "confirmed" and last["why"] == "confirmed" and "AED 2,700" in last["text"] and "AED 1,350" in last["text"] and "50% deposit" in last["text"]
    x = user.post(f"/api/requests/{rid}/action", json={"action": "deposit"}).json()
    last = x["messages"][-1]
    assert x["stage"] == "deposit_paid" and "booking is confirmed" in last["text"] and "AED 1,350" in last["text"]
    # the customer sees both on the website
    texts = [m["text"] for m in user.get("/site/chat", params={"id": "customer0001"}).json()["messages"]]
    assert any("good news" in t for t in texts) and any("See you on board" in t for t in texts)
    assert [e["text"] for e in x["events"]][0].startswith("Moved to Deposit paid")


def test_not_available_offers_other_boats_and_waits_for_the_choice(user):
    from app.db import session
    with session() as db:
        rid = new_request(db).id
    x = user.post(f"/api/requests/{rid}/action", json={"action": "not_available"}).json()
    msgs = x["messages"]
    assert x["stage"] == "new" and x["boat"] == "" and x["price"] == 0
    assert "not free" in msgs[-2]["text"] and "Luxx 55ft Yacht" in msgs[-2]["text"] and "check it with our team" in msgs[-2]["text"]
    offered = [b["slug"] for b in msgs[-1]["data"]["boats"]]
    assert msgs[-1]["kind"] == "boats" and offered and "luxx-014" not in offered
    # without a boat the buttons say what to do
    assert user.post(f"/api/requests/{rid}/action", json={"action": "confirmed"}).status_code == 400
    # Sam (or the AI) sets the new boat: the price follows
    x = user.post(f"/api/requests/{rid}/edit", json={"boat": offered[0]}).json()
    assert x["boat"] == offered[0] and x["price"] > 0 and x["deposit"] == round(x["price"] / 2)


def test_the_message_writer_falls_back_when_a_number_is_missing(web):
    from app import desk
    from app.db import session
    with session() as db:
        req = new_request(db)
        m = desk.confirmed(db, req, model=Fake(words("Good news! The boat is free, please pay AED 999.")))
        assert "AED 2,700" in m.text and "999" not in m.text
    with session() as db:
        req = new_request(db, thread="web:customer0009")
        m = desk.confirmed(db, req, model=Fake(words("Hi Omar, great news: Luxx 55ft Yacht is available. The total is AED 2,700 and the deposit is AED 1,350. Shall I send the payment details?")))
        assert m.text.startswith("Hi Omar, great news")


def test_an_arabic_customer_gets_arabic(web):
    from app import chat, desk
    from app.db import session
    with session() as db:
        chat.send(db, "web:customer0004", "كم السعر؟")
        req = new_request(db, thread="web:customer0004")
        assert req.lang == "ar"
        assert "عربون" in desk.confirmed(db, req).text and "AED 1,350" in desk.confirmed(db, req).text


# ------------------------------------------------------------------ follow-ups

def test_follow_ups_after_two_hours_and_a_day_then_stop(web):
    from app import chat, crm, desk
    from app.db import session
    from app.models import Message, Req, utcnow
    with session() as db:
        req = new_request(db, food="")
        crm.say(db, req.thread, "customer", "how much?")
        crm.say(db, req.thread, "ai", "Would you like food on board?")
        req.last_customer_at = utcnow() - timedelta(hours=1)
        assert desk.tick(db) == 0                                         # too early
        req.last_customer_at = utcnow() - timedelta(hours=2, minutes=5)
        assert desk.tick(db) == 1 and desk.tick(db) == 0                  # once
        req.last_customer_at = utcnow() - timedelta(hours=25)
        assert desk.tick(db) == 1 and desk.tick(db) == 0                  # the last one
        req.last_customer_at = utcnow() - timedelta(days=9)
        assert desk.tick(db) == 0 and req.followups == 2
        sent = list(db.scalars(select(Message).where(Message.why == "followup", Message.thread == req.thread).order_by(Message.id)))
        assert len(sent) == 2 and "food or no food" in sent[0].text and "available" not in sent[1].text.replace("availability", "")
        chat.send(db, req.thread, "sorry, still interested")              # the customer is back: the count starts again
        assert db.get(Req, req.id).followups == 0


def test_deposit_reminders_after_confirmation(web):
    from app import desk
    from app.db import session
    from app.models import utcnow
    with session() as db:
        req = new_request(db)
        desk.confirmed(db, req)
        assert desk.tick(db) == 0
        req.confirmed_at = utcnow() - timedelta(hours=4)
        assert desk.tick(db) == 1 and desk.tick(db) == 0
        req.confirmed_at = utcnow() - timedelta(hours=30)
        assert desk.tick(db) == 1 and desk.tick(db) == 0 and req.reminders == 2
        desk.deposit_received(db, req)
        req.confirmed_at = utcnow() - timedelta(days=5)
        assert desk.tick(db) == 0                                         # paid: no more reminders


def test_sample_requests_are_never_messaged_by_the_clock(web):
    from app import desk
    from app.db import session
    from app.models import Message
    with session() as db:
        before = len(list(db.scalars(select(Message))))
        assert desk.tick(db) == 0 and len(list(db.scalars(select(Message)))) == before


# ------------------------------------------------------------------ the demo data and the pages

def test_six_sample_requests_and_four_chats_fill_the_crm(user):
    d = user.get("/api/requests").json()
    rows = [x for x in d["requests"] if x["sample"]]
    assert len(rows) == 6 and {x["stage"] for x in rows} == {"new", "waiting", "confirmed", "deposit_paid", "done", "lost"}
    assert [s["name"] for s in d["stages"]] == ["New", "Waiting for owner", "Confirmed", "Deposit paid", "Done", "Lost"]
    assert all(x["price"] > 0 and x["deposit"] == round(x["price"] / 2) and x["boat_name"] for x in rows)
    chats = user.get("/api/chats").json()["chats"]
    assert len(chats) >= 4 and sum(1 for c in chats if c["sample"]) >= 4
    dash = user.get("/api/dashboard").json()
    n = dash["numbers"]
    assert n["waiting"] == 1 and n["confirmed"] == 2 and n["lost"] == 1 and n["value"] == 1100 + 10000 + 1500 and n["deposits_due"] == 550
    assert dash["boats"] and dash["todo"][0]["name"] == "Ahmed Al Mansoori"
    f = user.get("/api/followups").json()
    assert len(f["sent"]) == 3 and any(x["what"].startswith("Deposit reminder") for x in f["due"])
    notes = user.get("/api/notices").json()
    assert notes["unread"] == 1 and user.post("/api/notices/read", json={}).json()["unread"] == 0
    one = user.get(f"/api/requests/{rows[0]['id']}").json()
    assert one["messages"] or one["events"]
    # the buttons work on a sample too, so Sam can try them
    first = next(x for x in rows if x["stage"] == "new")
    x = user.post(f"/api/requests/{first['id']}/action", json={"action": "confirmed"}).json()
    assert x["stage"] == "confirmed" and "AED 1,350" in x["messages"][-1]["text"]
    assert user.post("/api/settings/samples", json={}).status_code == 200
    assert next(x for x in user.get("/api/requests").json()["requests"] if x["name"] == "Ahmed Al Mansoori")["stage"] == "new"


def test_the_enquiry_form_lands_in_the_crm_with_a_bell(user):
    body = {"id": "customer0005", "name": "Lina Form", "phone": "+971 50 123 4567", "date": day(7), "start": "17:00", "people": 20, "hours": 4, "boat": "luxx-023", "trip": "party", "notes": "Birthday"}
    r = user.post("/site/enquiry", json=body)
    assert r.status_code == 200 and "check availability with our team" in r.json()["message"]["text"] and "AED 6,400" in r.json()["message"]["text"]
    x = next(x for x in user.get("/api/requests").json()["requests"] if x["name"] == "Lina Form")
    assert (x["source"], x["people"], x["price"], x["deposit"], x["stage"]) == ("Enquiry form", 20, 6400, 3200, "new")
    assert user.get("/api/notices").json()["items"][0]["title"] == "New enquiry: Lina Form"
    assert user.post("/site/enquiry", json=body | {"people": 60}).status_code == 400          # more people than the boat takes
    assert user.post("/site/enquiry", json=body | {"date": "2020-01-01"}).status_code == 400
    assert len(user.get("/site/boats").json()["boats"]) == 25


def test_dubai_is_ready_with_its_own_boats_and_prices(user):
    from app import boats
    from app.db import session
    s = user.get("/api/settings").json()
    assert [(p["name"], p["on"], p["boats"]) for p in s["places"]] == [("Abu Dhabi", True, 25), ("Dubai", False, 0)]
    assert user.post("/api/settings/place", json={"key": "dubai", "on": True}).status_code == 400          # no boats yet
    s = user.post("/api/settings/boat", json={"place": "dubai", "name": "Marina Star 60", "guests": 18, "length_ft": 60, "per_hour": 1500, "min_hours": 2}).json()
    assert s["added"][0]["name"] == "Marina Star 60"
    with session() as db:
        assert "Marina Star 60" not in boats.fleet_text(db)               # Dubai is still off
    assert user.post("/api/settings/place", json={"key": "dubai", "on": True}).status_code == 200
    with session() as db:
        b = boats.find(db, "Marina Star 60")
        assert "Marina Star 60" in boats.fleet_text(db) and boats.quote(b, 10, 3)["total"] == 4500
    assert "Marina Star 60" in user.get("/yachts").text
    assert len(user.get("/api/fleet").json()["boats"]) == 26
    user.post("/api/settings/place", json={"key": "dubai", "on": False})
    assert "Marina Star 60" not in user.get("/yachts").text
    user.post(f"/api/settings/boat/{s['added'][0]['id']}/delete", json={})
    assert user.get("/api/settings").json()["added"] == []


def test_sam_can_write_himself_and_edit_a_request(user):
    from app.db import session
    with session() as db:
        rid = new_request(db).id
    x = user.post(f"/api/requests/{rid}/say", json={"text": "This is Sam, I will call you."}).json()
    assert x["messages"][-1]["role"] == "team"
    x = user.post(f"/api/requests/{rid}/edit", json={"hours": 4, "area": "islands"}).json()
    assert x["price"] == 4400 and x["deposit"] == 2200
    assert user.post(f"/api/requests/{rid}/edit", json={"boat": "nothing"}).status_code == 400
    assert user.post("/api/requests/99999/action", json={"action": "confirmed"}).status_code == 404


def test_the_website_form_is_tied_to_the_crm(user):
    # the live estimate on the form uses the same sums
    q = user.get("/site/quote", params={"boat": "luxx-014", "people": 12, "hours": 3, "food": "Live BBQ"}).json()
    assert (q["ok"], q["total"], q["deposit"]) == (True, 2700, 1350) and "AED 1,440 to AED 1,800" in q["food"]
    assert user.get("/site/quote", params={"boat": "luxx-006", "people": 20, "hours": 10}).json()["ok"] is False
    assert user.get("/site/quote").json()["ok"] is False
    r = user.post("/site/enquiry", json={"id": "customer0007", "name": "Noor Site", "phone": "+971501234567", "date": day(4), "start": "16:00", "people": 12, "hours": 3, "boat": "luxx-014", "trip": "sunset", "food": "Live BBQ"}).json()
    assert r["ref"].startswith("ADB-") and (r["price"], r["deposit"]) == (2700, 1350)
    x = next(x for x in user.get("/api/requests").json()["requests"] if x["name"] == "Noor Site")
    assert x["ref"] == r["ref"] and x["food"] == "Live BBQ" and x["trip"] == "sunset"
    # the customer sees the status of the request in the website chat, and it follows Sam's buttons
    assert user.get("/site/chat", params={"id": "customer0007"}).json()["status"] == {"ref": r["ref"], "stage": "new", "stage_name": "New"}
    user.post(f"/api/requests/{x['id']}/action", json={"action": "confirmed"})
    assert user.get("/site/chat", params={"id": "customer0007"}).json()["status"]["stage"] == "confirmed"
    # a card dragged in the pipeline moves without a message
    before = len(user.get(f"/api/requests/{x['id']}").json()["messages"])
    assert user.post(f"/api/requests/{x['id']}/stage", json={"stage": "done"}).json()["stage"] == "done"
    assert len(user.get(f"/api/requests/{x['id']}").json()["messages"]) == before
    assert user.post(f"/api/requests/{x['id']}/stage", json={"stage": "nowhere"}).status_code == 400
    sheet = user.get("/api/requests.csv")
    assert sheet.status_code == 200 and "Noor Site" in sheet.text and r["ref"] in sheet.text and "Reference,Status,Name" in sheet.text
    d = user.get("/api/dashboard").json()
    assert len(d["week"]) == 7 and d["week"][-1]["count"] >= 1 and d["feed"] and d["coming"]
    user.post("/api/logout", json={})
    assert user.get("/api/requests.csv").status_code == 401 and user.post(f"/api/requests/{x['id']}/stage", json={"stage": "new"}).status_code == 401
