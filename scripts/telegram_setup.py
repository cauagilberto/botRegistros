import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import config, telegram

COMANDOS = [
    {"command": "aporte", "description": "Registra um depósito: /aporte 250"},
    {"command": "total", "description": "Progresso de meta"},
    {"command": "extrato", "description": "Últimos aportes"},
    {"command": "desfazer", "description": "Cancela o seu último aporte"},
    {"command": "chatid", "description": "Mostra o ID deste chat"},
    {"command": "ajuda", "description": "Lista os comandos"},
]

def mostrar(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))

def ids():
    updates = telegram.call("getUpdates")
    if not updates:
        print("Nenhuma mensagem pendente. Mande /start pro bot (algo no grupo) e rode de novo.")
    for u in updates:
        m = u.get("message") or {}
        print(f"user {m.get('from', {}).get('frist_name')}: id={m.get('from', {}).get('id')}"
              f" | chat '{m.get('chat', {}).get('title') or 'privado'}': id={m.get('chat', {}).get('id')}")


def set_webhook(base_url: str):
    secret = config.WEBHOOK_SECRET
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret or ""):
        sys.exit("WEBHOOK_SECRET vazio ou inválido (só letras, números, _ e -).")
    url = base_url.rstrip("/") + "/api/webhook"
    telegram.call("setWebhook", url=url, secret_token=secret, allowed_updates=["message"], drop_pending_updates=True)
    telegram.call("setMyCommands", commands=COMANDOS)
    print(f"Webhook apontando para {url}")
    mostrar(telegram.call("getWebhookInfo"))


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao == "ids":
        ids()
    elif acao == "set" and len(sys.argv) > 2:
        set_webhook(sys.argv[2])
    elif acao == "info":
        mostrar(telegram.call("getWebhookInfo"))
    elif acao == "delete":
        mostrar(telegram.call("deleteWebhook"))
    else:
        print(__doc__)