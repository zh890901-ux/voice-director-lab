@echo off
set QWEN_DEMO_PORT=0
set QWEN_DEMO_NO_OPEN=
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 qwen_api_demo.py
) else (
  python qwen_api_demo.py
)
pause
