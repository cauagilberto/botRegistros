import pytest

from core import bot, config, store


@pytest.fixture
def fake(monkeypatch):
    """Substitui o Supabase por uma lista em memória."""
    dados = []
    monkeypatch.setattr(config, "USERS", {"111": "Ana", "222": "Bruno"})
    monkeypatch.setattr(config, "META", 10000.0)

    def add(r):
        if any(d["id"] == r["id"] for d in dados):
            return False
        dados.append(r)
        return True

    def ativos(limit=None):
        return [d for d in reversed(dados) if d["status"] == "ativo"][:limit]

    def cancel_last(person):
        for d in reversed(dados):
            if d["person"] == person and d["status"] == "ativo":
                d["status"] = "cancelado"
                return d
        return None

    monkeypatch.setattr(store, "add", add)
    monkeypatch.setattr(store, "ativos", ativos)
    monkeypatch.setattr(store, "cancel_last", cancel_last)
    return dados


def test_valores_variados(fake):
    bot.handle("/aporte 200", 111, 1)
    bot.handle("/aporte@CofreViagemBot 100", 111, 2)
    bot.handle("aportei 350,75", 111, 3)
    bot.handle("200", 111, 4)
    bot.handle("R$ 1.234,56 bônus", 111, 5)  # não é só valor nem tem verbo: ignorado
    assert [r["amount"] for r in fake] == [200.0, 100.0, 350.75, 200.0]


@pytest.mark.parametrize("entrada,esperado", [
    ("1.234", 1234.0), ("1.234,56", 1234.56), ("350.75", 350.75),
    ("350,75", 350.75), ("R$ 50", 50.0), ("10.000", 10000.0), ("1.5", 1.5),
    ("200", 200.0), ("200.", 200.0), ("200,", 200.0),
])
def test_to_float_valido(entrada, esperado):
    assert bot.to_float(entrada) == esperado

"""
@pytest.mark.parametrize("entrada", ["", "abc", "-5", "1.2.3", "12,345", "1,234.56", "1e3", "nan", "inf", "1234.567"])
def test_to_float_invalido_levanta_value_error(entrada):
    with pytest.raises(ValueError):
        bot.to_float(entrada)
"""


def test_rejeicoes(fake):
    assert "maior que zero" in bot.handle("/aporte 0", 111, 5)
    assert "maior que zero" in bot.handle("/aporte 999999", 111, 6)
    assert "inválido" in bot.handle("/aporte abc", 111, 7)
    assert "Uso" in bot.handle("/aporte", 111, 8)
    assert fake == []


def test_mensagem_repetida_nao_duplica(fake):
    bot.handle("/aporte 50", 111, 9, chat_id=-100)
    assert "já tinha sido" in bot.handle("/aporte 50", 111, 9, chat_id=-100)
    assert len(fake) == 1


def test_desfazer_nao_devolve_extrato(fake):
    bot.handle("/aporte 100", 111, 1)
    resp = bot.handle("/desfazer", 111, 2)
    assert "Últimos aportes" not in resp and resp.startswith("Cancelado")


def test_extrato(fake):
    assert bot.handle("/extrato", 111, 1) == "Nenhum aporte ainda."
    bot.handle("/aporte 100", 111, 2)
    assert "Últimos aportes" in bot.handle("/extrato", 111, 3)


def test_desfazer_so_o_proprio(fake):
    bot.handle("/aporte 100", 111, 1)
    bot.handle("/aporte 300", 222, 2)
    resp = bot.handle("/desfazer", 111, 3)
    assert "Cancelado: R$ 100,00" in resp
    assert [r["status"] for r in fake] == ["cancelado", "ativo"]
    assert "não tem aporte" in bot.handle("/desfazer", 111, 4)


def test_progresso(fake):
    bot.handle("/aporte 2.500", 111, 1)
    bot.handle("/aporte 2500", 222, 2)
    txt = bot.handle("/total", 111, 3)
    assert "Arrecadado: R$ 5.000,00 (50%)" in txt
    assert "- Ana: R$ 2.500,00" in txt and "- Bruno: R$ 2.500,00" in txt
    assert "Falta: R$ 5.000,00" in txt


def test_barra_de_progresso(fake):
    bot.handle("/aporte 2500", 111, 1)                      # 25% de 10.000
    assert "▓▓░░░░░░░░" in bot.handle("/total", 111, 2)
    bot.handle("/aporte 7500", 111, 3)                      # 100%
    assert "▓▓▓▓▓▓▓▓▓▓" in bot.handle("/total", 111, 4)

"""
def test_valor_invalido_e_respondido_sem_estourar(fake):
    for ruim in ("/aporte 1.2.3", "/aporte -50", "/aporte 12,345"):
        assert "inválido" in bot.handle(ruim, 111, 1)
    assert fake == []
"""


def test_bot_ignora_conversa_e_bloqueia_estranhos(fake):
    assert bot.handle("bora viajar!", 111, 1) is None
    assert bot.handle("2 pizzas hoje", 111, 2) is None
    assert "Bot privado" in bot.handle("/aporte 10", 999, 3)
    assert "Chat ID: -100" in bot.handle("/chatid", 999, 4, chat_id=-100)
    assert fake == []


def test_muta_estado():
    assert bot.muta_estado("/aporte 10") and bot.muta_estado("guardei 20")
    assert bot.muta_estado("/desfazer") and not bot.muta_estado("/total")

"""
def test_max_aporte_tem_prioridade_sobre_a_meta(fake, monkeypatch):
    monkeypatch.setattr(config, "META", 1000.0)
    monkeypatch.setattr(config, "MAX_APORTE", 5000.0)
    assert "registrado" in bot.handle("/aporte 1200", 111, 1)      # acima da meta, abaixo do teto
    assert "no máximo R$ 5.000,00" in bot.handle("/aporte 5001", 111, 2)
    assert len(fake) == 1
"""


def test_sem_max_aporte_o_limite_e_a_meta(fake, monkeypatch):
    monkeypatch.setattr(config, "MAX_APORTE", 0.0)
    assert "no máximo R$ 10.000,00" in bot.handle("/aporte 10001", 111, 1)