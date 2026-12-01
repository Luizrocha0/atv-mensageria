# Atividade Individual 2 · Mensageria (Rota Vital)

**Disciplina:** Infraestrutura de Software · ADS · CESAR School · 2026.2  
**Contexto:** Emissão assíncrona de guias de transporte (`G-<requisicaoId>`) do **Rota Vital** usando fila compatível com Amazon SQS.  
**Caminho escolhido:** **Caminho A (recomendado)** — **ElasticMQ local em Docker** (`softwaremill/elasticmq-native`, porta `9324`) com **Python 3.12 + `boto3`**.

---

## Sumário

1. [Arquitetura e Estrutura do Projeto](#1-arquitetura-e-estrutura-do-projeto)
2. [Pré-requisitos](#2-pré-requisitos)
3. [Como Rodar Passo a Passo](#3-como-rodar-passo-a-passo)
4. [Evidências Reais de Execução](#4-evidências-reais-de-execução)
5. [Respostas às 5 Perguntas da Atividade](#5-respostas-às-5-perguntas-da-atividade)
6. [Como Trocar para o Amazon SQS na Nuvem (Caminho B)](#6-como-trocar-para-o-amazon-sqs-na-nuvem-caminho-b)
7. [Uso de IA (Declaração PO-CESAR-021)](#7-uso-de-ia-declaração-po-cesar-021)

---

## 1. Arquitetura e Estrutura do Projeto

```text
Hospital / Solicitante
        │
        ▼
  [produtor.py]  ──(send_message: 20 válidos + 1 inválido)──▶  [Fila SQS: "guias"]
                                                               (ElasticMQ :9324 | VisibilityTimeout=15s)
                                                                      │
                                      ┌───────────────────────────────┴───────────────────────────────┐
                                      ▼                                                               ▼
                       [consumidor.py · PID A]                                         [consumidor.py · PID B]
               receive_message -> processar_pedido()                           receive_message -> processar_pedido()
               sucesso -> delete_message()                                     sucesso -> delete_message()
               falha   -> NÃO apaga (volta após 15s)                           falha   -> NÃO apaga (volta após 15s)
```

### Arquivos do repositório

| Arquivo / Pasta | Descrição |
| :--- | :--- |
| `docker-compose.yml` | Sobe o `softwaremill/elasticmq-native` expondo `9324` (API SQS) e `9325` (UI/admin). |
| `criar_fila.py` | Cria/garante a fila `guias` com `VisibilityTimeout=15` via `boto3` (e suporta `--purge` para limpar a fila entre testes). |
| `produtor.py` | Publica 20 pedidos válidos (`R-001` a `R-020`, `hospital: "H-Recife"`) e 1 pedido inválido (sem `requisicaoId`). |
| `consumidor.py` | Faz *long polling* na fila `guias`, imprime o PID do processo (`os.getpid()`), gera a guia `G-<requisicaoId>`, chama `delete_message` **somente após processar com sucesso** e deixa mensagens com falha retornarem após o `VisibilityTimeout`. |
| `tests/test_mensageria.py` | Testes unitários automatizados (`pytest`) cobrindo criação da fila, produtor, consumidor e tratamento de erros sem exclusão. |
| `evidencias/` | Saídas reais capturadas das execuções locais (subida da fila, produtor, 1 consumidor com reentregas e 2 consumidores em paralelo) + prints. |
| `prints/` | 4 scripts `.bat` automatizados (duplo-clique no Windows) para executar cada cenário na tela com pausa para captura de prints e vídeo. |
| `roteiro_video.md` | Roteiro cronometrado (até 3 minutos) para gravação da demonstração em vídeo. |

---

## 2. Pré-requisitos

- **Docker Desktop** (em execução)
- **Python 3.12+**
- *(Opcional)* **AWS CLI v2** — não é obrigatório para criar a fila porque o script `criar_fila.py` já executa `create_queue` com `VisibilityTimeout=15` usando `boto3`, mas os comandos equivalentes com AWS CLI também estão documentados abaixo.

---

## 3. Como Rodar Passo a Passo

### Passo 1 — Preparar o ambiente Python

No **PowerShell** (Windows):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No **Git Bash / WSL / Linux**:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

### Passo 2 — Subir o ElasticMQ e criar a fila `guias` (`VisibilityTimeout=15`)

Com o Docker Desktop aberto:

```powershell
docker compose up -d
python criar_fila.py --purge
```

*(Alternativa equivalente usando diretamente `docker run` + `aws` CLI conforme o enunciado, em Git Bash/WSL):*

```bash
docker run --rm -p 9324:9324 softwaremill/elasticmq-native
# Em outro terminal:
export AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x AWS_DEFAULT_REGION=us-east-1
aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 --endpoint-url http://localhost:9324
```

Saída esperada do `criar_fila.py`:

```text
QueueUrl: http://localhost:9324/000000000000/guias
VisibilityTimeout: 15
ApproximateNumberOfMessages: 0
ApproximateNumberOfMessagesNotVisible: 0
```

---

### Passo 3 — Cenário 1: Um consumidor + produtor (e reentrega após 15s)

1. **Terminal 1** — inicie um consumidor:
   ```powershell
   python consumidor.py
   ```
2. **Terminal 2** — publique as 21 mensagens (20 válidas + 1 inválida):
   ```powershell
   python produtor.py
   ```
3. **O que observar no Terminal 1:**
   - As 20 guias `G-R-001` até `G-R-020` são geradas com `ApproximateReceiveCount=1` e removidas da fila.
   - A 21ª mensagem (sem `requisicaoId`) gera erro, **não é apagada** e reaparece a cada **15 segundos** com `ApproximateReceiveCount=1`, `2`, `3`, `4`...
   - Pressione `Ctrl+C` para encerrar o consumidor.

---

### Passo 4 — Cenário 2: Dois consumidores em paralelo dividindo o trabalho

1. Limpe a fila da rodada anterior:
   ```powershell
   python criar_fila.py --purge
   ```
2. **Terminal 1** — inicie o Consumidor A:
   ```powershell
   python consumidor.py
   ```
3. **Terminal 2** — inicie o Consumidor B (exibirá outro `PID`):
   ```powershell
   python consumidor.py
   ```
4. **Terminal 3** — rode o produtor novamente:
   ```powershell
   python produtor.py
   ```
5. **O que observar:**
   - Os dois processos (`PID` distintos) dividem as 20 mensagens válidas entre si sem duplicar o processamento bem-sucedido.
   - A mensagem inválida continua voltando à fila a cada 15 segundos, podendo inclusive alternar entre os dois `PID`s a cada reentrega.

---

### Passo 5 — Rodar os testes unitários (`pytest`) e encerrar o ambiente

```powershell
pytest -v
docker compose down
```

---

## 4. Evidências Reais de Execução

Todos os prints (`.png`) e logs brutos (`.txt`) das execuções locais estão na pasta [`evidencias/`](./evidencias/):

### 4.1. Fila ElasticMQ no Docker + `VisibilityTimeout=15`
- Print: [`evidencias/print_01_fila_elasticmq.png`](./evidencias/print_01_fila_elasticmq.png) | Log bruto: [`evidencias/01_fila_elasticmq.txt`](./evidencias/01_fila_elasticmq.txt)

![Fila ElasticMQ no Docker](./evidencias/print_01_fila_elasticmq.png)

### 4.2. Produtor publicando 20 pedidos válidos + 1 inválido
- Print: [`evidencias/print_02_produtor.png`](./evidencias/print_02_produtor.png) | Log bruto: [`evidencias/02_produtor.txt`](./evidencias/02_produtor.txt)

![Saída do Produtor](./evidencias/print_02_produtor.png)

### 4.3. Um consumidor (`PID 6964`) + reentrega da mensagem inválida a cada 15s (`ApproximateReceiveCount` 1 → 4)
- Print: [`evidencias/print_03_um_consumidor_reentrega.png`](./evidencias/print_03_um_consumidor_reentrega.png) | Log bruto: [`evidencias/03_um_consumidor_reentrega.txt`](./evidencias/03_um_consumidor_reentrega.txt)

![Um consumidor e reentregas](./evidencias/print_03_um_consumidor_reentrega.png)

### 4.4. Dois consumidores em paralelo (`PID 12972` e `PID 16276`) dividindo as 20 mensagens
- Print: [`evidencias/print_04_dois_consumidores.png`](./evidencias/print_04_dois_consumidores.png) | Log bruto: [`evidencias/04_dois_consumidores.txt`](./evidencias/04_dois_consumidores.txt)

![Dois consumidores em paralelo](./evidencias/print_04_dois_consumidores.png)

---

## 5. Respostas às 5 Perguntas da Atividade

### 1. Por que o consumidor só apaga a mensagem depois de processar? O que aconteceria se apagasse antes?

Porque a chamada `delete_message` funciona como a confirmação explícita (*acknowledgment*) de que o trabalho de negócio foi realmente concluído. Quando o consumidor faz `receive_message`, a mensagem **não sai da fila**: ela apenas fica temporariamente invisível para outros consumidores durante o `VisibilityTimeout` (15 segundos). Ao chamar `delete_message` somente depois de validar o pedido e emitir a guia `G-<requisicaoId>`, garantimos que qualquer falha durante o processamento — uma exceção no código (como na mensagem sem `requisicaoId`), queda de conexão com banco de dados ou encerramento abrupto do processo — faça a mensagem voltar automaticamente para a fila após o timeout para ser reprocessada.

Se o consumidor apagasse a mensagem **antes** de processar (semântica *at-most-once*), qualquer erro ou queda do processo no meio da geração da guia resultaria em **perda definitiva da requisição**: a mensagem já não existiria mais na fila e nenhuma guia de transporte seria emitida para aquele pedido do hospital.

---

### 2. Com dois consumidores, como as mensagens se dividiram? A ordem foi mantida? O que a documentação do SQS diz sobre ordem nas filas padrão?

Na execução registrada em [`evidencias/04_dois_consumidores.txt`](./evidencias/04_dois_consumidores.txt), com dois processos rodando simultaneamente (`PID 12972` e `PID 16276`) e delay de `0.20s` por guia, as **20 mensagens válidas foram divididas exatamente meio a meio (10 para cada processo)** no padrão *Competing Consumers*:
- **`PID 12972` (10 guias):** `G-R-001`, `G-R-003`, `G-R-005`, `G-R-007`, `G-R-009`, `G-R-011`, `G-R-013`, `G-R-015`, `G-R-017`, `G-R-019`.
- **`PID 16276` (10 guias):** `G-R-002`, `G-R-004`, `G-R-006`, `G-R-008`, `G-R-010`, `G-R-012`, `G-R-014`, `G-R-016`, `G-R-018`, `G-R-020`.
- Já a 21ª mensagem (inválida) falhou primeiro no `PID 12972` (`ApproximateReceiveCount=1` às `18:15:45.435`) e, 15 segundos depois, reapareceu para o **outro** consumidor `PID 16276` (`ApproximateReceiveCount=2` às `18:16:00.427` e `ApproximateReceiveCount=3` às `18:16:15.453`).

Quanto à **ordem**: nesta rodada local específica, como o ElasticMQ roda em memória num único container e ambos os consumidores tinham exatamente o mesmo tempo fixo de `0.20s`, a linha do tempo combinada coincidiu de terminar de `G-R-001` a `G-R-020` (embora cada terminal isolado tenha visto apenas saltos ímpares ou pares). Contudo, basta um consumidor demorar um pouco mais numa mensagem (por latência de rede/banco ou lote maior) para que `G-R-002` termine antes de `G-R-001`.

Segundo a **documentação oficial do Amazon SQS para filas padrão (*Standard Queues*)**, filas Standard oferecem apenas **ordenação de melhor esforço (*best-effort ordering*)**: o SQS tenta entregar as mensagens na mesma ordem em que foram enviadas, mas, por distribuir o armazenamento em múltiplos servidores para alcançar alta disponibilidade e vazão quase ilimitada, mensagens podem chegar fora de ordem. Caso o sistema exija preservação estrita da ordem, deve-se usar uma **fila SQS FIFO** (`guias.fifo`) com `MessageGroupId`.

---

### 3. A fila padrão garante entrega pelo menos uma vez, e a mesma mensagem pode chegar duas vezes. O que isso exige do consumidor? Como vocês o tornariam idempotente?

A garantia de entrega **pelo menos uma vez (*at-least-once delivery*)** significa que nenhuma mensagem confirmada na fila será perdida, mas **duplicatas podem ocorrer** — por exemplo: (a) pela própria replicação distribuída dos servidores de uma fila Standard no SQS; (b) se o consumidor demorar mais que os 15 segundos do `VisibilityTimeout` para processar uma guia e outro consumidor receber a mesma mensagem em paralelo; ou (c) se o consumidor gerar a guia no banco, mas falhar na rede milissegundos antes de concluir o `delete_message`.

Isso exige que o consumidor seja **idempotente**: processar a mesma mensagem uma, duas ou várias vezes deve produzir exatamente o mesmo resultado final no sistema, sem criar duas guias de transporte nem despachar dois veículos para a mesma requisição hospitalar.

**Como tornar o consumidor idempotente no Rota Vital:**
1. Usar o identificador de negócio **`requisicaoId`** (ex.: `R-007`) como **chave de idempotência** (é melhor usar `requisicaoId` do que o `MessageId` do SQS, pois cobre também reenvios acidentais do próprio produtor).
2. Criar uma tabela de guias/controle com restrição **`UNIQUE (requisicao_id)`** no banco de dados (ou chave atômica `SET NX` no Redis / `ConditionExpression="attribute_not_exists(requisicaoId)"` no DynamoDB).
3. No consumidor, gravar a guia via operação atômica (`INSERT INTO guias (requisicao_id, codigo_guia, hospital) VALUES (...) ON CONFLICT (requisicao_id) DO NOTHING`). Se o registro já existir, o consumidor reconhece que aquela requisição já foi emitida anteriormente, **não duplica efeitos externos** (como envio de e-mail ou acionamento de frota) e executa `delete_message` normalmente para remover a cópia da fila.

---

### 4. Expliquem o visibility timeout com o que viram na mensagem inválida. Para que serve uma DLQ?

O **`VisibilityTimeout`** é a janela de tempo durante a qual uma mensagem lida por um consumidor fica oculta para todos os demais consumidores enquanto aguarda confirmação (`delete_message`). Na execução registrada em [`evidencias/03_um_consumidor_reentrega.txt`](./evidencias/03_um_consumidor_reentrega.txt), configuramos `VisibilityTimeout=15` segundos e vimos esse mecanismo acontecer na prática com a 21ª mensagem (`MessageId=dae46ce4-8526-4244-a33b-46fb52cdff00`, enviada sem `requisicaoId`):
1. Às **`17:35:38.395`**, o consumidor recebeu a mensagem pela 1ª vez (`ApproximateReceiveCount=1`), lançou `ValueError` por falta de `requisicaoId` e **não** chamou `delete_message`.
2. Pelos 15 segundos seguintes, a mensagem permaneceu na fila, porém invisível (`ApproximateNumberOfMessagesNotVisible: 1`), sem travar nem reaparecer imediatamente em loop infinito de CPU.
3. Exatamente **15 segundos depois**, às **`17:35:53.424`**, o timeout expirou e a fila tornou a mensagem visível novamente, entregando-a com `ApproximateReceiveCount=2` — repetindo o ciclo às **`17:36:08.453`** (`ApproximateReceiveCount=3`) e às **`17:36:23.459`** (`ApproximateReceiveCount=4`).

Uma **DLQ (*Dead-Letter Queue* / Fila de Mensagens Mortas)** serve para isolar mensagens que falham repetidamente (*poison messages*), como payloads malformados ou inconsistências permanentes de dados que jamais serão processados com sucesso. Sem uma DLQ, essa mensagem inválida ficaria voltando à fila principal a cada 15 segundos durante dias (até atingir o tempo máximo de retenção da fila), consumindo recursos dos workers, poluindo logs e distorcendo métricas. Ao associar uma DLQ com `RedrivePolicy` (por exemplo, `maxReceiveCount=3`), após 3 tentativas falhas a própria fila move automaticamente a mensagem problemática para a DLQ, mantendo a fila `guias` saudável e guardando a mensagem com defeito para auditoria, alerta da equipe e eventual reprocessamento (*redrive*) após correção.

---

### 5. No Rota Vital, qual a diferença entre o hospital chamar a emissão de guia diretamente (síncrono) e passar por uma fila (assíncrono)? O que se ganha e o que se perde?

No modelo **síncrono (chamada direta)**, o sistema do hospital faz uma requisição (ex.: `POST /guias` via HTTP) diretamente ao serviço emissor e fica bloqueado aguardando todas as validações, gravações e geração da guia terminarem na mesma chamada para receber o documento pronto. Já no modelo **assíncrono com fila**, o hospital registra o pedido de transporte, a requisição é publicada na fila `guias` em milissegundos (retornando imediatamente um protocolo como `202 Accepted` para `R-001`), e os processos consumidores retiram e emitem as guias em segundo plano.

**O que se ganha passando por uma fila:**
- **Desacoplamento e maior disponibilidade para a ponta crítica (hospital):** se o serviço de geração de guias cair, reiniciar para deploy ou sofrer lentidão no banco, o hospital **continua conseguindo registrar solicitações de transporte** normalmente; os pedidos ficam guardados com segurança na fila até os consumidores voltarem.
- **Absorção de picos de carga (*load leveling*):** se vários hospitais enviarem centenas de requisições simultâneas num horário crítico, a fila funciona como amortecedor (*buffer*), evitando sobrecarga no serviço emissor, e permite escalar horizontalmente apenas adicionando mais consumidores concorrentes.
- **Recuperação automática de falhas transitórias:** oscilações momentâneas não obrigam o atendente do hospital a reenviar o formulário; a mensagem volta após o `VisibilityTimeout` e é reprocessada.

**O que se perde (*trade-offs*):**
- **Ausência de resultado imediato na mesma resposta (consistência eventual):** o hospital não recebe a guia `G-R-001` pronta no retorno imediato da chamada; a interface precisa lidar com estados intermediários (*"Em processamento"*) e buscar o resultado depois via *polling*, *webhook* ou notificação em tempo real.
- **Complexidade operacional e arquitetural adicional:** é preciso manter e monitorar a infraestrutura da fila (atraso da fila, ajuste fino do `VisibilityTimeout`, configuração e alarme de DLQ), correlacionar logs entre processos separados e projetar os consumidores para lidar obrigatoriamente com **idempotência** e **possível entrega fora de ordem**.

---

## 6. Como Trocar para o Amazon SQS na Nuvem (Caminho B)

Como o ElasticMQ implementa a mesma API do Amazon SQS e os scripts usam `criar_cliente_sqs()` lendo variáveis de ambiente, o mesmo código funciona no SQS real da AWS sem alterar nenhuma linha de Python — basta remover o endpoint local (`SQS_ENDPOINT_URL=""`) e usar as credenciais configuradas via `aws configure` (perfil IAM restrito à fila):

```powershell
$env:SQS_ENDPOINT_URL=""
$env:AWS_DEFAULT_REGION="us-east-1"
# As credenciais vêm do ~/.aws/credentials configurado via `aws configure` (sem chaves no código)
python produtor.py --queue-name guias
python consumidor.py --queue-name guias
```

---

## 7. Uso de IA (Declaração PO-CESAR-021)

Em conformidade com a política institucional **PO-CESAR-021**, declara-se o uso de ferramenta de Inteligência Artificial Generativa no apoio ao desenvolvimento desta atividade:

- **Ferramenta utilizada:** Google Antigravity (assistente agêntico de engenharia de software).
- **Finalidade:** Apoio na organização modular dos scripts Python (`criar_fila.py`, `produtor.py` e `consumidor.py`) com `boto3`, criação da suíte de testes unitários com `pytest` (`tests/test_mensageria.py`), automação da captura dos logs de execução com 1 e 2 consumidores em `evidencias/` e revisão estrutural da documentação e do roteiro de vídeo.
- **Como foi validado:**
  1. **Revisão do código-fonte:** conferência direta de `consumidor.py` e `produtor.py` para assegurar que as 20 mensagens válidas e a 21ª inválida seguem o enunciado e que `sqs.delete_message` só é invocado dentro do bloco `try` após o retorno bem-sucedido de `processar_pedido`.
  2. **Testes automatizados:** execução de `pytest` validando cenários de sucesso, fila vazia, falha de validação sem exclusão da mensagem e configuração de `VisibilityTimeout=15`.
  3. **Execução prática e conferência dos logs reais no Docker/ElasticMQ:** inspeção dos timestamps nos arquivos da pasta `evidencias/`, comprovando o intervalo real de ~15 segundos entre as reentregas da mensagem inválida (`ApproximateReceiveCount` de `1` a `4`) e a divisão exata das 20 requisições entre dois processos consumidores distintos (`PID 12972` e `PID 16276`).
