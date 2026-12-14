"""Sam's buttons, and the messages the AI sends for him: confirmed, not available, deposit received, follow-ups, deposit reminders.

Every message is written by Claude from fixed facts. If the answer misses a number (or there is no key), the plain version below is sent instead, so a customer never gets a wrong amount.
"""

import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai, boats, crm, prompts
from .config import settings
from .models import Message, Req, aware, utcnow

log = logging.getLogger("desk")
FOLLOW_AFTER = (timedelta(hours=2), timedelta(days=1))       # the customer stopped replying
REMIND_AFTER = (timedelta(hours=3), timedelta(days=1))       # confirmed, no deposit yet


def day_words(day: str) -> str:
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return day or "your date"
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"


def _hi(req: Req, ar: bool) -> str:
    first = req.name.split()[0] if req.name else ""
    return (f"مرحباً {first}،" if first else "مرحباً،") if ar else (f"Hi {first}," if first else "Hello,")


def _write(req: Req, facts: str, plain: str, must: list[str], model=None) -> str:  # noqa: ANN001
    if model is None and not ai.on():
        return plain
    try:
        r = (model or ai.client()).messages.create(model=settings().chat_model, max_tokens=400, system=prompts.writer_prompt(req.lang),
                                                   messages=[{"role": "user", "content": f"Write the message from these facts:\n{facts}"}])
        text = " ".join(b.text for b in r.content if b.type == "text").strip()
    except Exception:  # noqa: BLE001
        log.exception("message writer failed")
        return plain
    return text if text and all(m in text for m in must) and len(text) < 700 else plain


def _send(db: Session, req: Req, text: str, why: str) -> Message:
    req.last_ai_at = utcnow()
    return crm.say(db, req.thread, "ai", text, why=why)


def asked_owner(db: Session, req: Req) -> None:
    crm.move(db, req, "waiting", "Sam asked the boat owner")


def confirmed(db: Session, req: Req, model=None) -> Message:  # noqa: ANN001
    """Sam checked with the owner: the boat is free. Tell the customer and ask for the 50% deposit."""
    b = boats.find(db, req.boat, only_on=False)
    if b is None:
        raise ValueError("Choose a boat on this request first.")
    crm.price(db, req)
    ar, when = req.lang == "ar", day_words(req.day) + (f" at {req.start}" if req.start else "")
    if req.price:
        total, dep = boats.aed(req.price), boats.aed(req.deposit)
        plain = (f"{_hi(req, True)} خبر سعيد: {b['name']} متاح يوم {req.day}{' الساعة ' + req.start if req.start else ''}. الإجمالي {total}. لتأكيد الحجز يرجى دفع عربون 50% وهو {dep} بتحويل بنكي أو نقداً. هل أرسل لك تفاصيل الدفع؟" if ar else
                 f"{_hi(req, False)} good news: {b['name']} is available on {when}. The total is {total}. To confirm your booking, please pay the 50% deposit of {dep} by bank transfer or cash. Shall I send the payment details?")
        facts, must = f"- Greeting: {_hi(req, ar)}\n- {b['name']} is available on {when}, checked with the owner.\n- Total: {total}.\n- To confirm, they pay the 50% deposit: {dep}, by bank transfer or cash.\n- Ask if you should send the payment details.", [total, dep]
    else:
        plain = (f"{_hi(req, True)} خبر سعيد: {b['name']} متاح يوم {req.day}. سيرسل لك فريقنا السعر ومبلغ العربون (50%) الآن." if ar else
                 f"{_hi(req, False)} good news: {b['name']} is available on {when}. Our team will send you the price and the 50% deposit amount now.")
        facts, must = f"- Greeting: {_hi(req, ar)}\n- {b['name']} is available on {when}, checked with the owner.\n- The team sends the price and the 50% deposit amount now. Say no price.", []
    crm.move(db, req, "confirmed", "the owner said yes")
    req.confirmed_at, req.reminders = utcnow(), 0
    return _send(db, req, _write(req, facts, plain, must, model), "confirmed")


def not_available(db: Session, req: Req, model=None) -> list[Message]:  # noqa: ANN001
    """The owner said no. Offer the closest other boats and wait for the customer's choice."""
    b = boats.find(db, req.boat, only_on=False)
    tried = [x for x in req.tried.split(",") if x] + ([req.boat] if req.boat else [])
    others = [q for q in boats.suggest(db, req.people, req.hours, skip=tuple(tried)) if q["ok"]][:2]
    ar, name, when = req.lang == "ar", (b["name"] if b else "that boat"), day_words(req.day)
    if others:
        offer = " or ".join(f"{q['boat']} ({q['words']})" for q in others)
        plain = (f"{_hi(req, True)} للأسف {name} غير متاح يوم {req.day}. خيار قريب: {' أو '.join(q['boat'] + ' (' + boats.aed(q['total']) + ')' for q in others)}. هل يناسبك أحدهما؟ سأتحقق من التوفر مع فريقنا." if ar else
                 f"{_hi(req, False)} sorry, {name} is not free on {when}. A close option is {offer}. Would you like one of these? I'll check it with our team.")
        facts = f"- Greeting: {_hi(req, ar)}\n- Sorry: {name} is not free on {when}.\n- Close options: {offer}.\n- Ask which one they would like. Say you will check it with the team (do not say it is available)."
        must = [boats.aed(q["total"]) for q in others]
    else:
        plain = (f"{_hi(req, True)} للأسف {name} غير متاح يوم {req.day}. فريقنا يبحث لك عن خيار آخر وسيتواصل معك قريباً." if ar else
                 f"{_hi(req, False)} sorry, {name} is not free on {when}. Our team is looking for another option for you and will message you shortly.")
        facts, must = f"- Greeting: {_hi(req, ar)}\n- Sorry: {name} is not free on {when}.\n- The team is looking for another option and will message shortly.", []
    req.tried, req.boat = ",".join(tried), ""
    crm.price(db, req)
    crm.event(db, req, "owner", f"Owner said no to {name}. Offered: {', '.join(q['boat'] for q in others) or 'nothing yet'}")
    crm.move(db, req, "new", "waiting for the customer to choose another boat")
    out = [_send(db, req, _write(req, facts, plain, must, model), "not_available")]
    cards = [boats.card(x) for x in (boats.find(db, q["slug"]) for q in others) if x]
    if cards:
        out.append(crm.say(db, req.thread, "ai", "", "boats", {"boats": cards}))
    return out


def deposit_received(db: Session, req: Req, model=None) -> Message:  # noqa: ANN001
    b = boats.find(db, req.boat, only_on=False)
    ar, name, when = req.lang == "ar", (b["name"] if b else "your boat"), day_words(req.day) + (f" at {req.start}" if req.start else "")
    if req.price:
        dep, rest = boats.aed(req.deposit), boats.aed(req.price - req.deposit)
        plain = (f"{_hi(req, True)} شكراً لك. استلمنا العربون {dep}. حجزك مؤكد: {name} يوم {req.day}{' الساعة ' + req.start if req.start else ''}. المبلغ المتبقي {rest} يدفع قبل الرحلة. نراك على متن القارب." if ar else
                 f"{_hi(req, False)} thank you. We have received your deposit of {dep}. Your booking is confirmed: {name} on {when}. The remaining {rest} is paid before the trip. See you on board.")
        facts, must = f"- Greeting: {_hi(req, ar)}\n- Thank them: the deposit of {dep} is received.\n- The booking is confirmed: {name} on {when}.\n- The remaining {rest} is paid before the trip.", [dep, rest]
    else:
        plain = (f"{_hi(req, True)} شكراً لك. استلمنا العربون وحجزك مؤكد: {name} يوم {req.day}. نراك على متن القارب." if ar else
                 f"{_hi(req, False)} thank you. We have received your deposit. Your booking is confirmed: {name} on {when}. See you on board.")
        facts, must = f"- Greeting: {_hi(req, ar)}\n- Thank them: the deposit is received.\n- The booking is confirmed: {name} on {when}. Say no amount.", []
    crm.move(db, req, "deposit_paid", "deposit received")
    return _send(db, req, _write(req, facts, plain, must, model), "deposit")


def follow_up(db: Session, req: Req, model=None) -> Message:  # noqa: ANN001
    """The customer stopped replying: a gentle nudge. The first asks for the next detail, the second is the last."""
    ar, left = req.lang == "ar", crm.missing(req)
    if req.followups == 0:
        ask = f"tell me {left[0]}" if left else "tell me if you would like to go ahead"
        plain = (f"{_hi(req, True)} هل ما زلت تخطط لرحلتك؟ أخبرني بالتفاصيل الناقصة وسأتحقق من التوفر مع فريقنا." if ar else
                 f"{_hi(req, False)} are you still planning your trip{' on ' + day_words(req.day) if req.day else ''}? Just {ask} and I'll check availability with our team.")
        facts = f"- Greeting: {_hi(req, ar)}\n- They stopped replying about their boat trip{' on ' + day_words(req.day) if req.day else ''}.\n- Ask kindly if they are still planning it, and to {ask}.\n- Say you will check availability with the team. Do not say anything is available."
    else:
        plain = (f"{_hi(req, True)} أتواصل معك للمرة الأخيرة. إذا ما زلت ترغب بالقارب، راسلني هنا في أي وقت." if ar else
                 f"{_hi(req, False)} just checking one last time. If you still want the boat, reply here any time and I'll take care of it.")
        facts = f"- Greeting: {_hi(req, ar)}\n- Last gentle check: if they still want the boat they can reply here any time.\n- No pressure. Do not say anything is available."
    req.followups += 1
    crm.event(db, req, "followup", f"Follow-up {req.followups} sent by the AI")
    return _send(db, req, _write(req, facts, plain, [], model), "followup")


def deposit_reminder(db: Session, req: Req, model=None) -> Message:  # noqa: ANN001
    b = boats.find(db, req.boat, only_on=False)
    ar, name, dep = req.lang == "ar", (b["name"] if b else "your boat"), boats.aed(req.deposit) if req.deposit else ""
    plain = (f"{_hi(req, True)} تذكير لطيف: {name} محجوز لك مبدئياً ليوم {req.day}. لتأكيد الحجز يرجى دفع العربون{' ' + dep if dep else ''}. هل أرسل لك تفاصيل الدفع؟" if ar else
             f"{_hi(req, False)} a gentle reminder: {name} is waiting for you on {day_words(req.day)}. To confirm it, please pay the 50% deposit{' of ' + dep if dep else ''}. Shall I send the payment details?")
    facts = f"- Greeting: {_hi(req, ar)}\n- Gentle reminder: {name} on {day_words(req.day)} is confirmed with the owner but not yet secured.\n- To secure it they pay the 50% deposit{': ' + dep if dep else ''}.\n- Ask if you should send the payment details."
    req.reminders += 1
    crm.event(db, req, "reminder", f"Deposit reminder {req.reminders} sent by the AI")
    return _send(db, req, _write(req, facts, plain, [dep] if dep else [], model), "reminder")


def tick(db: Session) -> int:
    """Every few minutes: send the follow-ups and deposit reminders that are due. Sample requests are left alone."""
    now, sent = utcnow(), 0
    for req in db.scalars(select(Req).where(Req.sample.is_(False), Req.stage.in_(("new", "confirmed")))):
        if req.stage == "confirmed":
            if req.reminders < len(REMIND_AFTER) and req.confirmed_at and now - aware(req.confirmed_at) >= REMIND_AFTER[req.reminders]:
                deposit_reminder(db, req)
                sent += 1
            continue
        last = db.scalar(select(Message).where(Message.thread == req.thread, Message.kind == "text").order_by(Message.id.desc()).limit(1))
        if last is None or last.role == "customer" or not req.last_customer_at or req.followups >= len(FOLLOW_AFTER):
            continue
        if now - aware(req.last_customer_at) >= FOLLOW_AFTER[req.followups]:
            follow_up(db, req)
            sent += 1
    return sent
