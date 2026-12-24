@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" launcher.py
) else (
  where py >nul 2>&1
  if errorlevel 1 (python launcher.py) else (py -3 launcher.py)
)
if errorlevel 1 pause
