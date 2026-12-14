import requests

from core import config

TABELA = "aportes"

def _url() -> str:
    url = config.SUPABASE_URL
    if not url.startswith("https://"):
        raise RuntimeError("SUPABASE_URL inválida (esperado http://xxxx.supabase.co)")
    if not config.SUPABASE_KEY:
        raise RuntimeError("SUPABASE_KEY não definida")
    return f"{url.rstrip('/')}/rest/v1/{TABELA}"

def _headers(prefer: str | None = None) -> dict:
    key = config.SUPABASE_KEY
    h = {"apikey": key, "Content-Type": "application/json"}

    if not key.startswith("sb_"):
        h["Authorization"] = f"Bearer {key}"
        if prefer:
            h["Prefer"] = prefer
        return h

def _req(method: str, params=None, json=None, prefer=None):
    r = requests.request(method, _url(), headers=_headers(prefer), params=params,
                         json=json, timeout=15)
    if not r.ok:
        raise RuntimeError(f"Supabase {r.status_code}: {r.text[:300]}")
    return r.json() if r.text else []

def ativos(limit: int | None = None) -> list[dict]:
    params = {"select": "*", "status": "eq.ativo", "order": "date.desc,created_at.desc"}
    if limit:
        params["limit"] = limit
    return _req("GET", params=params)


def add(row: dict) -> bool:
    criado = _req(
        "POST",
        params={"on_conflict": "id"},
        json=row,
        prefer="resolution=ignore-duplicates,return=representation",
    )
    return bool(criado)


def cancel_last(person: str):
    ult = _get({
        "select": "*",
        "person": f"eq.{person}",
        "status": "eq.ativo",
        "order": "created_at.desc",
        "limit": 1,
    })
    if not ult:
        return None

    row = ult[0]
    _req(
        "PATCH",
        params={"id": f"eq.{row['id']}", "status": "eq.ativo"},
        json={"status": "cancelado"},
        prefer="return=representation"
    )
    return row