"""Ads agent: turns real search demand into campaign proposals, watches cost per lead, pauses waste. Launching always needs a person."""
from collections import Counter
from sqlalchemy import select
import datetime as dt
from ..models import Campaign, Product, SearchLog, now
from .. import core, config

PLATFORMS = ("google", "linkedin")
MAX_PROPOSALS_PER_RUN = 3     # keep the approval queue readable; the rest follow on later runs
DEFAULT_BUDGET = 5000   # $50/day proposed per campaign
B2B_NOTE = "Targets professional roles and organizations only. No health-condition or personal-attribute targeting."


def top_queries(db, days=30, n=40):
    since = now() - dt.timedelta(days=days)
    c = Counter(q.lower().strip() for q in db.scalars(select(SearchLog.q).where(SearchLog.at >= since)) if len(q) > 2)
    return [q for q, _ in c.most_common(n)]


def tick(db):
    db.flush()
    prods = list(db.scalars(select(Product)))
    queries = top_queries(db)
    existing = {(c.platform, c.product_slug) for c in db.scalars(select(Campaign)) if c.status != "rejected"}
    proposed = 0
    for p in prods:
        for plat in PLATFORMS:
            if (plat, p.slug) in existing or proposed >= MAX_PROPOSALS_PER_RUN:
                continue
            kw = list(dict.fromkeys([t for t in p.tags if len(t) > 3][:6] + [q for q in queries if any(t in q for t in p.tags)][:6]))
            budget = min(DEFAULT_BUDGET, max(config.MAX_DAILY_AD_SPEND_CENTS - core.live_budget(db), 0))
            c = Campaign(platform=plat, product_slug=p.slug, name=f"{p.name} · {plat.title()}", keywords=kw,
                         headline=p.name + ": " + p.tagline[:60], body=(p.tagline + " " + B2B_NOTE)[:300], daily_budget_cents=budget, status="proposed")
            db.add(c); db.flush()
            core.queue(db, "ads", "ad_launch", subject=f"Launch {c.name} at ${budget/100:.0f}/day", body=f"Keywords: {', '.join(kw)}\n{c.body}", ref_id=c.id, autoable=False)
            proposed += 1
    paused = 0
    for c in db.scalars(select(Campaign).where(Campaign.status == "live")):
        cpl = c.spend_cents / c.leads_count if c.leads_count else None
        waste = (cpl is not None and cpl > config.MAX_CPL_CENTS) or (c.leads_count == 0 and c.spend_cents >= 3 * config.MAX_CPL_CENTS)
        if waste and core.queue(db, "ads", "ad_pause", subject=f"Pause {c.name}", body=f"Spend ${c.spend_cents/100:.0f}, leads {c.leads_count}, cost per lead limit ${config.MAX_CPL_CENTS/100:.0f}", ref_id=c.id):
            paused += 1
    return f"proposed {proposed} campaigns, flagged {paused} for pause"
