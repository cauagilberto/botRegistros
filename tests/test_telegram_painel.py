
import pytest

from core import config, painel, store, telegram


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setattr(config, "BOT_TOKEN", "123:ABC")
    monkeypatch.setattr(config, "PAINEL_CHAT_ID", "-100999")
    monkeypatch.setattr(config, "PAINEL_URL", "")
    monkeypatch.setattr(config, "META", 1000.0)
    monkeypatch.setattr(store, "ativos", lambda limit=None: [])


def ok(http, result=True):
    return http.responder(200, {"ok": True, "result": result})


def metodos(http):
    return [c.url.rsplit("/", 1)[1] for c in http.chamadas]


def test_call_envia_para_o_metodo_certo(cfg, http):
    ok(http, {"id": 1})
    assert telegram.call("getMe") == {"id": 1}
    assert http.chamadas[0].url == "https://api.telegram.org/bot123:ABC/getMe"


def test_call_levanta_erro_legivel(cfg, http):
    http.responder(400, {"ok": False, "description": "Bad Request: chat not found"})
    with pytest.raises(RuntimeError, match="chat not found"):
        telegram.call("getChat", chat_id=1)


def test_call_sem_token(monkeypatch):
    monkeypatch.setattr(config, "BOT_TOKEN", "")
    with pytest.raises(RuntimeError, match="BOT_TOKEN"):
        telegram.call("getMe")


def test_send_responde_a_mensagem(cfg, http):
    ok(http, {"message_id": 5})
    telegram.send(-100, "oi", reply_to=9)
    corpo = http.corpo_enviado()
    assert corpo["chat_id"] == -100 and corpo["text"] == "oi"
    assert corpo["reply_parameters"]["message_id"] == 9


def test_painel_desligado_sem_chat_id(monkeypatch, http):
    monkeypatch.setattr(config, "PAINEL_CHAT_ID", "")
    painel.atualizar()
    assert http.chamadas == []


def test_painel_cria_e_fixa_quando_nao_ha_fixada(cfg, http):
    ok(http, {})  # getChat sem pinned_message
    ok(http, {"message_id": 77})  # sendMessage
    ok(http)  # pinChatMessage
    painel.atualizar()
    assert metodos(http) == ["getChat", "sendMessage", "pinChatMessage"]
    assert http.corpo_enviado(-1) == {"chat_id": "-100999", "message_id": 77, "disable_notification": True}
    assert "COFRE VIAGEM" in http.corpo_enviado(1)["text"]


def test_painel_edita_a_mensagem_fixada_do_bot(cfg, http):
    ok(http, {"pinned_message": {"message_id": 42, "from": {"is_bot": True}}})
    ok(http, {"message_id": 42})
    painel.atualizar()
    assert metodos(http) == ["getChat", "editMessageText"]
    assert http.corpo_enviado()["message_id"] == 42


def test_painel_ignora_fixada_de_humano_e_cria_nova(cfg, http):
    ok(http, {"pinned_message": {"message_id": 5, "from": {"is_bot": False}}})
    ok(http, {"message_id": 78})
    ok(http)
    painel.atualizar()
    assert metodos(http) == ["getChat", "sendMessage", "pinChatMessage"]


def test_painel_not_modified_nao_cria_outra(cfg, http):
    ok(http, {"pinned_message": {"message_id": 42, "from": {"is_bot": True}}})
    http.responder(400, {"ok": False, "description": "Bad Request: message is not modified"})
    painel.atualizar()
    assert metodos(http) == ["getChat", "editMessageText"]


def test_painel_edicao_falha_por_outro_motivo_cria_nova(cfg, http):
    ok(http, {"pinned_message": {"message_id": 42, "from": {"is_bot": True}}})
    http.responder(400, {"ok": False, "description": "Bad Request: message to edit not found"})
    ok(http, {"message_id": 99})
    ok(http)
    painel.atualizar()
    assert metodos(http) == ["getChat", "editMessageText", "sendMessage", "pinChatMessage"]
