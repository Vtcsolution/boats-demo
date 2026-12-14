"""The AI chat. The same code answers the website widget and the WhatsApp-style chat page.

The loop: read the conversation, let Claude call tools, check the answer never confirms availability, save it.
"""

import json
import logging
import re
from datetime import datetime, time, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai, boats, crm, prompts
from .config import settings
from .models import Message, Req, utcnow
from .tools import CHECK, Ctx, definitions, run

log = logging.getLogger("chat")
HISTORY = 30
MAX_STEPS = 6
MAX_TEXT = 800
ARABIC = re.compile(r"[؀-ۿ]")
THREAD = re.compile(r"^web:[A-Za-z0-9_-]{8,40}$")

# a sentence that tells the customer the boat is free or the booking is done
CLAIMS = [re.compile(p, re.I) for p in (
    r"\b(is|are|it'?s|will be)\s+(\w+\s+){0,2}available\b", r"\bavailable\s+(on|for)\s+(that|your|the|this)\b", r"\b(booking|reservation|trip|date)\s+is\s+(now\s+)?(confirmed|booked|reserved)\b",
    r"\b(i have|i've|we have|we've|i|we)\s+(just\s+)?(booked|reserved|confirmed|held)\b", r"\byou(’|')?re (all )?(booked|confirmed|set)\b", r"\b(is|are)\s+(booked|reserved|held)\s+for you\b",
    r"(القارب|اليخت|هو|هي)\s*(متاح|متوفر)", r"تم\s*(تأكيد|حجز)", r"حجزك\s*مؤكد")]
SAFE = re.compile(r"\b(check|checks|checking|checked|if|whether|once|after|subject to|not|cannot|can't|don't|unless|until)\b|أتحقق|تحقق|إذا|اذا|بعد|حتى|لا\s", re.I)


def guard(words: str, stage: str, lang: str = "en") -> str:
    """Take out any sentence that confirms availability or a booking before Sam has done so, and say the team will check."""
    if stage in ("confirmed", "deposit_paid", "done") or not words:
        return words
    keep, cut = [], False
    for part in re.split(r"(?<=[.!?؟\n])\s+", words):
        if any(c.search(part) for c in CLAIMS) and not SAFE.search(part):
            cut = True
        else:
            keep.append(part)
    if not cut:
        return words
    check = prompts.CHECK_AR if lang == "ar" else CHECK
    text = " ".join(keep).strip()
    return text if check in text else (text + " " + check).strip()


def _history(db: Session, thread: str) -> list[dict]:
    rows = list(db.scalars(select(Message).where(Message.thread == thread, Message.kind == "text").order_by(Message.id.desc()).limit(HISTORY)))[::-1]
    out: list[dict] = []
    for m in rows:
        role = "user" if m.role == "customer" else "assistant"
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n" + m.text
        else:
            out.append({"role": role, "content": m.text})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def _tools() -> list[dict]:
    return [{"name": t["name"], "description": t["description"], "input_schema": {"type": "object", "properties": t["properties"], "required": t["required"]}} for t in definitions()]


def _note(db: Session, req: Req) -> str:
    b = boats.find(db, req.boat, only_on=False) if req.boat else None
    know = [("Name", req.name), ("Phone", req.phone), ("People", req.people or ""), ("Date", req.day), ("Start time", req.start), ("Hours", f"{req.hours:g}" if req.hours else ""),
            ("Trip type", req.trip), ("Food", req.food), ("Boat chosen", b["name"] if b else ""), ("Estimated price", boats.aed(req.price) if req.price else ""),
            ("50% deposit", boats.aed(req.deposit) if req.deposit else "")]
    lines = [f"- {k}: {v or 'not known yet'}" for k, v in know]
    return "## This customer\n" + "\n".join(lines) + f"\n- Status: {prompts.STATUS[req.stage]}\n"


def think(db: Session, req: Req, ctx: Ctx, model=None, seen: list | None = None) -> str:  # noqa: ANN001
    messages = _history(db, req.thread)
    if not messages:
        return ""
    system = prompts.chat_prompt(boats.now().strftime("%A %d %B %Y, %H:%M"), boats.fleet_text(db), boats.faq(), _note(db, req))
    model = model or ai.client()
    words = ""
    for _ in range(MAX_STEPS):
        r = model.messages.create(model=settings().chat_model, max_tokens=900, system=system, tools=_tools(), messages=messages)
        content, calls = [], []
        for block in r.content:
            if block.type == "text":
                content.append({"type": "text", "text": block.text})
                words = block.text.strip() or words
            elif block.type == "tool_use":
                content.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
                calls.append(block)
        if r.stop_reason != "tool_use" or not calls:
            break
        messages.append({"role": "assistant", "content": content})
        results = []
        for c in calls:
            out = run(db, ctx, c.name, c.input if isinstance(c.input, dict) else {})
            if seen is not None:
                seen.append(out)
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": json.dumps(out, ensure_ascii=False, default=str)})
        messages.append({"role": "user", "content": results})
        words = ""
    return words


def replies_today(db: Session) -> int:
    start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    return db.scalar(select(func.count(Message.id)).where(Message.role == "ai", Message.kind == "text", Message.created_at >= start)) or 0


def req_for(db: Session, thread: str, source: str = "Website chat") -> Req:
    """The request of a conversation. A first message makes a new card in the pipeline."""
    req = crm.by_thread(db, thread)
    if req is None:
        req = Req(thread=thread, source=source)
        db.add(req)
        db.flush()
        crm.event(db, req, "start", f"First message, from the {source.lower()}")
    return req


def send(db: Session, thread: str, text: str, source: str = "Website chat", model=None, seen: list | None = None) -> list[Message]:  # noqa: ANN001
    """Save the customer's message, run the AI, and return every new line (theirs, the answer, any photo cards)."""
    text = text.strip()[:MAX_TEXT]
    req = req_for(db, thread, source)
    req.last_customer_at, req.followups, req.updated_at = utcnow(), 0, utcnow()
    if ARABIC.search(text):
        req.lang = "ar"
    elif re.search(r"[A-Za-z]{3}", text):
        req.lang = "en"
    out = [crm.say(db, thread, "customer", text)]
    if req.stage in ("waiting", "confirmed", "deposit_paid"):
        crm.notify(db, req, "message", f"{crm.who(req)} wrote", text[:200])
    if req.stage == "lost":
        crm.move(db, req, "new", "the customer wrote again")
    if (not ai.on() and model is None) or replies_today(db) >= settings().ai_replies_per_day:
        return out + [crm.say(db, thread, "ai", prompts.OFFLINE, "notice")]
    ctx = Ctx(thread=thread, req_id=req.id)
    try:
        words = guard(think(db, req, ctx, model, seen), req.stage, req.lang)
    except Exception:  # noqa: BLE001 - a model outage must never lose the customer's message
        log.exception("chat failed for thread %s", thread[:12])
        words = ""
    out.append(crm.say(db, thread, "ai", words) if words else crm.say(db, thread, "ai", prompts.SORRY, "notice"))
    for card in ctx.cards:
        out.append(crm.say(db, thread, "ai", "", card["kind"], card["data"]))
    if words:
        req.last_ai_at = utcnow()
    return out
