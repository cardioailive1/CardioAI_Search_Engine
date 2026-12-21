import datetime as dt
from sqlalchemy import String, Integer, Text, DateTime, Boolean, ForeignKey, JSON, Float
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def now():
    return dt.datetime.utcnow()


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    tagline: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    audience: Mapped[str] = mapped_column(String(200), default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    stage: Mapped[str] = mapped_column(String(80), default="")   # honest regulatory/validation status, shown to buyers
    url: Mapped[str] = mapped_column(String(300), default="")


class Content(Base):
    __tablename__ = "content"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), default="resource")
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    url: Mapped[str] = mapped_column(String(300), default="")


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    title: Mapped[str] = mapped_column(String(160), default="")
    org: Mapped[str] = mapped_column(String(200), default="")
    org_type: Mapped[str] = mapped_column(String(60), default="")
    source: Mapped[str] = mapped_column(String(60), default="search")   # search | ads | referral | prospecting | manual
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"), nullable=True)
    interest: Mapped[str] = mapped_column(String(120), default="")      # product slug
    query: Mapped[str] = mapped_column(String(300), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    stage: Mapped[str] = mapped_column(String(30), default="new")       # new|contacted|engaged|meeting|proposal|won|lost
    score: Mapped[int] = mapped_column(Integer, default=0)
    score_reasons: Mapped[list] = mapped_column(JSON, default=list)
    consent: Mapped[bool] = mapped_column(Boolean, default=False)       # explicit opt-in to be contacted
    unsubscribed: Mapped[bool] = mapped_column(Boolean, default=False)
    value_cents: Mapped[int] = mapped_column(Integer, default=0)
    next_action: Mapped[str] = mapped_column(String(300), default="")
    last_touch: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)


class Action(Base):
    """Anything an agent wants to do that leaves the system or spends money. Sits here until approved (or auto-run if allowed)."""
    __tablename__ = "actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(40))                       # email | ad_launch | ad_pause | invoice_send | task
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected|done|blocked|dry_run
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    ref_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # campaign / invoice id
    subject: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    flags: Mapped[list] = mapped_column(JSON, default=list)             # guardrail findings
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)
    decided_by: Mapped[str] = mapped_column(String(120), default="")
    decided_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(30))                   # google | linkedin | meta
    product_slug: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(200))
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    headline: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(String(500), default="")
    daily_budget_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="proposed")  # proposed|live|paused|rejected
    spend_cents: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    leads_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(40), unique=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    customer: Mapped[str] = mapped_column(String(200))
    customer_email: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    amount_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="usd")
    issued: Mapped[dt.date] = mapped_column(default=dt.date.today)
    due: Mapped[dt.date] = mapped_column()
    status: Mapped[str] = mapped_column(String(20), default="draft")    # draft|sent|paid|void
    pay_url: Mapped[str] = mapped_column(String(400), default="")
    reminders: Mapped[list] = mapped_column(JSON, default=list)         # milestones already handled, e.g. ["-3","0","+3"]
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    paid_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)


class SearchLog(Base):
    __tablename__ = "search_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    q: Mapped[str] = mapped_column(String(300))
    results: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)


class AgentSetting(Base):
    __tablename__ = "agent_settings"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    mode: Mapped[str] = mapped_column(String(10), default="approve")    # off | approve | auto
    last_run: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_summary: Mapped[str] = mapped_column(String(400), default="")


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[dt.datetime] = mapped_column(DateTime, default=now)
    actor: Mapped[str] = mapped_column(String(80))
    event: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(String(500), default="")
