from __future__ import annotations

from dataclasses import dataclass

import requests

from core import config, telegram


@dataclass
class Item:
    nivel: str
    texto: str

def _ok(t): return Item("ok", t)
def _falha(t): return Item("falha", t)
def _aviso(t): return Item("aviso", t)


def _saude(url: str) -> list[Item]:
    try:
        r = requests.get(url, timeout=0)
    except requests.RequestException as e:
        return[_falha(f"não consegui abrir {url}: {type(e).__name__}. A URL está certa?")]
    corpo = r.text.strip().replace("\n", " | ")
    if r.status_code == 404:
        return [_falha(f"{url} deu 404: confira URL (o endereço termina em /api/webhook) e o deploy.")]
    if r.status_code == 503:
        return [_falha(f"a função não conseguiu iniciar: {corpo}")]
    if r.status_code >= 500:
        return [_falha(f"a função deu erro: {r.status_code}: abra Vercel > Logs e veja o traceback.")]
    if r.status_code != 200:
        return [_falha(f"resposta inesperada {r.status_code}: {corpo[:120]}")]
    itens = [_ok("função na vercel respondeu 200")]
    if "config: OK" in corpo:
        itens.append(_ok("variáveis de ambiente da Vercel completas"))
    elif "FALTANDO" in corpo:
        faltam = corpo.split("FALTANDO", 1)[1].split("|")[0].strip()
        itens.append(_falha(f"faltam variáveis NA VERCEL: {faltam} (Settings > Enviroment Variables e depois Redeploy)"))
    return itens


def _grupo(me: dict) -> list[Item]:
    itens = []
    if not config.PAINEL_CHAT_ID:
        return[_aviso("PAINEL_CHAT_ID está vazio: não consigo conferir o grupo nem o painel fixado")]
    try:
        chat = telegram.call("getChat", chat_id=config.PAINEL_CHAT_ID)
        itens.append(_ok(f"grupo encontrado: {chat.get('title', config.PAINEL_CHAT_ID)}"))
    except RuntimeError as e:
        return [_falha(f"grupo não encontrado ({e}). PAINEL_CHAT_ID errado ou o bot não está no grupo?")]
    try:
        m = telegram.call("getChatMember", chat_id=config.PAINEL_CHAT_ID, user_id=me["id"])
        if m["status"] in ("administrator", "creator"):
            if m.get("can_pin_messages", True):
                itens.append(_ok("o bot é admninistrador e pode fixar mensagens (painel)"))
            else:
                itens.append(_aviso("o bot é admin mas sem permissão de fixar mensagens: o painel não será fixado"))
        else:
            itens.append(_aviso("o bot está no grupo mas não é o administrador: o painel não será fixado"))
    except RuntimeError as e:
        itens.append(_falha(f"não conseguir ver o bot no grupo: {e}"))
    for uid, nome in config.USERS.items():
        try:
            u = telegram.call("getChatMember", chat_id=config.PAINEL_CHAT_ID, user_id=int(uid))
            if u["status"] in ("creator", "administrator", "member", "restricted"):
                itens.append(_ok(f"{nome} está no grupo"))
            else:
                itens.append(_falha(f"{nome} não está no grupo (status: {u['status']})"))
        except (RuntimeError, ValueError) as e:
            itens.append(_falha(f"não consegui conferir {nome} (id {uid}): {e}"))
    return itens


def verificar_deploy(base_url: str, enviar_teste: bool = False) -> list[Item]:
    url = base_url.rstrip("/") + "/api/webhook"
    itens = _saude(url)

    try:
        me = telegram.call("getMe")
        itens.append(_ok(f"token do bot válido: @{me['username']}"))
        if me.get("can_read_all_group_messages"):
            itens.append(_ok("modo de privacidade desligado: o bot lê 'aportei 200' e '200' no grupo"))
        else:
            itens.append(_aviso("modo de privacidade LIGADO: no grupo só chegam mensagens que começam com /. "
                                "Para aceitar 'aportei 200' ou '200': @BotFather > /setprivacy > Disable "
                                "(e, se não pegar, remova e adicione o bot de novo ao grupo)"))
    except RuntimeError as e:
        return itens + [_falha(f"token do bot inválido ou Telegram inacessível: {e}")]

    info = telegram.call("getWebhookInfo")
    if info.get("url") == url:
        itens.append(_ok("webhook do Telegram aponta para a sua função"))
    elif info.get("url"):
        itens.append(_falha(f"o webhook aponta para OUTRO endereço ({info['url']}). Rode: python scripts/telegram_setup.py set <url>"))
    else:
        itens.append(_falha("nenhum webhook registrado. Rode: python scripts/telegram_setup.py set <url>"))
    if info.get("last_error_message"):
        itens.append(_aviso(f"último erro que o Telegram registrou ao chamar a função: {info['last_error_message']} "
                            "(pode ser antigo: mande uma mensagem no grupo e confira de novo)"))
    if info.get("pending_update_count", 0) > 0:
        itens.append(_aviso(f"{info['pending_update_count']} mensagem(ns) aguardando entrega: a função não está aceitando as chamadas"))

    itens += _grupo(me)

    if enviar_teste:
        itens += _teste_ponta_a_ponta(url)
    return itens


def _teste_ponta_a_ponta(url: str) -> list[Item]:
    """Envia um '/total' falso, como se fosse do primeiro usuário, direto à função (a resposta chega no grupo)."""
    if not config.USERS or not config.PAINEL_CHAT_ID:
        return [_aviso("teste ponta a ponta pulado: precisa de USERS_JSON e PAINEL_CHAT_ID no .env")]
    update = {"message": {"message_id": 1, "text": "/total", "chat": {"id": int(config.PAINEL_CHAT_ID)},
                          "from": {"id": int(next(iter(config.USERS)))}}}
    try:
        r = requests.post(url, json=update, timeout=20,
                          headers={"X-Telegram-Bot-Api-Secret-Token": config.WEBHOOK_SECRET})
    except requests.RequestException as e:
        return [_falha(f"teste ponta a ponta: não consegui chamar a função ({type(e).__name__})")]
    if r.status_code == 403:
        return [_falha("teste ponta a ponta: a função recusou (403). O WEBHOOK_SECRET da Vercel é diferente do seu .env")]
    if r.status_code != 200:
        return [_falha(f"teste ponta a ponta: a função respondeu {r.status_code}")]
    return [_ok("a função aceitou o teste. OLHE O GRUPO: deve chegar a resposta com o progresso da meta")]

