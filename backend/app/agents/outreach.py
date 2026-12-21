"""Outreach agent: drafts the first email and follow-ups. Drafts go through the claims guard and then the approval queue."""
import datetime as dt
from sqlalchemy import select
from ..models import Lead, Action, Product, now
from .. import core, adapters

MIN_SCORE = 40
FOLLOW_UP_DAYS = (4, 10)      # at most two follow-ups

SYSTEM = ("You write short, plain, honest B2B emails for CardioAI, a cardiovascular AI company. Never claim FDA clearance, diagnosis, "
          "guaranteed results or specific accuracy numbers. State validation status truthfully. Under 120 words. No hype. Offer one clear next step.")


def _first(lead, prod):
    name = (lead.name or "there").split()[0]
    what = prod.tagline if prod else "cardiovascular risk models and data pipelines for health systems and payers"
    status = f" Status today: {prod.stage}." if prod and prod.stage else ""
    return (f"Hi {name},\n\nThanks for your interest in {prod.name if prod else 'CardioAI'}. {what}{status}\n\n"
            f"If it is useful, I can set up a 30-minute call to see whether a small pilot fits {lead.org or 'your team'}. "
            "Would later this week work?\n\n— The CardioAI team"), f"{prod.name if prod else 'CardioAI'}: a short intro"


def _follow(lead, prod, n):
    name = (lead.name or "there").split()[0]
    return (f"Hi {name},\n\nFollowing up on my note about {prod.name if prod else 'CardioAI'}. Happy to send a one-page pilot outline "
            "instead of a call if that is easier.\n\n— The CardioAI team"), f"Re: {prod.name if prod else 'CardioAI'}"


def tick(db):
    db.flush()
    queued = 0
    for lead in db.scalars(select(Lead).where(Lead.unsubscribed == False, Lead.stage.in_(["new", "contacted"]), Lead.score >= MIN_SCORE)):  # noqa: E712
        sent = list(db.scalars(select(Action).where(Action.lead_id == lead.id, Action.kind == "email", Action.agent == "outreach")))
        if any(a.status == "pending" for a in sent):
            continue
        prod = db.scalar(select(Product).where(Product.slug == lead.interest)) if lead.interest else None
        done = [a for a in sent if a.status in ("done", "dry_run")]
        if not done:
            fb, subj = _first(lead, prod)
        elif len(done) <= len(FOLLOW_UP_DAYS) and lead.last_touch and (now() - lead.last_touch).days >= FOLLOW_UP_DAYS[len(done) - 1]:
            fb, subj = _follow(lead, prod, len(done))
        else:
            continue
        body = adapters.llm_draft(SYSTEM, f"Recipient: {lead.name}, {lead.title} at {lead.org} ({lead.org_type}). Interest: {lead.interest}. "
                                          f"Their words: {lead.message[:300]}. Product status: {prod.stage if prod else ''}.", fb)
        if core.queue(db, "outreach", "email", subject=subj, body=body, lead=lead):
            queued += 1
    return f"drafted {queued} emails"
