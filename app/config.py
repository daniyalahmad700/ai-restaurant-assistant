from __future__ import annotations

import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"
DB_PATH = BASE_DIR / "orders.db"

# Load variables from .env in the project root (never override real env vars).
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()

ADMIN_COOKIE_NAME = "admin_session"
# Demo-grade session token derived from the password. No password is hardcoded.
ADMIN_COOKIE_VALUE = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest() if ADMIN_PASSWORD else ""

SESSION_COOKIE_MAX_AGE = 60 * 60 * 8  # 8 hours


def admin_is_configured() -> bool:
    return bool(ADMIN_PASSWORD)
