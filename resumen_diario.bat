@echo off
rem Busca ofertas y envia el resumen diario por correo (lo ejecuta el Programador de tareas de Windows).
cd /d "%~dp0"
if not exist "%LOCALAPPDATA%\RadarEmpleo" mkdir "%LOCALAPPDATA%\RadarEmpleo"
rem Python: RADAR_PYTHON (opcional) o el entorno que arma iniciar_radar.bat o el Python del sistema.
set "PY=%RADAR_PYTHON%"
if not defined PY set "PY=%LOCALAPPDATA%\RadarEmpleo\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m radar resumen >> "%LOCALAPPDATA%\RadarEmpleo\resumen.log" 2>&1
