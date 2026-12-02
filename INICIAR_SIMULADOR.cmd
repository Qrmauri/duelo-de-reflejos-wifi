@echo off
setlocal
cd /d "%~dp0intermediario"
if not exist ".venv\Scripts\python.exe" (
  echo Ejecuta PREPARAR.cmd primero.
  pause
  exit /b 1
)
.venv\Scripts\python.exe tarjeta_simulada.py
pause
