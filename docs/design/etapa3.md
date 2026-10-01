# Direção da etapa 3 — importação e análise com ferramentas locais

Registrada em 01/10/2026, antes de codificar, quando o usuário autorizou a etapa 3 "conforme o plano existente:
importação de vídeo local ou por URL, análise e transcrição, sugestão de blocos e referências visuais revisáveis",
preservando a comparação com o piloto e a separação entre limites visuais, tempos das falas e frames de referência.

Base: `pacote/2026-10-01-alterlife-studio-claude.md` (etapa 3) e o plano atualizado em
[`docs/planejamento/continuidade-2026-10-01.md`](../planejamento/continuidade-2026-10-01.md) (jobs, ferramentas,
incrementos 3A–3D, comparação). A ideia da Biblioteca por imagem **não** entra aqui
([índice do planejamento](../planejamento/LEIA-ME.md)).

## 1. O que o ambiente permite (medido nesta sessão)

- Nuvem Linux, FFmpeg/ffprobe 6.1.1 (filtros `silencedetect`, `scdet`, `select`, `blurdetect`…), 4 CPUs, sem GPU.
- **Modelos Whisper não podem ser baixados aqui** (Hugging Face e o servidor de modelos da OpenAI respondem 403 pelo
  proxy). PyPI e apt respondem. **Transcrição real só no Windows, pelo TVideo**; na nuvem, os testes usam
  adaptadores simulados e a transcrição Whisper base que já veio no piloto (saída real do TVideo, 30/09/2026).
- vTower e TVideo existem só no computador do usuário (`C:\Users\Coletex\Desktop\vtower` e `…\Tvideo`, pelo
  briefing). O piloto diz como foram usados: `vtower.downloader.baixar` (yt-dlp 2026.08.19, sem cookies) e a função
  `transcribe_audio` do TVideo (Whisper base, CUDA, idioma detectado), cuja saída tem `segments` (`text`, `start`,
  `end`, `speaker`), `language`, `source` e `full_text`. **As assinaturas exatas não são conhecidas**: o estúdio as
  inspeciona e diz o que encontrou, em vez de supor.
- No piloto, o maior escore de mudança de cena do FFmpeg é 0,04 (transições suaves, sem corte seco) e a música é
  contínua: não há silêncio abaixo de −30 dB. **Limiares fixos não acham nada**; as pistas precisam ser relativas ao
  próprio vídeo, e a falta de pista é dita como limitação, nunca como "zero cenas".

## 2. Princípios

1. **Três camadas separadas**, cada uma com proveniência: *limites dos blocos* (pistas visuais, pausas e falas, com
   evidência por limite), *tempos das falas* (da transcrição; nunca cortados nem movidos para caber num bloco) e
   *frames de referência* (observações do vídeo, com medidas; não são imagens-âncora).
2. **Nada é aprovado pela análise.** Tudo entra como "precisa revisar". Projeto novo recebe a análise como rascunho;
   **projeto que já tem trabalho humano recebe uma proposta comparável**, sem sobrescrever revisões nem aprovações.
3. **Ferramentas do usuário intocadas.** vTower e TVideo rodam como processos separados, nos próprios
   ambientes (o Python do `.venv` deles), com argumentos separados, tempo limite e troca de dados por arquivo JSON.
   O estúdio não copia, instala nem altera nada nelas. Ausência ou falha → "indisponível" com o motivo e a próxima
   ação; o fluxo básico (mídia, frames, blocos) continua.
4. **Sem dependência nova no estúdio.** Análise com FFmpeg/ffprobe (já usado na cópia de compatibilidade) e Python
   puro sobre imagens reduzidas. Sem numpy/OpenCV/PyAV: o lockfile e o Windows não mudam.
5. **Mídia entra sem caminho vindo do navegador.** Arquivo local: enviado pelo navegador para o estúdio (fluxo em
   blocos, com hash e limite configurável). Link: só pelo vTower, só `http(s)` público; login, bloqueio ou
   restrição aparecem como mensagem — sem cookies, sem contornar nada.
6. **Medidas registradas, não reputação.** Cada candidato guarda as medidas (nitidez, exposição, diferença para o
   vizinho, posição em transição) e os parâmetros usados; mesma entrada + mesmos parâmetros = mesmo resultado.

## 3. Jobs duráveis (`jobs/service.py`, `jobs/worker.py`)

- Tabela `jobs`: tipo, projeto, chave de idempotência, revisão de entrada, estado (`queued`, `running`,
  `succeeded`, `failed`, `cancelled`, `interrupted`), tentativa, progresso e passo atual, `lease_until`, saídas,
  `error_code`/`error_detail`, pedido de cancelamento. Tabela `job_steps`: cada passo com estado, hash da entrada,
  saída e tempo — **passo concluído com a mesma entrada é reaproveitado** numa nova tentativa.
- `enqueue_job(kind, project_id, input_revision, idempotency_key)`: mesma chave já concluída → devolve o resultado;
  em andamento → devolve o job; falhou/cancelado/interrompido → nova tentativa reaproveitando os passos prontos.
- **Worker único** (uma linha de execução no servidor); renova o `lease` enquanto trabalha; cancelamento entre passos
  e dentro dos subprocessos (encerra o processo).
- **Na partida:** job `running` com lease vencido vira `interrupted`. Se o passo interrompido é local e idempotente
  (FFmpeg, análise, transcrição local), volta para a fila sozinho; se é de rede (baixar link), espera o usuário
  clicar em *Retomar*. Nada pago existe nesta etapa; mesmo assim nenhuma chamada externa se repete sozinha.

## 4. Ferramentas locais (`integrations/local_tools.py`)

> **Contratos reais (revisão Windows de `7509e66`):** `vtower.downloader.baixar(url: str, destino: Path, formato=…, *,
> cookiefile: Path | None = None, …)` — `destino` é o **arquivo final**; sem `cookiefile`, o vTower usa
> `~/vTower/.vtower/cookies.txt`. O estúdio passa `Path` e um `cookiefile` **vazio** dele; sem esse parâmetro, não
> chama. `tvideo.core.transcriber.transcribe_audio(audio_path, language=None)` — modelo da configuração do TVideo
> (`config.whisper_model`), sem `model` nem `word_timestamps`: o perfil preciso e os tempos por palavra ficam
> indisponíveis e isso é registrado. A detecção de GPU é dita como detecção (CTranslate2), nunca como dispositivo
> usado. As suposições abaixo, anteriores à revisão, valem só onde não conflitam com isso.

- `[ferramentas]` no `alterlife.toml`: `vtower` e `tvideo` (pasta), `vtower_python`/`tvideo_python` (opcional:
  senão procura `.venv`, `venv`, `env`), `tvideo_modelo` (padrão `base`), `tvideo_modelo_preciso` (opcional). Sem
  configuração, procura as pastas de nome conhecido na Área de Trabalho e **diz que detectou**.
- `probe_local_tools(config)`: pasta, interpretador, versão do Python, módulo e função encontrados com a assinatura,
  versões (yt-dlp, whisper/faster-whisper, torch e CUDA quando houver), **modelos Whisper já presentes** (com
  tamanho), tempo de resposta. Estados: disponível, indisponível (com motivo e o que fazer), não configurado.
- Execução: o estúdio entrega ao Python da ferramenta um script de apoio próprio (`integrations/runners/`), com um
  arquivo JSON de pedido; o script importa a função, confere a assinatura, chama com os parâmetros reconhecidos e
  grava um JSON de resposta (inclui tempo e pico de memória). Assinatura não reconhecida → "indisponível" com os
  parâmetros encontrados. Modelo ausente → não baixa: o estúdio procura o arquivo do modelo **antes** de chamar (o
  openai-whisper baixaria sozinho; o modo offline do Hugging Face não o impede) e, sem ele, diz o tamanho, onde
  procurou e como obtê-lo (pasta extra opcional: `tvideo_pasta_modelos`).

## 5. Análise (`analysis/`) — incrementos na ordem do plano

- **Obter e identificar a mídia** (ffprobe): duração, vídeo, **todas as trilhas de áudio** (codec, canais, idioma da
  etiqueta), hash; a trilha escolhida fica registrada. Original preservado, cópia no projeto.
- **3A áudio e falas:** WAV 16 kHz mono da trilha escolhida → TVideo (perfil *básico* = Whisper base, linha de base
  do piloto; perfil *preciso* = modelo maior **só se já existir no computador**). Registro de ferramenta, modelo,
  parâmetros, tempo, memória e idioma detectado (editável; idioma da fala ≠ idioma do projeto). Conferência: tempos
  dentro da duração, monotônicos, sem texto vazio. Palavras com tempo só se a ferramenta devolver; senão
  "alinhamento por palavra indisponível". Envelope de energia do áudio (FFmpeg → PCM) com limiar relativo ao
  próprio vídeo: **pausas** e **som sem fala transcrita** (possível riso, música ou fala não reconhecida) viram
  pontos de atenção, nunca palavras. Sem TVideo: as falas ficam vazias com o motivo; o resto segue.
  Tradução: fora desta entrega (registrado no STATUS); idioma da fala, do projeto e de tradução ficam separados.
- **3B frames:** sequência reduzida em tons de cinza (FFmpeg, taxa limitada pela duração) → diferença entre
  vizinhos, exposição e nitidez (gradiente médio); picos relativos com espaçamento mínimo = candidatos de mudança;
  trechos de transição (diferença alta e contínua) marcados para evitar frame de mistura. Amostragem regular
  **sempre**; candidatos antes e depois de cada mudança; escolha por bloco preferindo nítido, bem exposto e fora de
  transição; parecidos ficam agrupados sem perder o instante. Extração dos escolhidos em JPEG pelo FFmpeg, no
  instante exato do quadro. Limite de quantidade por duração.
- **3C blocos e pontos de atenção:** limites candidatos = picos visuais; se o pico cai dentro de uma fala e há pausa
  perto, o limite vai para a pausa (evidência registrada); se não há, fica e a fala é marcada como atravessando o
  limite. Seleção com duração mínima/máxima por bloco; trecho longo sem pista recebe divisão regular dita como tal.
  Cobertura contínua de 0 à duração. Cada limite guarda método e evidências. Lista de pontos de atenção (fala
  duvidosa quando a ferramenta informar, palavra sem alinhamento, fala atravessando limite, transição ambígua, frame
  pouco representativo, som sem fala) com razão qualitativa e link para o trecho.
- **3D OCR (opcional) — adiado, não entra nesta entrega.** O adendo de continuidade o marca como opcional, o pedido
  de início da etapa 3 não o incluiu e o Tesseract não existe na nuvem para validar contra o binário real. Direção
  guardada para quando for retomado: Tesseract configurado → texto de legendas/cartazes por frame candidato, com
  caixa, idioma, método e confiança informada, numa camada separada; repetições agrupadas; divergência com a fala
  vira ponto de atenção. Nunca entra na transcrição. Indisponível não bloqueia nada.

## 6. Comparação com o piloto

- **Referência:** a versão revisada por humano de um projeto (revisões aprovadas de blocos e falas). No Windows do
  usuário, o piloto já tem 12/12 blocos e 31/31 falas aprovados — é essa a referência humana, calculada lá. Na nuvem
  só existe o piloto automático: a comparação aparece **rotulada como "dados automáticos do piloto, não é referência
  humana"**.
- Medidas: desvio de cada limite da referência para o limite sugerido mais próximo; blocos da referência sem frame
  candidato nítido; frames redundantes e escuros/desfocados; falas: diferença de palavras e de tempos contra as
  falas aprovadas (só se a análise transcreveu). Tempo de execução e ferramentas usadas. Pontos de inspeção
  conhecidos: o riso não transcrito (~16 s) e o limite aproximado 02/03 (16,5 s). Mais frames ou blocos não é melhor.
- Sem amostra que permita demonstrar melhora, o relatório diz isso.

## 7. Interface

- **Novo projeto:** origens *Pacote*, **Arquivo de vídeo do computador** (envio com progresso), **Link público**
  (pelo vTower; indisponível com motivo) e *Projeto vazio*. Depois de começar, o progresso por passo, com cancelar.
- **Página Análise** do projeto (ao lado de Estúdio · Biblioteca · Prompts): execuções, passos, ferramentas e
  versões, limitações, pontos de atenção com *Ir ao trecho*, frames candidatos com as medidas, comparação com a
  referência e *Analisar de novo* (proposta).
- **Ambiente:** seção *Ferramentas locais* com o diagnóstico de vTower e TVideo e como configurar.
- O Estúdio continua o lugar de corrigir: limites (*Ajustar início e fim*), falas e frame de referência.

## 8. Fora desta entrega

OCR (3D, adiado), tradução, diarização, detector semântico de cenas, download de modelos pelo estúdio, cookies/login
em plataformas, MCP (etapa 4), Flow (5) e CapCut (6).
