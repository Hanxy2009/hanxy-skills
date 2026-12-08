#!/usr/bin/env bash
# 闲时票验收：每票 take/放行/时长/结局 + 应用失败(跳回付费套餐)告警
# 用法: bash check-offpeak.sh [YYYY-MM-DD]   缺省查最近3天
set -u
LOGDIR="<home>/.zcode/v2/logs"
if [ $# -ge 1 ]; then FILES=("$LOGDIR/$1.log"); else
  FILES=("$LOGDIR"/2026-*.log)   # 全量扫，靠 grep 收敛
fi
grep -h "off-peak" "${FILES[@]}" 2>/dev/null \
 | grep -v "Invalid discriminator\|off-peak-task.list\|rpc:register" \
 | grep "take ticket\|dispatch requested\|dispatch failed\|run finished\|ticket expired\|应用失败\|sync cycle failed" \
 | sed -E 's/^\[([0-9-]+ [0-9:]+).*\[host\] \[[0-9-]+ ([0-9:]+)[^]]*\] //' \
 | sort -k1,1
echo "---- 应用失败(=跳回付费套餐)明细 ----"
grep -h "应用失败" "${FILES[@]}" 2>/dev/null \
 | grep -o "^\[2026-[0-9:-]* [0-9:]*\|error\":\"[^\"]*\"" | paste - - 2>/dev/null | tail -20
echo "---- 判定口径 ----"
echo "healthy: run finished status=completed 且 放行→结束 时长≤120min 且 无『应用失败』"
echo "截断: 无 finished 但有 ticket expired / 长跑>3h"
echo "跳回: 应用失败 project_token_scope_invalidated 后该会话 provider 变付费池"
