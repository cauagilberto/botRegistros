from __future__ import annotations

from datetime import datetime

from core import config, telegram
from core.bot import BR, progresso


def texto() -> str:
    agora = datetime.now(BR).strftime("%d/%m %H:%M")
    extra = f"\n{config.PAINEL_URL}" if config.PAINEL_URL else ""
    return f"COFRE VIAGEM\n\n{progresso()}\n\nAtualizado {agora}{extra}"

def atualizar():
    if not config.PAINEL_CHAT_ID:
        return
    txt = texto()
    chat = telegram.call("getChat", chat_id=config.PAINEL_CHAT_ID)
    fixada = chat.get("pinned_message") or {}
    if fixada.get("message_id") and fixada.get("from", {}).get("is_bot"):
        try:
            telegram.call("editMessageText", chat_id=config.PAINEL_CHAT_ID, message_id=fixada["message_id"], text=txt)
            return
        except RuntimeError as e:
            if "not modified" in str(e):
                return
    msg = telegram.call("sendMessage", chat_id=config.PAINEL_CHAT_ID, text=txt)
    
    telegram.call("pinChatMessage", chat_id=config.PAINEL_CHAT_ID,
                     message_id=msg["message_id"], disable_notification=True)