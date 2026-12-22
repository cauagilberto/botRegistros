"""Diagnóstico: mostra o que o bot enxerga de verdade e testa as duas conexões.

    python scripts/check_env.py

Não imprime segredos: só o tamanho e o começo de cada valor.
"""
import difflib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VARS = ["BOT_TOKEN", "WEBHOOK_SECRET", "META", "USERS_JSON",
        "SUPABASE_URL", "SUPABASE_KEY", "PAINEL_CHAT_ID", "PAINEL_URL"]
OPCIONAIS = {"PAINEL_CHAT_ID", "PAINEL_URL"}

# guarda o que já estava no terminal ANTES do config carregar o .env
no_terminal = {n: os.environ.get(n) for n in VARS}

from dotenv import dotenv_values  

from core import config, store, telegram 


def mascara(v: str) -> str:
    return f"{len(v)} caracteres, começa com '{v[:4]}…'"


def main() -> int:
    problemas = 0
    print(f"Pasta do projeto : {config.RAIZ}")
    print(f"Arquivo .env     : {config.ENV_FILE}  ->  {'ENCONTRADO' if config.ENV_FILE.exists() else 'NÃO EXISTE'}")

    if not config.ENV_FILE.exists():
        parecidos = [p.name for p in config.RAIZ.iterdir()
                     if p.is_file() and ("env" in p.name.lower() or p.suffix == ".json")]
        print(f"  Arquivos parecidos na pasta: {parecidos or 'nenhum'}")
        print("  O arquivo precisa se chamar exatamente '.env' (com o ponto, sem .txt) e ficar na raiz.")
        problemas += 1
    else:
        nomes_no_arquivo = list(dotenv_values(config.ENV_FILE).keys())
        print(f"  Nomes de variáveis dentro dele: {nomes_no_arquivo}")
        for nome in nomes_no_arquivo:
            if nome not in VARS:
                if nome.upper().startswith("SUPABASE") and "KEY" not in nome.upper() and nome != "SUPABASE_URL":
                    print(f"  ⚠ '{nome}' não é usado pelo bot. Se é a chave do Supabase, renomeie para SUPABASE_KEY.")
                else:
                    sug = difflib.get_close_matches(nome, VARS, n=1, cutoff=0.6)
                    print(f"  ⚠ '{nome}' não é usado pelo bot." + (f" Você quis dizer '{sug[0]}'?" if sug else ""))

    print("\nVariáveis lidas:")
    for nome in VARS:
        valor = os.getenv(nome, "") if nome != "SUPABASE_KEY" else config.SUPABASE_KEY
        if nome in ("META", "USERS_JSON", "SUPABASE_URL", "PAINEL_CHAT_ID", "PAINEL_URL"):
            exibir = valor if nome != "USERS_JSON" else f"{len(config.USERS)} usuário(s): {list(config.USERS.values())}"
        else:
            exibir = mascara(valor) if valor else ""
        if valor:
            print(f"  OK       {nome:15} {exibir}")
        elif nome in OPCIONAIS:
            print(f"  (vazio)  {nome:15} opcional")
        else:
            print(f"  FALTANDO {nome:15}")
            problemas += 1
        antes = no_terminal.get(nome)
        if antes is not None and valor and antes != valor:
            print(f"           ↳ o terminal já tinha {nome} com outro valor; o do .env foi usado.")
        if antes == "" and nome in ("SUPABASE_KEY",):
            print("           ↳ o terminal tinha SUPABASE_KEY VAZIA (era isso que escondia o .env).")

    for erro in config.ERROS:
        print(f"  ERRO: {erro}")
        problemas += 1

    print("\nTeste de conexão:")
    try:
        bot = telegram.call("getMe")
        print(f"  Telegram OK : @{bot['username']}")
    except Exception as e:
        print(f"  Telegram FALHOU: {e}")
        problemas += 1
    try:
        headers = store._headers()
    except Exception:
        headers = None
    if not headers or "apikey" not in headers:
        print(f"  Supabase FALHOU: o código monta headers={headers!r} -> o pedido sai SEM 'apikey'.")
        print("    -> o problema NÃO é a chave: é o código de core/store.py (função _headers).")
        print("       Ela precisa terminar com 'return h' FORA de qualquer 'if'. Compare com o arquivo do zip.")
        problemas += 1
    else:
        print(f"  Headers enviados ao Supabase: {sorted(headers)}  (nomes apenas)")
        try:
            store.ativos(limit=1)
            print("  Supabase OK : tabela 'aportes' respondeu")
        except Exception as e:
            print(f"  Supabase FALHOU: {e}")
            msg = str(e)
            if "42501" in msg or "permission denied" in msg:
                print("    -> a chave funciona, mas a tabela não tem permissão para ela (mudança do Supabase em 2026).")
                print("       Rode no SQL Editor:  grant select, insert, update, delete on public.aportes to service_role;")
            elif "No API key found" in msg:
                print("    -> o Supabase não recebeu o header 'apikey' (veja a linha de headers acima).")
            elif "Invalid API key" in msg or "Invalid JWT" in msg:
                print("    -> chave inválida/revogada: copie a SECRET atual em Settings > API Keys (não a publishable).")
            elif "401" in msg or "403" in msg:
                print("    -> acesso negado: confira se é a chave SECRET (sb_secret_...) e se o projeto não está pausado.")
            if "404" in msg or "PGRST205" in msg or "does not exist" in msg:
                print("    -> a tabela 'aportes' não existe: rode o schema.sql no SQL Editor do Supabase.")
            if "42703" in msg or "column" in msg:
                print("    -> falta coluna: rode o 'alter table ... add column if not exists tg_chat_id bigint'.")
            problemas += 1

    print("\n" + ("Tudo certo." if not problemas else f"{problemas} problema(s) acima."))
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
