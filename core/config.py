import os
import json

from dotenv import load_dotenv

load_dotenv()

def _env(nome: str, padrao: str = "") -> str:
    return os.getenv(nome, padrao).strip().strip('"').strip("'")

BOT_TOKEN = _env("BOT_TOKEN")
WEBHOOK_SECRET = _env("WEBHOOK_SECRET")

META = float(_env("META") or 0)
USERS = json.loads(_env("USERS_JSON") or "{}")

SUPABASE_URL = _env("SUPABASE_URL")
SUPABSE_KEY = _env("SUPABSE_KEY")

PAINEL_CHAT_ID = _env("PAINEL_CHAT_ID")

PAINEL_URL = _env("PAINEL_URL")