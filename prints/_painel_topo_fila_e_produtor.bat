@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo === PASSO 1: FILA ELASTICMQ NO AR (VISIBILITY TIMEOUT = 15s) ===
echo $ docker compose ps
docker compose ps
echo.
echo $ python criar_fila.py
.\.venv\Scripts\python.exe criar_fila.py
echo.
echo [Aguardando 6s com os 2 consumidores prontos abaixo antes de disparar o produtor...]
timeout /t 6 /nobreak >nul
echo.
echo === PASSO 2: PRODUTOR ENVIANDO 20 MENSAGENS VALIDAS + 1 INVALIDA ===
echo $ python produtor.py
.\.venv\Scripts\python.exe produtor.py
echo.
echo [Acompanhe abaixo os 2 PIDs dividindo as 20 guias e a mensagem invalida voltando a cada 15s!]
timeout /t 38 /nobreak >nul
echo.
echo === FIM DA DEMONSTRACAO (PODE PARAR A GRAVACAO!) ===