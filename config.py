"""Central configuration for the Procurement Assistant."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)  # auto-create on Streamlit Cloud

load_dotenv(BASE_DIR / ".env")


def _secret(key: str, default: str = "") -> str:
    """st.secrets (Streamlit Cloud) → os.getenv (local .env) → default."""
    try:
        import streamlit as st  # noqa: PLC0415
        val = st.secrets.get(key)
        if val:
            return str(val)
    except Exception:  # noqa: BLE001
        pass
    return os.getenv(key, default)


GROQ_API_KEY = _secret("GROQ_API_KEY", "").replace("\n", "").replace("\r", "").replace(" ", "").strip()
GROQ_MODEL = _secret("GROQ_MODEL", "openai/gpt-oss-120b")
SENDER_NAME = _secret("SENDER_NAME", "Abuzar Rashid")
SENDER_COMPANY = _secret("SENDER_COMPANY", "Abdullah Traders")
WEBMAIL_URL = _secret("WEBMAIL_URL", "https://rc.ds.network/")

# IMAP inbox monitoring (supplier reply notifications)
IMAP_HOST     = _secret("IMAP_HOST", "")
IMAP_PORT     = int(_secret("IMAP_PORT", "993"))
IMAP_USER     = _secret("IMAP_USER", "")
IMAP_PASSWORD = _secret("IMAP_PASSWORD", "")          # never printed / logged
IMAP_USE_SSL  = _secret("IMAP_USE_SSL", "true").lower() != "false"
IMAP_MAILBOX  = _secret("IMAP_MAILBOX", "INBOX")

MAX_EXTRACT_ATTEMPTS = 2        # first try + one guided retry (protects the Groq token cap)
MAX_RATE_LIMIT_WAIT_S = 90      # waits longer than this mean a daily cap: stop, don't loop
MAX_INPUT_CHARS = 12_000        # trim very long inputs before sending to the LLM

# Lower-case alias -> canonical brand name
BRAND_ALIASES = {
    "siemens": "Siemens",
    "eaton": "Eaton",
    "danfoss": "Danfoss",
    "gf": "GF+",
    "gf+": "GF+",
    "gf piping": "GF+",
    "gf piping systems": "GF+",
    "georg fischer": "GF+",
    "georg fischer piping systems": "GF+",
    "pall": "PALL Corporation",
    "pall corp": "PALL Corporation",
    "pall corporation": "PALL Corporation",
    "schneider": "Schneider Electric",
    "schneider electric": "Schneider Electric",
    "minimax": "Minimax",
}

COMPANY_FILE = DATA_DIR / "company.json"
COMPANY_EXAMPLE_FILE = DATA_DIR / "company.example.json"
SUPPLIERS_FILE = DATA_DIR / "suppliers.csv"
RFQ_LOG_FILE = OUTPUT_DIR / "rfq_log.csv"
QUOTES_FILE = OUTPUT_DIR / "quotes.csv"
_BANNED_REAL = DATA_DIR / "banned_terms.txt"
_BANNED_EXAMPLE = DATA_DIR / "banned_terms.example.txt"
DEFAULT_BANNED_FILE = _BANNED_REAL if _BANNED_REAL.exists() else _BANNED_EXAMPLE


def load_banned_terms(path: Path | None = None) -> list[str]:
    """End-client / project names that must never appear in an outgoing RFQ."""
    path = path or DEFAULT_BANNED_FILE
    if not path.exists():
        return []
    terms = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            terms.append(line)
    return terms


def load_company(path: Path | None = None) -> dict:
    """Company details printed on RFQ forms. Private file first, example as fallback."""
    import json

    path = path or (COMPANY_FILE if COMPANY_FILE.exists() else COMPANY_EXAMPLE_FILE)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # Always prefer SENDER_COMPANY from env/secrets over whatever is in the JSON file
    # This ensures Streamlit Cloud secrets override the example file defaults
    live_company = _secret("SENDER_COMPANY", "") or SENDER_COMPANY or "Abdullah Traders"
    data["name"] = live_company
    for key in ("address", "phone", "email", "ntn", "strn", "ship_to"):
        data.setdefault(key, "")
    if not data.get("address"):
        data["address"] = "12/A Block E Phase 1 Muhaffiz Town, Canal Bank, Lahore, PAKISTAN"
    if not data.get("ship_to"):
        data["ship_to"] = "12/ A Block E Phase 1 Muhaffiz town Canal Bank Lahore. Abdullah Traders, Lahore, Pakistan"
    if not data.get("phone") or data.get("phone") == "+92 300 0000000":
        data["phone"] = _secret("SENDER_PHONE", "") or "+92 300 4766329"
    if not data.get("email"):
        data["email"] = IMAP_USER or "sales@abdullah-traders.com.pk"
    data.setdefault("accent", "#EA7424")
    # Recompute logo_text from the final name (important after name override)
    data["logo_text"] = "".join(w[0] for w in data["name"].split()[:2]).upper() or "AT"
    return data
