"""Application configuration, loaded from environment and an optional .env file."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "C++ 代码医生"
APP_SUBTITLE = "基于 C++ 知识的代码修改和学习助手"
APP_VERSION = "1.0.0"


def _load_dotenv() -> None:
    """Tiny .env loader (no external dependency). Existing env vars win."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    try:
        lines = env_path.read_text(encoding="utf-8-sig").splitlines()
    except Exception:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


# ---- Paths ---------------------------------------------------------------
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(ROOT / "data" / "cpp_code_doctor.db")))
CASES_PATH = Path(os.environ.get("CASES_PATH", str(ROOT / "data" / "cases" / "cases.json")))
KB_DIR = Path(os.environ.get("KB_DIR", str(ROOT / "data" / "kb")))
DATA_DIR = ROOT / "data"
EVAL_DIR = DATA_DIR / "eval"
REPORT_DIR = ROOT / "report"
TMP_DIR = ROOT / "tmp"
for _p in (DB_PATH.parent, EVAL_DIR, TMP_DIR):
    _p.mkdir(parents=True, exist_ok=True)

# ---- LLM -----------------------------------------------------------------
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "deepseek").strip() or "deepseek"
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = (os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip() or "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat"
LLM_TEMPERATURE = _env_float("LLM_TEMPERATURE", 0.2)
LLM_MAX_TOKENS = _env_int("LLM_MAX_TOKENS", 3600)
LLM_TIMEOUT = _env_float("LLM_TIMEOUT", 180)
LLM_MOCK = _env_bool("LLM_MOCK", False)
# Public read-only demo mode: disable code execution and all write endpoints.
READ_ONLY_MODE = _env_bool("READ_ONLY_MODE", False)
LLM_JSON_MODE = _env_bool("LLM_JSON_MODE", True)

# ---- RAG / pipeline ------------------------------------------------------
KB_TOP_K = _env_int("KB_TOP_K", 5)
MAX_REPAIR = _env_int("MAX_REPAIR", 2)
MAX_CODE_CHARS = _env_int("MAX_CODE_CHARS", 16000)
MAX_ERROR_CHARS = _env_int("MAX_ERROR_CHARS", 4000)
MAX_BODY_BYTES = _env_int("MAX_BODY_BYTES", 300_000)

# ---- Web -----------------------------------------------------------------
APP_HOST = os.environ.get("APP_HOST", "127.0.0.1")
# Render/Railway-style platforms inject PORT; prefer explicit APP_PORT, then PORT.
APP_PORT = _env_int("APP_PORT", _env_int("PORT", 8000))
MAX_REQUESTS_PER_MINUTE = _env_int("MAX_REQUESTS_PER_MINUTE", 15)
DAILY_LLM_LIMIT = _env_int("DAILY_LLM_LIMIT", 150)
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").strip()

# ---- Human evaluation ----------------------------------------------------
REVIEW_PAGE_ENABLED = _env_bool("REVIEW_PAGE_ENABLED", True)
DEFAULT_EVALUATOR = os.environ.get("DEFAULT_EVALUATOR", "作者").strip() or "作者"
