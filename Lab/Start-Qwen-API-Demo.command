#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1 QWEN_DEMO_PORT=0
unset QWEN_DEMO_NO_OPEN
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if [ -x ../work/agent-env/bin/python ]; then
  exec ../work/agent-env/bin/python qwen_api_demo.py
fi
exec python3 qwen_api_demo.py
