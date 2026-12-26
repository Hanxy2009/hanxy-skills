#!/bin/bash
# 免费通道一键探活  2026-12-22 建档（skill free-model-channels）
# 用法: probe_free_channels.sh [--live]   --live = 加一次混元真实调用（免费档，1 次）
# 说明: ZCode 池通道（start-plan/闲时池）无法在 bash 内探测，请在 ZCode 会话内用 ListModels 查 account:bigmodel-* 条目。

set -u
LIVE=0
[ "${1:-}" = "--live" ] && LIVE=1

say() { printf '%s\n' "$*"; }

say "== 0. 候选通道注册状态（key 是否已入库 <cred-dir>/） =="
for k in siliconflow modelscope volc_ark zhipu_open openrouter; do
  if [ -f "<home>/<cred-dir>/${k}_key.txt" ]; then say "  ${k}: key 已入库"; else say "  ${k}: 未注册/未入库（入口见 references/websites.md）"; fi
done

say "== 0.5 OpenRouter 账户状态 =="
ORKEY=$(tr -d '\r\n' < "<home>/<cred-dir>/openrouter_key.txt" 2>/dev/null)
if [ -n "$ORKEY" ]; then
  o=$(curl -s -m 15 https://openrouter.ai/api/v1/key -H "Authorization: Bearer $ORKEY" 2>/dev/null | head -c 200)
  if [ -n "$o" ]; then say "  /key -> $o"; else say "  /key 无响应（网络/代理检查）"; fi
  if [ "$LIVE" = "1" ]; then
    printf '{"model":"openrouter/free","messages":[{"role":"user","content":"只回复两个字：在线"}],"max_tokens":64}' > /tmp/or_probe.json
    oc=$(curl -s -m 60 -o /tmp/or_probe_out.json -w '%{http_code}' https://openrouter.ai/api/v1/chat/completions -H "Authorization: Bearer $ORKEY" -H "Content-Type: application/json" -d @/tmp/or_probe.json)
    say "  openrouter/free 真调 HTTP=$oc -> $(head -c 200 /tmp/or_probe_out.json)"
    [ "$oc" = "200" ] && say "  探针 PASS（429=共享池拥挤，重试即可）"
  fi
fi

say "== 1. 混元桥 v3 (127.0.0.1:18830) =="
h=$(curl -s -m 4 -o /tmp/bridge_health.json -w '%{http_code}' http://127.0.0.1:18830/health 2>/dev/null)
if [ "$h" = "200" ]; then
  say "  /health 200 -> $(head -c 200 /tmp/bridge_health.json)"
else
  say "  /health HTTP=$h （非 200=桥挂；看门狗 WorkBuddyBridgeWatchdog 每 5 分钟拉起，或手动起 bridge）"
fi

if [ "$LIVE" = "1" ]; then
  say "  --live 真调 hy4flash-free（免费档）..."
  KEY=$(cat "<home>/bin/qwen4api/.hy4_bridge_key" 2>/dev/null)
  if [ -z "$KEY" ]; then
    say "  读不到桥 key <home>/bin/qwen4api/.hy4_bridge_key，跳过"
  else
    cat > /tmp/hy4_probe.json <<'EOF'
{"model":"hy4flash-free","messages":[{"role":"user","content":"只回复两个字：在线"}],"max_tokens":32}
EOF
    code=$(curl -s -m 60 -o /tmp/hy4_probe_out.json -w '%{http_code}' \
      http://127.0.0.1:18830/v1/chat/completions \
      -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
      -d @/tmp/hy4_probe.json)
    say "  HTTP=$code -> $(head -c 300 /tmp/hy4_probe_out.json)"
    [ "$code" = "200" ] && say "  探针 PASS（免费池可用）" || say "  探针 FAIL（查 channels.md A1 失效信号；换 hy4flash 再试）"
  fi
fi

say "== 2. TurboOCR 本机 :19527 =="
t=$(curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:19527/ 2>/dev/null)
if [ -n "$t" ] && [ "$t" != "000" ]; then say "  端口在 (HTTP=$t)"; else say "  端口不通（用前需启动 TurboOCR 桌面版）"; fi

say "== 3. 智谱清言网关 =="
say "  网关状态属 skill zhipu-qingyan-glm54-api 的会话进程，此处不探；失效信号=该 skill 坑表"

say "== 4. 池通道（需 ZCode 会话内操作） =="
say "  ListModels 查 account:bigmodel-start-plan/*（窗口外缺席=正常）与 account:bigmodel-offpeak-idle-plan/*"

say "== 完成。未接入候选（硅基流动/魔搭/智谱开放/火山/OpenRouter/Groq）无 key 不探，接入后在此登记。 =="
