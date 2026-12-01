@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Passo 1 - Fila ElasticMQ no Ar (VisibilityTimeout=15)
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
cls

echo $ docker compose up -d
docker compose up -d
echo.

timeout /t 2 /nobreak >nul

echo $ docker compose ps
docker compose ps
echo.

echo $ python criar_fila.py --purge
.\.venv\Scripts\python.exe criar_fila.py --purge
echo.

echo ============================================================================
echo [PRONTO PARA O PRINT 1]
echo Tire print desta janela (Win + Shift + S) e salve na pasta evidencias como:
echo   evidencias\print_01_fila_elasticmq.png
echo ============================================================================
pause