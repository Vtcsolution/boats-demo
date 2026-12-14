"""The tables. One Req per customer conversation: it is the card in the inbox and in the pipeline."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite gives times back without a zone; they are all UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def iso(dt: datetime | None) -> str:
    return aware(dt).isoformat() if dt else ""


class Base(DeclarativeBase):
    pass


def S(n: int, **kw):  # noqa: ANN201, N802
    return mapped_column(String(n), default="", **kw)


def D(**kw):  # noqa: ANN201, N802
    return mapped_column(DateTime(timezone=True), nullable=True, **kw)


STAGES = (("new", "New"), ("waiting", "Waiting for owner"), ("confirmed", "Confirmed"), ("deposit_paid", "Deposit paid"), ("done", "Done"), ("lost", "Lost"))
STAGE_NAME = dict(STAGES)


class Req(Base):
    __tablename__ = "requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = S(30)             # Website chat, Enquiry form
    lang: Mapped[str] = mapped_column(String(4), default="en")
    name: Mapped[str] = S(80)
    phone: Mapped[str] = S(30)
    people: Mapped[int] = mapped_column(Integer, default=0)
    day: Mapped[str] = S(10)                # 2026-12-20
    start: Mapped[str] = S(5)               # 16:00
    hours: Mapped[float] = mapped_column(Float, default=0)
    trip: Mapped[str] = S(20)               # party, family, fishing, sunset, other
    food: Mapped[str] = S(60)               # "No food", "Live BBQ", ...
    boat: Mapped[str] = S(40)               # slug
    area: Mapped[str] = S(12)               # corniche, islands
    notes: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(30), default="abu-dhabi")
    price: Mapped[int] = mapped_column(Integer, default=0)      # estimated, from the boat's own prices
    deposit: Mapped[int] = mapped_column(Integer, default=0)
    price_note: Mapped[str] = S(200)
    stage: Mapped[str] = mapped_column(String(14), default="new", index=True)
    ready: Mapped[bool] = mapped_column(Boolean, default=False)  # enough details to ask the owner
    tried: Mapped[str] = mapped_column(Text, default="")         # boats the owner said no to, comma separated
    followups: Mapped[int] = mapped_column(Integer, default=0)   # sent since the customer last wrote
    reminders: Mapped[int] = mapped_column(Integer, default=0)   # deposit reminders sent
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_customer_at: Mapped[datetime | None] = D()
    last_ai_at: Mapped[datetime | None] = D()
    confirmed_at: Mapped[datetime | None] = D()


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    thread: Mapped[str] = mapped_column(String(60), index=True)
    role: Mapped[str] = mapped_column(String(10))          # customer, ai, team
    kind: Mapped[str] = mapped_column(String(10), default="text")   # text, notice, boats
    text: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[str] = mapped_column(Text, default="")    # JSON for cards
    why: Mapped[str] = S(30)                               # followup, reminder, confirmed, not_available, deposit
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Event(Base):
    """History of a request: what happened and when."""
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    req_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notice(Base):
    """The bell."""
    __tablename__ = "notices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    req_id: Mapped[int] = mapped_column(Integer, default=0)
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = S(120)
    text: Mapped[str] = S(300)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Place(Base):
    """A location with its own boats and prices. Abu Dhabi is on; Dubai is ready for later."""
    __tablename__ = "places"
    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = S(60)
    on: Mapped[bool] = mapped_column(Boolean, default=False)


class Boat(Base):
    """A boat added in Settings (the Abu Dhabi fleet from the website lives in knowledge/boats.json)."""
    __tablename__ = "boats"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    place: Mapped[str] = mapped_column(String(30), index=True)
    name: Mapped[str] = S(80)
    guests: Mapped[int] = mapped_column(Integer, default=0)
    length_ft: Mapped[int] = mapped_column(Integer, default=0)
    per_hour: Mapped[int] = mapped_column(Integer, default=0)
    min_hours: Mapped[int] = mapped_column(Integer, default=2)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
