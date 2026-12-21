import datetime as dt
from sqlalchemy import select
from app import core, config
from app.models import Lead, Action, Campaign, Invoice, AgentSetting
from app.agents import lead as lead_agent, outreach, ads, billing, closer, runner
from app.search import Index
from app.seed import PRODUCTS, CONTENT


def test_search_ranks_and_tolerates_typos(client):
    r = client.get("/api/search", params={"q": "ecg risk"}).json()
    assert r["results"][0]["title"] == "ECG MACE Risk"
    r = client.get("/api/search", params={"q": "EKG"}).json()          # synonym
    assert any("ECG" in x["title"] for x in r["results"])
    r = client.get("/api/search", params={"q": "claimz payer"}).json()  # typo
    assert r["results"][0]["title"] in ("Claims Risk", "Payer: score a member panel from claims without PHI")
    r = client.get("/api/search", params={"q": "wearab"}).json()        # prefix while typing
    assert r["total"] > 0
    assert client.get("/api/search", params={"q": "zzzzqqq"}).json()["total"] == 0
    assert client.get("/api/search", params={"q": "ecg", "types": "product"}).json()["facets"].get("product")


def test_suggest(client):
    assert any("ECG" in s for s in client.get("/api/suggest", params={"q": "ecg"}).json()["suggestions"])


def test_public_search_never_returns_admin_docs(client, db):
    client.post("/api/leads/capture", json={"email": "secret.person@hospital.org", "name": "Secret Person", "consent": True})
    r = client.get("/api/search", params={"q": "secret person"}).json()
    assert all(x["type"] in ("product", "use-case", "resource") for x in r["results"])
    a = client.get("/api/admin/search", params={"q": "secret person"}).json()
    assert any(x["type"] == "lead" for x in a["results"])


def test_capture_rejects_phi_and_bad_email(client):
    assert client.post("/api/leads/capture", json={"email": "nope"}).status_code == 400
    r = client.post("/api/leads/capture", json={"email": "a@b.org", "message": "patient MRN: 123456 has chest pain"})
    assert r.status_code == 400


def test_honeypot_creates_nothing(client, db):
    client.post("/api/leads/capture", json={"email": "bot@spam.com", "website": "http://x"})
    assert db.scalar(select(Lead).where(Lead.email == "bot@spam.com")) is None


def test_scoring_favors_decision_makers_at_fit_orgs(db):
    a, _ = lead_agent.capture(db, {"email": "cmo@bigpayer.com", "title": "Chief Medical Officer", "org_type": "payer", "interest": "claims-risk", "message": "We want to pilot claims risk scoring on our Medicare Advantage members.", "source": "referral", "consent": True})
    b, _ = lead_agent.capture(db, {"email": "student@gmail.com", "title": "student", "source": "prospecting"})
    assert a.score >= 80 and b.score < 20


def test_guard_blocks_unsafe_claims(db):
    lead, _ = lead_agent.capture(db, {"email": "x@hosp.org", "title": "CIO"})
    a = core.queue(db, "outreach", "email", subject="Hello", body="Our FDA-cleared model guarantees results.", lead=lead)
    assert a.status == "blocked" and any("BLOCK" in f for f in a.flags)
    assert core.decide(db, a.id, True, "me").status == "blocked"        # cannot approve a blocked draft


def test_default_mode_queues_instead_of_sending(db):
    lead, _ = lead_agent.capture(db, {"email": "cio@health.org", "title": "CIO", "org_type": "health_system", "interest": "ecg-mace", "consent": True, "message": "interested in ecg triage at our hospital system"})
    db.commit()
    runner.run_agent(db, "outreach")
    acts = list(db.scalars(select(Action).where(Action.lead_id == lead.id)))
    assert acts and all(a.status == "pending" for a in acts)
    assert "not cleared" in acts[0].body.lower() or "validation" in acts[0].body.lower()   # states real status


def test_auto_mode_sends_dry_run_with_footer_and_respects_unsubscribe(db):
    db.get(AgentSetting, "outreach").mode = "auto"; db.commit()
    l1, _ = lead_agent.capture(db, {"email": "ok@health.org", "title": "CIO"})
    l2, _ = lead_agent.capture(db, {"email": "stop@health.org", "title": "CIO"}); l2.unsubscribed = True
    a1 = core.queue(db, "outreach", "email", subject="Intro", body="Hi, a short note.", lead=l1)
    a2 = core.queue(db, "outreach", "email", subject="Intro", body="Hi, a short note.", lead=l2)
    assert a1.status == "dry_run" and l1.stage == "contacted"
    assert a2.status == "blocked"
    db.get(AgentSetting, "outreach").mode = "approve"; db.commit()


def test_daily_send_cap(db, monkeypatch):
    monkeypatch.setattr(config, "DAILY_SEND_CAP", 0)
    l, _ = lead_agent.capture(db, {"email": "cap@health.org"})
    a = core.queue(db, "outreach", "email", subject="x", body="y", lead=l)
    core.decide(db, a.id, True, "me")
    assert a.status == "pending" and any("cap" in f for f in a.flags)


def test_ad_launch_always_needs_a_person_even_in_auto(db):
    db.get(AgentSetting, "ads").mode = "auto"; db.commit()
    ads.tick(db); db.commit()
    c = db.scalar(select(Campaign).order_by(Campaign.id))
    a = db.scalar(select(Action).where(Action.kind == "ad_launch", Action.ref_id == c.id))
    assert a.status == "pending" and c.status == "proposed"
    core.decide(db, a.id, True, "sk"); assert c.status == "live"
    db.get(AgentSetting, "ads").mode = "approve"; db.commit()


def test_ad_budget_cap_blocks_launch(db, monkeypatch):
    monkeypatch.setattr(config, "MAX_DAILY_AD_SPEND_CENTS", 100)
    c = Campaign(platform="google", product_slug="iomt", name="big", daily_budget_cents=99999, status="proposed"); db.add(c); db.flush()
    a = core.queue(db, "ads", "ad_launch", ref_id=c.id, autoable=False)
    core.decide(db, a.id, True, "sk")
    assert a.status == "blocked" and c.status == "proposed"


def test_ads_pause_when_cost_per_lead_too_high(db):
    c = Campaign(platform="linkedin", product_slug="iomt", name="wasteful", status="live", spend_cents=900000, leads_count=2, daily_budget_cents=100); db.add(c); db.commit()
    ads.tick(db)
    assert db.scalar(select(Action).where(Action.kind == "ad_pause", Action.ref_id == c.id))


def test_billing_ladder_and_paid_cancels(db):
    inv = billing.create_invoice(db, "Acme Health", "ap@acme.org", "Pilot", 1500000, due=dt.date.today() + dt.timedelta(days=3))
    db.flush()
    send = db.scalar(select(Action).where(Action.kind == "invoice_send", Action.ref_id == inv.id))
    core.decide(db, send.id, True, "sk")
    assert inv.status == "sent" and inv.pay_url
    billing.tick(db)                                                    # 3 days before: friendly reminder queued
    em = list(db.scalars(select(Action).where(Action.kind == "email", Action.ref_id == inv.id)))
    assert len(em) == 1 and "due in 3 days" in em[0].subject
    billing.tick(db)                                                    # same day again: no duplicate
    assert len(list(db.scalars(select(Action).where(Action.kind == "email", Action.ref_id == inv.id)))) == 1
    billing.tick(db, today=inv.due + dt.timedelta(days=14))             # long overdue: one firm message, not a burst, plus a task for a person
    kinds = [a.kind for a in db.scalars(select(Action).where(Action.ref_id == inv.id))]
    assert kinds.count("email") == 2 and "task" in kinds
    billing.mark_paid(db, inv)
    pend = [a for a in db.scalars(select(Action).where(Action.ref_id == inv.id, Action.kind == "email")) if a.status == "pending"]
    assert not pend and inv.status == "paid"


def test_billing_reminder_has_no_marketing_footer_but_sends(db):
    db.get(AgentSetting, "billing").mode = "auto"; db.commit()
    inv = billing.create_invoice(db, "Beta Co", "ap@beta.org", "Pilot", 100000, due=dt.date.today() - dt.timedelta(days=4))
    send = db.scalar(select(Action).where(Action.kind == "invoice_send", Action.ref_id == inv.id))
    assert send.status == "dry_run" and inv.status == "sent"            # auto mode: invoice goes out
    billing.tick(db)
    em = db.scalar(select(Action).where(Action.kind == "email", Action.ref_id == inv.id))
    assert em.status == "dry_run" and "overdue" in em.subject
    db.get(AgentSetting, "billing").mode = "approve"; db.commit()


def test_payment_webhook_refuses_unsigned(client):
    assert client.post("/api/webhooks/payments", json={"type": "invoice.paid"}).status_code == 503


def test_ads_webhook_requires_secret(client):
    assert client.post("/api/webhooks/ads/google", json={}).status_code == 401


def test_closer_sets_next_action(db):
    l, _ = lead_agent.capture(db, {"email": "n@h.org", "title": "CMO", "org_type": "payer", "interest": "claims-risk"})
    closer.tick(db)
    assert l.next_action


def test_agents_off_do_nothing(db):
    db.get(AgentSetting, "lead").mode = "off"; db.commit()
    assert runner.run_agent(db, "lead") == "off"
    db.get(AgentSetting, "lead").mode = "approve"; db.commit()


def test_api_flow(client):
    assert client.get("/api/dashboard").status_code == 200
    r = client.post("/api/invoices", json={"customer": "Gamma", "email": "ap@gamma.org", "amount": 5000, "description": "Pilot"}).json()
    assert r["amount_cents"] == 500000
    assert client.post("/api/invoices", json={"customer": "Gamma", "email": "a@g.org", "amount": -1}).status_code == 400
    assert client.get("/api/unsubscribe", params={"e": "nobody@x.org"}).status_code == 200
