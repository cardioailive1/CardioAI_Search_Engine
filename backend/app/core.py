"""Shared plumbing: audit trail, per-agent autonomy, the action queue (approve / auto-run) and the guardrails around it."""
import datetime as dt
from sqlalchemy import select, func
from . import config, guard, adapters
from .models import Audit, AgentSetting, Action, Lead, Campaign, Invoice, now

MODES = ("off", "approve", "auto")
ALWAYS_HUMAN = {"ad_launch"}          # spending money for the first time is never automatic


def audit(db, actor, event, detail=""):
    db.add(Audit(actor=actor, event=event, detail=detail[:500]))


def mode(db, agent):
    s = db.get(AgentSetting, agent)
    return s.mode if s else "approve"


def sent_today(db):
    start = dt.datetime.combine(dt.date.today(), dt.time.min)
    return db.scalar(select(func.count(Action.id)).where(Action.kind == "email", Action.status.in_(["done", "dry_run"]), Action.decided_at >= start)) or 0


def live_budget(db):
    return db.scalar(select(func.coalesce(func.sum(Campaign.daily_budget_cents), 0)).where(Campaign.status == "live")) or 0


def queue(db, agent, kind, subject="", body="", lead=None, ref_id=None, autoable=True):
    """Queue an action. Returns the Action, or None if the agent is switched off."""
    m = mode(db, agent)
    if m == "off":
        return None
    flags, status = [], "pending"
    if kind == "email":
        res = guard.check_copy(subject + "\n" + body)
        flags = res["flags"]
        if res["blocked"]:
            status = "blocked"
        if lead is not None and lead.unsubscribed:
            flags.append("BLOCK: recipient has unsubscribed")
            status = "blocked"
    a = Action(agent=agent, kind=kind, subject=subject, body=body, lead_id=lead.id if lead else None, ref_id=ref_id, flags=flags, status=status)
    db.add(a)
    db.flush()
    audit(db, agent, f"queued:{kind}", f"#{a.id} {subject[:80]} {'(blocked)' if status == 'blocked' else ''}")
    if status == "pending" and m == "auto" and autoable and kind not in ALWAYS_HUMAN:
        execute(db, a, actor=f"{agent}:auto")
    return a


def execute(db, a, actor):
    """Do the thing. Every branch re-checks the rules at execution time, because state may have changed since queueing."""
    if a.status not in ("pending", "approved"):
        return a
    a.decided_by, a.decided_at = actor, now()
    if a.kind == "email":
        lead = db.get(Lead, a.lead_id) if a.lead_id else None
        to = lead.email if lead else None
        if a.ref_id and not to:                       # invoice reminders carry the invoice id
            inv = db.get(Invoice, a.ref_id)
            to = inv.customer_email if inv else None
        if lead and lead.unsubscribed:
            a.status = "blocked"; a.flags = a.flags + ["BLOCK: recipient has unsubscribed"]
        elif not to:
            a.status = "blocked"; a.flags = a.flags + ["BLOCK: no recipient address"]
        elif sent_today(db) >= config.DAILY_SEND_CAP:
            a.status = "pending"; a.flags = [f for f in a.flags if "daily send cap" not in f] + ["Held: daily send cap reached, retry tomorrow"]
            a.decided_by, a.decided_at = "", None
        else:
            body = a.body + (guard.footer(f"{config.PUBLIC_URL}/api/unsubscribe?e={lead.email}") if lead else "")
            r = adapters.send_email(to, a.subject, body)
            a.status = "dry_run" if r.get("dry_run") else ("done" if r["ok"] else "blocked")
            if lead and a.status in ("done", "dry_run"):
                lead.last_touch = now()
                if lead.stage == "new":
                    lead.stage = "contacted"
    elif a.kind == "ad_launch":
        c = db.get(Campaign, a.ref_id)
        if c is None or c.status == "live":
            a.status = "blocked"
        elif live_budget(db) + c.daily_budget_cents > config.MAX_DAILY_AD_SPEND_CENTS:
            a.status = "blocked"; a.flags = a.flags + ["BLOCK: would exceed MAX_DAILY_AD_SPEND_CENTS"]
        else:
            adapters.ads_push(c, "launch"); c.status = "live"; a.status = "done"
    elif a.kind == "ad_pause":
        c = db.get(Campaign, a.ref_id)
        if c:
            adapters.ads_push(c, "pause"); c.status = "paused"
        a.status = "done"
    elif a.kind == "invoice_send":
        inv = db.get(Invoice, a.ref_id)
        if inv is None or inv.status not in ("draft", "sent"):
            a.status = "blocked"
        else:
            inv.pay_url = inv.pay_url or adapters.create_pay_link(inv)
            inv.status = "sent"
            body = f"Hello,\n\nInvoice {inv.number} for {inv.amount_cents/100:,.2f} {inv.currency.upper()} ({inv.description}) is due {inv.due:%B %d, %Y}.\nPay online: {inv.pay_url}\n\nThank you."
            r = adapters.send_email(inv.customer_email, f"Invoice {inv.number} from {config.SENDER_NAME}", body + guard.footer(f"{config.PUBLIC_URL}/api/unsubscribe?e={inv.customer_email}"))
            a.status = "dry_run" if r.get("dry_run") else "done"
    else:                                              # task: a note for a person; approving just acknowledges it
        a.status = "done"
    audit(db, actor, f"executed:{a.kind}", f"#{a.id} -> {a.status}")
    return a


def decide(db, action_id, approve, actor):
    a = db.get(Action, action_id)
    if a is None:
        return None
    if not approve:
        a.status, a.decided_by, a.decided_at = "rejected", actor, now()
        audit(db, actor, "rejected", f"#{a.id}")
        return a
    if a.status == "blocked":
        return a                                       # blocked items cannot be approved; edit and requeue instead
    a.status = "approved"
    return execute(db, a, actor)
