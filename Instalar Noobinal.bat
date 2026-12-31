@echo off
chcp 65001 >nul
title Instalar Noobinal
cd /d "%~dp0"
if not exist "instalar.ps1" goto suelto
if not exist "hud\app.pyw" goto suelto
rem Bypass vale solo para esta ventana: no cambia la configuracion de Windows
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "instalar.ps1" %*
pause
exit /b
:suelto
echo.
echo   Primero hay que extraer la carpeta: clic derecho en el archivo .zip, "Extraer todo".
echo   Despues, doble clic en "Instalar Noobinal" dentro de la carpeta que aparece.
echo.
pause
