"""A tiny local HTTP stand-in for the Hindsight API, used ONLY by tests.

It lets the real `hindsight-client` SDK serialise requests and parse responses.
It does word matching, not real memory, so it proves nothing about Hindsight's
quality or about the live Cloud service.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

API_KEY = "stub-key"
BANKS: dict[str, dict] = {}


def bank_profile(bank_id):
    return {"bank_id": bank_id, "name": bank_id, "mission": "",
            "disposition": {"skepticism": 3, "literalism": 3, "empathy": 3}}


def fact(doc_id, item):
    return {"id": f"id-{doc_id}", "text": item["content"], "type": "world", "document_id": doc_id,
            "metadata": item.get("metadata") or {}, "tags": item.get("tags") or []}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, body, status=200):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.headers.get("Authorization") != f"Bearer {API_KEY}":
            return self._send({"detail": "unauthorized"}, 401)
        path = urlparse(self.path).path
        if path == "/v1/default/banks" and self.command == "GET":
            return self._send({"banks": [], "total": 0, "limit": 100, "offset": 0})
        match = re.match(r"/v1/default/banks/([^/]+)(/.*)?$", path)
        if not match:
            return self._send({"detail": "not found"}, 404)
        bank_id, rest = unquote(match[1]), match[2] or ""
        docs = BANKS.get(bank_id)
        if rest == "" and self.command == "PUT":
            BANKS.setdefault(bank_id, {})
            return self._send(bank_profile(bank_id))
        if rest == "" and self.command == "DELETE":
            BANKS.pop(bank_id, None)
            return self._send({"success": True})
        if rest == "/memories" and self.command == "POST":
            docs = BANKS.setdefault(bank_id, {})
            for item in body["items"]:
                docs[item["document_id"]] = item
            return self._send({"success": True, "bank_id": bank_id, "items_count": len(body["items"]),
                               "async": False})
        if docs is None:
            return self._send({"detail": "bank not found"}, 404)
        words = set(re.findall(r"[a-z]{4,}", body.get("query", "").lower()))
        ranked = sorted(docs.items(), key=lambda kv: -len(words & set(re.findall(r"[a-z]{4,}", kv[1]["content"].lower()))))
        if rest == "/memories/recall":
            return self._send({"results": [fact(d, i) for d, i in ranked[:10]]})
        if rest == "/reflect":
            return self._send({"text": "Stub reflection.", "based_on": {
                "memories": [{"id": f"id-{d}", "text": i["content"], "document_id": d} for d, i in ranked[:3]]}})
        if rest == "/memories/list":
            items = [{"id": f"id-{d}", "text": i["content"], "context": i.get("context") or "", "date": "",
                      "fact_type": "world", "entities": "", "document_id": d} for d, i in docs.items()]
            return self._send({"items": items, "total": len(items), "limit": 100, "offset": 0})
        if rest.startswith("/documents/") and self.command == "DELETE":
            docs.pop(unquote(rest.split("/", 2)[2]), None)
            return self._send({"success": True, "message": "ok", "document_id": "x", "memory_units_deleted": 1})
        return self._send({"detail": "not found"}, 404)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _handle


def start(port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8899), Handler).serve_forever()
