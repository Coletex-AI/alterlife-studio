# Caminho autoral nativo — plano de implementação (05/10/2026)

> **Estado em 05/10/2026 (base `6a1ac93`):**
> - **Fase 1** (Tarefas 1–8, com AF1/AF2/AF2-F) foi executada, aceita, integrada à `main` e aplicada ao banco principal
>   (v33). A Esteira autoral, recorte próprio, também foi integrada.
> - **Fase 2:** as Tarefas 9–13 abaixo ficam como registro do planejamento original. Elas foram **substituídas** pela
>   revisão `docs/planejamento/plano-fase2-montagem-autoral-2026-10-05.md`, feita sobre o código atual.
> - A revisão ainda não foi executada nem autorizada.
> - As decisões D-P2, D-P2b e D-P3 continuam valendo.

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
  - worktree `worktrees/autoral-nativo`, ramo `claude/autoral-nativo`, criado a partir da `main` local consolidada
    (política de 05/10, `docs/planejamento/consolidacao-main-e-politica-de-integracao-2026-10-05.md`);
  - antes de abrir o ramo: conferir que não há outra entrega aceita esperando integração;
  - com o aceite de cada fase: integrar localmente à `main`, conferir e encerrar o ramo antes de abrir outro;
  - integrar o código não transfere dados: a aplicação ao banco principal continua com autorização própria;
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
- **Registro do método:** cada tarefa executada atualiza o registro do projeto em
  `docs/metodo-execucao-e-skills/projetos/` (etapas, fontes, ferramentas, falhas, correções, retomada), no modelo do
  `LEIA-ME.md` dessa pasta. Ao encerrar a etapa e logo depois de uma falha relevante.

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
| `backend/src/alterlife/mcp/server.py` | 1–2 | `get_authored_script`, `propose_authored_script`, `propose_story_synopsis`, item da Biblioteca sem frame, `list_library_uploads` e `get_reference_image` (leitura), recusa `authored_owned`, `get_assembly` (leitura) |
| `backend/src/alterlife/authored/ownership.py` | 1 | `authored_owned(conn, project_id)`: guarda única das edições diretas recusadas na obra autoral (ponto 3) |
| `backend/src/alterlife/prompts/service.py`, `prompts/template.py` | 1 | Revisão de conteúdo do bloco (ignora `retimed`); cabeçalho e continuidade sem número nem tempo absoluto na obra autoral (ponto 2) |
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
      "setting": {"entity_id": "<Entrada da escola>", "variant_id": "<manhã>"},
      "props": [{"entity_id": "<Caixa de bolo>", "variant_id": null}],
      "derived_from": [],
      "lines": [
        {"key": "f01", "speaker_entity_id": "<Framboesa>", "speaker_label": null, "text": "Mãe, fica aqui fora.", "start_us": 300000, "end_us": 1800000},
        {"key": null, "speaker_entity_id": "<Framboesa>", "speaker_label": null, "text": "Ninguém pode saber que você é minha mãe.", "start_us": 2000000, "end_us": 4800000}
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
- **Elenco, cenário e objetos:** os itens da Biblioteca existem, estão ativos e pertencem ao projeto; `cast` só
  aceita personagens, `setting` só cenário (0 ou 1 por cena) e `props` só objetos (0 a 6); a aparência pertence ao
  item (detalhe no ponto 4).
- **Chaves:**
  - `key` da cena nunca é reaproveitada, e `derived_from` só cita chaves da revisão anterior (detalhe no ponto 3);
  - cada fala também tem `key` estável (`fNN`, única no projeto), gerada pelo serviço quando vem `null` (detalhe no
    ponto 2).
- **Locutor:** `speaker_entity_id` precisa ser um personagem do `cast` daquela cena; cenário e objeto não falam.
- **Fontes lidas** (`sources_read`): cadastro e aparências de **todos** os itens citados (personagens, cenários e
  objetos), com revisão, estado e decisão, conferidas como na ficha (FD1/FD2).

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
      `planned_source_id`, `scene_key` e `line_key` NULL;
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
    line_key TEXT,                            -- chave estável da fala no roteiro autoral (NULL nos projetos com vídeo)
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
INSERT INTO transcript_segments (id, project_id, source_media_id, planned_source_id, line_key, source_index, start_us,
    end_us, text, speaker_label, source_method, base_state, revision, deleted, created_at, updated_at)
SELECT id, project_id, source_media_id, NULL, NULL, source_index, start_us, end_us, text, speaker_label, source_method,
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
- **Revisão nova aprovada,** comparada pela `scene_key` (regras completas nos pontos 2 e 3 do detalhamento):
  - cena igual em conteúdo e posição: nada é escrito;
  - cena que só mudou de posição: revisão `retimed` do bloco e das falas; o roteiro de produção não muda;
  - cena com conteúdo mudado: revisão nova do bloco e das falas; o roteiro de produção recebe revisão nova nos campos
    que só o modelo escreveu e proposta pendente nos editados por alguém;
  - cena nova: criada;
  - cena removida: `deleted = 1`, preservada no histórico.
  - Nada é apagado de fato, e cada passo vai para o histórico.
- **Uma só transação:** falha em qualquer passo desfaz tudo, e a revisão continua `proposed`.

**Testes:**
1. A aprovação cria N blocos, M falas, vínculos (elenco, cenário, objetos) e N roteiros em rascunho, com os tempos
   certos.
2. Uma revisão nova que muda uma cena gera revisão de conteúdo só daquela cena, e a aprovação do roteiro de produção
   dela fica desatualizada. (Mudança só de posição: testes do ponto 2.)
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
  - Novo projeto → Projeto vazio “Piloto — O bolo da mãe (ensaio, interface)”;
  - cadastrar os 5 personagens e 2 cenários na Biblioteca, com imagens sintéticas de teste;
  - escrever as cenas 1–2 no formulário e propor;
  - recusar uma revisão e aprovar outra.
  - Conferir na tabela: blocos, falas, elenco e 2 roteiros de produção em rascunho.
- [ ] **Pelo MCP, começando do zero** (protocolo real, em processo, apontado para a cópia), num **segundo** projeto
  vazio, “Piloto — O bolo da mãe (ensaio, MCP)”, criado pela interface **sem mídia, sem cenas e sem Biblioteca**
  (AN1):
  - `list_library_uploads` e `get_reference_image` das 2 imagens sintéticas enviadas pela interface;
  - `propose_library_item`: 5 personagens, 2 cenários com aparências (manhã e tarde) e 1 objeto, parte com imagem e
    parte só com descrição;
  - decisões na Biblioteca pela interface;
  - `get_authored_script` e `propose_authored_script` com as 10 cenas do exemplo, já com cenário e objetos;
  - uma tentativa com fonte velha (recusada);
  - a decisão do roteiro feita pela interface, registrada como do agente no ensaio técnico.
  - Conferir: 10 cenas, ~62 s, falas, vínculos de cenário e objeto, e roteiros de produção em rascunho.
- [ ] **Mudanças depois de materializar** (pontos 2 e 3, no projeto do MCP), cada uma como revisão nova:
  - mudar só o texto de uma cena;
  - alongar uma cena;
  - inserir uma cena no meio, remover outra e reordenar;
  - aprovar uma revisão sem mudanças;
  - alterar e remover uma fala;
  - dividir e unir pelo roteiro;
  - tentar dividir direto na tabela (recusado e levado ao roteiro).
  - Em cada uma, conferir: texto, tempos relativos e absolutos, ids, histórico, aprovações e o estado dos roteiros de
    produção e de um pacote exportado em simulação, sem Flow.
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

> Substituída pela revisão de 05/10/2026: `plano-fase2-montagem-autoral-2026-10-05.md`. O texto abaixo fica como
> registro.

### Tarefa 9: linha do tempo da obra autoral

**Arquivos:** `timeline/service.py` e `tests/test_obra_autoral_linha_do_tempo.py`.

- **Ramo em `build_timeline`:** `project_origin == 'autoral'` usa `timeline_duration_us` e não chama
  `original_media`. Não há trilha original.
- **Política de áudio padrão:** `preserve`, o áudio do próprio vídeo aprovado.
- **Conflitos:**
  - `speech_cut` **já existe** em `timeline/service.py`: reaproveitar no ramo autoral (a fala gerada passa do fim da
    cena). Ressalva: `speech_end_us` vem da energia sonora em janelas de 50 ms (`production/flow.py`), não do
    reconhecimento da fala;
  - novo, `no_audio`: vídeo sem áudio numa cena com fala planejada;
  - novo e só aviso, `new_junction`: emenda nova depois de reordenar (ponto 2).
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
3. Integração do ramo à `main` local, com o STATUS conciliado à mão, e encerramento do ramo integrado.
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

## Detalhamento dos quatro pontos (retomada de 05/10/2026)

Responde às lacunas AN1–AN4 do parecer do Codex (`entrega-claude/REVISAO-PLANO-AUTORAL-07dbd7b-2026-10-05.md`)
e à nota da Fase 2 sobre `speech_cut` (Tarefa 9).

**Revisão 2 (parecer `entrega-claude/REVISAO-PLANO-AUTORAL-51f12ac-2026-10-05.md`):**
- **A1:** excesso de referências. Elementos bloqueia e não corta, e cada caminho mantém a regra aprovada (ponto 4).
- **A2:** revisão de conteúdo gravada e comparada com a mesma identificação. D-P2b vale para os seis textos enviados.
  Há aceites de gravação depois do deslocamento (ponto 2, testes 13–18).

**Situação:**
- A Fase 1 **não está autorizada**. Este detalhamento é só documento.
- O Codex conferiu o SQL da migração 0033 numa cópia em memória: os dados existentes foram preservados.
- **Mudança no SQL da 0033: uma coluna nula a mais**, `line_key` em `transcript_segments`, que identifica a fala entre
  revisões (ponto 2).
  - Fica NULL em todas as linhas existentes.
  - O Codex refez a conferência em memória com esse acréscimo (parecer `51f12ac`):
    - as colunas antigas das 70 tabelas foram preservadas, assim como 236 cenas e 430 falas;
    - as colunas novas ficaram NULL;
    - os dois índices foram preservados;
    - `foreign_key_check` não deu erro.
  - Isso valida o SQL sobre esses dados. Não equivale a executar o migrador nem a validar os serviços.
  - O resto não muda:
    - `change_kind` das revisões é texto livre;
    - os vínculos de cenário e objeto já cabem em `block_library_links`;
    - as aprovações usam a tabela que existe.

**Verificado no código antes de detalhar** (HEAD `fd68c69`):
- `propose_library_item` exige de 1 a 6 frames recebidos por `get_frame` na sessão e de 1 a 200 blocos. Cria o item em
  rascunho (`create_entity`, `base_state = draft`) e grava os vínculos (`set_entity_blocks`).
- Mudar o tempo de um bloco escreve uma revisão nova (`_write_block`).
  - Hoje isso deixa desatualizadas a aprovação do bloco (`derive_item_review` compara a revisão exata) e o roteiro de
    produção (`_changes` compara `block_revision`).
  - Pelo roteiro de produção, também ficam desatualizados os itens do pacote e os resultados gerados (`_mark_stale` e
    `_stale` exigem o roteiro na mesma revisão e aprovado).
- O texto gravado no roteiro de produção tem posição e tempo:
  - o cabeçalho é “Bloco 05 — título (12,00–18,00 s)”;
  - a continuidade cita “Vem depois do bloco 04 …” e “aparece também nos blocos 02, 07”.
- `block_library_links` tem chave `(block_id, entity_id)`: uma aparência por item em cada cena, para qualquer tipo
  (personagem, cenário, objeto). O modelo do texto já trata cenário e objeto (`_SAME`).
- As falas não apontam para o bloco: pertencem a ele pelo intervalo de tempo.

### Ponto 1 — primeiros personagens pelo MCP num projeto vazio, sem frames

**Ordem do percurso:**
1. Coletex cria o projeto vazio.
2. Opcional: Coletex envia imagens à Biblioteca, soltas ou já num item.
3. O agente lê a Biblioteca (`list_references`) e as imagens enviadas (ferramentas novas abaixo).
4. O agente propõe os itens.
5. Coletex decide na Biblioteca.
6. Só depois o roteiro autoral cita os itens.

**Regras de `propose_library_item` num projeto sem mídia** (`origin_kind` `vazio` ou `autoral`):
- **`evidence` passa a aceitar de 0 a 6 itens.** Cada um traz `{reference_asset_id, caption}`:
  - a imagem precisa ser `reference_image` do próprio projeto;
  - precisa ter sido recebida por `get_reference_image` na mesma sessão, com a mesma honestidade exigida dos frames;
  - `frame_id` é recusado (`no_media_frames`).
- **Sem evidência:** `notes` passa a ser obrigatório e diz de onde veio a descrição (briefing de Coletex, ideia do
  agente, referência citada). Sem isso: `basis_missing`.
- **`block_ids` fica opcional:**
  - no projeto vazio precisa vir vazio (`no_scenes`);
  - na obra autoral é recusado (`authored_owned`), porque os vínculos vêm do roteiro (pontos 3 e 4);
  - no projeto com vídeo nada muda: frames e blocos continuam obrigatórios.
- **Legenda da imagem:** registra a origem (“Envio de Coletex `<nome>` sha `<10 primeiros>` — proposta de `<agente>`
  via MCP”), no lugar do frame.
- **Mesmo tipo e nome completam o item existente:** acrescentam aparência e imagens, como hoje. A identidade de um
  item que já existe nunca é reescrita pelo MCP.

**Ferramentas novas de leitura:**
- `list_library_uploads(project_id)`: imagens de referência do projeto que não estão em nenhum item (id, nome, tamanho,
  sha, data).
- `get_reference_image(asset_id)`: devolve a imagem ao agente e a registra na sessão, como `get_frame`.

**Pendente até a decisão, sem mecanismo novo:**
- O item nasce em rascunho, e a revisão 1 tem como autor `<agente> (MCP)`.
- A Biblioteca mostra “proposto pelo agente” a partir da autoria e da proveniência que já existem.
- Aprovar e recusar o cadastro, a aparência e a imagem continuam na interface, gravando o tipo de quem decidiu
  (`decision_actor_kinds`).
- Nenhuma ferramenta MCP aprova.

**Relação com o roteiro autoral:**
- O roteiro pode ser **proposto** com itens em rascunho. As fontes gravam o estado, e a tela o mostra.
- **Aprovar** o roteiro também não exige os itens aprovados: a história pode ser decidida antes do visual final.
- A geração continua protegida, porque o roteiro de produção não aprova sem o item aprovado (bloqueio que já existe).

**Ficha dramática:**
- No projeto vazio, a ficha é proposta sem fontes do tipo “roteiro”, porque ainda não há cenas.
- Depois da materialização, as fontes passam a incluir os roteiros das cenas, e a ficha aparece como “precisa de
  revisão”. É o comportamento esperado de FD1/FD2.

**Testes** (`test_obra_autoral_biblioteca.py`, `test_mcp.py`):
1. Projeto vazio, personagem só com descrição e `notes`: item em rascunho, revisão 1 com autoria do agente, nenhuma
   aprovação gravada.
2. Sem evidência e sem `notes`: `basis_missing`, nada gravado.
3. Recusas da imagem: não recebida na sessão (`image_not_received`), de outro projeto (`image_other_project`), e
   `frame_id` em projeto sem mídia (`no_media_frames`).
4. Imagem recebida: referência em rascunho, com a legenda de origem e o mesmo sha.
5. `block_ids` no vazio (`no_scenes`) e na obra autoral (`authored_owned`) são recusados.
6. Mesmo nome completa o item, e a identidade não muda.
7. Projeto com vídeo: os testes atuais de `propose_library_item` passam sem alteração.
8. A lista de ferramentas continua sem nenhuma que aprove.
9. A ficha é proposta no projeto vazio, sem fonte “roteiro”.

**Ensaio (Tarefa 8):**
- Pelo MCP, na cópia: 5 personagens e 2 cenários.
- Dois deles levam imagens sintéticas enviadas pela interface; os demais, só descrição.
- As decisões são tomadas pela interface.

### Ponto 2 — duração e ordem sem perder o que não mudou

**O que é conteúdo e o que é posição:**
- **Conteúdo da cena:** título, Onde, O que acontece, Começa, Termina, Atuação, Objetos (texto), Câmera, duração
  planejada, elenco/cenário/objetos com a aparência, e as falas (texto, locutor e tempos **relativos à cena**).
- **Posição:** a ordem e o tempo da obra (início e fim absolutos). É derivada da ordem e das durações.

**Ao materializar uma revisão aprovada**, cena a cena pela `key`:

| Situação | Bloco e falas | Roteiro de produção |
|---|---|---|
| Igual em conteúdo e posição | Nada é escrito | Nada |
| Só a posição mudou (outra cena antes mudou de duração, ou a ordem mudou) | Revisão `retimed`: início e fim deslocados pelo mesmo delta, duração igual; falas deslocadas pelo mesmo delta | Nada; continua na mesma revisão e com a mesma aprovação |
| Conteúdo mudou (inclusive a duração da própria cena) | Revisão `authored` | Campos que só o modelo escreveu: revisão nova. Campos editados por alguém: proposta pendente (ponto 3) |

**Falas entre revisões** (pela `key` da fala, guardada em `transcript_segments.line_key`):
- O segmento grava o tempo **absoluto**. O tempo relativo é o absoluto menos o início da cena.
- **Mesma `key`:**
  - texto ou locutor mudou, ou o tempo relativo mudou dentro da mesma cena: revisão `authored`;
  - só o absoluto mudou, porque a cena andou: `retimed`;
  - o absoluto ficou igual: nada é escrito, nem quando a fala passa para outra cena numa divisão (a fala às 4 s de
    c03 continua às 4 s da obra).
- **`key` nova (`null` na proposta):** segmento novo.
- **`key` ausente na revisão nova:** `deleted = 1`, preservado no histórico.
- **`key` repetida ou desconhecida:** recusada (`line_key_invalid`).

**A revisão de posição (`retimed`):**
- Só o materializador a escreve. O escritor confere que a duração e todos os campos de conteúdo são iguais e que o
  bloco e as falas dele se deslocam pelo mesmo delta; senão, falha e desfaz a transação.
- **Revisão de conteúdo:** é a última revisão do bloco que não é `retimed`. É calculada por uma função só,
  `content_revision(conn, block_id)`, a partir de `storyboard_block_revisions`. Nos projetos com vídeo não existe
  `retimed`, então ela é sempre igual à revisão real.
- Quem depende do **tempo** continua com a revisão real: linha do tempo, hash, pacote CapCut e exportação final.
  Essas saídas ficam desatualizadas, o que é correto, porque a montagem mudou.
- No histórico, aparece como “Cena c04 passou a começar em 14,0 s (antes 12,0 s): só a posição mudou”.

**Regra única de gravação e comparação (A2 do parecer `51f12ac`):** a dependência de conteúdo é **gravada e
comparada com a mesma identificação**.
- **Gravação:** `PromptDependencies` ganha o campo `block_content_revision`, preenchido por `_dependencies` com
  `content_revision(...)`.
  - Vale para todo caminho que grava revisão: `create_prompt`, `update_prompt`, `refresh_prompt`,
    `write_proposal_revision`, propostas pela leitura e a materialização.
  - `block_revision` (a real) continua gravada só como informação.
- **Comparação:** `_changes`, `_blockers`, `_view`, `_mark_stale`, `_stale` e a conferência final da fila
  (`_revalidate`) comparam `block_content_revision` gravada com `content_revision` atual, **por igualdade**.
  - Nunca se compara a revisão real gravada com a de conteúdo atual, nem o contrário. Um roteiro criado logo depois de
    um deslocamento grava a revisão de conteúdo e nasce em dia, não desatualizado.
- **Revisões antigas**, sem o campo: leem `block_revision` como revisão de conteúdo. É exato nos projetos com vídeo,
  onde as duas coincidem.
- **Concorrência:** continua pela revisão real. `expected_block_revision` em `create_prompt` e `refresh_prompt` segue
  conferindo a revisão atual do bloco, para que ninguém grave sobre uma tela velha.
- **Decisões na mesma revisão do roteiro de produção:** `retimed` não cria nem apaga decisões.
  - Aprovação retirada ou recusada continua valendo depois do deslocamento.
  - Aprovar de novo a mesma revisão funciona como hoje.

**Aprovação de cenas e falas na obra autoral** (decisão proposta, **D-P2**):
- A aprovação do roteiro autoral é a decisão sobre as cenas e as falas daquela revisão.
- Ao materializar, o estúdio grava a aprovação de cada bloco e fala escritos ou deslocados. Usa o decisor e o tipo do
  roteiro, com a nota “pela aprovação do roteiro autoral rev. N” e o vínculo no histórico.
- O que não foi reescrito mantém a aprovação que tinha.
- Assim não há segundo clique por cena, e a aprovação continua imutável e rastreável.
- **Alternativa:** aprovar cada cena de novo na tabela. Duplica decisões sem ganho de controle.

**O texto do roteiro de produção não carrega posição na obra autoral** (decisão proposta, **D-P2b**):
- O cabeçalho vira “Cena “título” (6,00 s)”, sem número e sem tempo absoluto.
- A continuidade gerada pelo modelo cita o item e a aparência sem números de bloco (“manter a mesma identidade em todas
  as cenas com esta aparência”).
- A continuidade não cita os vizinhos: Começa e Termina, escritos no roteiro autoral, carregam a passagem.
- **Ficam no texto:** a duração planejada e os tempos de fala relativos à cena (“(0,3–1,8 s nesta cena)”), que são
  conteúdo essencial.
- O número da cena continua na interface e no nome dos arquivos do pacote, que já é calculado na exportação.
- **Alcança todo texto efetivamente enviado, não só o cabeçalho salvo** (A2):
  - hoje o texto é recomposto em seis pontos, todos a partir de `deps.block_position`, `block_start_us` e
    `block_end_us`: `create_prompt` e `_write_revision` (texto do vídeo), `_view` (texto de imagem), `frame_text`
    (quadros inicial e final), `elements_text` (Elementos, sobre o texto salvo) e `_task` da fila (reconstrução a
    partir do snapshot);
  - na obra autoral, todos passam a usar uma função única, `generation_heading(deps, origin, mode)`, sem número nem
    tempo absoluto; os seis pontos não montam o cabeçalho por conta própria;
  - o hash conferido na exportação e em `_revalidate` é o do texto produzido por essa função.
- **Reordenar cria emendas novas:** a montagem mostra o aviso não bloqueante `new_junction` (“emenda nova entre c04 e
  c07: confira a continuidade”). O material da cena continua utilizável.
- **Projeto com vídeo:** cabeçalho e continuidade continuam como hoje, nos seis pontos.

**Efeito no que já foi gerado:**
- **Cena que só mudou de posição:** o roteiro de produção tem a mesma revisão e a mesma aprovação, e a revisão de
  conteúdo do bloco não mudou (regra única acima). Por isso não ficam desatualizados:
  - o item do pacote e o resultado gerado (`_mark_stale` e `_stale` olham o roteiro);
  - a conferência da fila, porque o texto enviado tem o mesmo hash (D-P2b);
  - a ficha dramática, porque a fonte “roteiro” tem a mesma revisão.
- **Cena que mudou de duração:** `planned_duration_us` muda, então o roteiro de produção recebe revisão nova e o item
  do pacote e o resultado dela ficam desatualizados. É o correto, porque o clipe tem outra duração.
- **Encurtar a cena deixando fala depois do novo fim:** recusado na validação (`line_outside_scene`), sem gravar. A
  fala precisa ser ajustada na mesma revisão.
- **Totais:** o limite de 180 s e a duração da origem planejada são recalculados.
- **Conjuntos:** a revisão do storyboard e da transcrição sobe. Se a montagem ou a exportação exigirem o conjunto
  aprovado, a aprovação dele é gravada pela mesma regra de D-P2.

**Testes** (`test_obra_autoral_tempos.py`, com 10 cenas, um pacote exportado e resultados sintéticos na fixture):
1. **Trocar c02 e c03:**
   - c02 e c03 recebem `retimed`; c01 e c04–c10 não recebem nada;
   - ids iguais; falas deslocadas pelo delta;
   - aprovações de blocos e falas válidas;
   - roteiros de produção na mesma revisão e aprovados;
   - itens do pacote e resultados em dia;
   - o hash da linha do tempo muda.
2. **Alongar c03 de 6 para 8 s:**
   - c03 recebe revisão de conteúdo; o roteiro de produção dela, revisão nova com 8 s e aprovação desatualizada;
   - o item do pacote e o resultado de c03 ficam desatualizados;
   - c04–c10 recebem `retimed` +2 s, com os roteiros intactos;
   - o total e a origem planejada sobem 2 s.
3. **Encurtar c03 com fala depois do novo fim:** recusado. Encurtar e ajustar a fala na mesma revisão: aceito.
4. **Mover c10 para o início:** só `retimed`, nenhuma revisão de conteúdo.
5. **Escritor de `retimed`:** recusa duração diferente, conteúdo diferente ou delta diferente entre o bloco e as falas.
6. **Textos enviados:** na obra autoral, os seis textos (vídeo, imagem, quadro inicial, quadro final, Elementos e
   tarefa da fila) saem sem número nem tempo absoluto, mantendo a duração e os tempos relativos de fala. Antes e
   depois de um `retimed`, os seis têm o mesmo hash. No projeto com vídeo, os seis ficam iguais aos de hoje
   (comparação com o texto atual).
7. **Consumidores do tempo:** linha do tempo, CapCut e exportação final ficam desatualizados após `retimed`, e o aviso
   `new_junction` aparece só depois de reordenar.
8. **Ficha dramática:** não passa a “precisa de revisão” só porque a ordem mudou.
9. **Mudar só o texto de c05** (O que acontece): c05 recebe revisão de conteúdo, e nenhuma outra cena nem fala recebe
   revisão.
10. **Inserir uma cena entre c04 e c05:**
    - a cena nova recebe chave nova, bloco, falas e roteiro de produção em rascunho;
    - c05–c10 recebem `retimed`;
    - remover c07 deixa c07 com `deleted = 1` e dá `retimed` em c08–c10.
11. **Revisão aprovada sem nenhuma mudança:** só o registro do roteiro. Nenhum bloco, fala, vínculo ou roteiro de
    produção é escrito.
12. **Falas:**
    - alterar o texto de `f03`: revisão `authored` só nela;
    - remover `f04`: `deleted = 1`;
    - fala nova com `key: null`: recebe `fNN` novo;
    - `key` repetida ou desconhecida: `line_key_invalid`.

**Aceites de gravação depois do deslocamento (A2).** Em cada caso, conferir:
- o estado do roteiro de produção aprovado;
- o quadro A fixado;
- o item do pacote exportado;
- o resultado gerado;
- a conferência final da fila (`_revalidate`).

13. **Criar o roteiro de produção depois de um `retimed`:**
    - grava `block_content_revision` igual à revisão de conteúdo e nasce sem mudança de dependência;
    - um pacote exportado logo depois não nasce desatualizado.
14. **Atualizar o roteiro depois de um `retimed`:** `refresh_prompt` e `update_prompt` gravam a revisão de conteúdo.
    Com o mesmo `expected_block_revision` antigo, a gravação é recusada por concorrência; com o atual, é aceita.
15. **Dois `retimed` seguidos** (alongar c02 e depois c03): os roteiros, o quadro A, o pacote, o resultado e a fila de
    c05 continuam em dia nos dois passos.
16. **Conteúdo mudado depois de um `retimed`:** o roteiro de c05 fica desatualizado, assim como o item do pacote, o
    resultado e a fila, que bloqueia com o motivo.
17. **Decisões na mesma revisão:**
    - aprovação retirada depois de um `retimed` deixa o roteiro sem aprovação, e o pacote e a fila bloqueiam;
    - aprovar de novo a mesma revisão volta a liberar;
    - uma recusa feita antes do `retimed` continua valendo depois dele.
18. **Revisões antigas sem `block_content_revision`** (snapshot de um projeto com vídeo): a leitura usa
    `block_revision`, e o estado de todos os roteiros da novela, num banco de teste, fica igual antes e depois.

### Ponto 3 — dividir, unir e editar falas: uma só fonte da verdade

**Fonte da verdade** (decisão proposta, **D-P3**):
- **Roteiro autoral aprovado:** é a fonte da camada da história. Define as cenas (ordem, duração e todo o conteúdo do
  ponto 2), as falas e os itens de cada cena.
- **Storyboard, transcrição e vínculos da obra autoral:** são a projeção materializada dele. Não se editam
  diretamente.
- **Roteiro de produção:** continua sendo a fonte do texto de geração (direção).
  - Nasce do roteiro autoral.
  - Os campos que vêm dele (Ação, Falas, Câmera e duração) são atualizados por revisões novas enquanto ninguém os
    editou (`template_owned`).
  - Campo editado por alguém nunca é sobrescrito: a revisão nova do roteiro autoral gera uma proposta pendente
    (`prompt_proposals`, agente “Estúdio — pelo roteiro autoral”), que a pessoa aceita ou descarta.

**Edição direta na obra autoral:** é recusada com `authored_owned` (422), sem gravar nada. A guarda é uma só
(`authored/ownership.py`), usada por:
- dividir, unir e mover limite;
- editar título, inferência ou frames do bloco;
- criar, editar e excluir fala;
- títulos de produção pela leitura;
- `set_entity_blocks` e o “Onde aparece” da Biblioteca;
- no MCP, `propose_storyboard_patch` e `propose_library_item` com `block_ids`.

**Na interface, as mesmas ações levam ao Roteiro autoral** com um rascunho preenchido:
- **“Dividir em 3,0 s”:**
  - c03 fica com 0–3 s, e uma cena nova com 3–6 s e `derived_from: ["c03"]`;
  - as falas são repartidas pelo tempo;
  - fala que atravessa o ponto fica marcada para a pessoa decidir.
- **“Unir com a seguinte”:** c03 recebe os textos juntos e o elenco somado, e c04 sai.
- **Editar fala:** abre a cena no formulário.
- Em todos os casos, o rascunho segue pelo “Propor esta revisão” normal.

**`scene_key`:**
- **Formato:** opaca, `cNN`, gerada pelo serviço como o próximo número **nunca usado** no projeto. Não é reaproveitada,
  nem depois de excluída (`key_reused`).
- **Divisão:** a primeira parte mantém a chave, com o mesmo bloco, roteiro de produção, vínculos e histórico; a segunda
  recebe chave nova com `derived_from`.
- **União:** a cena de cima mantém a chave e a outra sai (`deleted = 1`), com `derived_from` das duas na que fica.
- **`derived_from`:**
  - serve para rastrear: cita só chaves da revisão anterior (`unknown_origin`) e vai para o histórico;
  - não copia direção: a cena nova nasce do roteiro autoral pelo modelo, e se o roteiro de produção da origem tinha
    campos editados, a cena nova mostra o aviso “derivada de c03, que tinha direção editada (Câmera)”, com link.
- **Reordenar:** muda só a ordem na lista (ponto 2).
- **Cena que saiu:** o item do pacote e o resultado dela ficam desatualizados com “o bloco foi removido”, como hoje.

**Revisões em paralelo:** como na sinopse, propor exige `expected_revision` igual à revisão mais nova. Uma proposta
anterior pendente fica no histórico, sem decisão.

**Depois da geração:** uma fala gerada diferente da escrita é assunto da revisão do vídeo, não edição silenciosa do
roteiro. Ajustar a fala ao que saiu é uma revisão nova proposta explicitamente.

**Testes** (`test_obra_autoral_coerencia.py`, `obra-autoral-coerencia.test.tsx`):
1. **Cada rota e ferramenta de edição direta** devolve `authored_owned` num projeto autoral, e a impressão do projeto
   não muda.
2. **Divisão pelo roteiro:**
   - c03 mantém o id do bloco e recebe revisão de conteúdo;
   - a cena nova tem vínculos do roteiro, roteiro de produção em rascunho e `derived_from` no histórico;
   - as falas são repartidas.
3. **União pelo roteiro:** c03 fica e c04 sai com `deleted = 1`. O roteiro de produção de c04 fica no histórico, e o
   item do pacote dele fica desatualizado.
4. **Chave e origem inválidas:** chave reaproveitada e `derived_from` desconhecido são recusados.
5. **Campo editado e campo do modelo:** com a Câmera editada à mão, a revisão nova que muda a câmera gera proposta
   pendente e mantém o campo. Um campo que só o modelo escreveu vira revisão nova.
6. **Interface:**
   - na obra autoral, “Dividir” abre o roteiro com o rascunho, e a fala que atravessa o ponto aparece marcada;
   - no projeto com vídeo, nada muda.
7. **Projeto com vídeo:** os testes atuais de dividir, unir e falas passam sem alteração.

### Ponto 4 — cenários, objetos e aparências ligados às cenas, aos roteiros e aos pacotes

**Formato** (exemplo atualizado acima):
- `cast`: personagens;
- `setting`: 0 ou 1 cenário. Mais de um lugar numa cena de até 20 s indica que a cena deve ser dividida;
- `props`: de 0 a 6 objetos;
- cada um com `variant_id` opcional, que é a aparência: “manhã” no cenário, “moça, aluna” na personagem;
- os textos Onde e Objetos continuam como descrição;
- validação:
  - tipo errado na posição é recusado (`wrong_kind`);
  - aparência de outro item é recusada (`variant_mismatch`);
  - cenário ligado com Onde vazio gera só aviso.
- **Onde × identidade do cenário:**
  - Onde guarda a encenação daquela cena: luz, hora, enquadramento, posição das pessoas;
  - a identidade do cenário vem do item da Biblioteca e da aparência;
  - a materialização nunca copia Onde para a ficha do cenário, nem a ficha para Onde.

**Materialização e vínculos:**
- `block_library_links` recebe a união de personagens, cenário e objetos, com a aparência.
- Na obra autoral, os vínculos pertencem ao roteiro (ponto 3).

**Fontes (FD1/FD2):**
- `sources_read` e a conferência na aprovação cobrem cadastro e aparência de **cada item citado**, de qualquer tipo.
- Se um cenário mudar entre a leitura e a proposta: `authored_sources_changed`.
- **Depois de aprovado:** mudar a ficha de um item na Biblioteca não rematerializa nada.
  - O roteiro autoral mostra “precisa de revisão”.
  - Os roteiros de produção que usam o item mostram a mudança de dependência (comportamento atual).

**Roteiro de produção e pacotes:**
- `CastVersion` já carrega tipo, aparência e imagens. Por isso:
  - o cenário e os objetos entram na Identidade e no Estilo do texto;
  - entram nas versões gravadas e nas imagens do pacote de imagem e de vídeo.
- Imagens por item:
  - cenário ou objeto sem imagem da aparência usa o bloqueio `_stands_in`, já existente (decidir na Esteira);
  - a imagem da aparência (“manhã”) é preparada na Esteira, como a dos personagens.
- **Limite de imagens: mantém a regra já aprovada de cada caminho** (A1 do parecer `51f12ac`; conferido em
  `production/flow.py` e `prompts/flow_refs.py`). Ter cenário e objetos vinculados não muda nenhum dos três caminhos:

| Caminho | Quais imagens vão | Excesso conhecido | Imagem escolhida indisponível |
|---|---|---|---|
| **Imagem e quadro A/B como imagem** | Mecanismo atual (`chosen_pairs`): escolha manual (`flow_reference_ids`) ou automática (essenciais primeiro, depois um de cada item, pela prioridade de tipo) | O que passa do limite do modelo sai em `excluded_references`, com aviso (essencial fora gera aviso próprio) | Fora da escolha, com o motivo (`_usable`) |
| **Vídeo em Elementos** | Quadro A obrigatório (o inicial aprovado e fixado) + **só** as imagens escolhidas explicitamente para o vídeo (`video_reference_ids`). **Nada é anexado automaticamente** por estar vinculado à cena: o cenário e o objeto só vão se a pessoa os escolher | **Bloqueia** o pacote (`reference_choice_required`) e a fila, sem reduzir a seleção: a pessoa escolhe quais conservar na tela da cena | **Bloqueia** a cena (`video_selection` → pendência) e pede revisão da escolha; nada é retirado nem trocado sozinho |
| **Vídeo em Frames** | Só os quadros inicial e final fixados (`pin_frame`) | Não se aplica | Quadro fixado que deixou de ser o aprovado: o item fica desatualizado, como hoje |

- **Na obra autoral:** cenário e objetos com imagem aprovada passam a aparecer **como opções** em “Imagens que vão no
  vídeo” na tela da cena. A escolha continua da pessoa, e o agente só a propõe.

**Testes** (`test_obra_autoral_vinculos.py`):
1. **Roteiro com cenário “manhã” e 2 objetos:**
   - vínculos criados com as aparências;
   - dependências do roteiro de produção com os tipos;
   - texto com o cenário.
2. **Recusas:** `wrong_kind` e `variant_mismatch`.
3. **Fontes:** aparência do cenário mudada entre a leitura e a proposta dá `authored_sources_changed`.
4. **Pacotes simulados de c01, sem envio ao Flow** (A1):
   1. **Imagem e quadro A:**
      - escolha automática com 3 personagens, cenário e 2 objetos: essenciais primeiro, pela ordem atual;
      - o excedente fica em `excluded_references`, com aviso;
      - as versões são gravadas.
   2. **Elementos sem escolha para o vídeo:** vai só o quadro A. O cenário e os objetos vinculados **não** são anexados.
   3. **Elementos com cenário e objeto escolhidos:** vão o quadro A e os dois, nessa ordem, com as versões gravadas.
   4. **Elementos com escolha acima do confirmado do modelo:** `reference_choice_required`.
      - Nada é exportado, e a escolha gravada não muda.
      - A fila também não aceita a cena.
   5. **Elementos com uma imagem escolhida que foi retirada da Biblioteca:** a cena sai do pacote com a pendência
      “revise a escolha”, e nenhuma imagem é trocada.
   6. **Frames:** só os quadros inicial e final fixados, nenhuma imagem do elenco.
5. **Aparência trocada no roteiro:** trocar a aparência do cenário só em c02 afeta só o roteiro de produção de c02.
6. **Mudança na Biblioteca:** editar a identidade do cenário mostra a dependência mudada em todas as cenas que o usam e
   “precisa de revisão” no roteiro autoral, sem rematerializar.
7. **Ensaio (Tarefa 8):** 2 cenários com aparências (manhã e tarde) e 1 objeto (caixa de bolo).

### Onde cada ponto entra nas tarefas

| Ponto | Tarefas |
|---|---|
| 1 | 6 (MCP), 7 (selo “proposto pelo agente” na Biblioteca), 8 (ensaio) |
| 2 | 3 (materializador e `retimed`); 4 (`content_revision` e `block_content_revision` em `prompts/service.py`, comparação em `production/flow.py` e `production/queue.py`; `generation_heading` em `prompts/template.py` e `prompts/flow_refs.py`, usada pelos seis textos); 9 (`new_junction`) |
| 3 | 3 (`derived_from`, propostas pendentes), 4 (guarda `authored_owned`), 6 e 7 (MCP e interface) |
| 4 | 2 (validação e fontes); 3 (vínculos); 7 (cenário e objetos como opções em “Imagens que vão no vídeo”); 8 (ensaio com pacotes simulados nos três caminhos) |

**Decisões propostas para Coletex confirmar** (o Codex recomenda as três depois de A1 e A2; isso é parecer, não
aprovação):
- **D-P2:** aprovar o roteiro autoral decide as cenas e as falas daquela revisão, com rastreabilidade.
  - **Não aprova automaticamente** a Biblioteca, o roteiro de produção, a geração nem os resultados. Esses continuam
    com aprovação própria.
- **D-P2b:** o texto de geração da obra autoral fica sem número e sem tempo absoluto, nos seis textos enviados.
  - A duração e os tempos relativos de fala continuam no texto.
  - A posição continua na interface.
  - Reordenar mantém o material utilizável e pede conferência das emendas novas.
- **D-P3:** a história e a estrutura têm uma fonte única, o roteiro autoral.
  - Dividir, unir e editar abrem uma proposta nessa fonte.
  - Direção de produção editada à mão é preservada e recebe proposta, em vez de ser sobrescrita.

Este plano usa as três como padrão. Se Coletex escolher outra, mudam as tarefas 3, 4 e 7.

### Leitura audiovisual com o Gemini e registro do método

Adotado por Coletex: investigar a leitura audiovisual com o Gemini (melhorar os prompts; usos na importação e na obra
autoral). É estudo, sem chamada à API nem implementação.

O exercício de leitura por frame (Antigravity) e a comparação com o caminho audiovisual estão planejados em
`docs/metodo-execucao-e-skills/exercicios/E1-leitura-por-frame-drika7020.md`. O registro do método de cada projeto
está em `docs/metodo-execucao-e-skills/`.

**Pendentes:**
- escolha da história (R-2);
- leitura da referência `eb442242` (R-1);
- autorização da Fase 1 (os quatro pontos agora estão detalhados).

## Decisões abertas (seguem com Coletex)

- **R-1:** a leitura da referência.
- **R-2:** a história do piloto.
- **D-P2, D-P2b, D-P3:** padrões propostos no detalhamento dos quatro pontos.
- **Execução:** autorizar a execução deste plano (Fase 1, depois Fase 2), e cada aplicação ao principal.
