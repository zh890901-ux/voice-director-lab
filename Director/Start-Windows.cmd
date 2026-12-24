@echo off
setlocal
pushd "%~dp0"
set PYTHONUTF8=1
py -3 -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>nul
if not errorlevel 1 (
 py -3 app.py %*
 goto done
)
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>nul
if errorlevel 1 (
 echo Please install Python 3.10 or later from python.org and enable PATH.
 pause
 popd
 exit /b 1
)
python app.py %*
:done
if errorlevel 1 pause
popd
