@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Preparando demonstracao Rota Vital...

echo [1/2] Verificando Docker Desktop e container ElasticMQ...
docker ps >nul 2>&1
if errorlevel 1 (
    echo Iniciando Docker Desktop automaticamente - aguarde alguns segundos...
    docker desktop start >nul 2>&1
    for /L %%i in (1,1,25) do (
        docker ps >nul 2>&1
        if not errorlevel 1 goto :docker_ready
        timeout /t 2 /nobreak >nul
    )
)
:docker_ready
docker compose up -d >nul 2>&1
timeout /t 2 /nobreak >nul
.\.venv\Scripts\python.exe criar_fila.py --purge >nul

echo [2/2] Abrindo janela unica dividida em 3 paineis para gravacao...
where wt.exe >nul 2>&1
if not errorlevel 1 (
    wt.exe -M new-tab --title "Rota Vital - Mensageria SQS" cmd /k "%~dp0prints\_painel_topo_fila_e_produtor.bat" ; split-pane -H -s 0.58 cmd /k "%~dp0prints\_painel_consumidor_a.bat" ; split-pane -V -s 0.50 cmd /k "%~dp0prints\_painel_consumidor_b.bat"
) else (
    start "Consumidor A" cmd /k "%~dp0prints\_painel_consumidor_a.bat"
    start "Consumidor B" cmd /k "%~dp0prints\_painel_consumidor_b.bat"
    call "%~dp0prints\_painel_topo_fila_e_produtor.bat"
    pause
)