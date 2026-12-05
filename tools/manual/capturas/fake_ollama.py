"""Servidor mínimo que imita a API do Ollama, só para a captura da janela do assistente de IA."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ANSWER = (
    "O estudo contou com **214 estudantes** de graduação e pós-graduação de três universidades (p. 1). "
    "Os participantes responderam a um teste de compreensão logo após a leitura e outro uma semana depois, "
    "e parte deles foi entrevistada (p. 3).\n\n"
    "Principais achados:\n\n"
    "- **Mapas conceituais** tiveram a maior retenção após uma semana, cerca de 81% (p. 5).\n"
    "- **Perguntas ao texto** e **resumos próprios** vieram em seguida, com 74% e 68% (p. 5).\n"
    "- O **simples sublinhado** ficou bem abaixo, com 42% (p. 5).\n\n"
    "Os autores concluem que anotar com estratégia, mantendo o vínculo entre a nota e a página de origem, "
    "favorece uma leitura mais profunda (p. 7)."
)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/api/tags"):
            self._json({"models": [{"name": n} for n in
                                   ("gemma4:12b", "qwen3.6:latest", "deepseek-r1:14b", "multilingual-e5-large:latest")]})
        elif self.path.startswith("/api/ps"):
            self._json({"models": [{"name": "gemma4:12b", "size": 9_000_000_000, "size_vram": 9_000_000_000}]})
        else:
            self._json({})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path.startswith("/api/chat"):
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            words = ANSWER.split(" ")
            for i, w in enumerate(words):
                piece = w + (" " if i < len(words) - 1 else "")
                self.wfile.write((json.dumps({"message": {"content": piece}, "done": False}) + "\n").encode())
                time.sleep(0.004)
            self.wfile.write((json.dumps({"message": {"content": ""}, "done": True, "prompt_eval_count": 3000,
                                          "eval_count": 220}) + "\n").encode())
        elif self.path.startswith("/api/embed"):
            self._json({"embeddings": [[0.0] * 8 for _ in body.get("input", [])]})
        elif self.path.startswith("/api/show"):
            self._json({"model_info": {"general.context_length": 131072}})
        else:
            self._json({"done": True})


def start(port=11434):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
