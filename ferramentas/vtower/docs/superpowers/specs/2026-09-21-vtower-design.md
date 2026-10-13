# vTower — Arquivo pessoal de cursos em vídeo

**Data:** 2026-09-21
**Estado:** Design aprovado, pronto para plano de implementação

---

## 1. Propósito

Ferramenta pessoal, rodando em `localhost`, para baixar vídeos de cursos e de sites públicos,
organizá-los numa hierarquia **Categoria → Projeto → Módulo → Aula**, e espelhá-los numa nuvem
via `rclone`. O disco é a cópia de trabalho; a nuvem é o backup.

O caso central é um curso da Hotmart Club: a sidebar traz módulos numerados, cada um com várias
aulas, e o acesso exige sessão autenticada. O caso simples é um link do YouTube, que resolve
sozinho.

### Escopo

Dentro:

- Download de vídeo autenticado e não autenticado, via `yt-dlp` como biblioteca Python.
- Captura da árvore de um curso Hotmart por extensão de navegador.
- Organização determinística em disco, legível sem o app.
- Upload incremental para nuvem via `rclone`, com verificação.
- Dashboard local (biblioteca, fila, ajustes) com progresso ao vivo.
- Limpeza manual de espaço local, restrita ao que já está confirmado na nuvem.

Fora (YAGNI):

- Transcrição, indexação e busca semântica.
- Player embutido.
- Multiusuário, contas, autenticação de verdade.
- Adaptadores para plataformas além de Hotmart. A arquitetura deixa a porta aberta; o código não
  antecipa.
- Qualquer contorno de DRM.

### Limite explícito sobre DRM

Se uma aula estiver protegida por DRM (Widevine/PlayReady), o `yt-dlp` falha e o item termina em
`failed` com `failure_kind = "drm"` e mensagem direta. Sem retry, sem tentativa alternativa. Isso
é uma decisão de escopo, não um bug a ser corrigido depois.

---

## 2. Arquitetura

```
┌─ Extensão Chrome MV3 ──────────────────────────┐
│  content/hotmart.js  — escuta a API interna     │
│  background.js       — coleta cookies, envia    │
│  options.html        — token do backend         │
└───────── POST http://127.0.0.1:8765/api/ingest ─┘
                         │
┌─ Backend FastAPI (127.0.0.1:8765) ─────────────┐
│  api/        rotas REST + SSE                  │
│  queue       pool de workers assíncronos       │
│  downloader  wrapper de yt-dlp                 │
│  organizer   construção e sanitização de path  │
│  uploader    wrapper de rclone + verificação   │
│  credentials cookies em memória, com TTL       │
│  db          SQLite (catálogo e estado)        │
└────────────────────────────────────────────────┘
                         │
┌─ Web UI (servida pelo FastAPI) ────────────────┐
│  Biblioteca · Fila · Ajustes                   │
└────────────────────────────────────────────────┘
```

Cada unidade tem uma responsabilidade e uma fronteira testável em isolamento:

| Unidade | Faz | Depende de |
|---|---|---|
| `organizer` | Título → caminho de arquivo seguro e único | nada (função pura + checagem de existência) |
| `downloader` | URL + cookies → arquivo local, com progresso | `yt-dlp`, `ffmpeg` |
| `uploader` | Arquivo local → remoto verificado | `rclone` |
| `queue` | Ordena o trabalho, aplica concorrência e retry | `downloader`, `uploader`, `db` |
| `credentials` | Guarda cookies por projeto, em memória, com expiração | nada |
| `api` | Expõe estado e recebe comandos | `db`, `queue` |

O `organizer` não sabe o que é um download. O `downloader` não sabe o que é a nuvem. A `queue` é o
único lugar que conhece a ordem das coisas.

### Stack

- Python 3.11+, FastAPI, SQLAlchemy 2.x, SQLite.
- `yt-dlp` como biblioteca (não `subprocess`), para progresso e erros estruturados.
- `ffmpeg` no PATH, para remuxar HLS em MP4.
- `rclone` no PATH, configurado previamente por `rclone config`.
- Frontend: HTML + Tailwind via CDN + JS vanilla. **Sem build step.** A API é HTTP + SSE, então
  trocar por React/Vite no futuro não exige mexer no backend.

---

## 3. Modelo de dados

### Hierarquia

| Nível | Origem | Exemplo |
|---|---|---|
| **Categoria** | Definida por você no momento da importação | `Cripto` |
| **Projeto** | Nome do curso, capturado e editável | `Criptocampos Comunidade` |
| **Módulo** | Seção da sidebar, capturada | `01 - Seja bem-vindo` |
| **Aula (item)** | Vídeo, capturado | `02 - Conheça nossa comunidade no DISCORD` |

### Esquema

```sql
project(
  id INTEGER PK,
  nome TEXT NOT NULL,
  categoria TEXT NOT NULL,
  plataforma TEXT NOT NULL,          -- 'hotmart' | 'youtube' | 'generico'
  origem_url TEXT,
  precisa_reautenticar BOOLEAN DEFAULT 0,
  criado_em TIMESTAMP,
  UNIQUE(categoria, nome)
)

module(
  id INTEGER PK,
  project_id INTEGER FK,
  ordem INTEGER NOT NULL,
  nome TEXT NOT NULL,
  UNIQUE(project_id, ordem)
)

item(
  id INTEGER PK,
  module_id INTEGER FK,
  ordem INTEGER NOT NULL,
  titulo TEXT NOT NULL,
  source_url TEXT NOT NULL,
  duracao_s INTEGER,
  estado TEXT NOT NULL,              -- ver máquina de estados
  failure_kind TEXT,                 -- 'drm'|'network'|'auth'|'disk'|'unknown'
  failure_msg TEXT,
  tentativas INTEGER DEFAULT 0,
  local_path TEXT,
  remote_path TEXT,
  bytes_local INTEGER,
  bytes_remote INTEGER,
  hash_local TEXT,
  removida_na_origem BOOLEAN DEFAULT 0,
  atualizado_em TIMESTAMP,
  UNIQUE(module_id, source_url)
)

job(
  id INTEGER PK,
  item_id INTEGER FK,
  tipo TEXT NOT NULL,                -- 'download' | 'upload'
  estado TEXT NOT NULL,              -- 'queued'|'running'|'done'|'failed'|'cancelled'
  progresso REAL DEFAULT 0,          -- 0.0 a 1.0
  velocidade_bps INTEGER,
  eta_s INTEGER,
  criado_em TIMESTAMP,
  atualizado_em TIMESTAMP
)

setting(chave TEXT PK, valor TEXT)
```

Chaves de `setting`: `raiz_local`, `rclone_remote`, `rclone_prefixo`, `concorrencia`,
`api_token`, `formato_preferido`.

`formato_preferido` é uma string de seletor de formato do `yt-dlp`. Default:
`bestvideo[height<=1080]+bestaudio/best[height<=1080]` — melhor qualidade até 1080p, remuxada em
MP4. Aula de curso raramente passa disso, e travar o teto evita baixar 4K sem querer.

Um projeto nasce com `categoria = "Sem categoria"`, já que a extensão não pergunta nada no momento
da captura. Você atribui a categoria de verdade pela UI (`PATCH /api/projects/{id}`), e o
`organizer` move os arquivos já baixados para o novo caminho quando isso acontece.

Esse move tem uma condição de corrida óbvia: mover arquivo debaixo de um worker que está
escrevendo nele corrompe o download. A regra é simples e restritiva de propósito —
**`PATCH` que altere `categoria` ou `nome` é rejeitado com 409 enquanto o projeto tiver qualquer
job em `queued` ou `running`.** A resposta diz quantos jobs faltam, e a UI oferece pausar a fila.
Renomear é raro; download em andamento é comum. Quem espera é a renomeação.

O move em si é transacional por item: move o arquivo, grava `local_path` novo, e só então
considera feito. Se o processo morrer no meio, os itens já movidos estão consistentes e os demais
continuam apontando para o caminho antigo — que ainda existe. Na inicialização, um item cujo
`local_path` não existe mais em disco é rebaixado para `pending`, e baixa de novo.

### Máquina de estados do item

```
                    ┌──────────────────────────────┐
                    ▼                              │ (retry)
  pending ──→ downloading ──→ downloaded ──→ uploading ──→ archived
                    │              │              │           │
                    ▼              ▼              ▼           ▼ (liberar espaço)
                 failed         failed         failed    archived_remoto
```

Transições permitidas, e nenhuma outra:

| De | Para | Gatilho |
|---|---|---|
| `pending` | `downloading` | worker pega o job |
| `downloading` | `downloaded` | arquivo completo em disco |
| `downloading` | `failed` | erro no `yt-dlp` |
| `downloaded` | `uploading` | worker de upload pega o job |
| `uploading` | `archived` | upload verificado (tamanho e, quando disponível, hash) |
| `uploading` | `failed` | erro no `rclone` ou verificação divergente |
| `archived` | `archived_remoto` | limpeza manual apagou a cópia local |
| `failed` | `pending` | retry manual ou automático |

**A regra que sustenta a política de retenção:** só item em `archived` é elegível para limpeza
local. Item em `downloaded` — baixado mas não confirmado na nuvem — nunca entra na lista. Isso é
invariante testada, não convenção.

---

## 4. Organização em disco e na nuvem

### Layout

```
<raiz_local>/<Categoria>/<Projeto>/<NN - Módulo>/<NN - Aula>.<ext>
```

Exemplo real:

```
D:/vtower/Cripto/Criptocampos Comunidade/01 - Seja bem-vindo/02 - Conheça nossa comunidade no DISCORD.mp4
```

O caminho remoto espelha o local, sob um prefixo:

```
<rclone_remote>:<rclone_prefixo>/<Categoria>/<Projeto>/<NN - Módulo>/<NN - Aula>.<ext>
```

O espelhamento é deliberado: o Drive fica navegável sem o app, e o acervo sobrevive à ferramenta.

### Sanitização de nomes

Títulos de aula viram nomes de arquivo, e é aqui que mora a maior parte dos bugs reais. Regras,
aplicadas nesta ordem, por componente de caminho:

1. Normalizar Unicode para NFC.
2. Remover caracteres de controle (`U+0000`–`U+001F`).
3. Substituir `< > : " / \ | ? *` por `-`.
4. Colapsar espaços repetidos.
5. Remover pontos e espaços finais (o Windows os descarta silenciosamente, criando divergência
   entre o que está no banco e o que está no disco).
6. Se o nome, ignorando extensão, colidir com nome reservado do Windows (`CON`, `PRN`, `AUX`,
   `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`), prefixar com `_`.
7. Truncar cada componente em 120 caracteres, preservando a extensão.
8. Se o caminho absoluto ainda passar de 240 caracteres, truncar progressivamente o título da
   aula até caber. Nunca truncar a extensão.
9. Se o nome final já existir e não pertencer a este item, anexar ` (2)`, ` (3)`, e assim por
   diante.

O prefixo de ordem é zero-padded na largura do maior índice do nível (2 dígitos até 99 itens,
3 a partir de 100), para que a ordenação alfabética do explorador de arquivos coincida com a
ordem do curso.

---

## 5. Captura: extensão ↔ backend

### Estratégia

A extensão é fina de propósito: um botão, um payload, e ela sai da história. Quando a Hotmart
mudar, o conserto é pequeno e localizado.

**Primária — escutar a API interna.** A página da Hotmart Club consulta um endpoint próprio para
montar a sidebar. O content script instala um wrapper em `window.fetch` e em
`XMLHttpRequest.prototype.open/send`, e lê as respostas que a página já estava pedindo. Isso
entrega a árvore em JSON, com título, ordem, duração e identificadores — sem depender de classe
CSS nem de estrutura de DOM.

**Fallback — ler o DOM.** Se o endpoint mudar de forma ou de rota, a extensão extrai a sidebar
renderizada. Menos preciso, mas mantém a ferramenta viva até o adaptador ser corrigido.

A extensão não baixa nada e não conhece o modelo de dados do backend além do payload abaixo.

### Payload de ingestão

```json
{
  "plataforma": "hotmart",
  "projeto": { "nome": "Criptocampos Comunidade", "url": "https://hotmart.com/..." },
  "categoria_sugerida": null,
  "modulos": [
    {
      "ordem": 1,
      "nome": "Seja bem-vindo!!!",
      "aulas": [
        { "ordem": 1, "titulo": "Comece por aqui!", "url": "https://...", "duracao_s": 68 },
        { "ordem": 2, "titulo": "Conheça nossa comunidade no DISCORD", "url": "https://...", "duracao_s": null }
      ]
    }
  ],
  "auth": { "cookies": [ { "name": "...", "value": "...", "domain": "...", "path": "/" } ] }
}
```

A categoria é escolhida por você na UI do backend depois da ingestão; a extensão não pergunta nada.

### Recaptura de um curso que já existe

Cursos ganham aulas novas com o tempo, então recapturar precisa ser uma operação segura e
corriqueira. A ingestão é **idempotente e aditiva**, casando por `origem_url` do projeto e, dentro
dele, por `source_url` do item:

- Aula nova no payload → item criado em `pending`.
- Aula já existente → mantém estado, arquivo e histórico. Um item `archived` não é rebaixado.
- Aula que sumiu do payload → **não é apagada**. Recebe `removida_na_origem = 1` e continua
  visível na biblioteca, esmaecida. A ferramenta é um arquivo; o instrutor tirar a aula do ar é
  exatamente o caso em que você mais quer a sua cópia.
- Título ou ordem mudou → atualiza o registro, e o `organizer` renomeia o arquivo local para
  seguir. O caminho em disco é derivado do banco, sempre.

### Credenciais

Cookies chegam pela extensão (`chrome.cookies`, permissão `cookies`), e não por
`--cookies-from-browser`. O motivo é concreto: no Windows o Chrome mantém o arquivo de cookies
bloqueado enquanto está aberto — e ele estará aberto, já que você acabou de clicar no botão da
extensão.

Os cookies ficam **apenas em memória**, num `CredentialStore` indexado por `project_id`, com TTL
de 12 horas. Não entram no SQLite, não vão para log, não aparecem na API. Quando expiram ou quando
o servidor responde 403, o projeto recebe `precisa_reautenticar = 1`, e a UI pede que você reabra
a página do curso e clique na extensão de novo.

### Segurança do servidor local

O problema é real e específico: um servidor HTTP em `localhost` é alcançável por qualquer aba
aberta no seu navegador.

**CORS sozinho não protege contra escrita.** Um site malicioso pode disparar um POST "simples"
(por exemplo `Content-Type: text/plain`) para `127.0.0.1:8765` sem preflight; o CORS apenas impede
que ele *leia a resposta*. Se a rota executou a ação, o estrago já aconteceu.

Três medidas, nesta ordem de importância:

1. **Token compartilhado.** Gerado na primeira execução, exibido nos Ajustes, colado uma vez nas
   opções da extensão. Toda rota de escrita exige `Authorization: Bearer <token>` e rejeita o que
   vier sem ele. Além de ser um segredo, o header `Authorization` não é safelisted em CORS, o que
   **força o navegador a fazer preflight** — e aí a política de origem passa a valer de fato.
2. **Bind exclusivo em `127.0.0.1`.** Nunca `0.0.0.0`, que exporia a ferramenta para a rede local.
3. **CORS restrito a `chrome-extension://<id>`.** Para o ID ser estável entre recarregamentos em
   modo desenvolvedor, o `manifest.json` fixa uma chave `key`.

Token e CORS se reforçam: o token barra chamadas sem segredo; o CORS barra chamadas com segredo
vindas da origem errada.

---

## 6. Execução

### Fila

Pool de workers assíncronos, concorrência default **2**, configurável. Dois downloads simultâneos
aproximam o comportamento da ferramenta ao de um humano impaciente; dez aproximam do de um
scraper. Retry com backoff exponencial (`5s · 2^n`), máximo 3 tentativas, apenas para falhas
classificadas como transitórias.

### Pipeline por item

Cada aula sobe assim que termina de baixar, em vez de esperar o curso inteiro. Se travar na aula
40 de 60, as 39 anteriores já estão na nuvem. A alternativa deixaria dezenas de GB órfãos em disco
e nada salvo.

### Retomada

O `yt-dlp` escreve `.part` e continua de onde parou. Combinado com o estado em SQLite, fechar o app
no meio de um curso e reabrir depois apenas continua: na inicialização, itens presos em
`downloading` ou `uploading` voltam para `pending`, já que nenhum worker está mais cuidando deles.

### Verificação de upload

Depois do `rclone copyto`, o backend roda `rclone lsjson` no caminho remoto e compara o tamanho.
Quando o remoto suporta hash, compara também o hash obtido por `rclone hashsum`. Só com
coincidência o item vira `archived`. Divergência é falha de upload, não sucesso parcial — é essa
verificação que torna seguro apagar o arquivo local depois.

---

## 7. API

Todas as rotas sob `/api`, servidas em `127.0.0.1:8765`. Todas exigem
`Authorization: Bearer <token>`, exceto `GET /api/health`.

| Método | Rota | Faz |
|---|---|---|
| `GET` | `/api/health` | Vivo? Versões de `yt-dlp`, `ffmpeg`, `rclone` |
| `POST` | `/api/ingest` | Recebe a árvore da extensão, cria projeto/módulos/itens |
| `POST` | `/api/resolve` | Recebe uma URL avulsa (YouTube etc.), cria projeto de um item |
| `GET` | `/api/projects` | Lista com contagem por estado |
| `GET` | `/api/projects/{id}` | Árvore completa com estado por item |
| `PATCH` | `/api/projects/{id}` | Renomear, trocar categoria |
| `POST` | `/api/projects/{id}/start` | Enfileira os itens `pending` e `failed` |
| `POST` | `/api/projects/{id}/free-space` | Apaga o local dos itens `archived` |
| `GET` | `/api/jobs` | Fila atual |
| `POST` | `/api/jobs/{id}/cancel` | Cancela |
| `POST` | `/api/items/{id}/retry` | Devolve item `failed` para `pending` |
| `GET` | `/api/stream` | SSE: `job.progress`, `item.estado`, `queue.estado` |
| `GET`/`PUT` | `/api/settings` | Raiz local, remote, concorrência, formato |

`POST /api/projects/{id}/free-space` responde com a lista do que **vai** apagar e o total em bytes;
a exclusão só ocorre com `confirmar: true` no corpo. Apagar arquivo é irreversível e merece o passo
extra.

---

## 8. Tratamento de erros

| Situação | `failure_kind` | Resposta |
|---|---|---|
| Conteúdo sob DRM | `drm` | Falha definitiva, mensagem explícita, **zero retry** |
| Rede, timeout, 5xx | `network` | Retry com backoff, até 3 tentativas |
| 403, sessão expirada | `auth` | Projeto marcado `precisa_reautenticar`, fila do projeto pausada |
| Disco cheio | `disk` | Pausa a **fila inteira**, não falha item a item |
| Upload divergente | `unknown` | Item permanece `downloaded`, nunca elegível para limpeza |
| `ffmpeg`/`rclone` ausentes | — | Detectado em `/api/health` na inicialização, UI avisa antes de você enfileirar qualquer coisa |

Disco cheio pausa tudo porque a falha não é do item: continuar apenas produziria uma sequência de
arquivos pela metade.

---

## 9. Testes

O esforço vai onde os bugs de verdade acontecem: caminho de arquivo e transição de estado.

**Unitários**

- `organizer`: cada regra de sanitização, nomes reservados do Windows, truncamento por componente
  e por caminho absoluto, colisão com sufixo incremental, padding de ordem em 2 e 3 dígitos.
- Máquina de estados: toda transição válida permitida, toda inválida rejeitada. Em particular,
  item em `downloaded` nunca aparece na lista de elegíveis para limpeza.
- Classificação de erro: exceções do `yt-dlp` mapeadas no `failure_kind` correto, com DRM
  distinguido de falha de rede.

**Integração**

- `queue` com `downloader` e `uploader` falsos: concorrência respeitada, backoff aplicado, cancelamento
  interrompe, retomada após reinício devolve `downloading` para `pending`.
- Parser do adaptador Hotmart rodando contra JSON real capturado do site e salvo como fixture — os
  testes não dependem do site estar no ar.
- Rotas da API: escrita sem `Authorization` retorna 401, inclusive nas rotas que parecem inofensivas.

**Ponta a ponta**

- Um vídeo público curto do YouTube, baixado, organizado e enviado para um remote `rclone` do tipo
  `local` apontando para um diretório temporário. Fecha o circuito inteiro sem depender de nuvem
  nem de conta paga.

**Extensão**

- Parser testado contra HTML e JSON salvos, sem navegador.

---

## 10. Ordem de construção

Cada fase entrega algo que funciona sozinho.

1. **Núcleo.** FastAPI, SQLite, `organizer`, `downloader`, CLI. Um link do YouTube funciona ponta a
   ponta e aterrissa no caminho certo em disco.
2. **Nuvem.** `uploader` com `rclone`, verificação, estados de arquivo, limpeza manual de espaço.
3. **Dashboard.** Biblioteca, fila e ajustes, com SSE.
4. **Extensão.** Adaptador Hotmart, ingestão, credenciais em memória, token.

A extensão vem por último de propósito: quando ela chegar, o pipeline inteiro por baixo já está
testado, e qualquer bug fica isolado na captura — sem se misturar com download, estado ou upload.

---

## 11. Estrutura de arquivos

```
vtower/
├─ backend/
│  ├─ vtower/
│  │  ├─ config.py          settings, token, descoberta de binários
│  │  ├─ db.py              engine, sessão, migrações
│  │  ├─ models.py          SQLAlchemy
│  │  ├─ schemas.py         Pydantic (payload de ingestão inclusive)
│  │  ├─ states.py          máquina de estados e transições válidas
│  │  ├─ organizer.py       título → caminho seguro
│  │  ├─ downloader.py      yt-dlp
│  │  ├─ uploader.py        rclone + verificação
│  │  ├─ credentials.py     cookies em memória, TTL
│  │  ├─ queue.py           workers, backoff, pausa global
│  │  ├─ events.py          broker SSE
│  │  ├─ api/               ingest, library, jobs, settings, health
│  │  └─ cli.py
│  └─ tests/
├─ extension/
│  ├─ manifest.json         MV3, com `key` fixa
│  ├─ background.js         cookies, POST para o backend
│  ├─ content/hotmart.js    adaptador
│  └─ options.html/.js      token
├─ web/
│  ├─ index.html            Biblioteca · Fila · Ajustes
│  └─ app.js
└─ docs/superpowers/specs/
```

Nenhum arquivo cresce além de uma responsabilidade. Quando um deles começar a inchar, é sinal de
que uma fronteira está no lugar errado.
