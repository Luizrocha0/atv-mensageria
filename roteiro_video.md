# Roteiro Rápido de Vídeo (1 Único Clique · ~50 segundos)

Você não precisa digitar nenhum comando nem abrir vários terminais na mão!  
O arquivo **`GRAVAR_VIDEO.bat`** faz **tudo sozinho** numa única tela dividida em 3 painéis.

---

## Como gravar em menos de 1 minuto

1. Abra o gravador de tela (`Win + Alt + R` na Xbox Game Bar ou OBS).
2. Dê **duplo-clique** em **`GRAVAR_VIDEO.bat`** (ou rode `.\GRAVAR_VIDEO.bat` no terminal).
3. Ele vai abrir automaticamente **uma única janela maximizada com 3 painéis** e rodar tudo na ordem certa em ~48 segundos:

### O que falar enquanto assiste na tela (3 frases curtas):

- **`0:00 – 0:07` (Painel de cima mostrando o Docker e a fila):**
  > *"Aqui está o ElasticMQ rodando em Docker na porta 9324 e a fila `guias` configurada com `VisibilityTimeout` de 15 segundos, com dois consumidores já aguardando nos painéis de baixo."*

- **`0:07 – 0:16` (Produtor dispara e os 2 painéis de baixo dividem as 20 guias):**
  > *"O produtor publica 20 requisições válidas do Rota Vital e 1 inválida sem `requisicaoId`. Nos dois painéis inferiores, cada consumidor tem um PID diferente, divide as 20 guias `G-R-001` a `G-R-020` meio a meio e só apaga cada mensagem com `delete_message` após processar."*

- **`0:16 – 0:48` (Mensagem inválida voltando a cada 15s):**
  > *"Já a 21ª mensagem, sem `requisicaoId`, gera erro e não é apagada da fila. Por causa do `VisibilityTimeout` de 15 segundos, ela volta automaticamente para a fila a cada 15 segundos com o `ApproximateReceiveCount` subindo de 1 para 2 e 3."*

4. Quando aparecer **`=== FIM DA DEMONSTRACAO (PODE PARAR A GRAVACAO!) ===`**, encerre a gravação!
