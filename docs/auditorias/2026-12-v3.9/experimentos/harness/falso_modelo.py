"""Servidor local que imita a API de mensagens com respostas ROTEIRIZADAS. Nenhum crédito, nenhuma rede externa.
Uso: python3 falso_modelo.py <porta> <roteiro.json> <log.jsonl>
roteiro: {"principal":[turno,...],"<cargo>":[turno,...]}; turno = {"texto":"..."} ou {"ferramenta":"Bash","entrada":{...}} ou lista de ferramentas."""
import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
porta, rot, log = int(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3]
cont, trava = {}, threading.Lock()
def quem(req):
    s = json.dumps(req.get("system",""), ensure_ascii=False)
    for c in rot:
        if c != "principal" and rot[c] and rot[c][0].get("marca") and rot[c][0]["marca"] in s: return c
    return "principal"
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_HEAD(self): self.send_response(200); self.end_headers()
    def do_GET(self): self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(b'{"data":[]}')
    def do_POST(self):
        corpo=self.rfile.read(int(self.headers.get("content-length",0)))
        try: req=json.loads(corpo)
        except Exception: req={}
        if "count_tokens" in self.path:
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(json.dumps({"input_tokens":len(corpo)//4}).encode()); return
        if "/messages" not in self.path:
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(b"{}"); return
        c=quem(req); tools=[t.get("name") for t in req.get("tools",[])]
        aux = not tools
        with trava:
            i=cont.get(c,0)
            if not aux: cont[c]=i+1
            open(log,"a").write(json.dumps({"quem":c,"aux":aux,"i":i,"model":req.get("model"),"tools":tools,"system_chars":len(json.dumps(req.get("system",""),ensure_ascii=False)),"tools_chars":len(json.dumps(req.get("tools",[]),ensure_ascii=False)),"messages":req.get("messages"),"system":req.get("system")},ensure_ascii=False)+"\n")
        import re as _re
        ids=_re.findall(r'agentId\W+([0-9a-f]{8,})',json.dumps(req.get("messages",[])))
        turnos=[t for t in rot.get(c,[]) if "marca" not in t or len(t)>1]
        t = {"texto":"ok"} if aux or i>=len(turnos) else turnos[i]
        if ids: t=json.loads(json.dumps(t).replace("@AGENTE",ids[0]))
        blocos=[]
        for n,f in enumerate(t.get("ferramentas",[t] if "ferramenta" in t else [])): blocos.append({"type":"tool_use","id":f"toolu_{c}_{i}_{n}".replace("-","_"),"name":f["ferramenta"],"input":f["entrada"]})
        if not blocos: blocos=[{"type":"text","text":t.get("texto","ok")}]
        stop="tool_use" if blocos[0]["type"]=="tool_use" else "end_turn"
        uso={"input_tokens":10,"output_tokens":5,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}
        if not req.get("stream"):
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers()
            self.wfile.write(json.dumps({"id":"msg_x","type":"message","role":"assistant","model":req.get("model"),"content":blocos,"stop_reason":stop,"stop_sequence":None,"usage":uso}).encode()); return
        self.send_response(200); self.send_header("content-type","text/event-stream"); self.end_headers()
        def ev(n,d): self.wfile.write(f"event: {n}\ndata: {json.dumps(d,ensure_ascii=False)}\n\n".encode()); self.wfile.flush()
        ev("message_start",{"type":"message_start","message":{"id":f"msg_{c}_{i}","type":"message","role":"assistant","model":req.get("model"),"content":[],"stop_reason":None,"stop_sequence":None,"usage":uso}})
        for k,b in enumerate(blocos):
            if b["type"]=="text":
                ev("content_block_start",{"type":"content_block_start","index":k,"content_block":{"type":"text","text":""}}); ev("content_block_delta",{"type":"content_block_delta","index":k,"delta":{"type":"text_delta","text":b["text"]}})
            else:
                ev("content_block_start",{"type":"content_block_start","index":k,"content_block":{**b,"input":{}}}); ev("content_block_delta",{"type":"content_block_delta","index":k,"delta":{"type":"input_json_delta","partial_json":json.dumps(b["input"],ensure_ascii=False)}})
            ev("content_block_stop",{"type":"content_block_stop","index":k})
        ev("message_delta",{"type":"message_delta","delta":{"stop_reason":stop,"stop_sequence":None},"usage":{"output_tokens":5}}); ev("message_stop",{"type":"message_stop"})
ThreadingHTTPServer(("127.0.0.1",porta),H).serve_forever()
