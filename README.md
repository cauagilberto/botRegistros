# Cofre Viagem

[![Testes](https://github.com/cauagilberto/botRegistros/actions/workflows/tests.yml/badge.svg)](https://github.com/cauagilberto/botRegistros/actions/workflows/tests.yml)

Bot de Telegram para um casal registrar, num grupo, os depósitos de uma reserva de viagem.
Basta mandar `/aporte 250` (ou só `250`) e o valor entra no banco, o progresso da meta é
recalculado e uma mensagem fixada no grupo é atualizada.

```
/aporte 1.234,56 passagem   →  R$ 1.234,56 registrado para Ana!
                               Meta: R$ 15.000,00
                               Arrecadado: R$ 1.234,56 (8%)
                               ▓░░░░░░░░░
```

## Arquitetura

```mermaid
flowchart LR
    TG[Telegram] -- "POST /api/webhook<br/>X-Telegram-Bot-Api-Secret-Token" --> W[api/webhook.py<br/>Vercel Function]
    W --> B[core/bot.py<br/>lógica pura]
    B --> S[core/store.py<br/>adaptador]
    S -- "PostgREST (HTTPS)" --> DB[(Supabase<br/>Postgres)]
    W --> P[core/painel.py]
    P --> T[core/telegram.py]
    W --> T
    T -- "Bot API" --> TG
```

| Camada | Responsabilidade | Conhece rede? |
|---|---|---|
| `api/webhook.py` | cola HTTP: valida o secret, lê o update, sempre responde 200 | sim |
| `core/bot.py` | interpreta comandos e monta as respostas | **não** (testável sem mocks de HTTP) |
| `core/store.py` | único arquivo que conhece o Supabase | sim |
| `core/telegram.py`, `core/painel.py` | Bot API e painel fixado | sim |

Decisões de projeto:

- **Webhook serverless em vez de polling:** não precisa de máquina ligada 24h; custo zero na Vercel Hobby.
- **Sem framework de bot:** só `requests`. Menos dependências e cold start menor.
- **Idempotência:** o id do aporte é `tg-<chat>-<mensagem>` e o insert usa `on_conflict=id` + `ignore-duplicates`. Se o Telegram reenviar a mesma mensagem, nada é duplicado.
- **Webhook sempre responde 200:** erro interno vira mensagem amigável no chat, nunca laço de reenvio.
- **Fuso:** a Vercel roda em UTC; as datas usam `UTC-3`.
- **Retry só onde é seguro:** `store.py` repete em falha de rede/502/503/504 (POST e PATCH são idempotentes); o Telegram não, para não duplicar mensagens.
- **Banco fechado:** RLS ligado e sem policies; só a chave secreta (server-side) acessa.

## Comandos

| Comando | O que faz |
|---|---|
| `/aporte <valor> [descrição]` | registra um depósito (`250`, `350,75`, `1.234,56`, `R$ 50`) |
| `aportei 200`, `guardei 200`, `200` | atalhos para `/aporte` |
| `/total` | progresso da meta |
| `/extrato` | últimos aportes |
| `/desfazer` | cancela o seu último aporte |
| `/chatid` | mostra o ID do chat e o seu (útil na configuração) |

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # preencha
python scripts/check_env.py     # confere variáveis e testa Supabase + Telegram
pytest                          # testes (não usam rede)
python dev_bot.py               # conversa com o bot no terminal, usando o banco real
```

Variáveis de ambiente: veja `.env.example`. Esquema do banco: `schema.sql`.

## Deploy

1. Rode `schema.sql` no SQL Editor do Supabase.
2. Importe o repositório na Vercel e cadastre as variáveis de `.env.example` em *Settings → Environment Variables*.
3. Depois do deploy: `python scripts/telegram_setup.py set https://SEU-PROJETO.vercel.app`.
4. No @BotFather: `/setprivacy` → *Disable*. Adicione o bot ao grupo e torne-o administrador (para fixar o painel).

## Testes

`pytest --cov=core --cov=api` — a rede é bloqueada em `tests/conftest.py` na camada mais baixa do
`requests`, então nenhum teste fala com Supabase ou Telegram de verdade. O CI roda a mesma suíte a cada push.

## Roadmap

- [ ] Valores monetários com `Decimal` em vez de `float`
- [ ] Restringir o bot a um `ALLOWED_CHAT_IDS`
- [ ] Dashboard web somente-leitura (view no Supabase)
- [ ] Logging estruturado + alerta de erro (Sentry)
- [ ] Conciliação do declarado × extrato bancário (Open Finance)
