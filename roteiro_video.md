# Roteiro de Vídeo — Atividade 2 (Mensageria · Rota Vital)

**Duração alvo:** até **2 minutos e 50 segundos** (limite: **3 minutos**).  
**Formato:** gravação de tela com 3 terminais visíveis (ou alternância rápida) + narração objetiva em português.

---

## Preparação antes de gravar (30s fora do vídeo)

1. Abrir o diretório `atividade_2_mensageria` e ativar o ambiente virtual:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Garantir que o container ElasticMQ está rodando e a fila `guias` está vazia:
   ```powershell
   docker compose up -d
   python criar_fila.py --purge
   ```
3. Deixar 3 terminais preparados:
   - **Terminal 1:** Consumidor A (`python consumidor.py`)
   - **Terminal 2:** Consumidor B (`python consumidor.py`)
   - **Terminal 3:** Comandos Docker, `criar_fila.py` e `produtor.py`

---

## Sequência do Vídeo (<= 3 minutos)

### Bloco 1 — Fila ElasticMQ no ar e `VisibilityTimeout=15` (`0:00 – 0:40`)
- **Na tela (Terminal 3):**
  ```powershell
  docker compose ps
  python criar_fila.py
  ```
- **O que mostrar:**
  - Container `rota-vital-elasticmq` (`softwaremill/elasticmq-native`) em execução na porta `9324`.
  - Saída do `criar_fila.py` exibindo `QueueUrl` (`http://localhost:9324/000000000000/guias`) e `VisibilityTimeout: 15`.
- **Fala objetiva:**
  > "Estou usando o Caminho A com ElasticMQ local em Docker na porta 9324. Aqui o container está no ar e o script `criar_fila.py` garante a fila `guias` com `VisibilityTimeout` de 15 segundos."

### Bloco 2 — Dois consumidores paralelos com PIDs distintos (`0:40 – 1:40`)
- **Na tela:**
  1. Iniciar `python consumidor.py` no **Terminal 1** (exibe `[PID <A>]`).
  2. Iniciar `python consumidor.py` no **Terminal 2** (exibe `[PID <B>]`).
  3. No **Terminal 3**, executar:
     ```powershell
     python produtor.py
     ```
- **O que mostrar:**
  - Saída do `produtor.py` enviando 20 pedidos válidos (`R-001` a `R-020`) e 1 pedido inválido (sem `requisicaoId`).
  - Os dois terminais de consumidores processando em paralelo, exibindo **PIDs diferentes**, gerando as guias `G-R-001`..`G-R-020` para `H-Recife` e dividindo o trabalho entre si (mostrando também que a ordem entre PIDs não é estritamente sequencial em fila Standard).
- **Fala objetiva:**
  > "Com dois consumidores concorrentes em processos separados, cada um exibe seu próprio PID. Ao rodar o produtor com 21 mensagens, as 20 requisições válidas são divididas entre os dois PIDs, cada mensagem é entregue a um consumidor por vez e só é apagada via `delete_message` após gerar a guia `G-<requisicaoId>`."

### Bloco 3 — Reentrega da mensagem inválida a cada 15s (`1:40 – 2:35`)
- **Na tela (Terminal 1 ou 2, mantendo um consumidor rodando após parar o outro com Ctrl+C):**
  - Aguardar ~35–45 segundos observando o log do pedido sem `requisicaoId`.
- **O que mostrar:**
  - A linha de erro exibindo `[PID <X>] ERRO ao processar ... | ApproximateReceiveCount=1`, depois ~15 segundos depois `ApproximateReceiveCount=2`, e ~15 segundos depois `ApproximateReceiveCount=3`, com a indicação de que `delete_message` **não** foi chamado.
- **Fala objetiva:**
  > "A 21ª mensagem não possui `requisicaoId`. O consumidor registra o erro sem chamar `delete_message`. Como o `VisibilityTimeout` é de 15 segundos, após esse tempo a mensagem volta para a fila e é reentregue com `ApproximateReceiveCount` incrementado de 1 para 2, 3 e assim por diante."

### Bloco 4 — Encerramento (`2:35 – 2:50`)
- **Na tela (Terminal 3):**
  ```powershell
  python criar_fila.py --purge
  ```
- **Fala objetiva:**
  > "Isso comprova a garantia *at-least-once* do SQS, a importância da idempotência nas guias e por que uma Dead-Letter Queue seria necessária em produção para isolar mensagens inválidas após `maxReceiveCount` tentativas."
