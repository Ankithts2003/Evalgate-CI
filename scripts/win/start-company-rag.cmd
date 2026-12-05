@echo off
setlocal
title EvalGate - Company RAG (port 8002)
call "%~dp0_common.cmd"

echo.
echo  ========================================
echo   Company RAG  -  http://127.0.0.1:8002
echo  ========================================
echo   Northstar multi-department knowledge base.
echo   Keep this window open while testing.
echo   Press Ctrl+C to stop.
echo.

"%PY%" -m company_rag
echo.
echo Company RAG stopped.
pause
