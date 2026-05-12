# =====================================================================
# config.py  —  Central config loader
# All other files import from here instead of reading env vars directly.
# =====================================================================

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file (works locally; on cloud just set env vars directly)
load_dotenv()

def _require(key: str) -> str:
    """Get an env var or raise a clear error if it's missing."""
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"Missing required environment variable: {key}\n"
            f"Add it to your .env file. See .env.example for reference."
        )
    return val

# ── API Keys ──────────────────────────────────────────────────────
GROQ_API_KEY    = _require("GROQ_API_KEY")
RAPIDAPI_KEY    = _require("RAPIDAPI_KEY")
ASSEMBLYAI_KEY  = _require("ASSEMBLYAI_KEY")

# ── App Config ────────────────────────────────────────────────────
RECRUITER_PIN   = os.getenv("RECRUITER_PIN", "demo2024")   # fallback for dev

# ── Paths ─────────────────────────────────────────────────────────
# Resolves relative to this config.py file, so it works on any machine
_PROJECT_ROOT = Path(__file__).parent
CSV_FOLDER    = os.getenv("CSV_FOLDER", "csv")
BASE_PATH     = _PROJECT_ROOT / CSV_FOLDER
