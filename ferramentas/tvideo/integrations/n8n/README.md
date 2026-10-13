# Integração do TVideo com o n8n

Este guia explica como integrar a API do TVideo em seus fluxos de trabalho do n8n para automação de processamento de vídeos.

## Pré-requisitos
- Instância do n8n rodando (local ou na nuvem).
- API do TVideo em execução (por padrão em `http://localhost:8000`).

## Usando o nó HTTP Request
Para chamar a API do TVideo, você usará o nó **HTTP Request** no n8n.
Configurações básicas para o endpoint `/process`:
- **Method:** POST
- **URL:** `http://localhost:8000/process` (ou sua URL de produção)
- **Authentication:** None (a menos que você tenha adicionado autenticação)
- **Send Headers:** Não necessário para o básico, mas `Content-Type: application/json` é recomendado.
- **Send Body:** Ative esta opção e escolha JSON.
- **Body Parameters:**
  - `url`: A URL do vídeo do YouTube.
  - `format_type`: (opcional) Formato desejado (ex: `markdown`, `context`, `summary`).
  - `language`: (opcional) Idioma para tradução (ex: `pt`, `en`).

## Exemplos de Fluxos de Trabalho (Workflows)

### 1. Processar vídeo e salvar resultado
Neste fluxo, o n8n recebe um webhook com uma URL de vídeo, processa via TVideo e salva o resultado em um arquivo.
- **Trigger:** Webhook recebendo `url` no body.
- **HTTP Request:** Chama o `/process` da API do TVideo.
- **Write to File / Google Drive / Notion:** Salva a saída (Markdown) do vídeo.
> *Veja o arquivo `tvideo_workflow_process.json` para importar.*

### 2. Monitor de playlist
Verifica uma playlist do YouTube periodicamente e processa vídeos novos.
- **Trigger:** Schedule (ex: a cada 1 hora).
- **YouTube Node:** Busca vídeos de uma playlist específica.
- **Loop / Item Lists:** Itera sobre cada vídeo.
- **HTTP Request:** Envia a URL do vídeo para o `/process` da API.

### 3. Chat RAG via webhook
Cria um bot de perguntas e respostas sobre um vídeo específico.
- **Trigger:** Webhook recebendo `url` e `question` no body.
- **HTTP Request:** Chama o `/chat` do TVideo passando a URL e a pergunta.
- **Respond to Webhook:** Retorna a resposta e as fontes de volta ao cliente.
> *Veja o arquivo `tvideo_workflow_chat.json` para importar.*

### 4. Pipeline completo
Um fluxo mais avançado que engloba processamento, resumo e notificação.
- **Trigger:** Webhook (pode vir de um formulário ou bot).
- **HTTP Request:** Chama `/process`.
- **AI Agent / HTTP Request:** Usa o resultado para gerar um resumo executivo customizado (se não usar o formato summary direto).
- **Slack / Discord / Email:** Envia a notificação com o resumo para a equipe.

### 5. Processamento em Lote (Batch)
Envia múltiplas URLs para processamento simultâneo.
- **Trigger:** Webhook com um array de `urls` no body.
- **HTTP Request:** Chama `/batch`.
- **Respond to Webhook:** Retorna os resultados do lote.
> *Veja o arquivo `tvideo_workflow_batch.json` para importar.*

## Dicas Importantes

- **Timeouts:** O processamento de vídeos longos pode demorar minutos (devido ao download, transcrição no Whisper, etc.). Configure o campo `Timeout` no nó HTTP Request do n8n para um valor alto (ex: 300000 ms ou 5 minutos) para evitar que o fluxo falhe enquanto espera a resposta.
- **Tratamento de Erros:** Ative a opção *Continue On Fail* no nó HTTP Request ou use o nó *Error Trigger* para lidar com falhas de processamento.
- **Variáveis de Ambiente:** É boa prática armazenar a URL da API do TVideo (`http://localhost:8000`) nas variáveis de ambiente do n8n para facilitar a mudança de ambientes.
