import time

from core import config
from core.bot import handle

if not config.USERS:
    raise SystemExit("Defina USERS_JSON no .env primeiro.")
uid = int(next(iter(config.USERS)))
print(f"REPL local como {config.USERS[str(uid)]}. Ctrl+C sai.")
mid = int(time.time())

while True:
    try:
        txt = input("> ")
    except (EOFError, KeyboardInterrupt):
        break
    print(handle(txt, uid, mid, chat_id=0) or "(ignorado)")
    mid += 1