@echo off
setlocal EnableExtensions
title EvalGate - Check RAG
call "%~dp0_common.cmd"

set "TARGET=%~1"
if "%TARGET%"=="" (
  echo.
  echo  Usage:
  echo    check-rag.cmd http://127.0.0.1:8002
  echo.
  echo  Examples:
  echo    check-rag.cmd http://127.0.0.1:8001
  echo    check-rag.cmd http://127.0.0.1:8002
  echo    check-rag.cmd http://127.0.0.1:9000
  echo.
  echo  Your RAG must already be running and accept POST /query
  echo.
  exit /b 2
)

set "OUT=%EVALGATE_ROOT%\evals\results\check-rag.json"
echo.
echo  Checking RAG at: %TARGET%
echo  Report will be:  evals\results\check-rag.md
echo.

"%PY%" -m evalgate_cli evaluate ^
  --dataset datasets/golden/golden-qa.yaml ^
  --target-url %TARGET% ^
  --baseline evals/baselines/golden-qa.json ^
  --policy config/policy.yaml ^
  --gate ^
  --concurrency 4 ^
  --output "%OUT%"

set "EXITCODE=%ERRORLEVEL%"
echo.
if "%EXITCODE%"=="0" (
  echo  RESULT: PASS
) else if "%EXITCODE%"=="1" (
  echo  RESULT: FAIL
) else (
  echo  RESULT: ERROR - is the RAG URL running?
)
echo  Report: %EVALGATE_ROOT%\evals\results\check-rag.md
echo.
exit /b %EXITCODE%
