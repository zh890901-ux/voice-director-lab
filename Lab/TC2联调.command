#!/bin/bash
cd "$(dirname "$0")" || exit 1
export LAB_TC2=10.80.39.209 LAB_PORT=18779
exec /bin/bash ./启动语音导播.command
