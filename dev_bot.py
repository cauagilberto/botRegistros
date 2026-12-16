import time

from core import config
from core.bot import handle

problemas = config.faltando("SUPABASE_URL", "SUPABASE_KEY", "USERS_JSON", "META") + config.ERROS
if problemas:
    raise SystemExit(f"Configuração incompleta: {problemas}\nRode: python scripts/check_env.py")

uid = int(next(iter(config.USERS)))
print(f"REPL local como {config.USERS[str(uid)]}. Ctrl+C sai.")
mid = int(time.time())

while True:
    try:
        txt = input("> ")
    except (EOFError, KeyboardInterrupt):
        break
    try:
        print(handle(txt, uid, mid, chat_id=0) or "(ignorado)")
    except Exception as e:
        print(f"ERRO: {e}")
    mid += 1