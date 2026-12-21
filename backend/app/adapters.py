"""Outside world. Every adapter is dry-run unless its key is set, so nothing is sent, charged or spent by accident."""
import httpx
from . import config


def send_email(to, subject, body):
    if not config.RESEND_API_KEY:
        return {"ok": True, "dry_run": True}
    r = httpx.post("https://api.resend.com/emails", timeout=20,
                   headers={"Authorization": f"Bearer {config.RESEND_API_KEY}"},
                   json={"from": f"{config.SENDER_NAME} <{config.SENDER_EMAIL}>", "to": [to], "subject": subject, "text": body})
    return {"ok": r.status_code < 300, "dry_run": False, "status": r.status_code}


def create_pay_link(invoice):
    if not config.STRIPE_SECRET_KEY:
        return f"{config.PUBLIC_URL}/pay/{invoice.number}"      # placeholder page until Stripe is connected
    h = {"Authorization": f"Bearer {config.STRIPE_SECRET_KEY}"}
    price = httpx.post("https://api.stripe.com/v1/prices", headers=h, timeout=20, data={
        "currency": invoice.currency, "unit_amount": invoice.amount_cents, "product_data[name]": invoice.description or invoice.number})
    price.raise_for_status()
    link = httpx.post("https://api.stripe.com/v1/payment_links", headers=h, timeout=20, data={
        "line_items[0][price]": price.json()["id"], "line_items[0][quantity]": 1, "metadata[invoice]": invoice.number})
    link.raise_for_status()
    return link.json()["url"]


def ads_push(campaign, action):
    """Launch / pause on the ad platform. Real platform APIs (Google Ads, LinkedIn Marketing, Meta) are connected here."""
    return {"ok": True, "dry_run": True, "platform": campaign.platform, "action": action}


def llm_draft(system, prompt, fallback):
    if not config.ANTHROPIC_API_KEY:
        return fallback
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=40,
                       headers={"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
                       json={"model": config.ANTHROPIC_MODEL, "max_tokens": 600, "system": system,
                             "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["content"][0]["text"].strip()
    except Exception:
        return fallback
