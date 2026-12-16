from __future__ import annotations

import requests

from core import config


def call(method: str, **payload):
    if not config.BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN não definido")
    r = requests.post(
        f"https://api.telegram.org/bot{config.BOT_TOKEN}/{method}",
        json=payload,
        timeout=10,
    )
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method}: {data.get('description')}")
    return data["result"]

def send(chat_id, text: str, reply_to: int | None = None):
    payload = {"chat_id": chat_id, "text": text}
    if reply_to:
        payload["reply_parameters"] = {
            "message_id": reply_to,
            "allow_sending_without_reply": True,
        }
    return call("sendMessage", **payload)