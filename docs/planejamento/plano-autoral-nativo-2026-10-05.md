# Caminho autoral nativo — plano de implementação (05/10/2026)

> **Para quem executa:** seguir as tarefas em sequência (CLAUDE.md: sem agentes paralelos). Os passos usam caixas
> `- [ ]`. **Este documento só planeja:** nada foi implementado, migrado ou gerado. Executar exige autorização de
> Coletex, e aplicar ao principal, outra autorização.

**Objetivo:** um projeto **sem vídeo de origem** passa a nascer de um roteiro e chegar até o MP4 final pelo estúdio:
1. proposta da história, pela interface ou pelo MCP;
2. decisão de Coletex;
3. cenas e falas planejadas;
4. Biblioteca e referências;
5. roteiros de produção, pacotes e fila (fluxo existente);
6. revisão de imagem, voz e sincronia;
7. montagem com o áudio dos vídeos gerados;
8. exportação final.

**Exemplo de planejamento:** “O bolo da mãe” (`docs/planejamento/referencia-drika7020-e-piloto-autoral-2026-10-05.md`).
A história **não está escolhida** (decisão R-2). Aqui ela só serve de dado de teste e de ensaio.

**Arquitetura:**
- **Origem da obra:** uma **origem planejada** própria (`planned_sources`), distinta da mídia física
  (`source_media`). Cenas e falas passam a apontar para **exatamente uma** das duas.
- **Tempo das cenas:** os tempos (`source_start_us` e `source_end_us`) continuam nas mesmas colunas e, na obra
  autoral, significam o **tempo da obra** (a soma das durações planejadas).
- **O roteiro autoral:** um registro com revisões (`authored_scripts`), no padrão da sinopse e das fichas:
  autoria, decisão e fontes com revisão, estado e decisão (FD1/FD2).
- **Aprovar materializa:** a aprovação cria ou atualiza as cenas, as falas, o elenco e os roteiros de produção em
  rascunho.
- **Montagem e exportação:** a montagem ganha um ramo para a origem planejada, com o áudio dos vídeos gerados. A
  exportação final 720p serve a todo projeto.

**Tecnologias:** Python 3.14, FastAPI, SQLite e FFmpeg no backend; React 19 e Vitest no frontend; SDK MCP oficial;
Playwright para o ensaio.

## Restrições globais

- **Onde se trabalha:**
  - worktree `worktrees/autoral-nativo`, ramo `claude/autoral-nativo`, criado a partir do principal (HEAD atual);
  - o principal (8742) não recebe a migração até a aplicação autorizada, porque `start.ps1` migra sozinho.
- **Ensaio:**
  - numa **cópia nova** dos dados reais (`pesquisa/autoral-nativo-AAAA-MM-DD/copia-dados`), servida na 8797 com o
    código do worktree;
  - o banco real é conferido por impressão (hash) antes e depois de cada ensaio.
- **Projetos existentes intactos:** novela, referência, pilotos e ensaios. A migração preserva todas as linhas, ids,
  revisões, aprovações e históricos. Nenhum comportamento muda para projeto com vídeo; os testes conferem.
- **Sem geração nem Flow:**
  - nesta implementação não há geração de mídia por modelo nem envio ao Flow;
  - o ensaio da Fase 2 usa clipes sintéticos feitos pelo FFmpeg (cor e tom), importados pelo retorno externo que já
    existe.
- **O agente propõe, não aprova:** nenhuma ferramenta MCP aprova. A decisão é da interface e grava o tipo de quem
  decidiu (pessoa ou agente numa tarefa delegada).
- **Fontes conferidas:** ao propor (o que se leu) e ao aprovar (as gravadas), por revisão, estado e decisão.
- **Montagem:** a fala nunca é cortada nem deslocada em silêncio; o que não couber vira conflito visível.
- **Interface e qualidade:**
  - português do Brasil, identidade Dramatika, temas claro, escuro e sistema, computador e celular;
  - reaproveitar a abertura e a tabela do Roteiro e os padrões `ws-*`;
  - ruff e prettier só nos arquivos tocados (a HEAD tem arquivos sem formatação).

## Mapa de arquivos

| Arquivo | Fase | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/storage/migrations/0033_obra_autoral.sql` | 1 | `planned_sources`, `authored_scripts`; reconstrução de `storyboard_blocks` e `transcript_segments` com origem exclusiva |
| `backend/src/alterlife/domain/authored.py` | 1 | Modelos: cena e fala planejadas, proposta, decisão, revisão, visão, origem do projeto |
| `backend/src/alterlife/authored/script.py` | 1 | Fontes, mudanças, propor, decidir, ler |
| `backend/src/alterlife/authored/materialize.py` | 1 | Criar e atualizar origem planejada, cenas, falas, elenco e roteiros de produção ao aprovar |
| `backend/src/alterlife/authored/origin.py` | 1 | `project_origin(conn, project_id)` e `timeline_duration_us(...)` |
| `backend/src/alterlife/projects/service.py`, `storyboard/queries.py`, `storyboard/service.py` | 1 | Duração e validação pela origem certa; workspace com `origin_kind` |
| `backend/src/alterlife/analysis/*`, `adaptation/derive.py`, `exports/storyboard.py`, `narrative/analysis_package.py`, `library/service.py` | 1 | Guardas: recusam ou ignoram a origem planejada sem abrir arquivo |
| `backend/src/alterlife/api/app.py` | 1–2 | Rotas do roteiro autoral, da montagem e da exportação final |
| `backend/src/alterlife/mcp/server.py` | 1–2 | `get_authored_script`, `propose_authored_script`, `propose_story_synopsis`, item da Biblioteca sem frame, `get_assembly` (leitura) |
| `backend/src/alterlife/timeline/service.py`, `timeline/outputs.py`, `exports/ffmpeg.py` | 2 | Ramo da origem planejada; conflitos `speech_cut` e `no_audio`; exportação final |
| `frontend/src/api/types.ts`, `client.ts` | 1–2 | Tipos e chamadas |
| `frontend/src/pages/script/AuthoredScript.tsx` | 1 | Seção “Roteiro autoral” no Roteiro do projeto sem vídeo |
| `frontend/src/pages/Workbench.tsx`, `pages/NewProject.tsx` | 1 | Estúdio sem player na obra autoral; o projeto vazio leva ao roteiro autoral |
| `frontend/src/pages/production/AssemblySection.tsx` | 2 | Montagem da obra autoral; botão e download da exportação final |
| `backend/tests/test_obra_autoral_*.py`, `frontend/tests/obra-autoral*.test.tsx` | 1–2 | Testes |
| `pesquisa/autoral-nativo-AAAA-MM-DD/*.py` | 1–2 | Cópia, impressão, ensaio pela interface (Playwright) e pelo MCP, clipes sintéticos |

---

## Formato do roteiro autoral (com o exemplo)

```json
{
  "expected_revision": 0,
  "story": {
    "title": "O bolo da mãe",
    "logline": "Uma aluna de confeitaria apresenta o bolo da mãe como seu; a jurada reconhece o sabor de uma campeã sumida.",
    "synopsis": "…",
    "cast": [
      {"entity_id": "<Framboesa>", "variant_id": "<moça, aluna>"},
      {"entity_id": "<Dona Melancia>", "variant_id": null}
    ]
  },
  "scenes": [
    {
      "key": "c01",
      "title": "Framboesa esconde a mãe na entrada",
      "planned_duration_us": 6000000,
      "where": "Entrada da escola de confeitaria, manhã",
      "what": "Framboesa puxa a mãe para trás de uma coluna; a mãe segura a caixa de bolo.",
      "starts": "Framboesa segura o braço da mãe.",
      "ends": "A mãe baixa os olhos, abraçada à caixa.",
      "acting": [{"entity_id": "<Framboesa>", "visible": "olha para os lados, nervosa", "emotion": "vergonha"}],
      "objects": "Caixa de bolo simples.",
      "camera": "Plano médio, câmera na altura dos olhos.",
      "cast": [{"entity_id": "<Framboesa>", "variant_id": "<moça, aluna>"}, {"entity_id": "<Dona Melancia>", "variant_id": null}],
      "lines": [
        {"speaker_entity_id": "<Framboesa>", "speaker_label": null, "text": "Mãe, fica aqui fora.", "start_us": 300000, "end_us": 1800000},
        {"speaker_entity_id": "<Framboesa>", "speaker_label": null, "text": "Ninguém pode saber que você é minha mãe.", "start_us": 2000000, "end_us": 4800000}
      ]
    }
  ],
  "sources_read": [],
  "note": "Exemplo de planejamento; a história não está escolhida."
}
```

**Regras de validação** (o serviço recusa e não grava nada):
- **Cenas:**
  - 1 a 60 cenas, cada uma de 1 a 20 s;
  - total de até 180 s;
  - `key` única e estável entre revisões: é ela que liga a revisão nova à cena já criada.
- **Falas:**
  - dentro da cena (`0 ≤ start < end ≤ duração`), sem sobreposição do mesmo locutor;
  - locutor do elenco da cena, ou `speaker_label` livre para “voz”, “narrador” e similares.
- **Elenco:** os itens da Biblioteca existem, estão ativos e pertencem ao projeto.
- **Fontes lidas** (`sources_read`): cadastro e aparências do elenco, com revisão, estado e decisão, conferidas como
  na ficha (FD1/FD2).

---

# FASE 1 — Fundação e entrada (G1, G2, G3, G4, G7)

### Tarefa 1: migração 0033 (origem planejada, roteiro autoral e reconstrução das duas tabelas)

**Arquivos:**
- criar `storage/migrations/0033_obra_autoral.sql`;
- teste em `tests/test_obra_autoral_migracao.py`.

- [ ] **Passo 1: teste falhando.**
  - Copiar o banco v32 de teste (fixture que gera dados de vídeo, autoria e revisões).
  - Migrar e conferir:
    - todas as linhas, ids e colunas de `storyboard_blocks` e `transcript_segments` iguais, com
      `planned_source_id` NULL;
    - as 8 tabelas que referenciam as duas continuam íntegras (`PRAGMA foreign_key_check` vazio);
    - os índices `blocks_by_project` e `segments_by_project` foram recriados;
    - uma linha sem nenhuma origem, ou com as duas, é recusada (`CHECK`).
- [ ] **Passo 2: a migração.** Segue o padrão já usado na 0029 (`defer_foreign_keys` e tabela `_copia`):

```sql
-- Obra autoral (fase 1). Origem planejada distinta da mídia física; cenas e falas apontam para exatamente uma.
CREATE TABLE planned_sources (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL UNIQUE REFERENCES projects (id),
    script_revision INTEGER NOT NULL CHECK (script_revision >= 1),
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE authored_scripts (
    project_id TEXT NOT NULL REFERENCES projects (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    story_json TEXT NOT NULL,
    scenes_json TEXT NOT NULL,
    sources_json TEXT NOT NULL,
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK (author_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'rejected')),
    decided_by TEXT,
    decided_kind TEXT CHECK (decided_kind IN ('human', 'agent')),
    decided_at TEXT,
    decision_note TEXT,
    materialized_at TEXT,
    PRIMARY KEY (project_id, revision)
);
PRAGMA defer_foreign_keys = ON;
CREATE TABLE storyboard_blocks_copia AS SELECT * FROM storyboard_blocks;
DROP TABLE storyboard_blocks;
CREATE TABLE storyboard_blocks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT REFERENCES source_media (id),
    planned_source_id TEXT REFERENCES planned_sources (id),
    scene_key TEXT,                           -- chave estável da cena no roteiro autoral (NULL nos projetos com vídeo)
    original_label TEXT,
    title TEXT NOT NULL,
    source_start_us INTEGER NOT NULL CHECK (source_start_us >= 0),   -- na obra autoral: tempo da obra
    source_end_us INTEGER NOT NULL CHECK (source_end_us > source_start_us),
    observed_visual TEXT NOT NULL,
    narrative_inference TEXT NOT NULL,
    uncertainty_notes TEXT NOT NULL,
    boundary_kind TEXT NOT NULL CHECK (boundary_kind IN ('approximate_editorial_group', 'human_adjusted', 'planned')),
    frame_asset_ids_json TEXT NOT NULL,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((source_media_id IS NULL) != (planned_source_id IS NULL))
);
INSERT INTO storyboard_blocks (id, project_id, source_media_id, planned_source_id, scene_key, original_label, title,
    source_start_us, source_end_us, observed_visual, narrative_inference, uncertainty_notes, boundary_kind,
    frame_asset_ids_json, base_state, revision, deleted, created_at, updated_at)
SELECT id, project_id, source_media_id, NULL, NULL, original_label, title, source_start_us, source_end_us,
    observed_visual, narrative_inference, uncertainty_notes, boundary_kind, frame_asset_ids_json, base_state,
    revision, deleted, created_at, updated_at FROM storyboard_blocks_copia;
DROP TABLE storyboard_blocks_copia;
CREATE INDEX blocks_by_project ON storyboard_blocks (project_id, deleted, source_start_us);
CREATE TABLE transcript_segments_copia AS SELECT * FROM transcript_segments;
DROP TABLE transcript_segments;
CREATE TABLE transcript_segments (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT REFERENCES source_media (id),
    planned_source_id TEXT REFERENCES planned_sources (id),
    source_index INTEGER,
    start_us INTEGER NOT NULL CHECK (start_us >= 0),          -- na obra autoral: tempo da obra
    end_us INTEGER NOT NULL CHECK (end_us > start_us),
    text TEXT NOT NULL,
    speaker_label TEXT,
    source_method TEXT NOT NULL,                              -- 'roteiro' nas falas planejadas
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((source_media_id IS NULL) != (planned_source_id IS NULL))
);
INSERT INTO transcript_segments (id, project_id, source_media_id, planned_source_id, source_index, start_us, end_us,
    text, speaker_label, source_method, base_state, revision, deleted, created_at, updated_at)
SELECT id, project_id, source_media_id, NULL, source_index, start_us, end_us, text, speaker_label, source_method,
    base_state, revision, deleted, created_at, updated_at FROM transcript_segments_copia;
DROP TABLE transcript_segments_copia;
CREATE INDEX segments_by_project ON transcript_segments (project_id, deleted, start_us);
```

- [ ] **Passo 3: reconferir as dependências.** Antes de fechar o SQL, reler na cópia `sqlite_master` (índices,
  gatilhos e visões das duas tabelas) e reproduzir **todos**.
  - Hoje há só os dois índices citados e nenhum gatilho; as 8 tabelas que referenciam as duas foram conferidas.
- [ ] **Passo 4:** rodar os testes de migração e a suíte inteira do backend (que migra o banco de teste). Commit.

**Aceite:**
- migração reversível por backup;
- impressão das tabelas de projetos existentes idêntica antes e depois (colunas antigas);
- `foreign_key_check` vazio.

### Tarefa 2: domínio e serviço do roteiro autoral (propor, decidir, ler)

**Arquivos:** `domain/authored.py`, `authored/script.py`, `tests/test_obra_autoral_roteiro.py`.

**Interfaces produzidas:**
- modelos `PlannedLine`, `PlannedScene`, `AuthoredStory`, `AuthoredScriptPropose`, `AuthoredScriptDecision`,
  `AuthoredScriptRevision`, `AuthoredScriptView`. A visão traz `current`, `approved`, `shown`, `changes`,
  `needs_review`, `shown_changes`, `current_sources` e `revisions`, como a sinopse e a ficha;
- `script_view(db, project_id)`;
- `propose_script(db, project_id, data, actor, actor_kind)`;
- `decide_script(db, project_id, data, actor, actor_kind)`.

**Regras:**
- o projeto precisa **não ter mídia física**: projeto com vídeo recusa, com o código `project_has_media`;
- as fontes são o cadastro e as aparências do elenco, com revisão, estado e decisão, como em
  `library/dramatic_profiles.current_sources`, reaproveitando `_States`.

**Testes:**
1. Propor no projeto vazio grava `proposed`, autoria e fontes.
2. Fonte que mudou entre a leitura e a proposta: recusada (`authored_sources_changed`).
3. Validações: cena fora de 1–20 s; total acima de 180 s; fala fora da cena; locutor fora do elenco; `key`
   repetida. Todas são recusadas, sem gravar.
4. Projeto com vídeo recusa.
5. Aprovar exige as fontes ainda atuais; recusar é sempre possível.
6. Revisão recusada: mostra a aprovada anterior.
7. Controle sem mudança: propor, aprovar e ver “em dia”.

### Tarefa 3: materializar ao aprovar

**Arquivos:** `authored/materialize.py`, chamado por `decide_script` na mesma transação;
`tests/test_obra_autoral_materializa.py`.

**Comportamento:**
- **Origem planejada:** é criada ou atualizada, com a duração igual à soma das cenas e a revisão do roteiro.
- **Cada cena** vira um bloco:
  - `planned_source_id`, `scene_key` e título;
  - tempos sequenciais e `boundary_kind = 'planned'`;
  - `observed_visual` vazio e `narrative_inference` com o resumo da cena.
- **Cada fala** vira um segmento:
  - `source_method = 'roteiro'`;
  - `speaker_label` com o nome do item ou o rótulo livre;
  - tempos da obra.
- **Elenco:** `block_library_links` com a variante.
- **Roteiro de produção em rascunho:** `create_prompt(db, block_id, PromptCreate(…, fields=…))`, nos mesmos
  formatos de texto que a leitura narrativa já produz:
  - `action`: Onde, O que acontece, Começa, Termina, Atuação, Objetos;
  - `dialogue`: “Nome: “texto” (a–b s nesta cena)”;
  - `camera`;
  - `planned_duration_us`.
- **Revisão nova aprovada,** comparada pela `scene_key`:
  - cena mantida: revisão nova do bloco e das falas, e o roteiro de produção é atualizado em revisão nova. As
    aprovações existentes ficam desatualizadas, como hoje;
  - cena nova: criada;
  - cena removida: `deleted = 1`, preservada no histórico.
  - Nada é apagado de fato, e cada passo vai para o histórico.
- **Uma só transação:** falha em qualquer passo desfaz tudo, e a revisão continua `proposed`.

**Testes:**
1. A aprovação cria N blocos, M falas, elenco e N roteiros em rascunho, com os tempos certos.
2. Uma revisão nova que muda uma cena gera revisão nova só daquela cena, e a aprovação do roteiro dela fica
   desatualizada.
3. Cena removida: `deleted = 1`, e o histórico registra.
4. Falha simulada no meio desfaz tudo.
5. Projetos com vídeo ficam intactos: impressão antes e depois.

### Tarefa 4: consumidores da origem (guardas)

**Arquivos:**
- `authored/origin.py` com `project_origin(conn, project_id) -> Literal["video", "autoral", "vazio"]` e
  `timeline_duration_us(conn, project_id) -> int`;
- os ajustes nos consumidores abaixo;
- `tests/test_obra_autoral_consumidores.py`.

| Consumidor | Ajuste |
|---|---|
| `storyboard/queries.py` (duração do intervalo) e `storyboard/service.py` (`_media_duration`) | Usam `timeline_duration_us`. Dividir e unir funcionam na obra autoral |
| `projects/service.py` (`get_workspace` e `_summary`) | `media = []` e `origin_kind`, sem aviso de mídia ausente |
| `analysis/*` (iniciar análise) | Recusa `project_is_authored`, sem tarefa |
| `adaptation/derive.py` | Recusa derivar de obra autoral |
| `exports/storyboard.py` (pacote de revisão) | Sai sem mídia, com o roteiro autoral |
| `narrative/analysis_package.py` | Recusa (não há frames) |
| `library/service.py` (recorte de frame) | Recusa frame de origem planejada |
| `mcp/server.py` (`get_frame` e `propose_storyboard_patch` com visual observado) | Recusam na obra autoral |
| `timeline/*` | Ramo próprio na Fase 2. Na Fase 1, `original_media` mantém o erro claro `no_media` |

**Teste-guarda:** percorrer todas as rotas GET da API e as ferramentas de leitura do MCP num projeto autoral
materializado.
- Nenhuma responde 500.
- Nenhuma tenta abrir um arquivo: um `MediaStore` de teste registra qualquer tentativa de abrir caminho.

### Tarefa 5: REST

**Arquivos:** `api/app.py`, testes.

- **Rotas:**
  - `GET` e `POST /api/projects/{id}/authored-script`;
  - `POST /api/projects/{id}/authored-script/decision`.
- **`ProjectSummary`** ganha `origin_kind`.
- **Códigos:**
  - 409 para revisão antiga;
  - 422 para fonte mudada, validação ou projeto com mídia.

### Tarefa 6: MCP

**Arquivos:** `mcp/server.py`, `tests/test_mcp.py`, `docs/MCP.md`.

| Ferramenta | Tipo | Observação |
|---|---|---|
| `get_authored_script` | leitura | Visão completa, com `current_sources` |
| `propose_authored_script` | proposta | Pede `expected_revision` e `sources_read`. Fica pendente; a decisão é da interface |
| `propose_story_synopsis` | proposta | Previsto no recorte de 04/10, sobre os roteiros de produção atuais |
| `propose_library_item` | proposta | Na obra autoral, `evidence` passa a aceitar `{reference_asset_id, caption}` de imagens que Coletex já enviou à Biblioteca, ou nenhuma evidência (item só com descrição, marcado “proposto”). `block_ids` fica opcional. Projeto com vídeo continua exigindo frame |
| `get_assembly` | leitura (Fase 2) | Linha do tempo, conflitos e saídas, sem renderizar |

**Testes:**
- a lista de ferramentas continua sem nenhuma que aprove;
- propor pelo MCP fica pendente;
- fonte velha é recusada;
- item da Biblioteca sem frame só é aceito em obra autoral.

### Tarefa 7: interface

**Arquivos:** `NewProject.tsx`, `Workbench.tsx`, `pages/script/AuthoredScript.tsx`, `ScriptOverviewPage.tsx`,
`types.ts`, `client.ts`, `tests/obra-autoral.test.tsx`.

- **Projeto vazio:** o resultado oferece “Começar o roteiro autoral” e “Cadastrar a Biblioteca”.
- **Roteiro** (`origin_kind = 'autoral'` ou `'vazio'`):
  - a seção **“Roteiro autoral”** fica antes da abertura;
  - selo de estado;
  - história (frase, sinopse, elenco escolhido da Biblioteca);
  - lista de cenas com formulário recolhível: Onde, O que acontece, Começa, Termina, Atuação por personagem do
    elenco, Objetos, Câmera, duração e falas (tabela com locutor, texto e tempos);
  - total planejado ao vivo;
  - “Propor esta revisão”, que envia `sources_read`;
  - Aprovar e Recusar, com nota;
  - fontes e histórico sob demanda.
  - **Depois de aprovado,** a abertura, a tabela e a leitura em sequência aprovadas aparecem como hoje, porque as
    cenas existem.
- **Estúdio** (`Workbench.tsx`) na obra autoral: sem player. Mostra as cenas planejadas, com a duração, e um link
  para o Roteiro.
- **Biblioteca:** como hoje, com cadastro e envio de imagens.

**Testes Vitest:**
1. Projeto vazio mostra o convite.
2. O formulário valida a duração e a fala fora da cena antes de enviar.
3. Propor envia `sources_read`.
4. “Precisa de revisão” esconde Aprovar.
5. Na obra autoral, o Estúdio mostra as cenas e não tenta tocar vídeo.
6. Projeto com vídeo continua igual: os testes atuais passam sem mudança.

### Tarefa 8: validação da Fase 1 em cópia (interface e MCP)

- [ ] **Preparar a cópia:**
  - cópia nova dos dados reais e impressão (`impressao.py` ampliado para **todas as tabelas, por projeto**);
  - servir na 8797 com o worktree; a migração 0033 é aplicada só na cópia, com backup.
- [ ] **Pela interface** (script Playwright, computador e celular, claro e escuro):
  - Novo projeto → Projeto vazio “Piloto — O bolo da mãe (ensaio)”;
  - cadastrar os 5 personagens e 2 cenários na Biblioteca, com imagens sintéticas de teste;
  - escrever as cenas 1–2 no formulário e propor;
  - recusar uma revisão e aprovar outra.
  - Conferir na tabela: blocos, falas, elenco e 2 roteiros de produção em rascunho.
- [ ] **Pelo MCP** (protocolo real, em processo, apontado para a cópia):
  - `get_authored_script`;
  - `propose_authored_script` com as 10 cenas do exemplo;
  - uma tentativa com fonte velha (recusada);
  - a decisão feita pela interface, registrada como do agente no ensaio técnico.
  - Conferir: 10 cenas, ~62 s, falas e roteiros de produção em rascunho.
- [ ] **Preservação:**
  - impressão de todos os outros projetos idêntica (tabelas por `project_id`);
  - workspace JSON da novela e da referência iguais aos de antes, exceto o campo novo `origin_kind = 'video'`;
  - banco real igual ao início.
- [ ] **Registro:** capturas, relatório e STATUS no ramo.

**Aceite da Fase 1:**
- um projeto vazio recebe um roteiro proposto pela interface **e** pelo MCP, com fontes conferidas duas vezes;
- aprovado, vira cenas, falas, elenco e roteiros de produção em rascunho;
- uma revisão nova atualiza só o que mudou, sem perder histórico;
- nenhum caminho abre arquivo da origem planejada;
- os projetos existentes ficam idênticos;
- suítes completas verdes; ensaio em cópia registrado.

---

# FASE 2 — Montagem com áudio gerado e exportação final (G5, G6)

### Tarefa 9: linha do tempo da obra autoral

**Arquivos:** `timeline/service.py` e `tests/test_obra_autoral_linha_do_tempo.py`.

- **Ramo em `build_timeline`:** `project_origin == 'autoral'` usa `timeline_duration_us` e não chama
  `original_media`. Não há trilha original.
- **Política de áudio padrão:** `preserve`, o áudio do próprio vídeo aprovado.
- **Conflitos novos:**
  - `speech_cut`: a fala gerada passa do fim da cena (`speech_end_us > duração`);
  - `no_audio`: vídeo sem áudio numa cena com fala planejada.
- **Conflitos atuais mantidos:** lacuna, resultado faltando ou desatualizado.
- Os mesmos dados dão o mesmo hash da linha do tempo.

**Testes:**
- duração igual à soma planejada;
- conflitos `speech_cut` e `no_audio`;
- **a linha do tempo da novela, num banco de teste, tem o mesmo hash antes e depois** (projetos com vídeo intactos).

### Tarefa 10: prévia e pacote CapCut da obra autoral

**Arquivos:** `timeline/outputs.py`, `exports/ffmpeg.py`, `domain/assembly.py`.

- A prévia da obra autoral usa a base de silêncio e o áudio de cada vídeo gerado. É o modo “adaptação” que já
  existe, rotulado “áudio dos vídeos gerados”.
- O tamanho vem da proporção do projeto (9:16 → 540×960 na prévia).
- O pacote CapCut é feito a partir da linha do tempo autoral.

**Testes** (com clipes sintéticos do FFmpeg):
- a duração e o fluxo de áudio da prévia conferidos por `ffprobe`;
- com áudio gerado, o volume medido é diferente de silêncio.

### Tarefa 11: exportação final 720p (todo projeto)

**Arquivos:** `timeline/outputs.py`, `timeline/jobs.py`, `exports/ffmpeg.py`, `api/app.py`,
`tests/test_exportacao_final.py`.

- **Saída nova `final_mp4`,** em tarefa de segundo plano.
- **Exige** a linha do tempo completa e marcada como final, pelas regras atuais.
- **Formato:**
  - 720×1280 em 9:16 (outras proporções com lado menor de 720), 30 fps;
  - H.264 High, CRF 18, `+faststart`;
  - AAC 192 kbps, 48 kHz.
- **Registro:** hash, tamanho, hash da linha do tempo, quem pediu; download por rota própria.
- **Modos:**
  - obra autoral: áudio dos vídeos gerados;
  - projeto com vídeo: o modo de áudio escolhido (original ou adaptação).

**Testes:**
- recusa se não estiver marcada como final;
- dimensões, duração (±1 quadro), fluxo de áudio e `faststart` conferidos por `ffprobe`;
- saída antiga, depois de a linha do tempo mudar, aparece como desatualizada.

### Tarefa 12: interface da montagem e MCP de leitura

**Arquivos:** `pages/production/AssemblySection.tsx`, `mcp/server.py` (`get_assembly`) e testes.

- **Montagem da obra autoral:**
  - rótulo “Áudio dos vídeos gerados (obra autoral, sem vídeo original)”;
  - conflitos novos com mensagem e ação (“Ajustar a duração da cena no Roteiro autoral”, “Trocar o vídeo”);
  - botão **“Exportar vídeo final (720p)”**, habilitado só com o final marcado; progresso e download.
- **`get_assembly` (MCP):** leitura da linha do tempo, dos conflitos e das saídas. Não renderiza nem marca final.

### Tarefa 13: validação da Fase 2 em cópia

- [ ] **Clipes sintéticos:** na cópia da Fase 1, gerar pelo FFmpeg 10 clipes 720×1280 de cor (um por cena), com um
  tom de 1 s no lugar de cada fala planejada. Uma cena recebe clipe **sem áudio**, e outra um clipe **mais longo**
  com o tom passando do fim.
- [ ] **Importar** pelo retorno externo existente (Esteira) e aprovar na interface, como agente no ensaio técnico.
  São só arquivos sintéticos: não há geração nem Flow.
- [ ] **Conferir pela interface e pelo MCP** (`get_assembly`): os conflitos `no_audio` e `speech_cut` aparecem.
  Trocar esses dois clipes por versões corretas; a linha do tempo fica completa.
- [ ] **Saídas:** prévia, pacote CapCut, marcar como final e **exportar final 720p**. Conferir por `ffprobe`
  (720×1280, ~62 s, áudio presente) e assistir a amostras: frames em 0, 30 e 60 s e o nível de áudio.
- [ ] **Preservação:** a linha do tempo da novela na cópia tem o mesmo hash de antes; o banco real está igual ao
  início.
- [ ] **Registro:** relatório, capturas e STATUS.

**Aceite da Fase 2:**
- a obra autoral do ensaio sai do estúdio como MP4 final 720p com o áudio dos vídeos gerados;
- fala cortada e vídeo sem áudio aparecem como conflito e impedem o final;
- a exportação final também funciona para projeto com vídeo;
- os projetos existentes ficam idênticos;
- suítes verdes; ensaio registrado.

---

## Aplicação ao principal (depois de cada fase, com autorização própria)

É o mesmo procedimento da ficha dramática, já ensaiado:
1. Fechar o 8742 e a 8799.
2. Backup completo e impressão de **todas** as tabelas por projeto.
3. Merge com o STATUS conciliado à mão.
4. Testes no principal.
5. `start.ps1`, que migra com backup automático.
6. Conferência estrita: projetos existentes idênticos, versão nova, nenhuma obra autoral criada sem pedido.
7. Reabrir os servidores e registrar.

Em caso de falha, restaurar o backup e avisar antes de seguir.

## Riscos e respostas

| Risco | Resposta |
|---|---|
| A reconstrução das tabelas perde algo | Teste de migração com impressão e `foreign_key_check`; ensaio na cópia real antes; backup automático |
| Um consumidor esquecido tenta abrir arquivo | Teste-guarda com `MediaStore` instrumentado sobre todas as rotas e ferramentas |
| Revisão nova do roteiro bagunça as cenas | Ligação pela `scene_key`; mudanças viram revisões, nada é apagado; uma só transação |
| O áudio gerado corta fala no fim da cena | Conflito `speech_cut` visível; o final fica bloqueado; a pessoa ajusta a duração ou troca o vídeo |
| A exportação final difere da prévia | O mesmo filtro do FFmpeg, mudando só tamanho e qualidade; teste por `ffprobe` |
| A história do exemplo vira decisão por acaso | Rotulada como exemplo em todo dado de ensaio; nada no principal sem R-2 |

## Ponto de parada (05/10/2026): a detalhar no plano e nos testes antes da Fase 1

**Situação:**
- A Fase 1 **não está autorizada**.
- O Codex conferiu o SQL da migração 0033 numa cópia em memória: os dados existentes foram preservados.

**Faltam quatro pontos, a detalhar no plano e cobrir com testes antes de executar:**

1. **Primeiros personagens pelo MCP num projeto vazio, sem frames.**
   - A ordem: cadastrar o elenco **antes** de existir roteiro ou cena (a obra autoral nasce sem cenas).
   - O que muda: `propose_library_item` hoje exige frames e cenas.
   - A detalhar:
     - as regras da proposta só com descrição;
     - a proposta com imagens que Coletex enviou;
     - como o item fica pendente até a decisão;
     - os testes no projeto vazio.
2. **Tempos ao mudar a duração ou a ordem das cenas.**
   - Recalcular o tempo da obra das cenas seguintes e das falas, **preservando** o que não mudou: ids, revisões,
     aprovações de cenas e roteiros sem alteração de conteúdo.
   - Definir o que conta como mudança: o tempo mudou, o conteúdo não.
   - Definir o efeito nos roteiros de produção (`planned_duration_us`) e nos pacotes.
   - Testes de reordenar, encurtar e alongar.
3. **Coerência entre dividir e unir cenas, editar falas e revisar o roteiro autoral.**
   - O ponto: editar pelo Estúdio ou pela tabela (dividir, unir, falas) altera cenas que o roteiro autoral também
     descreve.
   - A decidir:
     - uma só fonte da verdade;
     - o que vira revisão nova do roteiro;
     - como a `scene_key` sobrevive a divisão e união;
     - o que fica bloqueado ou é avisado.
   - Testes de cada caminho, nas duas direções.
4. **Cenários e objetos da Biblioteca ligados às cenas e aos pacotes.**
   - Hoje o exemplo de roteiro só liga personagens. A detalhar:
     - cenário (com aparência, como “manhã”) e objetos por cena, gravados como vínculos do elenco
       (`block_library_links`), para que entrem nas versões do roteiro de produção e nos pacotes de imagem e vídeo;
     - fontes FD1/FD2 desses itens;
     - testes do pacote.

**Também no planejamento, adotado por Coletex:** investigar a **leitura audiovisual com o Gemini**:
- melhorar os prompts da leitura;
- estudar usos na importação de vídeos e em projetos criados do zero.

É estudo; não há chamada a API nem implementação neste ponto.

**Pendentes:**
- escolha da história (R-2);
- leitura da referência `eb442242` (R-1);
- autorização da Fase 1, depois de detalhados os quatro pontos.

## Decisões abertas (seguem com Coletex)

- **R-1:** a leitura da referência.
- **R-2:** a história do piloto.
- **Execução:** autorizar a execução deste plano (Fase 1, depois Fase 2), e cada aplicação ao principal.
