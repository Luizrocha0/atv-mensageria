@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Passo 2 - Produtor (20 validas + 1 invalida)
docker ps >nul 2>&1
if errorlevel 1 (
    echo [Iniciando Docker Desktop automaticamente - aguarde alguns segundos...]
    docker desktop start >nul 2>&1
    for /L %%i in (1,1,20) do (
        docker ps >nul 2>&1
        if not errorlevel 1 goto :docker_ok
        timeout /t 2 /nobreak >nul
    )
)
:docker_ok
docker compose up -d >nul 2>&1
.\.venv\Scripts\python.exe criar_fila.py --purge >nul
cls

echo $ python produtor.py
.\.venv\Scripts\python.exe produtor.py
echo.

echo ============================================================================
echo [PRONTO PARA O PRINT 2]
echo Tire print desta janela (Win + Shift + S) e salve na pasta evidencias como:
echo   evidencias\print_02_produtor.png
echo ============================================================================
pause