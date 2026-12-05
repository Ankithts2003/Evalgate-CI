@echo off
rem Shared helpers for EvalGate Windows launchers.
set "EVALGATE_ROOT=%~dp0..\.."
for %%I in ("%EVALGATE_ROOT%") do set "EVALGATE_ROOT=%%~fI"
cd /d "%EVALGATE_ROOT%"

if exist "%EVALGATE_ROOT%\.venv\Scripts\python.exe" (
  set "PY=%EVALGATE_ROOT%\.venv\Scripts\python.exe"
) else (
  set "PY=python"
)

if not exist "%EVALGATE_ROOT%\evals\results" mkdir "%EVALGATE_ROOT%\evals\results" >nul 2>&1
