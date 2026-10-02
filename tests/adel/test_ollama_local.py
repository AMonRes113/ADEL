import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from src.assistant.ajolote_v7.llm.ollama import GeneradorLocal

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/api/tags':
            body=json.dumps({'models':[{'name':'qwen2.5:3b'},{'name':'other:1b'}]}).encode()
            self.send_response(200); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
        else: self.send_response(404); self.end_headers()
    def do_POST(self):
        if self.path != '/api/chat': self.send_response(404); self.end_headers(); return
        _=self.rfile.read(int(self.headers.get('Content-Length','0')))
        self.send_response(200); self.send_header('Content-Type','application/x-ndjson'); self.end_headers()
        for obj in [{'message':{'content':'hola '}},{'message':{'content':'desde Ollama'},'done':True}]:
            self.wfile.write((json.dumps(obj)+'\n').encode()); self.wfile.flush()
    def log_message(self,*args): pass

def test_local_ollama_status_and_generation():
    server=HTTPServer(('127.0.0.1',0),Handler); t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
    try:
        cfg={'ollama':{'enabled':True,'base_url':f'http://127.0.0.1:{server.server_port}','model':'missing:9b','ping_timeout':1,'timeout':2,'num_predict':20,'num_ctx':512}}
        g=GeneradorLocal(cfg)
        assert g.estado()['model']=='qwen2.5:3b'
        assert g.estado()['model_ready'] is True
        assert g.generar([{'role':'user','content':'hola'}])=='hola desde Ollama'
    finally:
        server.shutdown(); server.server_close()
