@echo off
chcp 65001 >nul
title Noobinal
cd /d "%~dp0"
rem Ruta completa: "python" a secas abre el alias de la Microsoft Store
rem En las copias instaladas desde GitHub, Python viene al lado
set "PY=%~dp0..\python\python.exe"
if not exist "%PY%" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if exist "%PY%" ("%PY%" servidor.py %*) else (py -3 servidor.py %*)
if errorlevel 1 pause
