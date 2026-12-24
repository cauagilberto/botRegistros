import pytest

from core import config, diagnostico

URL = "https://meu.vercel.app"
HOOK = URL + "/api/webhook"


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    monkeypatch.setattr(config, "BOT_TOKEN", "123:ABC")
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "segredo")
    monkeypatch.setattr(config, "PAINEL_CHAT_ID", "-100999")
    monkeypatch.setattr(config, "USERS", {"111": "Ana", "222": "Bruno"})


def tg(http, resultado):
    return http.responder(200, {"ok": True, "result": resultado})


def pagina(http, status=200, texto="Cofre Viagem bot no ar\nconfig: OK"):
    return http.responder(status, texto=texto)


def tudo_certo(http, privacidade_off=True, webhook=HOOK, erro=None, admin="administrator"):
    pagina(http)
    tg(http, {"id": 7, "username": "CofreBot", "can_read_all_group_messages": privacidade_off})
    info = {"url": webhook, "pending_update_count": 0}
    if erro:
        info["last_error_message"] = erro
    tg(http, info)
    tg(http, {"title": "Cofre do casal"})                              # getChat
    tg(http, {"status": admin, "can_pin_messages": True})              # bot no grupo
    tg(http, {"status": "creator"}); tg(http, {"status": "member"})    # Ana, Bruno


def niveis(itens):
    return {i.nivel for i in itens}


def textos(itens, nivel):
    return " || ".join(i.texto for i in itens if i.nivel == nivel)


def test_tudo_certo(http):
    tudo_certo(http)
    itens = diagnostico.verificar_deploy(URL)
    assert niveis(itens) == {"ok"}, textos(itens, "falha") + textos(itens, "aviso")


def test_privacidade_ligada_vira_aviso_com_instrucao(http):
    tudo_certo(http, privacidade_off=False)
    itens = diagnostico.verificar_deploy(URL)
    assert "setprivacy" in textos(itens, "aviso") and not textos(itens, "falha")


def test_webhook_apontando_para_outro_lugar_ou_ausente(http):
    tudo_certo(http, webhook="https://antigo.vercel.app/api/webhook")
    assert "OUTRO endereço" in textos(diagnostico.verificar_deploy(URL), "falha")
    tudo_certo(http, webhook="")
    assert "nenhum webhook" in textos(diagnostico.verificar_deploy(URL), "falha")


def test_ultimo_erro_do_telegram_e_mostrado(http):
    tudo_certo(http, erro="Wrong response from the webhook: 500 Internal Server Error")
    assert "500 Internal Server Error" in textos(diagnostico.verificar_deploy(URL), "aviso")


def test_bot_sem_ser_admin_avisa_do_painel(http):
    tudo_certo(http, admin="member")
    assert "não será fixado" in textos(diagnostico.verificar_deploy(URL), "aviso")


@pytest.mark.parametrize("status,texto,trecho", [
    (500, "", "Vercel > Logs"),
    (404, "", "404"),
    (503, "Cofre Viagem: FALHA AO INICIAR\nModuleNotFoundError: x", "não conseguiu iniciar"),
])
def test_funcao_com_problema_e_explicada(http, status, texto, trecho):
    pagina(http, status, texto)
    tg(http, {"id": 7, "username": "B", "can_read_all_group_messages": True})
    tg(http, {"url": HOOK})
    tg(http, {"title": "g"}); tg(http, {"status": "administrator"}); tg(http, {"status": "member"}); tg(http, {"status": "member"})
    assert trecho in textos(diagnostico.verificar_deploy(URL), "falha")


def test_variaveis_faltando_na_vercel(http):
    pagina(http, texto="Cofre Viagem bot no ar\nconfig: FALTANDO SUPABASE_KEY, META")
    tg(http, {"id": 7, "username": "B", "can_read_all_group_messages": True}); tg(http, {"url": HOOK})
    tg(http, {"title": "g"}); tg(http, {"status": "administrator"}); tg(http, {"status": "member"}); tg(http, {"status": "member"})
    assert "SUPABASE_KEY, META" in textos(diagnostico.verificar_deploy(URL), "falha")


def test_usuario_fora_do_grupo(http):
    pagina(http)
    tg(http, {"id": 7, "username": "B", "can_read_all_group_messages": True}); tg(http, {"url": HOOK})
    tg(http, {"title": "g"}); tg(http, {"status": "administrator"}); tg(http, {"status": "left"}); tg(http, {"status": "member"})
    assert "Ana não está no grupo" in textos(diagnostico.verificar_deploy(URL), "falha")


def test_token_invalido(http):
    pagina(http)
    http.responder(401, {"ok": False, "description": "Unauthorized"})
    assert "token do bot inválido" in textos(diagnostico.verificar_deploy(URL), "falha")


@pytest.mark.parametrize("status,nivel,trecho", [(200, "ok", "OLHE O GRUPO"), (403, "falha", "WEBHOOK_SECRET")])
def test_teste_ponta_a_ponta(http, status, nivel, trecho):
    tudo_certo(http)
    http.responder(status, texto="ok")
    itens = diagnostico.verificar_deploy(URL, enviar_teste=True)
    ultimo = itens[-1]
    assert ultimo.nivel == nivel and trecho in ultimo.texto
    enviado = http.corpo_enviado()
    assert enviado["message"]["text"] == "/total" and enviado["message"]["from"]["id"] == 111
    assert http.chamadas[-1].headers["X-Telegram-Bot-Api-Secret-Token"] == "segredo"
