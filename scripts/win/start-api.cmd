@echo off
setlocal
title EvalGate - API (port 8000)
call "%~dp0_common.cmd"

echo.
echo  ========================================
echo   EvalGate API  -  http://127.0.0.1:8000
echo  ========================================
echo   Needed for the dashboard.
echo   Keep this window open.
echo   Press Ctrl+C to stop.
echo.

"%PY%" -m evalgate_cli serve --host 127.0.0.1 --port 8000
echo.
echo API stopped.
pause
