@echo off
title Radar de Empleo - Busqueda Directa
cd /d "%~dp0"

echo ==================================================
echo   Ejecutando rastreo en portales de empleo...
echo ==================================================
echo.

rem Python: RADAR_PYTHON (opcional) o el entorno que arma iniciar_radar.bat o el Python del sistema.
set "PY=%RADAR_PYTHON%"
if not defined PY set "PY=%LOCALAPPDATA%\RadarEmpleo\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m radar buscar

echo.
echo Presione cualquier tecla para salir...
pause >nul
