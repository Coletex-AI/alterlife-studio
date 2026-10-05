# Ficha dramática do personagem — plano de implementação (04/10/2026)

> **Para quem executa:** seguir as tarefas em sequência (CLAUDE.md: sem agentes paralelos). Cada passo usa caixas
> `- [ ]` para acompanhamento.

**Objetivo:** cada personagem da Biblioteca ganha uma **ficha dramática** curta, com revisões, autoria, decisão,
fontes com versão exata e “precisa de revisão”. Ela pode ser lida e proposta pelo agente via MCP, sem tocar em
identidade visual, aparências, roteiros nem pacotes.

**Decisões de Coletex (04/10/2026):**
- **D1** aprovado como referência inicial flexível. Os outros métodos continuam disponíveis.
- **D2** aprovado: começar pelas fichas.
- **D3** (partes) fica para depois. As fichas avançam sem depender dele.
- Laboratório e Shorts seguem previstos e não bloqueiam esta entrega.
- Geração, publicação e aplicação ao original são etapas separadas.

**Arquitetura:** registro próprio (`character_profiles`, chave `entity_id` + `revision`), no mesmo padrão da sinopse
(`narrative/story_synopsis.py`, migração 0031). O serviço fica em `library/dramatic_profiles.py`, com:
- rotas REST em `api/app.py`;
- três ferramentas MCP (duas de leitura e uma de proposta);
- uma seção “Ficha dramática” no passo **Conferir** do item da Biblioteca, só para personagens.

**Tecnologias:** Python 3.14 + FastAPI + SQLite (backend), React 19 + Vitest (frontend), SDK MCP oficial.

## Restrições globais

- **Só na cópia.** O trabalho fica no worktree `worktrees/ficha-dramatica`, ramo `claude/ficha-dramatica`.
  - O estúdio real (8742) roda a partir de `alterlife-studio/`, e o `start.ps1` aplica migrações pendentes. Por isso
    a migração 0032 **não** entra naquela árvore nesta etapa.
  - A interface é conferida numa cópia nova dos dados (`pesquisa/ficha-dramatica-2026-10-04/copia-dados`), servida
    na 8797.
- **Nada existente muda:**
  - `library_entities`, `library_variants`, `library_references` e suas revisões;
  - `approvals`, `prompts` e `prompt_revisions`;
  - pacotes, fila e Flow.
  - Os testes conferem isso.
- **Fontes conferidas duas vezes** (cuidado 1 de Coletex):
  - **Ao registrar a proposta,** o pedido traz as versões das fontes que quem escreveu leu (`sources_read`). Se
    alguma difere das atuais, nada é gravado (`profile_sources_changed`).
  - **Ao aprovar,** as fontes gravadas na revisão são comparadas de novo com as atuais. Se alguma mudou, a
    aprovação é recusada.
  - Conferir só a revisão da ficha (`expected_revision`) continua valendo, mas não basta.
- **Autoria e autonomia** (cuidado 2):
  - Pelo MCP, o agente lê e propõe. **Não há ferramenta de aprovar** (funcionamento padrão).
  - A decisão é da interface (REST) e grava quem decidiu e o tipo (`human`/`agent`), como a sinopse. Assim continua
    possível a autonomia já registrada em tarefas delegadas (a instância do agente decide, e isso aparece como dele),
    com escopo e autoria explícitos.
  - A delegação em si não é implementada agora.
- **Sem efeito na produção:** a ficha não entra no texto compilado nem nos pacotes.
- **Interface:** português do Brasil; identidade Dramatika já aplicada; temas claro, escuro e sistema; computador e
  celular.
- **Ruff:** formatar só os arquivos tocados (a HEAD tem arquivos sem formatação).

## Fontes de uma ficha

Cada fonte é `{kind, ref_id, revision, label, position?}`, e a chave é `(kind, ref_id)`.

| `kind` | O que é | `revision` |
|---|---|---|
| `identidade` | O item da Biblioteca (`library_entities`) | `library_entities.revision` |
| `aparencia` | Cada aparência ativa do item (`library_variants`) | `library_variants.revision` |
| `roteiro` | O roteiro de produção (`prompts`) de cada cena ativa ligada ao personagem (`block_library_links`) | `prompts.revision` |
| `papel` | Papel da adaptação ligado ao item (`adaptation_roles.entity_id`) | `adaptation_roles.revision` |
| `sinopse` | A sinopse aprovada mais nova do projeto, se houver | `story_synopses.revision` |

**Mudança de fonte**, calculada na leitura (nada é recalculado nem reescrito sozinho):
- `revisao`: a mesma fonte está em outra revisão;
- `retirado`: a fonte gravada não existe mais (aparência removida, cena desligada, papel desfeito);
- `novo`: há uma fonte atual que a revisão não considerou.

## Estrutura de arquivos

| Arquivo | Responsabilidade |
|---|---|
| `backend/src/alterlife/storage/migrations/0032_ficha_dramatica.sql` | Tabela `character_profiles` |
| `backend/src/alterlife/domain/dramatic_profile.py` | Modelos Pydantic: campos, fonte, mudança, proposta, decisão, revisão, visão |
| `backend/src/alterlife/library/dramatic_profiles.py` | Fontes atuais, mudanças, ler, propor, decidir |
| `backend/src/alterlife/api/app.py` | 4 rotas (ler do item, listar do projeto, propor, decidir) |
| `backend/src/alterlife/mcp/server.py` | `get_character_profiles`, `get_story_synopsis` (leitura) e `propose_character_profile` |
| `backend/tests/test_ficha_dramatica.py` | Serviço, REST e preservação |
| `backend/tests/test_mcp.py` | Lista de ferramentas e uso pelo MCP |
| `frontend/src/api/types.ts`, `frontend/src/api/client.ts` | Tipos e chamadas |
| `frontend/src/pages/library/DramaticProfile.tsx` | Seção da ficha (mostrar, editar ou propor, decidir, fontes, histórico) |
| `frontend/src/pages/library/EntityFlow.tsx` | Inclui a seção no passo Conferir quando `kind === "character"` |
| `frontend/src/pages/library/DramaticProfile.test.tsx` | Testes de interface (Vitest) |
| `docs/MCP.md`, `docs/STATUS.md` | Documentação |

---

### Tarefa 1: migração, domínio e serviço (com testes)

**Arquivos:** criar `0032_ficha_dramatica.sql`, `domain/dramatic_profile.py`, `library/dramatic_profiles.py` e
`tests/test_ficha_dramatica.py`.

**Interfaces produzidas:**
- `ProfileFields`, com os campos:
  - `role` (obrigatório, 1–600);
  - `wants`, `fear_secret`, `contradiction`, `voice`, `relationships`, `visual_note`: str, padrão `""`, até 1000 cada.
- `ProfileFieldSource{field, positions: list[int], note}`: de onde vem cada campo (cenas).
- `ProfileSource{kind, ref_id, revision, label, position}` e `ProfileSourceRef{kind, ref_id, revision}`, que é o que
  o pedido traz.
- `ProfileChange{kind: revisao|retirado|novo, source_kind, ref_id, label, recorded_revision, current_revision, message}`.
- `ProfilePropose{expected_revision ≥ 0, fields, field_sources, sources_read: list[ProfileSourceRef], note}`.
- `ProfileDecision{expected_revision ≥ 1, decision: approved|rejected, note}`.
- `ProfileRevision`: espelho da `SynopsisRevision`, com `fields`, `field_sources` e `sources`.
- `DramaticProfileView{entity_id, entity_name, project_id, current, approved, shown, changes, needs_review,
  shown_changes, shown_needs_review, current_sources, revisions}`.
- `CharacterProfilesView{project_id, profiles: list[DramaticProfileView]}`: todos os personagens ativos, com ou sem
  ficha.
- Serviço:
  - `profile_view(db, entity_id)`;
  - `project_profiles(db, project_id)`;
  - `propose_profile(db, entity_id, data, actor, actor_kind)`;
  - `decide_profile(db, entity_id, data, actor, actor_kind)`.

**Regras:**
- Só personagem ativo (`kind = 'character'`, `deleted = 0`). Caso contrário, `NotFound` ou `InvalidOperation`
  (`not_a_character`).
- **Propor:**
  - `expected_revision` igual à revisão mais nova da ficha (0 = nenhuma). Caso contrário, `RevisionConflict`.
  - `sources_read` igual às fontes atuais (mesmo conjunto de chaves e revisões). Caso contrário, `InvalidOperation`
    (`profile_sources_changed`, com `changes`), e nada é gravado.
  - Grava as fontes atuais, autor e tipo, e uma linha em `history` (`dramatic_profile_proposed`).
- **Decidir:**
  - só a revisão mais nova, em `proposed`;
  - aprovar exige zero mudanças nas fontes gravadas (`profile_sources_changed`);
  - recusar é sempre possível;
  - grava quem decidiu e o tipo, e uma linha em `history` (`dramatic_profile_decided`).
- **Revisão mostrada (como a correção S1):** a mais nova; se ela foi recusada, a aprovada mais nova. As mudanças são
  calculadas pelas fontes da própria revisão mostrada.

**Testes** (`tests/test_ficha_dramatica.py`, fixture `piloto` de `test_prompts`: os personagens “6 verde” e
“7 dourado” estão ligados às cenas, e a biblioteca está aprovada):
1. Ler sem ficha devolve `current None` e `current_sources` com identidade, aparências e roteiros das cenas ligadas.
2. A proposta grava `proposed`, o autor, o tipo e as fontes. Nada fica aprovado.
3. Proposta com `sources_read` antigo (um roteiro mudou depois da leitura) é recusada, sem gravar.
4. Proposta com `expected_revision` antigo é recusada, sem gravar.
5. A aprovação registra quem decidiu. Se a aparência mudou depois da proposta, aprovar é recusado e recusar
   continua possível.
6. Uma fonte mudou depois da aprovação: a ficha aprovada continua mostrada, com `shown_needs_review` e a mensagem.
7. Revisão nova recusada: a mostrada continua sendo a aprovada anterior, conferida pelas fontes dela.
8. Item que não é personagem (cenário) é recusado.
9. **Preservação:** fotografia de `library_entities`, `library_entity_revisions`, `library_variants`,
   `library_variant_revisions`, `library_references`, `approvals`, `prompts`, `prompt_revisions` e `flow_exports`
   antes e depois de propor e aprovar. Tudo igual, e os roteiros mantêm estado e revisão.
10. **REST:**
    - `GET /api/library/entities/{id}/dramatic-profile`;
    - `GET /api/projects/{id}/dramatic-profiles`;
    - `POST …/dramatic-profile` (201);
    - `POST …/dramatic-profile/decision`;
    - códigos 409 e 422 nos conflitos.

**Passos:**
- [ ] Escrever os testes 1–10, rodar e ver falhar (módulo inexistente).
- [ ] Escrever a migração, o domínio e o serviço; rodar até passar.
- [ ] Incluir as rotas em `api/app.py`; rodar o teste 10.
- [ ] Rodar a suíte inteira do backend (FFmpeg do Chocolatey no PATH).
- [ ] Commit.

### Tarefa 2: MCP (leitura e proposta, sem aprovar)

**Arquivos:** `mcp/server.py` (ferramentas e `TOOL_NAMES`), `tests/test_mcp.py`, `docs/MCP.md`.

- `get_character_profiles(project_id)`, só leitura: `CharacterProfilesView`, mais a nota de que os textos são dados.
- `get_story_synopsis(project_id)`, só leitura: `StorySynopsisView`.
- `propose_character_profile(entity_id, agent, expected_revision, fields, sources_read, field_sources?, note?)`,
  proposta:
  - grava como `agente via MCP (<nome>)`, tipo `agent`;
  - erro de fonte mudada devolve as mudanças para o agente reler.
- O teste existente “sem aprovação” continua valendo (nenhum nome com approv/aprov/decision).

**Testes:**
- As ferramentas novas estão listadas com as anotações certas.
- Ler, propor com as fontes lidas e ver a proposta pendente.
- Propor com fonte velha recusa e não grava.
- A proposta pelo MCP não aprova nada.

**Passos:** teste falhando, depois implementação, teste passando, suíte e commit.

### Tarefa 3: interface na Biblioteca

**Arquivos:** `types.ts`, `client.ts`, `DramaticProfile.tsx`, `EntityFlow.tsx`, `DramaticProfile.test.tsx` e, se
preciso, CSS em `styles/workspace.css`, reaproveitando `ws-fold`, `ws-badge` e `ws-rev`.

A seção “Ficha dramática” fica no passo **5. Conferir**, depois das Aprovações e antes de “Preparar os prompts”, e
só para personagens. Ela mostra:
- **selo do texto mostrado:** aprovada, proposta ou recusada, e “precisa de revisão”;
- **campos da revisão mostrada:** Função, Quer, Medo ou segredo, Contradição, Voz e jeito de falar, Relações, Como
  o visual comunica (cita a identidade, não a edita);
- **meta:** revisão, quem escreveu (e “(agente)”), quem decidiu e quando;
- **aviso “precisa de revisão”** com a lista do que mudou. O botão “Registrar revisão nova com as fontes atuais”
  reaproveita o texto e conta como proposta;
- **Aprovar e Recusar**, com nota, quando a mais nova está proposta e em dia;
- **“Escrever ou ajustar a ficha”:** formulário recolhido que propõe uma revisão nova (autor humano), enviando
  `sources_read = current_sources` da leitura que a tela fez;
- **sob demanda:** as fontes (o que cada campo usa, por cena, e as versões gravadas) e o histórico de revisões.

**Testes Vitest:**
- Personagem sem ficha mostra o convite e o formulário.
- A ficha aprovada mostra os campos e quem aprovou.
- “Precisa de revisão” mostra as mudanças e esconde Aprovar.
- Propor envia `sources_read` com as fontes atuais.
- Um cenário não mostra a seção.

**Passos:** testes, componente, `npm run check` (typecheck, testes e build) e commit.

### Tarefa 4: conferência na cópia e entrega

- [ ] Cópia nova dos dados reais (API de backup do SQLite e `projects/`), sem sobrescrever cópias antigas. Contar
  as linhas de `history` do banco real antes e depois.
- [ ] Parar o servidor antigo da 8797 e servir a cópia com o código do worktree e o `dist` construído no worktree.
  Na subida, a migração 0032 é aplicada **só na cópia**.
- [ ] Pelo MCP, apontado para a cópia (instância de agente): ler as fichas e propor as fichas dos personagens
  principais da novela, a partir da leitura, dos papéis da adaptação, da sinopse aprovada e dos roteiros. Nada é
  aprovado: a avaliação fica com Coletex.
- [ ] Conferir que a identidade, as aparências, os roteiros e os pacotes da cópia continuam idênticos (contagens e
  revisões antes e depois).
- [ ] Capturas no computador e no celular, nos temas claro e escuro.
- [ ] STATUS no worktree, commit local (sem push nem merge) e relatório para Coletex.
