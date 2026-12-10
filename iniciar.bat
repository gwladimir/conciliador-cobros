@echo off
cd /d "%~dp0"
echo Iniciando el conciliador. Cuando termine, abra http://localhost:8000
docker compose up --build
pause
