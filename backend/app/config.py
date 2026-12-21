import os


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./growth.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@cardioailive.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")          # empty = login disabled, dev token below
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-change-me")
DEV_OPEN = os.environ.get("DEV_OPEN", "0") == "1"               # local dev: skip auth

PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8000")
# Tolerate stray spaces, quotes and trailing slashes pasted into the Render form: browsers send the origin without a slash.
CORS_ORIGINS = [o.strip().strip("\"'").rstrip("/") for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Outbound guardrails (CAN-SPAM / healthcare marketing)
SENDER_NAME = os.environ.get("SENDER_NAME", "CardioAI")
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "hello@cardioailive.com")
POSTAL_ADDRESS = os.environ.get("POSTAL_ADDRESS", "")          # required in every commercial email
DAILY_SEND_CAP = _int("DAILY_SEND_CAP", 50)
MAX_DAILY_AD_SPEND_CENTS = _int("MAX_DAILY_AD_SPEND_CENTS", 20000)
MAX_CPL_CENTS = _int("MAX_CPL_CENTS", 25000)

# Integrations (all optional; missing key = dry-run, nothing leaves the system)
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
ADS_WEBHOOK_SECRET = os.environ.get("ADS_WEBHOOK_SECRET", "")
WORKER_INTERVAL_SECONDS = _int("WORKER_INTERVAL_SECONDS", 300)
