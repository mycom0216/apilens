"""표준 라이브러리 http.server 기반 데모 UI + /api/ask."""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .rag import ApiLens

PAGE = """<!doctype html><meta charset="utf-8"><title>ApiLens</title>
<body style="font-family:sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem">
<h1>ApiLens</h1><p>OpenAPI 명세 질문 → 근거 인용 답변 (근거 없으면 기권)</p>
<form onsubmit="go(event)"><input id="q" style="width:75%;padding:.5rem" placeholder="예: 주문 취소 조건은?">
<button>질문</button></form><pre id="out" style="white-space:pre-wrap"></pre>
<script>
async function go(e) {
  e.preventDefault();
  const r = await fetch("/api/ask?q=" + encodeURIComponent(q.value));
  const j = await r.json();
  out.textContent = j.text + "\\n\\n" +
    (j.abstained ? "(기권)" : "근거: " + j.citations.map(c => c.chunk_id).join(", "));
}
</script>"""


# 요청마다 명세 파일을 읽거나 검색 인덱스를 새로 만들 필요가 없다. 클로저가 이미 초기화된 ApiLens 인스턴스를 핸들러에서 공유하도록 한다.
def make_handler(lens: ApiLens):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/api/ask":
                q = parse_qs(u.query).get("q", [""])[0]
                body = json.dumps(lens.ask(q).to_dict(), ensure_ascii=False)
                ctype = "application/json"
            else:
                body, ctype = PAGE, "text/html"
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass
    return H


def serve(lens: ApiLens, port: int = 8000) -> None:
    print(f"ApiLens on http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), make_handler(lens)).serve_forever()
