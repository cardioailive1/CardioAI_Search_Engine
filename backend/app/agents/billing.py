"""Billing agent: sends invoices, reminds on a fixed ladder, escalates to a person. It never contacts a customer more than once per milestone."""
import datetime as dt
from sqlalchemy import select, func
from ..models import Invoice, Action, now
from .. import core

LADDER = [(-3, "friendly"), (0, "due"), (3, "overdue"), (7, "firm"), (14, "escalate"), (30, "collections")]
TONE = {
    "friendly": ("Invoice {n} is due in 3 days", "Hello,\n\nA quick reminder that invoice {n} ({amt}) is due on {due}. Pay online: {url}\n\nThank you."),
    "due": ("Invoice {n} is due today", "Hello,\n\nInvoice {n} ({amt}) is due today. Pay online: {url}\n\nIf you have already paid, thank you and please ignore this."),
    "overdue": ("Invoice {n} is now overdue", "Hello,\n\nInvoice {n} ({amt}) was due on {due} and has not been paid. Pay online: {url}\n\nIf something is blocking payment, reply and we will help."),
    "firm": ("Second notice: invoice {n}", "Hello,\n\nInvoice {n} ({amt}) is 7 days past due. Please pay at {url} or tell us the expected payment date."),
    "escalate": ("Final reminder: invoice {n}", "Hello,\n\nInvoice {n} ({amt}) is 14 days past due. Please pay at {url} or contact us today so we can agree a plan."),
}


def next_number(db):
    y = dt.date.today().year
    n = (db.scalar(select(func.count(Invoice.id)).where(Invoice.number.like(f"INV-{y}-%"))) or 0) + 1
    return f"INV-{y}-{n:04d}"


def create_invoice(db, customer, email, description, amount_cents, due=None, lead_id=None, terms_days=30):
    if amount_cents <= 0:
        raise ValueError("amount must be positive")
    inv = Invoice(number=next_number(db), customer=customer, customer_email=email, description=description, amount_cents=amount_cents,
                  lead_id=lead_id, due=due or dt.date.today() + dt.timedelta(days=terms_days))
    db.add(inv); db.flush()
    core.queue(db, "billing", "invoice_send", subject=f"Send {inv.number} to {customer}", body=f"{amount_cents/100:,.2f} due {inv.due}", ref_id=inv.id)
    core.audit(db, "billing", "invoice_created", inv.number)
    return inv


def mark_paid(db, inv, actor="payment"):
    if inv.status != "paid":
        inv.status, inv.paid_at = "paid", now()
        for a in db.scalars(select(Action).where(Action.ref_id == inv.id, Action.status == "pending", Action.kind == "email")):
            a.status = "rejected"; a.decided_by = "system: invoice paid"   # cancel queued reminders
        core.audit(db, actor, "invoice_paid", inv.number)


def tick(db, today=None):
    today = today or dt.date.today()
    db.flush()
    reminded = tasks = 0
    for inv in db.scalars(select(Invoice).where(Invoice.status == "sent")):
        days = (today - inv.due).days
        due_marks = [m for m, _ in LADDER if m <= days]
        if not due_marks:
            continue
        latest = max(due_marks)
        handled = list(inv.reminders)
        todo = [m for m in due_marks if str(m) not in handled]
        if not todo:
            continue
        inv.reminders = handled + [str(m) for m in due_marks if str(m) not in handled]   # older missed steps are skipped, not sent in a burst
        tone = dict(LADDER)[latest]
        amt = f"{inv.amount_cents/100:,.2f} {inv.currency.upper()}"
        if tone in TONE and str(latest) in [str(m) for m in todo]:
            subj, body = TONE[tone]
            fmt = dict(n=inv.number, amt=amt, due=f"{inv.due:%B %d, %Y}", url=inv.pay_url)
            if core.queue(db, "billing", "email", subject=subj.format(**fmt), body=body.format(**fmt), ref_id=inv.id):
                reminded += 1
        if tone in ("escalate", "collections") and not inv.escalated or tone == "collections":
            inv.escalated = True
            if core.queue(db, "billing", "task", subject=f"{'Collections review' if tone == 'collections' else 'Call the customer'}: {inv.number} ({inv.customer})",
                          body=f"{amt}, {days} days past due. A person should decide next steps.", ref_id=inv.id):
                tasks += 1
    return f"{reminded} reminders, {tasks} tasks"
