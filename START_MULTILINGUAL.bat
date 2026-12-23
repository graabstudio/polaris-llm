@echo off
title Qwen4-35B on two RX 580 - multilingual
set PY=python
python -c "" >nul 2>nul || set PY=py -3
%PY% "%~dp0scripts\launch.py" multilingual %*
set CODE=%ERRORLEVEL%
if not defined NO_PAUSE pause
exit /b %CODE%
