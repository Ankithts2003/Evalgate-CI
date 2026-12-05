@echo off
rem Checks a running RAG. Pass the URL as the first argument.
rem Example: check-rag.cmd http://127.0.0.1:8002
call "%~dp0scripts\win\check-my-rag.cmd" %*
