#!/bin/bash
cd "$(dirname "$0")" || exit 1
export LAB_TC2="${LAB_TC2:-192.168.100.2}" LAB_PORT="${LAB_PORT:-18779}"
exec /bin/bash ./启动语音导播.command
