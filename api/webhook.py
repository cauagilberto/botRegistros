import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


ERRO_IMPORT = None
try:
    from core import config, painel, telegram
    from core.bot import handle, muta_estado
except Exception as e:
    ERRO_IMPORT = f"{type(e).__name__}: {str(e)[:200]}"
    print("FALHA AO IMPORTAR O BOT:\n" + traceback.format_exc())

OBRIGATORIAS_PRODUCAO = ("BOT_TOKEN", "WEBHOOK_SECRET", "USERS_JSON", "META", "SUPABASE_URL", "SUPABASE_KEY")


def texto_estado() -> tuple[int, str]:
    if ERRO_IMPORT:
        return 503, f"Cofre Viagem: FALHA AO INICIAR\n{ERRO_IMPORT}\nVeja o traceback em Vercel > Logs."
    faltando = config.faltando(*OBRIGATORIAS_PRODUCAO)
    linha = "config: OK" if not faltando else "config: FALTANDO " + ", ".join(faltando)
    problemas = "\n".join(config.ERROS)
    return 200, "Cofre Viagem bot no ar\n" + linha + (f"\n{problemas}" if problemas else "")


def processar(update: dict):
    msg = update.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")
    user_id = msg.get("from", {}).get("id")
    text, mid = msg.get("text") or "", msg.get("message_id")
    if not (chat_id and user_id and text):
        return

    try:
        reply = handle(text, user_id, mid, chat_id)
    except Exception as e:
        print("Erro no handle:", repr(e))
        reply = "Falha ao acessar o banco, tenta de novo daqui a pouco."

    if reply:
        telegram.send(chat_id, reply, reply_to=mid)

    if muta_estado(text):
        try:
            painel.atualizar()
        except Exception as e:
            print("Erro no painel:", repr(e))

#API = f"https://api.telegram.org/bot{BOT_TOKEN}"

class handler(BaseHTTPRequestHandler):
    def _responder(self, status: int = 200, body: bytes = b"ok"):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)
    
    def do_GET(self):
        status, corpo = texto_estado()
        self._responder(status, corpo.encode())

    def do_POST(self):
        if ERRO_IMPORT:
            self._responder(503, b"bot nao iniciou")
            return
        recebido = self.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if not config.WEBHOOK_SECRET or recebido != config.WEBHOOK_SECRET:
            self._responder(403, b"forbidden")
            return
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
            processar(json.loads(self.rfile.read(tamanho) or b"{}"))
        except Exception as e:
            print("Erro no webhook:", repr(e))
        self._responder()

