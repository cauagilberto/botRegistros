import pytest
import requests


@pytest.fixture(autouse=True)
def sem_rede(monkeypatch):
    """Nenhum teste pode tocar Supabase/Telegram de verdade (nem com .env local)."""
    def bloqueado(*a, **k):
        raise AssertionError("Teste tentou acessar a rede: faça monkeypatch do store/telegram.")
    monkeypatch.setattr(requests.sessions.Session, "request", bloqueado)
