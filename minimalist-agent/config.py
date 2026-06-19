"""
Central config. Load values from environment variables (set in Vercel dashboard).
No secrets ever live in code.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

_BASE_DIR = Path(__file__).resolve().parent


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


# ── Anthropic ─────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = _require("ANTHROPIC_API_KEY")
CLAUDE_MODEL      = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

# ── Brand ─────────────────────────────────────────────────────────────────────
BRAND_NAME           = os.getenv("BRAND_NAME", "Minimalist")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.65"))
MAX_AGENT_TURNS      = int(os.getenv("MAX_AGENT_TURNS", "8"))

# ── Knowledge base ────────────────────────────────────────────────────────────
KB_CHUNKS_PATH = os.getenv("KB_CHUNKS_PATH", str(_BASE_DIR / "kb_chunks.json"))
KB_TOP_K       = int(os.getenv("KB_TOP_K", "6"))
