#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
export PYTHONUTF8=1
if [ -x ../work/agent-env/bin/python ]; then
  lab_python=../work/agent-env/bin/python
elif [ -x .venv/bin/python ]; then
  lab_python=.venv/bin/python
else
  lab_python=python3
fi
if ! "$lab_python" launcher.py; then
  if [ -t 0 ]; then read -r -p "按回车键关闭窗口…"; fi
  exit 1
fi
