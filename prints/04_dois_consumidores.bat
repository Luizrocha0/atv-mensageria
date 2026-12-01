@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Passo 4 - Produtor (Dois Consumidores em Paralelo)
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

echo Abrindo 2 janelas separadas de Consumidor (PIDs diferentes)...
start "Terminal 1 - Consumidor A" cmd /k "chcp 65001 >nul && echo $ python consumidor.py && .\.venv\Scripts\python.exe consumidor.py --max-seconds 36 --delay 0.20 && echo. && echo [Consumidor A finalizado - pronto para o print!]"
start "Terminal 2 - Consumidor B" cmd /k "chcp 65001 >nul && echo $ python consumidor.py && .\.venv\Scripts\python.exe consumidor.py --max-seconds 36 --delay 0.20 && echo. && echo [Consumidor B finalizado - pronto para o print!]"

timeout /t 2 /nobreak >nul
cls

echo $ python produtor.py
.\.venv\Scripts\python.exe produtor.py
echo.

echo ============================================================================
echo [PRONTO PARA O PRINT 4]
echo Coloque as janelas "Consumidor A" e "Consumidor B" lado a lado na tela!
echo Aguarde ~35s para aparecerem tambem as reentregas (ApproximateReceiveCount=1, 2, 3)
echo e tire um print pegando os terminais (Win + Shift + S):
echo   evidencias\print_04_dois_consumidores.png
echo ============================================================================
pause