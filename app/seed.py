"""Sample bookings so the demo looks alive: 6 requests and 4 chats, made fresh every day around today's date. No real person, no real booking."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import boats, crm
from .desk import day_words
from .models import Event, Message, Notice, Req, utcnow
from .tools import CHECK


def _wipe(db: Session) -> None:
    ids = list(db.scalars(select(Req.id).where(Req.sample.is_(True))))
    if ids:
        db.execute(delete(Event).where(Event.req_id.in_(ids)))
    db.execute(delete(Message).where(Message.thread.like("sample:%")))
    db.execute(delete(Notice).where(Notice.sample.is_(True)))
    db.execute(delete(Req).where(Req.sample.is_(True)))
    db.flush()


def _req(db: Session, n: int, ago_h: float, stage: str, in_days: int, **f) -> Req:  # noqa: ANN003
    now = utcnow()
    r = Req(thread=f"sample:{n}", sample=True, stage=stage, ready=True, day=(boats.now().date() + timedelta(days=in_days)).isoformat(),
            created_at=now - timedelta(hours=ago_h), updated_at=now - timedelta(hours=max(0.2, ago_h - 1)), last_customer_at=now - timedelta(hours=max(0.3, ago_h - 0.5)), **f)
    db.add(r)
    db.flush()
    crm.price(db, r)
    return r


def _chat(db: Session, r: Req, lines: list[tuple], ago_h: float) -> None:
    t = utcnow() - timedelta(hours=ago_h)
    for i, line in enumerate(lines):
        role, text = line[0], line[1]
        why = line[2] if len(line) > 2 else ""
        gap = timedelta(hours=float(line[3])) if len(line) > 3 else timedelta(minutes=1.5 * i)
        db.add(Message(thread=r.thread, role=role, text=text, why=why, created_at=t + gap))
    db.flush()


def _events(db: Session, r: Req, rows: list[tuple]) -> None:
    for hours_ago, kind, text in rows:
        db.add(Event(req_id=r.id, kind=kind, text=text, created_at=utcnow() - timedelta(hours=hours_ago)))


def make(db: Session) -> None:
    _wipe(db)
    A = boats.aed
    # 1. new: a sunset cruise, all details in, waiting for Sam to ask the owner
    r1 = _req(db, 1, 1.2, "new", 3, name="Ahmed Al Mansoori", phone="+971500000101", people=12, start="16:30", hours=3, trip="sunset", food="No food", boat="luxx-014", area="corniche", source="Website chat")
    _chat(db, r1, [("customer", "Hi, is the 55ft yacht available this weekend?"),
                   ("ai", f"Hello, thanks for your message. {CHECK} How many people will be on board?"),
                   ("customer", "12 people, for sunset"), ("ai", "Lovely. Which date, and what time would you like to start?"),
                   ("customer", f"{day_words(r1.day)}, around 4:30pm, 3 hours"),
                   ("ai", f"Luxx 55ft Yacht takes up to 15 guests. Around the Corniche it is AED 900 per hour, so 3 hours is {A(r1.price)}. Would you like food on board, or no food?"),
                   ("customer", "No food. I'm Ahmed, 050 000 0101"),
                   ("ai", f"Thank you, Ahmed. A 50% deposit of {A(r1.deposit)} confirms the booking once the boat is checked. {CHECK}")], 1.2)
    _events(db, r1, [(1.2, "start", "First message, from the website chat"), (0.9, "request", "Booking request saved by the AI")])
    # 2. waiting for owner: a birthday party with BBQ
    r2 = _req(db, 2, 5, "waiting", 6, name="Sarah Thompson", phone="+971500000102", people=25, start="17:00", hours=4, trip="party", food="Live BBQ", boat="luxx-023", source="Website chat")
    _chat(db, r2, [("customer", "How much for a birthday party on a yacht? We are 25"),
                   ("ai", "Happy to help with the party. Which date, and what time would you like to start?"),
                   ("customer", f"{day_words(r2.day)} at 5pm, 4 hours"),
                   ("ai", f"For 25 guests I suggest Luxx White 66: AED 1,600 per hour with a 4 hour minimum, so {A(r2.price)} for 4 hours. It comes with a water slide and trampoline. Would you like food on board?"),
                   ("customer", "Yes BBQ please. Sarah, 050 000 0102"),
                   ("ai", f"Live BBQ is AED 120 to AED 150 per person, on top of the boat. A 50% deposit of {A(r2.deposit)} confirms the booking. {CHECK}")], 5)
    _events(db, r2, [(5, "start", "First message, from the website chat"), (4.7, "request", "Booking request saved by the AI"), (4.2, "stage", "Moved to Waiting for owner: Sam asked the boat owner")])
    # 3. confirmed, in Arabic: deposit reminder already sent
    r3 = _req(db, 3, 9, "confirmed", 4, name="خالد الحمادي", phone="+971500000103", people=10, start="09:00", hours=2, trip="family", food="No food", boat="luxx-025", lang="ar", source="Website chat")
    r3.confirmed_at, r3.reminders = utcnow() - timedelta(hours=5), 1
    _chat(db, r3, [("customer", "السلام عليكم، كم سعر القارب لعائلة ١٠ أشخاص؟"),
                   ("ai", f"وعليكم السلام. Luxx Blue يتسع حتى 10 أشخاص بسعر AED 550 للساعة والحد الأدنى ساعتان، أي {A(r3.price)}. ما التاريخ ووقت البداية؟"),
                   ("customer", f"{r3.day} الساعة ٩ صباحاً، ساعتين، بدون طعام. خالد 0500000103"),
                   ("ai", f"شكراً خالد. عربون 50% وهو {A(r3.deposit)} يؤكد الحجز. سأتحقق من التوفر مع فريقنا وأؤكد لك قريباً."),
                   ("ai", f"مرحباً خالد، خبر سعيد: Luxx Blue متاح يوم {r3.day} الساعة 09:00. الإجمالي {A(r3.price)}. لتأكيد الحجز يرجى دفع عربون 50% وهو {A(r3.deposit)} بتحويل بنكي أو نقداً. هل أرسل لك تفاصيل الدفع؟", "confirmed", 4),
                   ("ai", f"مرحباً خالد، تذكير لطيف: Luxx Blue محجوز لك مبدئياً ليوم {r3.day}. لتأكيد الحجز يرجى دفع العربون {A(r3.deposit)}. هل أرسل لك تفاصيل الدفع؟", "reminder", 7)], 9)
    _events(db, r3, [(9, "start", "First message, from the website chat"), (8.6, "request", "Booking request saved by the AI"), (5, "stage", "Moved to Confirmed: the owner said yes"), (2, "reminder", "Deposit reminder 1 sent by the AI")])
    # 4. deposit paid: catamaran package
    r4 = _req(db, 4, 30, "deposit_paid", 9, name="Priya Nair", phone="+971500000104", people=18, start="15:00", hours=5, trip="family", food="Buffet", boat="luxx-013", source="Website chat")
    _chat(db, r4, [("customer", "Do you have a catamaran for 18 people?"),
                   ("ai", f"Yes, Luxx Catamaran 48 takes up to 20 guests. It is a 5-hour package: {A(r4.price)} for 15 to 20 people, with 1 hour of jet ski and a floating pool. Which date would you like?"),
                   ("customer", f"{day_words(r4.day)}, 3pm. Buffet too. Priya 050 000 0104"),
                   ("ai", f"Buffet is AED 150 to AED 250 per person, on top of the boat. A 50% deposit of {A(r4.deposit)} confirms the booking. {CHECK}"),
                   ("ai", f"Hi Priya, good news: Luxx Catamaran 48 is available on {day_words(r4.day)} at 15:00. The total is {A(r4.price)}. To confirm your booking, please pay the 50% deposit of {A(r4.deposit)} by bank transfer or cash. Shall I send the payment details?", "confirmed", 3),
                   ("customer", "Paid by transfer just now", "", 20),
                   ("ai", f"Hi Priya, thank you. We have received your deposit of {A(r4.deposit)}. Your booking is confirmed: Luxx Catamaran 48 on {day_words(r4.day)} at 15:00. The remaining {A(r4.price - r4.deposit)} is paid before the trip. See you on board.", "deposit", 21)], 30)
    _events(db, r4, [(30, "start", "First message, from the website chat"), (29.5, "request", "Booking request saved by the AI"), (27, "stage", "Moved to Confirmed: the owner said yes"), (9, "stage", "Moved to Deposit paid: deposit received")])
    # 5. done: fishing on the speedboat, came from the enquiry form
    r5 = _req(db, 5, 150, "done", -2, name="James Carter", phone="+971500000105", people=6, start="06:30", hours=3, trip="fishing", food="No food", boat="luxx-017", source="Enquiry form", notes="Morning fishing, own rods.")
    _events(db, r5, [(150, "start", "Enquiry form on the website"), (148, "stage", "Moved to Confirmed: the owner said yes"), (140, "stage", "Moved to Deposit paid: deposit received"), (40, "stage", "Moved to Done: trip finished")])
    # 6. lost: stopped replying after two follow-ups
    r6 = _req(db, 6, 70, "lost", 12, name="Fatima Al Zaabi", phone="+971500000106", people=40, start="18:00", hours=3, trip="party", food="", boat="luxx-022", source="Website chat", notes="Stopped replying.")
    r6.followups = 2
    _chat(db, r6, [("customer", "price for 40 people party boat?"),
                   ("ai", f"For 40 guests I suggest Luxx BB Houseboat: AED 1,250 per hour for up to 40 people with a 3 hour minimum, so {A(r6.price)}. Which date are you planning?"),
                   ("customer", f"{day_words(r6.day)} evening"),
                   ("ai", "Thank you. Would you like food on board, or no food?"),
                   ("ai", f"Hello, are you still planning your trip on {day_words(r6.day)}? Just tell me food or no food and I'll check availability with our team.", "followup", 2.1),
                   ("ai", "Hello, just checking one last time. If you still want the boat, reply here any time and I'll take care of it.", "followup", 24.2)], 70)
    _events(db, r6, [(70, "start", "First message, from the website chat"), (67.9, "followup", "Follow-up 1 sent by the AI"), (45.8, "followup", "Follow-up 2 sent by the AI"), (20, "stage", "Moved to Lost: no reply")])
    for r, kind, title, text, hours, read in ((r1, "request", "New booking request: Ahmed Al Mansoori", "12 people, 3 hours, sunset", 0.9, False), (r4, "message", "Priya Nair wrote", "Paid by transfer just now", 10, True),
                                              (r2, "request", "New booking request: Sarah Thompson", "25 people, 4 hours, party", 4.7, True)):
        db.add(Notice(req_id=r.id, kind=kind, title=title, text=text, read=read, sample=True, created_at=utcnow() - timedelta(hours=hours)))
    db.flush()


def seed(db: Session, force: bool = False) -> bool:
    """Make the samples once a day (Abu Dhabi time)."""
    boats.places(db)
    today = boats.now().date().isoformat()
    if not force and crm.stored(db, "seed_day") == today:
        return False
    make(db)
    crm.store(db, "seed_day", today)
    return True
