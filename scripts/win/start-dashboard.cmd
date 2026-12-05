@echo off
setlocal
title EvalGate - Dashboard (port 3000)
call "%~dp0_common.cmd"

echo.
echo  ========================================
echo   Dashboard  -  http://localhost:3000
echo  ========================================
echo   Tip: start API (port 8000) and a RAG first.
echo   Keep this window open.
echo   Press Ctrl+C to stop.
echo.

cd /d "%EVALGATE_ROOT%\dashboard"
if not exist "node_modules" (
  echo Installing dashboard packages first...
  call npm install
  if errorlevel 1 (
    echo npm install failed. Is Node.js installed?
    pause
    exit /b 1
  )
)
if not exist ".env.local" if exist ".env.example" copy /Y ".env.example" ".env.local" >nul

call npm run dev
echo.
echo Dashboard stopped.
pause
