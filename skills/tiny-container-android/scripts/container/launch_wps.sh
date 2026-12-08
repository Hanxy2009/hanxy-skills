#!/bin/bash
# 在容器内启动 WPS（供 adb 通道调用，避免在 input text 里出现重定向符号）
setsid wps > /tmp/wps_run.log 2>&1 &
sleep 2
echo "wps 启动请求已发出"
pgrep -a wps | head -3
