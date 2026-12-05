@echo off
setlocal
title EvalGate - Demo RAG (port 8001)
call "%~dp0_common.cmd"

echo.
echo  ========================================
echo   Demo RAG  -  http://127.0.0.1:8001
echo  ========================================
echo   Keep this window open while testing.
echo   Press Ctrl+C to stop.
echo.

"%PY%" -m evalgate_cli demo-rag --host 127.0.0.1 --port 8001
echo.
echo Demo RAG stopped.
pause
