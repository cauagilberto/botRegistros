import pytest

from core import config, store


class Resp:
    def __init__(self, status=200, corpo=None, texto=None):
        self.status_code, self._corpo = status, corpo
        self.ok = status < 400
        self.text = texto if texto is not None else ("" if corpo is None else "x")

    def json(self):
        return self._corpo


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_KEY", "sb_secret_teste")


def sessao(monkeypatch, *respostas):
    chamadas = []
    fila = list(respostas)

    def fake(method, url, **kw):
        chamadas.append((method, url, kw))
        return fila.pop(0)

    monkeypatch.setattr(store._sessao, "request", fake)
    return chamadas


def test_header_chave_nova_nao_usa_authorization(cfg):
    h = store._headers()
    assert h["apikey"] == "sb_secret_teste" and "Authorization" not in h


def test_header_chave_legada_usa_authorization(monkeypatch, cfg):
    monkeypatch.setattr(config, "SUPABASE_KEY", "eyJhbGciOi.legada")
    assert store._headers()["Authorization"] == "Bearer eyJhbGciOi.legada"


def test_config_faltando_da_erro_claro(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_KEY", "")
    with pytest.raises(RuntimeError, match="SUPABASE_KEY"):
        store._url()
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        store._url()
    assert config.faltando("SUPABASE_URL", "SUPABASE_KEY") == ["SUPABASE_URL", "SUPABASE_KEY"]


def test_add_true_quando_insere_e_false_quando_duplicado(monkeypatch, cfg):
    chamadas = sessao(monkeypatch, Resp(201, [{"id": "a"}]), Resp(201, [], texto="[]"))
    assert store.add({"id": "a"}) is True
    assert store.add({"id": "a"}) is False
    assert chamadas[0][2]["params"] == {"on_conflict": "id"}
    assert "ignore-duplicates" in chamadas[0][2]["headers"]["Prefer"]


def test_erro_do_supabase_vira_mensagem_legivel(monkeypatch, cfg):
    sessao(monkeypatch, Resp(401, texto='{"message":"Invalid API key"}'))
    with pytest.raises(RuntimeError, match="401.*Invalid API key"):
        store.ativos()


def test_cancel_last(monkeypatch, cfg):
    sessao(monkeypatch, Resp(200, [], texto="[]"))
    assert store.cancel_last("Ana") is None
    chamadas = sessao(monkeypatch, Resp(200, [{"id": "x1", "amount": 5}]), Resp(200, [{}]))
    assert store.cancel_last("Ana")["id"] == "x1"
    assert chamadas[1][0] == "PATCH" and chamadas[1][2]["json"] == {"status": "cancelado"}


def test_conftest_bloqueia_rede(cfg):
    with pytest.raises(AssertionError, match="rede"):
        store.ativos()
