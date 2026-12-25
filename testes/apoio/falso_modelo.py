"""Servidor local que imita a API de mensagens com respostas ROTEIRIZADAS: sem conta, sem crédito, sem rede externa.

Serve para rodar o Claude Code de verdade e ver o que a PLATAFORMA faz com os hooks, o sandbox e as skills.
Não diz nada sobre a qualidade dos agentes: quem "responde" aqui é o roteiro.

  python3 falso_modelo.py <roteiro.json> <registro.jsonl>      # imprime a porta escolhida

Roteiro: {"principal": [passo, ...], "<cargo>": [{"marca": "trecho do prompt do cargo"}, passo, ...]}
Passo: {"texto": "..."} ou {"ferramenta": "Bash", "entrada": {...}}. Acabou o roteiro, responde "ok".
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROTEIRO = json.load(open(sys.argv[1], encoding="utf-8"))
REGISTRO = sys.argv[2]
contagem, trava = {}, threading.Lock()
USO = {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}


def quem_fala(req):
    sistema = json.dumps(req.get("system", ""), ensure_ascii=False)
    return next((c for c, passos in ROTEIRO.items() if passos and passos[0].get("marca") and passos[0]["marca"] in sistema),
                "principal")


def proximo_passo(req):
    cargo = quem_fala(req)
    passos = [p for p in ROTEIRO.get(cargo, []) if "marca" not in p]
    with trava:
        i = contagem.get(cargo, 0)
        if req.get("tools"):  # sem ferramentas é chamada auxiliar da plataforma (título, resumo): não gasta passo
            contagem[cargo] = i + 1
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(json.dumps({"quem": cargo, "messages": req.get("messages")}, ensure_ascii=False) + "\n")
    passo = passos[i] if req.get("tools") and i < len(passos) else {"texto": "ok"}
    if "ferramenta" in passo:
        return {"type": "tool_use", "id": f"toolu_{cargo}_{i}".replace("-", "_"), "name": passo["ferramenta"], "input": passo["entrada"]}
    return {"type": "text", "text": passo["texto"]}


class Api(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def responder(self, corpo, tipo="application/json"):
        self.send_response(200)
        self.send_header("content-type", tipo)
        self.end_headers()
        self.wfile.write(corpo)

    def do_HEAD(self):
        self.responder(b"")

    def do_GET(self):
        self.responder(b'{"data": []}')

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get("content-length", 0)))
        if "count_tokens" in self.path:
            return self.responder(json.dumps({"input_tokens": len(corpo) // 4}).encode())
        if "/messages" not in self.path:
            return self.responder(b"{}")
        req = json.loads(corpo)
        bloco = proximo_passo(req)
        parada = "tool_use" if bloco["type"] == "tool_use" else "end_turn"
        msg = {"id": "msg_x", "type": "message", "role": "assistant", "model": req.get("model"), "stop_sequence": None, "usage": USO}
        if not req.get("stream"):
            return self.responder(json.dumps({**msg, "content": [bloco], "stop_reason": parada}).encode())
        if bloco["type"] == "text":
            vazio, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": bloco["text"]}
        else:
            vazio, delta = {**bloco, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(bloco["input"])}
        eventos = [{"type": "message_start", "message": {**msg, "content": [], "stop_reason": None}},
                   {"type": "content_block_start", "index": 0, "content_block": vazio},
                   {"type": "content_block_delta", "index": 0, "delta": delta},
                   {"type": "content_block_stop", "index": 0},
                   {"type": "message_delta", "delta": {"stop_reason": parada, "stop_sequence": None}, "usage": {"output_tokens": 5}},
                   {"type": "message_stop"}]
        self.responder("".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in eventos).encode(), "text/event-stream")


servidor = ThreadingHTTPServer(("127.0.0.1", 0), Api)
print(servidor.server_address[1], flush=True)
servidor.serve_forever()
