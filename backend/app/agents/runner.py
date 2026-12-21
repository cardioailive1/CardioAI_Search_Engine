from sqlalchemy import select
from ..models import AgentSetting, now
from .. import core
from . import lead, outreach, ads, closer, billing

AGENTS = {"lead": lead.tick, "outreach": outreach.tick, "ads": ads.tick, "closer": closer.tick, "billing": billing.tick}


def run_agent(db, name):
    s = db.get(AgentSetting, name)
    if s is None or s.mode == "off":
        return "off"
    try:
        summary = AGENTS[name](db)
        db.commit()
    except Exception as e:                       # one agent failing must not stop the others
        db.rollback()
        summary = f"error: {type(e).__name__}: {e}"[:300]
        core.audit(db, name, "agent_error", summary)
    s = db.get(AgentSetting, name)
    s.last_run, s.last_summary = now(), summary
    db.commit()
    return summary


def run_all(db):
    return {n: run_agent(db, n) for n in AGENTS}
