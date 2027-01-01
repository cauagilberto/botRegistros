"""Guardas da configuração de deploy (Vercel).

Erros aqui NÃO quebram os outros testes, mas derrubam o site em produção:
  - entrypoint inválido  -> o build falha e o site continua no deploy antigo (ou dá 404);
  - dependência fora do pyproject.toml -> a função sobe sem 'requests' e responde 500/503.
"""
import importlib
import json
import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _pyproject() -> dict:
    return tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))


def _requirements() -> set[str]:
    linhas = (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
    return {ln.strip().replace(" ", "") for ln in linhas if ln.strip() and not ln.lstrip().startswith(("#", "-"))}


def test_entrypoint_tem_formato_modulo_objeto_e_aponta_para_algo_que_existe():
    ep = _pyproject().get("tool", {}).get("vercel", {}).get("entrypoint", "")
    assert re.fullmatch(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*", ep), (
        f'[tool.vercel] entrypoint = {ep!r} é inválido. Use "modulo.submodulo:objeto", '
        'ex.: "api.webhook:handler" (com "api/webhook" o build da Vercel falha).')
    modulo, objeto = ep.split(":")
    arquivo = RAIZ / (modulo.replace(".", "/") + ".py")
    assert arquivo.exists(), f"o entrypoint aponta para {arquivo.name}, que não existe"
    assert hasattr(importlib.import_module(modulo), objeto), f"{modulo} não define '{objeto}'"


def test_dependencias_do_pyproject_sao_iguais_ao_requirements():
    """A Vercel instala do pyproject.toml e IGNORA o requirements.txt quando aquele existe."""
    declaradas = _pyproject().get("project", {}).get("dependencies")
    assert declaradas, ("pyproject.toml precisa de [project] com 'dependencies': sem isso a Vercel não "
                        "instala requests/python-dotenv e a função responde 500.")
    assert {d.replace(" ", "") for d in declaradas} == _requirements(), \
        "as dependências do pyproject.toml e do requirements.txt precisam ser iguais"


def test_vercel_json_aponta_para_funcao_existente_e_raiz_abre_a_pagina_de_saude():
    cfg = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
    for caminho in cfg.get("functions", {}):
        assert (RAIZ / caminho).exists(), f"vercel.json referencia {caminho}, que não existe"
    assert {"source": "/", "destination": "/api/webhook"} in cfg.get("rewrites", []), \
        "sem o rewrite, abrir a raiz do site dá 404 (só /api/webhook existe)"


def test_python_fixado_para_a_vercel():
    assert re.fullmatch(r"3\.1[2-9]", (RAIZ / ".python-version").read_text().strip())
