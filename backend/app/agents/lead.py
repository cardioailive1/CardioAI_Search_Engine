"""Lead agent: captures leads (search, ad clicks, referrals, licensed prospect lists), scores them, and keeps the score fresh."""
import re
import datetime as dt
from sqlalchemy import select
from ..models import Lead, Campaign, Product, now
from .. import core, guard

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLE_W = [(r"chief|cmo|cio|cto|ceo|coo|cfo|vp|vice president|head of|director", 25), (r"cardiolog|physician|md\b|clinical|medical director", 20),
          (r"actuar|analytics|data scien|informatic|quality|population health", 15), (r"manager|lead|program", 8)]
ORG_W = {"payer": 25, "health_system": 25, "digital_health": 15, "research": 10, "other": 3}
FREE_MAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "aol.com"}
SRC_W = {"referral": 15, "ads": 10, "search": 8, "prospecting": 3, "manual": 5}


def score(lead):
    s, why = 0, []
    for pat, w in ROLE_W:
        if re.search(pat, lead.title or "", re.I):
            s += w; why.append(f"role +{w}"); break
    w = ORG_W.get(lead.org_type, 0)
    if w:
        s += w; why.append(f"{lead.org_type} +{w}")
    dom = lead.email.split("@")[-1].lower()
    if dom not in FREE_MAIL:
        s += 10; why.append("work email +10")
    if lead.interest:
        s += 10; why.append("named a product +10")
    if lead.message and len(lead.message) > 40:
        s += 10; why.append("wrote a real message +10")
    sw = SRC_W.get(lead.source, 0)
    s += sw; why.append(f"source {lead.source} +{sw}")
    if lead.consent:
        s += 5; why.append("opted in +5")
    return min(s, 100), why


def capture(db, p, actor="lead"):
    """p: dict with email, name, title, org, org_type, source, interest, query, message, consent, campaign_id"""
    email = (p.get("email") or "").strip().lower()
    if not EMAIL.match(email):
        raise ValueError("a valid email is required")
    blob = " ".join(str(p.get(k, "")) for k in ("message", "query", "name", "title"))
    if guard.contains_phi(blob):
        raise ValueError("Please do not send patient identifiers (SSN, MRN, date of birth) through this form.")
    lead = db.scalar(select(Lead).where(Lead.email == email))
    created = lead is None
    if created:
        lead = Lead(email=email)
        db.add(lead)
    for k in ("name", "title", "org", "org_type", "interest", "query", "message"):
        if p.get(k):
            setattr(lead, k, str(p[k])[:1000])
    if created:
        lead.source = p.get("source") or "search"
        lead.campaign_id = p.get("campaign_id")
    lead.consent = bool(p.get("consent")) or lead.consent
    lead.score, lead.score_reasons = score(lead)
    if created and lead.campaign_id:
        c = db.get(Campaign, lead.campaign_id)
        if c:
            c.leads_count += 1
    db.flush()
    core.audit(db, actor, "lead_captured" if created else "lead_updated", f"{email} src={lead.source} score={lead.score}")
    return lead, created


def tick(db):
    db.flush()
    n = 0
    for lead in db.scalars(select(Lead).where(Lead.stage.in_(["new", "contacted", "engaged", "meeting", "proposal"]))):
        s, why = score(lead)
        if s != lead.score:
            lead.score, lead.score_reasons = s, why; n += 1
    return f"rescored {n} leads"
