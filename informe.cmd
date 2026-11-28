@echo off
rem Informe de tasatokens. Solo lee tus registros; no cambia nada ni usa la red.
cd /d "%~dp0"
call tasatokens.cmd report --days 60 --project "%USERPROFILE%" > informe.txt 2>&1
type informe.txt
echo.
echo Guardado en informe.txt
pause
