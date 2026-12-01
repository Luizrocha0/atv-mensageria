@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Passo 3 - 1 Consumidor + Reentrega a cada 15s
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
.\.venv\Scripts\python.exe produtor.py >nul
cls

echo [Rodando por 38s: gera as 20 guias e mostra 3 reentregas da mensagem invalida a cada 15s]
echo.
echo $ python consumidor.py
.\.venv\Scripts\python.exe consumidor.py --max-seconds 38
echo.

echo ============================================================================
echo [PRONTO PARA O PRINT 3]
echo Tire print desta janela (Win + Shift + S) mostrando as guias e os 3 ERROs
echo (ApproximateReceiveCount=1, 2 e 3) e salve na pasta evidencias como:
echo   evidencias\print_03_um_consumidor_reentrega.png
echo ============================================================================
pause