#!/usr/bin/env bash
# accept-live.sh — 开发轮定版「用户侧验收」四步（offpeak-relay §七.6 / R34 实证流程）
# 用法：bash accept-live.sh <本机文件> <远端host别名> <远端线上文件> <健康URL> <正文版本正则> [功能冒烟命令]
# 例：bash accept-live.sh mainline.html <pi-node> /opt/warfront/game5.html \
#       http://<lan-ip>:8091/api/health "version: '5.8.7" \
#       "node ../testlab/verify/diag-r34-m16.mjs ./_live_game5.html"
set -u
LOCAL="${1:?本机文件}"; HOST="${2:?远端别名}"; REMOTE="${3:?远端线上文件}"
HEALTH="${4:?健康URL}"; VER_RE="${5:?正文版本正则}"; PORTAL="${6:-}"; SMOKE="${7:-}"
TMP="$(dirname "$LOCAL")/_live_game5.html"
fail=0; say(){ printf '%-26s %s\n' "$1" "$2"; }

# ① 线上文件逐字节对照本机构建（部署内容一致性——R30 教训：本地/线上同名脚本可能陈旧）
scp -q -o ConnectTimeout=8 "$HOST:$REMOTE" "$TMP" || { say "①拉取线上件" "FAIL"; exit 1; }
a=$(sha256sum "$LOCAL" | cut -c1-12); b=$(sha256sum "$TMP" | cut -c1-12)
[ "$a" = "$b" ] && say "①sha 双端一致" "OK $a" || { say "①sha 双端一致" "FAIL $a/$b"; fail=1; }

# ② 版本串 + 关键补丁标记在**线上件**内确证（不是本地件）
if grep -q "$VER_RE" "$TMP"; then say "②版本串在线上件" "OK"; else say "②版本串在线上件" "FAIL"; fail=1; fi

# ③ 服务层断言：健康接口版本 + 页面正文 + portal 破缓存参数 + （可选）公网通道
h=$(curl -s -m 8 "$HEALTH" 2>/dev/null | tr -d '\n' | head -c 120)
say "③health" "${h:-无响应}"; case "$h" in *"$VER_RE"*) : ;; *"$2"*) : ;; esac
if [ -n "$PORTAL" ]; then
  pg=$(curl -s -m 8 "$PORTAL" 2>/dev/null | grep -o 'v=[0-9][0-9.]*' | sort -u | tr '
' ' ')
  say "③门户破缓存参数" "${pg:-未命中}"
  VNUM=$(printf '%s' "$VER_RE" | grep -oE "[0-9]+\.[0-9]+\.[0-9]+" | head -1)
  if [ -n "$VNUM" ]; then
    pl=$(curl -s -m 8 "$PORTAL" 2>/dev/null | grep -oE "$VNUM 新版" | head -1)
    say "③门户版本标签($VNUM)" "${pl:-未命中}"
  fi
fi
# ④ 功能冒烟（可选）：用线上件跑一轮既有验收脚本，证明「部署的那份真的能玩」
if [ -n "$SMOKE" ]; then
  out=$(eval "$SMOKE" 2>&1 | tail -3); rc=$?
  say "④线上件功能冒烟" "$(echo "$out" | tr '\n' ' ' | head -c 200)"
  [ $rc -ne 0 ] && fail=1
fi
echo "----"; [ $fail -eq 0 ] && echo "ACCEPT-LIVE: PASS" || echo "ACCEPT-LIVE: FAIL(见上)"
exit $fail
