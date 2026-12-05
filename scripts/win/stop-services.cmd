@echo off
setlocal EnableExtensions
title EvalGate - Stop Services

echo.
echo  Stopping EvalGate services on ports 8000, 8001, 8002, 3000...
echo.

for %%P in (8000 8001 8002 3000) do (
  for /f "tokens=5" %%A in ('netstat -ano ^| findstr ":%%P " ^| findstr "LISTENING"') do (
    echo  Stopping PID %%A on port %%P
    taskkill /F /PID %%A >nul 2>&1
  )
)

echo.
echo  Done. Ports should be free now.
echo.
