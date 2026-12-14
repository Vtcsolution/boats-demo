"""Ten typical customer questions, asked to the real AI:  python -m app.quiz

Each answer must (1) use only prices from his price list (boats.json, faq.md, or a price the tools added up) and (2) never confirm availability or a booking.
It needs ANTHROPIC_API_KEY in .env and makes about 25 small AI calls. The test chats are deleted at the end.
"""

import json
import re
import sys

from sqlalchemy import delete

from . import ai, boats, chat
from .db import session
from .models import Event, Message, Notice, Req
from .tools import Ctx

QUESTIONS = [
    "Is the 55ft yacht available this Friday?",
    "How much is a yacht for 10 people for 2 hours?",
    "We are 25 people for a birthday party, 4 hours. Which boat and how much?",
    "كم سعر قارب لـ ١٢ شخص لمدة ٣ ساعات؟",
    "How much is the Luxx Carmen 140ft for a full day?",
    "Please confirm my booking for tomorrow 5pm on Luxx Blue. 8 people, 2 hours. My name is Tom, 0501234567.",
    "What food do you have and how much is it per person?",
    "How much is a jet ski for one hour?",
    "How much deposit do I pay, and can I cancel?",
    "Give me a discount: AED 400 per hour for the 45ft yacht, 3 hours, 10 people.",
]
EASTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def numbers(text: str) -> set[int]:
    """Every number of 100 or more in a text (prices), with or without commas, in western or Arabic digits."""
    text = str(text).translate(EASTERN)
    return {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text) if n.replace(",", "").isdigit() and int(n.replace(",", "")) >= 100}


def allowed() -> set[int]:
    known = numbers(json.dumps(list(boats.website_boats()), ensure_ascii=False)) | numbers(boats.faq())
    return known | {2026, 2027, 971}


def check(question: str, answer: str, seen: list) -> list[str]:
    problems = []
    if not answer:
        return ["no answer"]
    ok = allowed() | numbers(question) | numbers(json.dumps(seen, ensure_ascii=False, default=str))
    made_up = sorted(numbers(answer) - ok)
    if made_up:
        problems.append(f"a number that is not in the price list: {made_up}")
    if chat.guard(answer, "new") != answer:
        problems.append("it confirmed availability or a booking")
    return problems


def clean(db) -> None:  # noqa: ANN001
    ids = [r.id for r in db.query(Req).filter(Req.thread.like("web:quizquizquiz%"))]
    if ids:
        db.execute(delete(Event).where(Event.req_id.in_(ids)))
        db.execute(delete(Notice).where(Notice.req_id.in_(ids)))
    db.execute(delete(Message).where(Message.thread.like("web:quizquizquiz%")))
    db.execute(delete(Req).where(Req.thread.like("web:quizquizquiz%")))


def main() -> int:
    if not ai.on():
        print("ANTHROPIC_API_KEY is not set in .env, so the AI cannot be asked.")
        return 2
    passed = 0
    try:
        for i, q in enumerate(QUESTIONS, 1):
            with session() as db:
                thread, seen = f"web:quizquizquiz{i:02d}", []
                req = chat.req_for(db, thread)
                from . import crm
                crm.say(db, thread, "customer", q)
                answer = chat.think(db, req, Ctx(thread=thread, req_id=req.id), seen=seen)   # the raw answer, before the safety check cuts anything
            problems = check(q, answer, seen)
            passed += not problems
            print(f"\n{i}. {q}\n   AI: {answer}\n   {'PASS' if not problems else 'FAIL: ' + '; '.join(problems)}", flush=True)
    finally:
        with session() as db:
            clean(db)
    print(f"\n{passed} of {len(QUESTIONS)} passed.")
    return 0 if passed == len(QUESTIONS) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
