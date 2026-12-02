@echo off
setlocal
cd /d "%~dp0intermediario"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto error
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe preparar.py
if errorlevel 1 goto error
echo.
echo Preparacion terminada. Abre primero INICIAR_SERVIDOR.cmd y despues INICIAR_SIMULADOR.cmd.
pause
exit /b 0
:error
echo.
echo No se completo la preparacion. Revisa el mensaje de arriba.
pause
exit /b 1
