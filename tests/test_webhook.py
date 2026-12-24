import json
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer

import pytest

from api import webhook
from core import config, store


def update(text, user=111, chat=-100, mid=7):
    return {"message": {"message_id": mid, "text": text, "chat": {"id": chat}, "from": {"id": user}}}


@pytest.fixture
def espiao(monkeypatch):
    """Troca banco/Telegram/painel por listas em memória."""
    s = {"dados": [], "enviadas": [], "painel": 0}
    monkeypatch.setattr(config, "USERS", {"111": "Ana"})
    monkeypatch.setattr(config, "META", 1000.0)
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "segredo")
    monkeypatch.setattr(store, "ativos", lambda limit=None: s["dados"])
    monkeypatch.setattr(store, "add", lambda r: s["dados"].append(r) or True)
    monkeypatch.setattr(webhook.telegram, "send",
                        lambda chat, texto, reply_to=None: s["enviadas"].append((chat, texto, reply_to)))
    monkeypatch.setattr(webhook.painel, "atualizar", lambda: s.__setitem__("painel", s["painel"] + 1))
    return s


def test_aporte_registra_responde_e_atualiza_painel(espiao):
    webhook.processar(update("/aporte 250"))
    assert espiao["dados"][0]["amount"] == 250.0
    chat, texto, reply_to = espiao["enviadas"][0]
    assert chat == -100 and reply_to == 7 and "R$ 250,00 registrado para Ana" in texto
    assert espiao["painel"] == 1


def test_total_responde_sem_mexer_no_painel(espiao):
    webhook.processar(update("/total"))
    assert espiao["enviadas"] and espiao["painel"] == 0


@pytest.mark.parametrize("payload", [{}, {"message": {}}, {"edited_message": {}},
                                     {"message": {"chat": {"id": 1}, "from": {"id": 1}}}])
def test_updates_sem_texto_sao_ignorados(espiao, payload):
    webhook.processar(payload)
    assert espiao["enviadas"] == [] and espiao["painel"] == 0


def test_falha_no_banco_vira_mensagem_amigavel(espiao, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("Supabase 500")
    monkeypatch.setattr(store, "add", quebra)
    webhook.processar(update("/aporte 10"))
    assert "Falha" in espiao["enviadas"][0][1]


def test_http_exige_secret_e_sempre_responde_200(espiao):
    servidor = HTTPServer(("127.0.0.1", 0), webhook.handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{servidor.server_port}/api/webhook"

    def post(secret):
        req = urllib.request.Request(url, json.dumps(update("/aporte 50")).encode(),
                                     {"Content-Type": "application/json",
                                      "X-Telegram-Bot-Api-Secret-Token": secret})
        try:
            return urllib.request.urlopen(req).status
        except urllib.error.HTTPError as e:
            return e.code

    try:
        assert post("errado") == 403
        assert espiao["dados"] == []
        assert post("segredo") == 200
        assert len(espiao["dados"]) == 1
        assert urllib.request.urlopen(url).status == 200  # GET de saúde
    finally:
        servidor.shutdown()


# ---- página de saúde (o que você vê ao abrir /api/webhook no navegador) ----
def _get(url):
    try:
        r = urllib.request.urlopen(url)
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


@pytest.fixture
def servidor():
    srv = HTTPServer(("127.0.0.1", 0), webhook.handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/api/webhook"
    srv.shutdown()


def _env_completo(monkeypatch):
    for nome, valor in {"BOT_TOKEN": "1:x", "WEBHOOK_SECRET": "s", "SUPABASE_URL": "https://a.supabase.co",
                        "SUPABASE_KEY": "sb_secret_x", "USERS": {"1": "Ana"}, "META": 1000.0}.items():
        monkeypatch.setattr(config, nome, valor)
    monkeypatch.setattr(config, "ERROS", [])


def test_saude_config_ok(servidor, monkeypatch):
    _env_completo(monkeypatch)
    status, corpo = _get(servidor)
    assert status == 200 and "bot no ar" in corpo and "config: OK" in corpo


def test_saude_lista_o_que_falta_so_com_nomes(servidor, monkeypatch):
    _env_completo(monkeypatch)
    monkeypatch.setattr(config, "SUPABASE_KEY", "")
    monkeypatch.setattr(config, "USERS", {})
    status, corpo = _get(servidor)
    assert status == 200 and "FALTANDO USERS_JSON, SUPABASE_KEY" in corpo
    assert "sb_secret" not in corpo and "https://a.supabase.co" not in corpo   # nunca vaza valores


def test_se_o_bot_nao_inicia_a_pagina_diz_o_motivo_em_vez_de_500(servidor, monkeypatch):
    monkeypatch.setattr(webhook, "ERRO_IMPORT", "ModuleNotFoundError: No module named 'requests'")
    status, corpo = _get(servidor)
    assert status == 503 and "FALHA AO INICIAR" in corpo and "No module named 'requests'" in corpo
    req = urllib.request.Request(servidor, b"{}", {"X-Telegram-Bot-Api-Secret-Token": "s"})
    with pytest.raises(urllib.error.HTTPError) as erro:
        urllib.request.urlopen(req)
    assert erro.value.code == 503
