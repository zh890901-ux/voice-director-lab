#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
echo '启动 12 路测试图及 3 路合成，请保持此窗口开启。'
/usr/local/bin/python3 -u rehearsal/ndi.py &
sender=$!
trap 'kill "$sender" 2>/dev/null || true' EXIT
sleep 2
if ! kill -0 "$sender" 2>/dev/null; then echo 'NDI 启动失败'; exit 1; fi
/bin/bash ./TC2联调.command
if kill -0 "$sender" 2>/dev/null; then echo '维持 NDI 发流，按 Ctrl+C 停止'; wait "$sender"; fi
