"""用 curl 对百炼 MCP 端点发 initialize，判定 Harness 服务码是否存在（200=存在，404=无）。"""
import io
import json
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

cfg = json.load(open(r"<home>\.bailian\config.json", encoding="utf-8"))
KEY = cfg["aliyun-main"]["api_key"]
BASE = "https://dashscope.aliyuncs.com/api/v1/mcps"

CODES = [
    "EnhancedSearch", "VerticalSearch", "WebParser", "WebParse", "WebReader",
    "WebCrawler", "TextGenerateImage", "ImageGenerate", "TextToSpeech",
    "SpeechSynthesis", "SpeechRecognition", "CodeInterpreter", "WebSearch",
    "KnowledgeBase", "Memory", "ManagedAgent", "Sandbox", "HarnessAgent",
    "VideoGenerate", "TextToVideo", "ParseX", "DocumentParse", "ImageEdit",
    "BailianWebSearch", "QuarkSearch", "IflowSearch",
]

INIT = json.dumps({
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2024-11-05",
               "capabilities": {},
               "clientInfo": {"name": "zcode-probe", "version": "1"}},
})

found = []
for c in CODES:
    r = subprocess.run(
        ["curl", "-s", "-m", "25", "-o", "-", "-w", "\n__HTTP:%{http_code}",
         BASE + "/" + c + "/mcp",
         "-H", "Content-Type: application/json",
         "-H", "Accept: application/json, text/event-stream",
         "-H", "Authorization: Bearer " + KEY,
         "--data-binary", INIT],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip()
    body, _, code = out.rpartition("__HTTP:")
    code = code.strip()
    tip = body.replace("\r", " ").replace("\n", " ")[:150]
    mark = "OK  " if code == "200" else ("NO  " if code == "404" else "??  ")
    print(f"{mark} {c:22} HTTP {code}  {tip}")
    if code == "200":
        found.append(c)

print("\nFOUND:", found)
json.dump(found, open("mcp_found.json", "w", encoding="utf-8"))
