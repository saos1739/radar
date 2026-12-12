@echo off
rem Enciende el panel de Radar de Empleo. Doble clic, o scripts\crear_acceso_directo.ps1 para tenerlo en el escritorio.
rem Opciones: --demo (ofertas ficticias) y --solo-preparar (solo instala el entorno).
title Radar de Empleo
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar_radar.ps1" %*
if errorlevel 1 (
    echo.
    pause
)
