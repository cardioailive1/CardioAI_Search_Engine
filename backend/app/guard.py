"""Marketing guardrails. Outbound copy is checked before it can be queued; findings are stored on the Action so a person sees them."""
import re
from . import config

# Claims the company must not make unless it has the clearance/evidence. Matches are flagged, and "block" ones stop the send.
BLOCK = [
    (r"\bfda[- ]?(cleared|approved)\b", "Implies FDA clearance. Say what the regulatory status really is."),
    (r"\bguarantee[sd]?\b", "Guarantee language."),
    (r"\b(diagnos(e|es|is)|cures?|prevents? (heart|stroke|death))\b", "Diagnostic or treatment claim."),
    (r"\b(reduces?|lowers?|saves?) (mortality|deaths|lives)\b", "Outcome claim without evidence on file."),
    (r"\b\d{1,3}(\.\d+)?% (more )?accura", "Specific accuracy claim; cite the validation study instead."),
]
WARN = [
    (r"\b(patient|patients)\b.*\b(mrn|dob|ssn)\b", "Looks like patient identifiers in marketing copy."),
    (r"\b(ssn|social security|mrn)\b", "Possible PHI term."),
]
PHI = re.compile(r"(\b\d{3}-\d{2}-\d{4}\b|\bMRN[:# ]*\d+|\bDOB[:# ]*\d)", re.I)


def check_copy(text):
    flags, blocked = [], False
    for pat, msg in BLOCK:
        if re.search(pat, text, re.I):
            flags.append("BLOCK: " + msg)
            blocked = True
    for pat, msg in WARN:
        if re.search(pat, text, re.I | re.S):
            flags.append("WARN: " + msg)
    if not config.POSTAL_ADDRESS:
        flags.append("WARN: POSTAL_ADDRESS is not set; commercial email needs a physical address (CAN-SPAM).")
    return {"blocked": blocked, "flags": flags}


def contains_phi(text):
    return bool(PHI.search(text or ""))


def footer(unsub_url):
    addr = config.POSTAL_ADDRESS or "[postal address not configured]"
    return f"\n\n--\n{config.SENDER_NAME} · {addr}\nNot for you? Unsubscribe: {unsub_url}"
