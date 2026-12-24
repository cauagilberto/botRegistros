import pytest

from core import config, store


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_KEY", "sb_secret_teste")


def test_headers_chave_nova_so_apikey(cfg):
    h = store._headers()
    assert h is not None, "_headers() precisa fazer 'return h'"
    assert h["apikey"] == "sb_secret_teste"
    assert "Authorization" not in h


def test_headers_chave_legada_usa_authorization(monkeypatch, cfg):
    monkeypatch.setattr(config, "SUPABASE_KEY", "eyJhbGciOi.legada")
    h = store._headers(prefer="return=minimal")
    assert h["Authorization"] == "Bearer eyJhbGciOi.legada"
    assert h["Prefer"] == "return=minimal"


def test_requisicao_chega_com_a_chave(cfg, http):
    """Garante que a chave realmente vai no pedido HTTP (o log do CI mostrou pedidos sem apikey)."""
    http.responder(200, [])
    store.ativos(limit=3)
    req = http.chamadas[0]
    assert req.method == "GET"
    assert req.url.startswith("https://abc.supabase.co/rest/v1/aportes?")
    assert "status=eq.ativo" in req.url and "limit=3" in req.url
    assert req.headers["apikey"] == "sb_secret_teste"


def test_config_faltando_da_erro_claro(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_KEY", "")
    with pytest.raises(RuntimeError, match="SUPABASE_KEY"):
        store._url()
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        store._url()
    assert config.faltando("SUPABASE_URL", "SUPABASE_KEY") == ["SUPABASE_URL", "SUPABASE_KEY"]


def test_add_true_quando_insere_e_false_quando_duplicado(cfg, http):
    http.responder(201, [{"id": "a"}]).responder(201, [])
    assert store.add({"id": "a"}) is True
    assert store.add({"id": "a"}) is False
    req = http.chamadas[0]
    assert req.method == "POST" and "on_conflict=id" in req.url
    assert "ignore-duplicates" in req.headers["Prefer"]
    assert http.corpo_enviado(0) == {"id": "a"}


def test_erro_do_supabase_vira_mensagem_legivel(cfg, http):
    http.responder(401, texto='{"message":"Invalid API key"}')
    with pytest.raises(RuntimeError, match="401.*Invalid API key"):
        store.ativos()


def test_cancel_last(cfg, http):
    http.responder(200, [])
    assert store.cancel_last("Ana") is None

    http.responder(200, [{"id": "x1", "amount": 5}]).responder(200, [{"id": "x1"}])
    assert store.cancel_last("Ana")["id"] == "x1"
    patch = http.chamadas[-1]
    assert patch.method == "PATCH" and "id=eq.x1" in patch.url and "status=eq.ativo" in patch.url
    assert http.corpo_enviado() == {"status": "cancelado"}


def test_sessao_tem_retry_configurado():
    adaptador = store._sessao.get_adapter("https://abc.supabase.co")
    assert adaptador.max_retries.total == 2
    assert 503 in adaptador.max_retries.status_forcelist


def test_rede_real_continua_bloqueada(cfg):
    """Sem resposta combinada, qualquer chamada ao Supabase falha alto em vez de sair pra internet."""
    with pytest.raises(AssertionError, match="rede"):
        store.ativos()


# ---- regressão: o bug do "Configuração incompleta: ['USERS_JSON']" no dev_bot.py ----
def test_faltando_reconhece_users_json_quando_o_env_esta_correto(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_KEY", "sb_secret_teste")
    monkeypatch.setattr(config, "USERS", {"111": "Ana", "222": "Bruno"})
    monkeypatch.setattr(config, "META", 1000.0)
    assert config.faltando(*config.OBRIGATORIAS_DEV) == []      # era ['USERS_JSON'] com o bug


def test_faltando_aponta_o_que_realmente_falta(monkeypatch):
    monkeypatch.setattr(config, "USERS", {})
    monkeypatch.setattr(config, "META", 0.0)
    assert config.faltando("USERS_JSON", "META") == ["USERS_JSON", "META"]


def test_faltando_nome_desconhecido_levanta_erro_em_vez_de_mentir():
    with pytest.raises(ValueError, match="não é uma variável conhecida"):
        config.faltando("USER_JSON")                              # nome com erro de digitação


def test_todas_as_obrigatorias_do_dev_bot_sao_nomes_conhecidos():
    config.faltando(*config.OBRIGATORIAS_DEV)                     # não pode levantar ValueError
