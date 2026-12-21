import hmac, hashlib, time, datetime as dt
from collections import defaultdict, Counter
from fastapi import FastAPI, Depends, HTTPException, Request, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import jwt
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from . import config, core
from .db import Base, engine, get_db, SessionLocal
from .models import Product, Content, Lead, Action, Campaign, Invoice, SearchLog, AgentSetting, Audit, now
from .search import Index
from .seed import seed
from .agents import lead as lead_agent, billing, runner

app = FastAPI(title="CardioAI Search Engine", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)


# ---------------- auth -----------------
class Login(BaseModel):
    email: str
    password: str


def make_token(email):
    return jwt.encode({"sub": email, "exp": int(time.time()) + 12 * 3600}, config.JWT_SECRET, algorithm="HS256")


@app.post("/api/auth/login")
def login(b: Login):
    ok = config.ADMIN_PASSWORD and hmac.compare_digest(b.password, config.ADMIN_PASSWORD) and b.email.lower() == config.ADMIN_EMAIL.lower()
    if not ok:
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(b.email), "email": b.email}


def admin(authorization: str = Header(default="")):
    if config.DEV_OPEN:
        return "dev"
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in required")
    try:
        return jwt.decode(authorization[7:], config.JWT_SECRET, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired")


# ---------------- search -----------------
_cache = {"at": 0, "idx": None}


def public_docs(db):
    docs = [dict(id=f"p{p.id}", type="product", title=p.name, body=f"{p.tagline} {p.description}", tags=p.tags, url=p.url, scope="public",
                 extra={"stage": p.stage, "audience": p.audience, "slug": p.slug}) for p in db.scalars(select(Product))]
    docs += [dict(id=f"c{c.id}", type=c.kind, title=c.title, body=c.body, tags=c.tags, url=c.url, scope="public", extra={}) for c in db.scalars(select(Content))]
    return docs


def admin_docs(db):
    d = public_docs(db)
    d += [dict(id=f"l{l.id}", type="lead", title=l.name or l.email, body=f"{l.org} {l.title} {l.message} {l.query}", tags=[l.stage, l.source, l.interest], url=f"/leads/{l.id}", scope="admin", extra={"score": l.score}) for l in db.scalars(select(Lead))]
    d += [dict(id=f"i{i.id}", type="invoice", title=i.number, body=f"{i.customer} {i.description}", tags=[i.status], url=f"/billing/{i.id}", scope="admin", extra={}) for i in db.scalars(select(Invoice))]
    d += [dict(id=f"m{c.id}", type="campaign", title=c.name, body=" ".join(c.keywords), tags=[c.platform, c.status], url=f"/ads/{c.id}", scope="admin", extra={}) for c in db.scalars(select(Campaign))]
    return d


def pub_index(db):
    if _cache["idx"] is None or time.time() - _cache["at"] > 30:
        _cache["idx"], _cache["at"] = Index(public_docs(db)), time.time()
    return _cache["idx"]


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/search")
def search(q: str = Query("", max_length=200), types: str = "", limit: int = 10, offset: int = 0, db: Session = Depends(get_db)):
    q = q.strip()
    if not q:
        return {"query": "", "total": 0, "facets": {}, "results": [], "did_you_mean": None}
    res = pub_index(db).search(q, "public", [t for t in types.split(",") if t] or None, min(limit, 25), max(offset, 0))
    db.add(SearchLog(q=q[:300], results=res["total"]))
    db.commit()
    return res


@app.get("/api/suggest")
def suggest(q: str = Query("", max_length=100), db: Session = Depends(get_db)):
    return {"suggestions": pub_index(db).suggest(q)}


@app.get("/api/products")
def products(db: Session = Depends(get_db)):
    return [dict(slug=p.slug, name=p.name, tagline=p.tagline, audience=p.audience, tags=p.tags, stage=p.stage) for p in db.scalars(select(Product))]


@app.get("/api/admin/search")
def admin_search(q: str, types: str = "", limit: int = 15, db: Session = Depends(get_db), who=Depends(admin)):
    return Index(admin_docs(db)).search(q, "admin", [t for t in types.split(",") if t] or None, min(limit, 50))


# ---------------- lead capture (public) -----------------
_hits = defaultdict(list)


class Capture(BaseModel):
    email: str
    name: str = ""
    title: str = ""
    org: str = ""
    org_type: str = ""
    interest: str = ""
    query: str = ""
    message: str = ""
    consent: bool = False
    website: str = ""        # honeypot: real people leave it empty


@app.post("/api/leads/capture")
def capture(b: Capture, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "?"
    _hits[ip] = [t for t in _hits[ip] if time.time() - t < 3600]
    if len(_hits[ip]) >= 10:
        raise HTTPException(429, "Too many requests, try later")
    _hits[ip].append(time.time())
    if b.website:
        return {"ok": True}
    try:
        lead, created = lead_agent.capture(db, {**b.model_dump(), "source": "search"})
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True, "message": "Thanks. We will be in touch."}


@app.get("/api/unsubscribe", response_class=HTMLResponse)
def unsubscribe(e: str, db: Session = Depends(get_db)):
    lead = db.scalar(select(Lead).where(Lead.email == e.strip().lower()))
    if lead:
        lead.unsubscribed = True
        for a in db.scalars(select(Action).where(Action.lead_id == lead.id, Action.status == "pending")):
            a.status, a.decided_by = "rejected", "system: unsubscribed"
        core.audit(db, "system", "unsubscribed", lead.email)
        db.commit()
    return "<html><body style='font-family:sans-serif;padding:40px'><h2>You are unsubscribed.</h2><p>You will not receive more marketing email from us.</p></body></html>"


@app.get("/pay/{number}", response_class=HTMLResponse)
def pay_page(number: str, db: Session = Depends(get_db)):
    """Landing page for the invoice link while Stripe is not connected. With Stripe connected the link goes to a Stripe payment link instead."""
    inv = db.scalar(select(Invoice).where(Invoice.number == number))
    if not inv:
        raise HTTPException(404)
    from html import escape
    state = "Paid. Thank you." if inv.status == "paid" else f"Due {inv.due:%B %d, %Y}"
    return (f"<html><body style='font-family:sans-serif;max-width:480px;margin:10vh auto;padding:0 20px'><h2>Invoice {escape(inv.number)}</h2>"
            f"<p><b>{inv.amount_cents/100:,.2f} {inv.currency.upper()}</b> · {escape(inv.description)}</p><p>{state}</p>"
            f"<p style='color:#555'>Online card payment is being set up. Please reply to the invoice email and we will send payment details.</p></body></html>")


# ---------------- webhooks -----------------
@app.post("/api/webhooks/ads/{platform}")
async def ads_webhook(platform: str, request: Request, db: Session = Depends(get_db), x_webhook_secret: str = Header(default="")):
    if not config.ADS_WEBHOOK_SECRET or not hmac.compare_digest(x_webhook_secret, config.ADS_WEBHOOK_SECRET):
        raise HTTPException(401, "bad secret")
    p = await request.json()
    c = db.get(Campaign, p.get("campaign_id")) if p.get("campaign_id") else None
    if c:
        c.spend_cents = int(p.get("spend_cents", c.spend_cents)); c.clicks = int(p.get("clicks", c.clicks))
    if p.get("lead"):
        try:
            lead_agent.capture(db, {**p["lead"], "source": "ads", "campaign_id": c.id if c else None}, actor=f"ads:{platform}")
        except ValueError as e:
            db.rollback(); raise HTTPException(400, str(e))
    db.commit()
    return {"ok": True}


@app.post("/api/webhooks/payments")
async def pay_webhook(request: Request, db: Session = Depends(get_db), stripe_signature: str = Header(default="")):
    raw = await request.body()
    if config.STRIPE_WEBHOOK_SECRET:
        try:
            parts = dict(x.split("=", 1) for x in stripe_signature.split(","))
            expected = hmac.new(config.STRIPE_WEBHOOK_SECRET.encode(), f"{parts['t']}.".encode() + raw, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, parts.get("v1", "")) or abs(time.time() - int(parts["t"])) > 600:
                raise ValueError
        except Exception:
            raise HTTPException(400, "bad signature")
    else:
        raise HTTPException(503, "STRIPE_WEBHOOK_SECRET not set; refusing unsigned payment events")
    ev = (await request.json())
    if ev.get("type") in ("checkout.session.completed", "invoice.paid", "payment_intent.succeeded"):
        num = ((ev.get("data") or {}).get("object") or {}).get("metadata", {}).get("invoice")
        inv = db.scalar(select(Invoice).where(Invoice.number == num)) if num else None
        if inv:
            billing.mark_paid(db, inv); db.commit()
    return {"ok": True}


# ---------------- admin -----------------
def lead_out(l):
    return dict(id=l.id, email=l.email, name=l.name, title=l.title, org=l.org, org_type=l.org_type, source=l.source, interest=l.interest,
                stage=l.stage, score=l.score, reasons=l.score_reasons, next_action=l.next_action, value_cents=l.value_cents,
                unsubscribed=l.unsubscribed, created_at=l.created_at.isoformat(), message=l.message)


@app.get("/api/leads")
def leads(stage: str = "", db: Session = Depends(get_db), who=Depends(admin)):
    q = select(Lead).order_by(Lead.score.desc(), Lead.created_at.desc()).limit(500)
    if stage:
        q = q.where(Lead.stage == stage)
    return [lead_out(l) for l in db.scalars(q)]


class LeadPatch(BaseModel):
    stage: str | None = None
    value_cents: int | None = None


STAGES = ["new", "contacted", "engaged", "meeting", "proposal", "won", "lost"]


@app.patch("/api/leads/{lid}")
def patch_lead(lid: int, b: LeadPatch, db: Session = Depends(get_db), who=Depends(admin)):
    l = db.get(Lead, lid)
    if not l:
        raise HTTPException(404)
    if b.stage:
        if b.stage not in STAGES:
            raise HTTPException(400, "bad stage")
        core.audit(db, who, "stage", f"{l.email}: {l.stage}->{b.stage}"); l.stage = b.stage; l.last_touch = now()
    if b.value_cents is not None:
        l.value_cents = max(0, b.value_cents)
    db.commit()
    return lead_out(l)


def action_out(a, db):
    l = db.get(Lead, a.lead_id) if a.lead_id else None
    return dict(id=a.id, agent=a.agent, kind=a.kind, status=a.status, subject=a.subject, body=a.body, flags=a.flags,
                lead=(l.name or l.email) if l else None, created_at=a.created_at.isoformat(), decided_by=a.decided_by)


@app.get("/api/actions")
def actions(status: str = "pending", db: Session = Depends(get_db), who=Depends(admin)):
    q = select(Action).order_by(Action.id.desc()).limit(200)
    if status != "all":
        q = q.where(Action.status == status)
    return [action_out(a, db) for a in db.scalars(q)]


@app.post("/api/actions/{aid}/{verb}")
def decide(aid: int, verb: str, db: Session = Depends(get_db), who=Depends(admin)):
    if verb not in ("approve", "reject"):
        raise HTTPException(404)
    a = core.decide(db, aid, verb == "approve", who)
    if a is None:
        raise HTTPException(404)
    db.commit()
    return action_out(a, db)


@app.get("/api/campaigns")
def campaigns(db: Session = Depends(get_db), who=Depends(admin)):
    return [dict(id=c.id, platform=c.platform, name=c.name, product=c.product_slug, keywords=c.keywords, daily_budget_cents=c.daily_budget_cents, status=c.status,
                 spend_cents=c.spend_cents, clicks=c.clicks, leads=c.leads_count, cpl_cents=(c.spend_cents // c.leads_count if c.leads_count else None)) for c in db.scalars(select(Campaign).order_by(Campaign.id.desc()))]


class InvoiceIn(BaseModel):
    customer: str
    email: str
    description: str = ""
    amount: float
    terms_days: int = 30
    lead_id: int | None = None


def inv_out(i):
    days = (dt.date.today() - i.due).days
    return dict(id=i.id, number=i.number, customer=i.customer, email=i.customer_email, description=i.description, amount_cents=i.amount_cents, currency=i.currency,
                issued=i.issued.isoformat(), due=i.due.isoformat(), status=i.status, overdue_days=max(days, 0) if i.status == "sent" else 0, pay_url=i.pay_url, escalated=i.escalated)


@app.get("/api/invoices")
def invoices(db: Session = Depends(get_db), who=Depends(admin)):
    return [inv_out(i) for i in db.scalars(select(Invoice).order_by(Invoice.due))]


@app.post("/api/invoices")
def new_invoice(b: InvoiceIn, db: Session = Depends(get_db), who=Depends(admin)):
    try:
        inv = billing.create_invoice(db, b.customer, b.email, b.description, round(b.amount * 100), lead_id=b.lead_id, terms_days=b.terms_days)
    except ValueError as e:
        raise HTTPException(400, str(e))
    db.commit()
    return inv_out(inv)


@app.post("/api/invoices/{iid}/paid")
def invoice_paid(iid: int, db: Session = Depends(get_db), who=Depends(admin)):
    inv = db.get(Invoice, iid)
    if not inv:
        raise HTTPException(404)
    billing.mark_paid(db, inv, actor=who); db.commit()
    return inv_out(inv)


class ModeIn(BaseModel):
    mode: str


@app.get("/api/agents")
def agents(db: Session = Depends(get_db), who=Depends(admin)):
    return [dict(name=s.name, mode=s.mode, last_run=s.last_run.isoformat() if s.last_run else None, last_summary=s.last_summary) for s in db.scalars(select(AgentSetting))]


@app.patch("/api/agents/{name}")
def set_mode(name: str, b: ModeIn, db: Session = Depends(get_db), who=Depends(admin)):
    s = db.get(AgentSetting, name)
    if not s or b.mode not in core.MODES:
        raise HTTPException(400, "bad agent or mode")
    core.audit(db, who, "mode", f"{name}: {s.mode}->{b.mode}"); s.mode = b.mode; db.commit()
    return {"name": name, "mode": s.mode}


@app.post("/api/agents/{name}/run")
def run_now(name: str, db: Session = Depends(get_db), who=Depends(admin)):
    if name not in runner.AGENTS:
        raise HTTPException(404)
    return {"summary": runner.run_agent(db, name)}


@app.get("/api/audit")
def audit_log(db: Session = Depends(get_db), who=Depends(admin)):
    return [dict(at=a.at.isoformat(), actor=a.actor, event=a.event, detail=a.detail) for a in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(150))]


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), who=Depends(admin)):
    ls = list(db.scalars(select(Lead)))
    by_stage, by_source = Counter(l.stage for l in ls), Counter(l.source for l in ls)
    inv = list(db.scalars(select(Invoice)))
    sent = [i for i in inv if i.status == "sent"]
    overdue = [i for i in sent if i.due < dt.date.today()]
    cs = list(db.scalars(select(Campaign)))
    spend, cl = sum(c.spend_cents for c in cs), sum(c.leads_count for c in cs)
    week = now() - dt.timedelta(days=7)
    logs = list(db.scalars(select(SearchLog).where(SearchLog.at >= week)))
    top = Counter(s.q.lower() for s in logs).most_common(8)
    zero = Counter(s.q.lower() for s in logs if s.results == 0).most_common(8)
    return dict(
        leads=dict(total=len(ls), hot=sum(1 for l in ls if l.score >= 70 and l.stage not in ("won", "lost")), by_stage={s: by_stage.get(s, 0) for s in STAGES}, by_source=dict(by_source),
                   new_7d=sum(1 for l in ls if l.created_at >= week)),
        pipeline_cents=sum(l.value_cents for l in ls if l.stage in ("meeting", "proposal")), won_cents=sum(l.value_cents for l in ls if l.stage == "won"),
        billing=dict(outstanding_cents=sum(i.amount_cents for i in sent), overdue_cents=sum(i.amount_cents for i in overdue), overdue_count=len(overdue),
                     paid_cents=sum(i.amount_cents for i in inv if i.status == "paid")),
        ads=dict(spend_cents=spend, leads=cl, cpl_cents=(spend // cl if cl else None), live=sum(1 for c in cs if c.status == "live"), daily_budget_cents=core.live_budget(db), cap_cents=config.MAX_DAILY_AD_SPEND_CENTS),
        search=dict(searches_7d=len(logs), top=top, zero_results=zero),
        pending_actions=db.scalar(select(func.count(Action.id)).where(Action.status == "pending")) or 0,
        outbound=dict(sent_today=core.sent_today(db), cap=config.DAILY_SEND_CAP, live_sending=bool(config.RESEND_API_KEY), live_payments=bool(config.STRIPE_SECRET_KEY)),
    )
