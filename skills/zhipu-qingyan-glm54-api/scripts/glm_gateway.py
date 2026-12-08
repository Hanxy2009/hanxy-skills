"""OpenAI-compatible gateway for chatglm.cn GLM-5.4 (personal use only).

  set GLM_REFRESH_TOKEN=<refresh_token>   (or put it in token.json)
  python glm_gateway.py --port 8099

  GET  /v1/models
  POST /v1/chat/completions   stream / non-stream, text + image_url
"""
import argparse
import base64
import json
import os
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

from glm_client import GLMClient

_lock = threading.Lock()
_state = {"client": None, "ts": 0}


def get_client():
    with _lock:
        now = time.time()
        if _state["client"] and now - _state["ts"] < 6 * 3600:
            return _state["client"]
        c = GLMClient()
        if not c.refresh_token:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token.json")
            if os.path.exists(path):
                c.refresh_token = json.load(open(path, encoding="utf-8")).get("refresh_token")
        c.refresh()
        _state["client"] = c
        _state["ts"] = now
        return c


def save_image(url_or_b64):
    """Download/decode an OpenAI image_url into a temp file, return path."""
    if url_or_b64.startswith("data:"):
        head, b64 = url_or_b64.split(",", 1)
        ext = "png" if "png" in head else "jpg"
        fd, p = tempfile.mkstemp(suffix="." + ext)
        with os.fdopen(fd, "wb") as f:
            f.write(base64.b64decode(b64))
        return p
    r = requests.get(url_or_b64, timeout=60)
    r.raise_for_status()
    ct = r.headers.get("content-type", "")
    ext = "png" if "png" in ct else "jpg"
    fd, p = tempfile.mkstemp(suffix="." + ext)
    with os.fdopen(fd, "wb") as f:
        f.write(r.content)
    return p


def to_prompt_and_files(messages):
    """Flatten OpenAI messages to text + upload image parts."""
    texts = []
    files = []
    c = get_client()
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if isinstance(content, str):
            texts.append(content)
            continue
        for p in content or []:
            t = p.get("type")
            if t == "text":
                texts.append(p.get("text", ""))
            elif t == "image_url":
                u = p.get("image_url", {})
                u = u.get("url") if isinstance(u, dict) else u
                try:
                    path = save_image(u)
                    r = c.upload(path)
                    files.append({"file_id": r["file_id"], "file_url": r["file_url"],
                                  "file_name": r["file_name"], "file_type": r["file_type"]})
                finally:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
    prompt = "\n".join(x for x in texts if x)
    return prompt, files


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.rstrip("/") == "/v1/models":
            ids = ["glm-5.4", "glm-5.3", "glm-5.3-flash"]
            self._json(200, {"object": "list", "data": [
                {"id": i, "object": "model", "owned_by": "zhipu"} for i in ids]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.rstrip("/").endswith("/chat/completions"):
            self._json(404, {"error": "not found"})
            return
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        model = req.get("model", "glm-5.4")
        stream = bool(req.get("stream"))
        effort = req.get("reasoning_effort") or "max"
        networking = bool(req.get("web_search") or req.get("networking"))
        try:
            prompt, files = to_prompt_and_files(req.get("messages", []))
            client = get_client()
            cid = "chatcmpl-" + uuid.uuid4().hex[:24]
            created = int(time.time())

            human = os.environ.get("GLM_HUMANIZE", "1") != "0"
            if not stream:
                out = client.chat(prompt, model=model, effort=effort,
                                  networking=networking, files=files or None,
                                  human=human)
                msg = {"role": "assistant", "content": out["text"]}
                if out.get("think"):
                    msg["reasoning_content"] = out["think"]
                self._json(200, {
                    "id": cid, "object": "chat.completion", "created": created, "model": model,
                    "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                })
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            def send(obj):
                self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode())
                self.wfile.flush()

            base = {"id": cid, "object": "chat.completion.chunk", "created": created, "model": model}
            send({**base, "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]})
            for kind, delta in client.chat_stream(
                    prompt, model=model, effort=effort, networking=networking,
                    files=files or None, human=human):
                d = {"content": delta} if kind == "text" else {"reasoning_content": delta}
                send({**base, "choices": [{"index": 0, "delta": d, "finish_reason": None}]})
            send({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except Exception as e:
            try:
                self._json(502, {"error": {"message": str(e)}})
            except Exception:
                pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    args = ap.parse_args()
    print(f"listening http://127.0.0.1:{args.port}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
