@echo off
setlocal
if "%LAB_TC2%"=="" set LAB_TC2=192.168.100.2
if "%LAB_PORT%"=="" set LAB_PORT=18779
call "%~dp0Start-Windows.cmd"
