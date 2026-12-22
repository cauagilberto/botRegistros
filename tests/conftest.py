import json

import pytest
import requests
from requests.adapters import HTTPAdapter


class FakeHTTP:
    def __init__(self):
        self.chamadas: list[requests.PreparedRequest] = []
        self._fila: list[requests.Response] = []

    def responder(self, status: int = 200, corpo=None, texto: str | None = None):
        r = requests.Response()
        r.status_code = status
        r.encoding = "utf-8"
        r._content = (texto if texto is not None else json.dumps(corpo if corpo is not None else [])).encode()
        r.headers["Content-Type"] = "application/json"
        self._fila.append(r)
        return self

    def corpo_enviado(self, i: int = -1):
        corpo = self.chamadas[i].body
        return json.loads(corpo) if corpo else None
    

@pytest.fixture(autouse=True)
def http(monkeypatch) -> FakeHTTP:
    fake = FakeHTTP()

    def send(self, request, **kwargs):
        fake.chamadas.append(requests)
        if not fake._fila:
            raise AssertionError(
                f"Teste tentou acessar a rede sem resposta combinada: {request.method}{request.url}."
                "Use http.responder(...) ou faça monkeypatch do store/telegram."
            )
        return fake._fila.pop(0)

    monkeypatch.setattr(HTTPAdapter, "send", send)
    return fake
