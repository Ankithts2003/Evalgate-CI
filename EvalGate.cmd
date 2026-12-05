@echo off
cd /d "%~dp0"
echo.
echo  EvalGate CI - commands for users
echo  --------------------------------
echo.
echo  What is a .cmd file?
echo    A Windows command script. Double-click it, or run it from CMD.
echo    It runs the tool for you so users do not type Python.
echo.
echo  What is Demo RAG?
echo    Small practice RAG that ships with this tool. Port 8001.
echo    Use it to try EvalGate when you do not have your own RAG yet.
echo.
echo  What is Company RAG?
echo    Larger practice RAG with many company departments/docs. Port 8002.
echo    Harder/more realistic test subject. Still only for practice.
echo.
echo  Your real RAG:
echo    Any RAG you built that accepts POST /query. Use its URL with check-rag.
echo.
echo  Commands (run from this folder in CMD):
echo.
echo    start-demo-rag.cmd
echo    start-company-rag.cmd
echo    check-rag.cmd http://127.0.0.1:8002
echo    check-rag.cmd http://YOUR-RAG-HOST:PORT
echo    stop-services.cmd
echo.
echo    start-api.cmd          (optional)
echo    start-dashboard.cmd    (optional)
echo.
echo  Report after check:
echo    evals\results\check-rag.md
echo.
