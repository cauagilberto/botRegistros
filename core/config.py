import os
import json
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
ENV_FILE = RAIZ / ".env"

load_dotenv(ENV_FILE, override=True)

ERROS: list[str] = []

def _env(*nomes: str) -> str:
    for nome in nomes:
        valor =  os.getenv(nome, "").strip().strip('"').strip("'")
        if valor:
            return valor
    return ""

BOT_TOKEN = _env("BOT_TOKEN")
WEBHOOK_SECRET = _env("WEBHOOK_SECRET")

try:
    META = float(_env("META") or 0)
except ValueError:
    META = 0.0
    ERROS.append("META não é um número (use 15000, sem R$, ponto ou vírgula)")

try:
    USERS = json.loads(_env("USERS_JSON") or "{}")
except json.JSONDecodeError as e:
    USERS = {}
    ERROS.append(f'USERS_JSON não é um JSON válido ({e}). Ex.: {{"1234456789": "Ana"}}')

SUPABASE_URL = _env("SUPABASE_URL")
SUPABASE_KEY = _env("SUPABASE_KEY", "SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY")

PAINEL_CHAT_ID = _env("PAINEL_CHAT_ID")

PAINEL_URL = _env("PAINEL_URL")

def faltando(*nomes: str) -> list[str]:
    return [n for n in nomes if not globals().get(n)]