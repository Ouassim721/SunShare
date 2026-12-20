@echo off
rem SunShare : "make demo", "make test"... sans installer GNU Make.
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=py -3.11"
%PY% "%~dp0tools\tasks.py" %*
