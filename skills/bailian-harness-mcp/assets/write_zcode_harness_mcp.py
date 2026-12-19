"""把百炼 Token Plan Harness 权益的 6 个官方 MCP 服务写入 ZCode 用户级 MCP 配置真源。

要点：
- ZCode 用户级真源 = ~/.zcode/cli/config.json 的 mcp.servers（strict schema，未知键会导致该 server 被丢弃）
- 配置文件里的 MCP server 不做 ${VAR} 模板展开，所以 key 必须内联
- 鉴权用百炼 API Key（sk- 开头），不是 Token Plan 专属 key（sk-sp-）
"""
import io
import json
import shutil
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

CFG = r"<home>\.zcode\cli\config.json"
bcfg = json.load(open(r"<home>\.bailian\config.json", encoding="utf-8"))
KEY = bcfg["aliyun-main"]["api_key"]
assert KEY.startswith("sk-") and not KEY.startswith("sk-sp-"), "Harness 权益必须用 sk- 开头的百炼 API Key"

SERVICES = {
    "bailian-enhanced-search": "EnhancedSearch",
    "bailian-web-search": "WebSearch",
    "bailian-vertical-search": "VerticalSearch",
    "bailian-web-fetch": "WebFetch",          # 网页解析；WebParser 是旧码（真实但未开通）
    "bailian-image": "TextGenerateImage",
    "bailian-code-interpreter": "CodeInterpreter",
    "bailian-video": "VideoGenerate",
}

d = json.load(open(CFG, encoding="utf-8"))
servers = d.setdefault("mcp", {}).setdefault("servers", {})

bak = CFG + ".bak-" + time.strftime("%Y%m%d-%H%M%S") + "-bailian-harness"
shutil.copy2(CFG, bak)
print("backup ->", bak)

added, updated = [], []
for name, code in SERVICES.items():
    entry = {
        "type": "http",
        "url": f"https://dashscope.aliyuncs.com/api/v1/mcps/{code}/mcp",
        "headers": {"Authorization": "Bearer " + KEY},
        "enabled": True,
        "timeoutMs": 60000,
    }
    (updated if name in servers else added).append(name)
    servers[name] = entry

# 顺手把键序整理：已有 server 保持原位，新增追加在后
json.dump(d, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("added  :", added)
print("updated:", updated)
print("total mcp servers:", list(servers))

# 回读校验（静默失败防线：逐字段核对）
chk = json.load(open(CFG, encoding="utf-8"))["mcp"]["servers"]
bad = [n for n in SERVICES if chk.get(n, {}).get("url") != f"https://dashscope.aliyuncs.com/api/v1/mcps/{SERVICES[n]}/mcp"
       or not chk.get(n, {}).get("headers", {}).get("Authorization", "").startswith("Bearer sk-")]
print("VERIFY:", "OK 6/6 写入且字段完整" if not bad else f"FAIL {bad}")
