import sys, json, base64, os, socket, struct, urllib.request, urllib.parse
CDP = os.environ.get("CDP_HTTP", "http://127.0.0.1:9222")

def http_json(path, method="GET"):
    req = urllib.request.Request(CDP + path, method=method)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

class WS:
    def __init__(self, host, port, path):
        self.sock = socket.create_connection((host, port), timeout=20)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key))
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk: raise RuntimeError("handshake EOF")
            resp += chunk
        head, _, rest = resp.partition(b"\r\n\r\n")
        status = head.split(b"\r\n")[0].decode(errors="replace")
        if " 101 " not in status: raise RuntimeError("handshake failed: " + status)
        self.buf = rest

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk: raise RuntimeError("socket EOF")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send_text(self, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytes([0x81])
        n = len(data)
        if n < 126: header += bytes([0x80 | n])
        elif n < 65536: header += bytes([0x80 | 126]) + struct.pack(">H", n)
        else: header += bytes([0x80 | 127]) + struct.pack(">Q", n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(header + mask + masked)

    def recv_message(self, timeout=20):
        self.sock.settimeout(timeout)
        payload = b""
        while True:
            b1, b2 = self._read(2)
            fin = b1 & 0x80; op = b1 & 0x0F
            masked = b2 & 0x80; n = b2 & 0x7F
            if n == 126: n = struct.unpack(">H", self._read(2))[0]
            elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if masked else None
            data = self._read(n)
            if mask: data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8: raise RuntimeError("close frame")
            if op in (9, 10): continue
            payload += data
            if fin: return payload.decode("utf-8", errors="replace")

def run_eval(ws_path, expr, wait=20):
    p = urllib.parse.urlsplit(CDP)
    host = p.hostname or "127.0.0.1"; port = p.port or 9222
    ws = WS(host, port, ws_path)
    payload = json.dumps({"id": 1, "method": "Runtime.evaluate",
        "params": {"expression": expr, "returnByValue": True, "awaitPromise": True}})
    ws.send_text(payload)
    msg = json.loads(ws.recv_message(wait))
    if "error" in msg:
        print(json.dumps({"error": msg["error"]}, ensure_ascii=False))
    else:
        r = msg.get("result", {}).get("result", {})
        if r.get("subtype") == "error":
            print("PAGE_ERROR: " + str(r.get("description", ""))[:2000])
        else:
            print(json.dumps(r.get("value"), ensure_ascii=False))

def main():
    action = sys.argv[1]
    if action == "tabs":
        for t in http_json("/json/list"):
            if t.get("type") == "page":
                print("%s | %s | %s" % (t["id"], t.get("title", ""), t.get("url", "")))
    elif action == "open":
        url = sys.argv[2]
        r = http_json("/json/new?" + urllib.request.quote(url, safe=""), method="PUT")
        print(json.dumps({"id": r.get("id"), "url": r.get("url"), "title": r.get("title")}, ensure_ascii=False))
    elif action == "close":
        tab = sys.argv[2]
        print(json.dumps(http_json("/json/close/" + tab), ensure_ascii=False))
    elif action in ("eval", "evalfile"):
        ws_path = sys.argv[2]
        if action == "evalfile":
            with open(sys.argv[3], encoding="utf-8") as f:
                expr = f.read()
        else:
            expr = sys.argv[3]
        wait = int(sys.argv[4]) if len(sys.argv) > 4 else 20
        run_eval(ws_path, expr, wait)
    else:
        print("unknown action")

if __name__ == "__main__":
    main()
