@echo off
setlocal
title EvalGate - Unit Tests
call "%~dp0_common.cmd"

echo.
echo  Running pytest...
echo.
"%PY%" -m pytest -q
echo.
pause
