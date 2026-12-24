from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

from core import config, store

BR = timezone(timedelta(hours=-3))

AJUDA = (
    "Comandos:\n"
    "/aporte [valor] - registra um depósito \n"
    "/total - progesso atual da meta \n"
    "/extrato - últimos aportes \n"
    "/desfazer - cancela o último aporte \n"
    "/ajuda - repete esta mensagem \n"
    "/chatid - mostra o ID deste chat"
)

_SIMPLES = re.compile(r"\d+([.,]\d{1,2})?")
_MILHAR_BR = re.compile(r"\d{1,3}(\.\d{3})*(,\d+)?")
#_MILHAR_BR = re.compile(r"\d{1,3}(\.\d{3})+") original
#_MILHAR_BR = re.compile(r"^\d{1,3}(\.\d{3})*(,\d+)?$")   #ajuste para ver se aceita 1.234,56
_COM_VERBO = re.compile(
    r"^(?:aportei|depositei|guardei|aporte)\s*(?:r\$\s*)?(\d[\d.,]*)\s*(.*)$", re.IGNORECASE)
_SO_VALOR = re.compile(r"^(?:r\$\s*)?(\d[\d.,]*)$", re.IGNORECASE)

def brl(v: float) -> str:
    return ("R$ " + f"{v:,.2f}").replace(",", "X").replace(".", ",").replace("X", ".")

def to_float(s) -> float:
    texto = str(s).replace("R$", "").replace(" ", "").strip().rstrip(".,")

    if not texto:
        raise ValueError("valor vazio")
    if _SIMPLES.fullmatch(texto):
        return float(texto.replace(",", "."))
    if _MILHAR_BR.fullmatch(s):
        return float(texto.replace(".", "").replace(",", "."))
    raise ValueError(f"valor inválido ou ambíguo: {s!r}")
    
def interpretar(text: str) -> tuple[str, list[str]]:
    t = (text or "").strip()
    if not t:
        return "", []
    parts = t.split()
    cmd = parts[0].split("@")[0].lower()
    if cmd.startswith("/"):
        return cmd, parts[1:]
    m = _COM_VERBO.match(t)
    if m:
        return "/aporte", [m.group(1)] + m.group(2).split()
    m = _SO_VALOR.match(t)
    if m:
        return "/aporte", [m.group(1)]
    return "", []
    

def muta_estado(text) -> bool:
    return interpretar(text)[0] in ("/aporte", "/desfazer")


def progresso() -> str:
    ativos = store.ativos()
    total = sum(float(r["amount"]) for r in ativos)
    por = {}
    for r in ativos:
        por[r["person"]] = por.get(r["person"], 0.0) + float(r["amount"])
    meta = config.META
    pct = min(total / meta, 1.0) if meta > 0 else 0.0
    n = round(pct * 10)
    linhas = [
        f"Meta: {brl(meta)}",
        f"Arrecadado: {brl(total)} ({pct:.0%})",
        "▓" * n + "░" * (10 - n)
    ]
    linhas += [f"- {p}: {brl(v)}" for p, v in sorted(por.items())]
    linhas.append(f"Falta: {brl(max(meta - total, 0))}")
    return "\n".join(linhas)

def extrato(n: int = 5) -> str:
    ativos = store.ativos(limit=n)
    if not ativos:
        return "Nenhum aporte ainda."
    return "Últimos aportes:\n" + "\n".join(
        f"{r['date']} - {r['person']} - {brl(float(r['amount']))}" for r in ativos
    )

def limite_aporte() -> float:
    for candidato in (config.MAX_APORTE, config.META):
        if candidato > 0:
            return candidato
    return math.inf

def _aporte(args, person, user_id, message_id, chat_id) -> str:
    if not args:
        return "Uso: /aporte <valor> [descrição]\nEx.: /aporte 250 ou /aporte 1.234,56"
    try:
        valor = to_float(args[0])
    except ValueError:
        return "Valor inválido. Ex.: /aporte 400 ou /aporte 350,75"
    limite = config.META if config.META > 0 else math.inf
    if not (math.isfinite(valor) and 0 < valor <= limite):
        teto = f" e no máximo {brl(limite)}" if math.isfinite(limite) else ""
        return f"O valor deve ser maior que zero{teto}."
    valor = round(valor, 2)
    agora = datetime.now(BR)
    novo = store.add({
        "id": f"tg-{chat_id}-{message_id}",
        "date": agora.date().isoformat(),
        "person": person,
        "amount": valor,
        "description": " ".join(args[1:]) or f"VIAGEM-{person.upper()}",
        "source": "bot",
        "status": "ativo",
        "tg_chat_id": chat_id,
        "tg_message_id": message_id,
        "created_at": agora.astimezone(timezone.utc).isoformat(timespec="seconds"),
    })
    if not novo:
        return "Esse aporte já tinha sido registrado."
    return f"{brl(valor)} registrado para {person}!\n\n" + progresso()

def handle(text: str, user_id: int, message_id: int, chat_id: int = 0) -> str | None:
    cmd, args = interpretar(text)
    if not cmd:
        return None
    if cmd == "/chatid":
        return f"Chat ID: {chat_id}\nSeu user ID: {user_id}"

    person = config.USERS.get(str(user_id))
    if not person:
        return f"Bot privado. Seu ID: {user_id} - peça pro admin liberar."

    if cmd in ("/start", "/ajuda", "/help"):
        return f"Olá, {person}!\n\n{AJUDA}"
    if cmd == "/total":
        return progresso()
    if cmd == "/extrato":
        return extrato()
    if cmd == "/desfazer":
        r = store.cancel_last(person)
        if not r:
            return "Você não tem aporte ativo para cancelar."
        return f"Cancelado: {brl(float(r['amount']))} de {r['date']}.\n\n" + progresso()
    if cmd == "/aporte":
        return _aporte(args, person, user_id, message_id, chat_id)
    return AJUDA