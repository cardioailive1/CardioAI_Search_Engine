"""Closer agent: reads every open lead and says what to do next. It does not send anything itself; it writes the next action and raises tasks for people."""
import datetime as dt
from sqlalchemy import select
from ..models import Lead, Action, now
from .. import core

OPEN = ["new", "contacted", "engaged", "meeting", "proposal"]
STALL_DAYS = {"contacted": 7, "engaged": 7, "meeting": 5, "proposal": 7}


def next_action(lead):
    age = (now() - (lead.last_touch or lead.created_at)).days
    if lead.stage == "new":
        return "Send first email" if lead.score >= 40 else "Low fit: nurture only"
    if lead.stage == "contacted":
        return "Follow up" if age >= 4 else "Wait for reply"
    if lead.stage == "engaged":
        return "Book a discovery call"
    if lead.stage == "meeting":
        return "Send pilot outline and agree success metric"
    if lead.stage == "proposal":
        return "Chase decision; confirm data agreement owner"
    return ""


def tick(db):
    db.flush()
    tasks = 0
    for lead in db.scalars(select(Lead).where(Lead.stage.in_(OPEN))):
        lead.next_action = next_action(lead)
        limit = STALL_DAYS.get(lead.stage)
        age = (now() - (lead.last_touch or lead.created_at)).days
        if limit and age >= limit and lead.score >= 50:
            exists = db.scalar(select(Action.id).where(Action.kind == "task", Action.lead_id == lead.id, Action.status == "pending"))
            if not exists and core.queue(db, "closer", "task", subject=f"Stalled {lead.stage}: {lead.name or lead.email} ({lead.org})",
                                          body=f"No touch for {age} days. Score {lead.score}. Suggested: {lead.next_action}.", lead=lead):
                tasks += 1
    return f"updated next actions, {tasks} stalled-deal tasks"
