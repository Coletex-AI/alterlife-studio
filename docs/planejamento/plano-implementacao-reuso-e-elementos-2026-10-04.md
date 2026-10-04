# Plano de implementação — Etapa 1: reuso das imagens no Flow e vídeo em Elementos (04/10/2026)

> **Para quem executa:** use `superpowers:executing-plans`, em sequência, uma tarefa por vez, com parada para revisão
> entre as tarefas. O `CLAUDE.md` do projeto proíbe equipes de agentes em paralelo. Os passos usam caixas (`- [ ]`).
>
> **Situação (04/10, tarde):** **implementado**, de `0ad4efe` a `3e93101`, e verificado em simulação. Os números e as
> decisões de execução estão no `STATUS.md`. **Não observado no Flow real.** A Tarefa 13 não foi executada: depende de
> uma inspeção separada.
>
> **Situação anterior:** plano, **não implementado**.
> - Autorizado por Coletex só para **elaboração**. A implementação depende da aprovação dele.
> - Novela em pausa. **Nenhum envio de mídia** autorizado: nenhum teste aqui fala com o Flow.

**Objetivo:**
- a fila deixa de subir cópias de imagens que já estão no projeto do Flow (conferência pelo id do anexo);
- o vídeo das cenas passa a sair em **Elementos**, com o quadro A aprovado como referência principal;
- **Frames** continua opcional;
- o pacote registra o modo e as versões exatas das imagens.

**Arquitetura:**
- Tabela nova `flow_media`, uma linha por mídia do Flow, com original e cópias do mesmo conteúdo e uma preferida
  explícita. É preenchida pelos resultados importados, pelos anexos conferidos e por uma carga inicial dos dados de 03–04/10.
- O pacote de vídeo (`flow_exports`) ganha o **modo** registrado e cada item ganha os **quadros fixados**: resultado,
  tentativa, sha256 e decisão.
- A tarefa que a extensão recebe passa a levar as mídias conhecidas de cada imagem. A extensão busca pelo título,
  inclui, lê o id do anexo e só aceita id do grupo.
- O estúdio confere a lista completa de anexos (id, função e ordem) antes de qualquer envio.

**Tecnologias:**
- **Backend:** Python 3 + FastAPI + SQLite (migrações SQL numeradas), pytest.
- **Extensão:** MV3 em JavaScript puro (`direto.js`, `sidepanel.js`).
- **Interface:** React + TypeScript + Vitest (jsdom para a extensão).

## Restrições globais (valem para todas as tarefas)

- **Sem mídia e sem Flow:** nenhuma geração, nenhum envio ao Flow, nenhum crédito.
  - Testes só com a extensão simulada (`FakeExtension`, de `backend/tests/test_fila_flow.py`) e com o DOM simulado
    (`frontend/tests/extensao-direto.test.ts`).
  - A validação no Flow real é etapa separada e depende de autorização específica de Coletex.
- **Histórico preservado:**
  - nada é apagado;
  - manifestos, textos e referências de pacotes anteriores **não mudam**;
  - tentativas anteriores ficam como estão;
  - mudanças entram por colunas novas, linhas novas e registros no histórico.
- **Texto ao Flow:** é o do pacote, sem paráfrase.
  - Abertura aprovada de Elementos, palavra por palavra:
    > A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição,
    > cenário, luz, roupas e identidade dos personagens. O vídeo não precisa começar idêntico a ela; os personagens se
    > movem com naturalidade, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade.
- **Interface e mensagens:** em português do Brasil.
- **`pacote/`:** somente leitura.
- **Registro do que é cada coisa:** em cada entrega, distinguir **implementado**, **testado em simulação**,
  **observado no Flow** e **aceito artisticamente**.
- **Ruff:** formatar **só** os arquivos tocados (`ruff format <arquivos>`). Fora de `backend/`, usar
  `--stdin-filename`.
- **Banco real:**
  - intocado nos testes;
  - a migração é exercitada numa **cópia de dados** nova (porta 8797, pasta nova em `pesquisa/`), com a contagem do
    histórico antes e depois.
- **Commits:** locais, sem push, terminando com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Regressões a preservar** (aprendizados 15, 16 e 18):
  - miniatura não carregada não é geração;
  - bloco de vídeo pronto não é geração;
  - escolha automática de até 6 imagens. Uma referência escolhida nunca some por causa de limite.

**Comandos:**
- **Backend:** `cd backend && PATH="/c/ProgramData/chocolatey/bin:$PATH" .venv/Scripts/python.exe -m pytest tests/<arquivo> -q`
- **Interface:** `cd frontend && npx vitest run tests/<arquivo>` e `npm run typecheck`
- **Painel da extensão:** `node --test scripts/tests/`

## Decisões de implementação que este plano assume (confirmar na aprovação)

Detalhes que a rev. 2 deixou abertos ou que o código revelou:

| # | Decisão | Por quê |
|---|---|---|
| D1 | **Pacotes de vídeo anteriores não abrem fila nova:** “pacote anterior a 04/10, sem versões fixadas: monte um pacote novo”. As tentativas antigas ficam como estão. | Eles não registram o quadro usado. Resolver o quadro na hora seria a substituição silenciosa que o cuidado 2 proíbe. |
| D2 | **Modo dos 17 pacotes de vídeo existentes:** os 4 com filas ficam `Frames` (origem `fila`). Os 13 sem fila ficam **sem modo**, com a origem `sem_registro` (ambíguo, sinalizado). Pacote com filas em modos diferentes fica sem modo, com a origem `filas_divergentes`. | Cuidado 1. Conferido no banco: 4 pacotes com filas, todas em Frames; 13 sem fila nenhuma. |
| D3 | **A Esteira monta o pacote do quadro inicial antes do de vídeo.** Sem quadro A aprovado, a próxima ação é “Montar o pacote do quadro inicial”. Com o quadro montado e não aprovado, a cena espera a geração e a aprovação na tela da cena. | O pacote de vídeo fixa o quadro A aprovado e não pode ser montado antes dele. |
| D4 | **“Escolher no Flow”:** o item volta à fila marcado para escolha manual. Quando chega naquela imagem, a extensão espera até 5 min que Coletex a inclua à mão na caixa, lê o id e só aceita se for do grupo. | Rev. 2, 3.3. A caixa começa vazia, então a inclusão manual acontece no meio do preparo. |
| D5 | **Candidata errada:** a caixa é esvaziada (“Apagar comando”, já usado) e os anexos já conferidos são **reconstruídos** e conferidos de novo. Retirar um único anexo fica para depois de uma inspeção. | O botão de retirar um anexo ainda não foi inspecionado. O esvaziamento já funciona no Flow real. |
| D6 | **“Procurar de novo” relendo o título no editor** é a Tarefa 13, condicional a uma inspeção só de leitura. Até lá, renomeação se resolve com o **termo digitado**. | O seletor do título no editor ainda não foi confirmado. |
| D7 | **Texto em Elementos:** além da abertura, as linhas “Imagem de apoio de X: a imagem anexada é…” do texto aprovado ficam **só** para imagens que vão de fato no vídeo. As de imagens que não vão são retiradas. É uma transformação fixa, visível no texto do pacote. | Sem isso, o texto falaria de imagens que não estão anexadas. Exemplo real no pacote `b0e0a5` (cena 09: “Imagem de apoio de Sala da casa…”). |
| D8 | **Limite em Elementos:** quadro A + imagens marcadas acima do **confirmado** do modelo bloqueia. Na montagem do pacote, só quando o modelo é informado; na criação da fila, sempre (o modelo é conhecido). Pacotes de imagem continuam como hoje (avisam acima do confirmado e nada é retirado). | Cuidado 3 e aprendizado 18. Hoje nenhum limite retira imagens (`max_references` é `None` em todos). |

## Correções da revisão `1912510` (entrega-claude/REVISAO-PLANO-ETAPA1-1912510-2026-10-04.md) — VALEM SOBRE OS TRECHOS DAS TAREFAS

Coletex aprovou a direção de D1–D8 em 04/10 com estas correções. Onde o código de uma tarefa diverge daqui, **vale
esta seção**.

**C1 — Conferência dos anexos (Tarefa 6, `attachment_problems`).** Correspondência exata, não só contagem e ordem:
- cada referência exigida aparece **exatamente uma vez**: nenhuma repetida, nenhuma ausente, nenhum índice estranho;
- as posições são inteiros **únicos** e formam exatamente `0..n-1`;
- ordenando pela posição, os índices saem na ordem do pacote;
- cada anexo tem o conteúdo da referência, a **função** (`slot`) dela e um **id do grupo**.

Testes, todos impedindo o `ready_to_send`:
- A repetido com B ausente;
- índice duplicado;
- posição duplicada;
- posição inválida (ausente, negativa, fora da faixa ou não inteira);
- ordem invertida;
- troca entre Início e Fim;
- id incompatível;
- o caso correto passa.

**C2 — Registro de mídia (Tarefa 6, `record_flow_media`).**
- `how = "reusada"` ou `"escolha_manual"` **só confirma** um id que **já está no grupo** (`mark_found`). Id
  desconhecido → recusa (`flow_media_unknown_id`), sem registrar. Nome ou conteúdo declarado não comprovam equivalência.
- `how = "enviada"` (subida desta tentativa) só registra mídia nova quando:
  - (a) o grupo está **vazio** neste projeto do Flow (primeira subida); ou
  - (b) há **autorização de cópia** válida para **esta imagem** (índice e sha256) neste item, ainda **não consumida**.
    O backend confere a autorização em `recovery_json.copy_allowed[índice]` (`by`, `at`, `sha256`) e a **consome** ao
    registrar (`consumed_at`, `attempt_id`, `file_id`). A cópia entra com `source = "copia_autorizada"` e `copy_of`.
- Fora disso → recusa (`flow_copy_not_authorized`).
- O caminho “achada pelo nome” **sai**:
  - com grupo vazio, a extensão sobe (primeira subida);
  - a busca pelo nome exato do estúdio continua só como confirmação de uma subida **desta** tentativa que não acusou o
    anexo (“o arquivo pode ter ido para o projeto”), e aí conta como `enviada`;
  - as subidas anteriores estão em `flow_media` pela carga inicial.
- O painel registra cada anexo **à medida que entra** (inclusive os anteriores a uma falha), para que uma retomada não
  suba de novo a mesma imagem.

Testes:
- id desconhecido apresentado como reusado (recusa);
- escolha manual de id desconhecido (recusa);
- subida com grupo não vazio sem autorização (recusa);
- autorização de outra imagem (recusa);
- autorização já consumida (recusa);
- primeira subida válida (aceita, preferida);
- cópia autorizada válida (aceita, consumida, `copy_of`);
- reuso correto (aceito, `last_found_at`).

**C3 — Busca no seletor (Tarefa 10, `anexarConferido`).**
- Nada de elementos de uma interface descartada.
- A cada candidata, a lista é lida **de novo no seletor atual**, e escolhe-se a primeira linha cuja chave (miniatura +
  texto) ainda não foi conferida.
- Depois de candidata errada: fecha o seletor, reconstrói a caixa e repete a busca.
- Limites: 5 candidatas e 5 reconstruções por imagem.
- Reconstrução sem sucesso (id diferente do já confirmado ou anexo que não entra) → pausa “não localizada”, motivo
  `falha_de_leitura`, com as candidatas já conferidas registradas, caixa esvaziada e nada enviado.

Testes:
- primeira candidata errada e segunda certa, com o seletor antigo removido de fato;
- duas candidatas de mesmo título;
- reconstrução recolocando anexos anteriores;
- reconstrução sem sucesso.

**C4 — Escolha das imagens do vídeo (Tarefa 3).**
- `set_video_references` valida contra as referências **utilizáveis** (`_usable(cast, manual=True)`): imagem principal
  retirada ou em “preparar” não entra (`video_reference_unusable`).
- `carry_selection` **não filtra** a escolha do vídeo: ela é mantida como está.
- `video_selection(deps) -> (pares, pendências)` diz, para cada id que deixou de existir ou de ser utilizável, o motivo.
- `PromptView.video_reference_problems` mostra as pendências.
- O pacote de vídeo **deixa de fora a cena** com pendência, com o motivo e “revise a escolha na tela da cena”.
- Nada é retirado ou trocado sozinho. Remover é edição explícita, com revisão e histórico.

Testes:
- imagem escolhida perde elegibilidade por decisão de aparência;
- imagem some das dependências;
- escolha inválida no endpoint;
- atualização de dependências deixa pendência visível;
- escolha válida mantém exatamente as referências.

**Cuidados nas decisões (mesma revisão e Coletex):**
- **D1:** pacotes antigos continuam consultáveis, baixáveis e com resultados e tentativas. Só fila **nova** é
  bloqueada. Nada é recriado nem reenviado.
- **D3:** a Esteira só **monta o pacote** do quadro inicial (não gera mídia) e **reaproveita** quadro já aprovado.
- **D4:** passados os 5 min de escolha manual, pausa recuperável: “não localizada”, motivo
  `escolha_manual_sem_inclusao`, com as mesmas saídas, inclusive cancelar e retomar. O tempo-limite **não** autoriza
  subida nem envio.
- **D5/D6:** reconstrução e termo digitado são o caminho inicial. Retirada de um anexo e releitura do título **não**
  são anunciadas como validadas antes da inspeção (Tarefa 13, separada).
- **D7:**
  - retirar **apenas** as declarações automáticas de apoio de identidade (“Imagem de apoio de X: a imagem anexada é…”)
    de imagens que **não** serão anexadas;
  - todo o resto do texto aprovado fica: identidade, aparência, cenário, objetos, ação, falas, câmera e estilo;
  - a transformação fica registrada no item (`text_changes`: linhas retiradas e acrescentadas, com o motivo) e o texto
    final aparece na tela;
  - mudança narrativa continua sendo revisão do roteiro.
- **D8:** contagem e mensagens usam o modelo **efetivo** (o do pacote, se informado; na fila, o escolhido), qualquer que
  seja.

**Execução:** autorizada por Coletex em 04/10 para a etapa inteira, em sequência, com testes e commits locais.
- Para em bloqueio, contradição material ou mudança de escopo.
- Ao concluir, aguarda a avaliação dele.
- Acompanhamento em três blocos: migração/serviços (1–2), pacote/fila (3–9), extensão/interface/verificação (10–14).

## Mapa de arquivos

| Arquivo | Responsabilidade |
|---|---|
| `backend/src/alterlife/storage/migrations/0030_reuso_midia_flow_e_modo_do_pacote.sql` (novo) | `flow_media` + carga inicial; `flow_exports.video_mode/_origin`; `asset_attempt_options.flow_title`; `asset_run_items.recovery_json` |
| `backend/src/alterlife/domain/flow_media.py` (novo) | `FlowMediaView`, `FlowMediaPreferred` |
| `backend/src/alterlife/production/flow_media.py` (novo) | grupo de mídias, registro, preferida, busca registrada |
| `backend/src/alterlife/domain/prompts.py` | `video_reference_ids`, `VideoReferencesUpdate`, `PromptView.video_references` |
| `backend/src/alterlife/prompts/flow_refs.py` | `video_pairs`, `carry_selection` com a escolha do vídeo |
| `backend/src/alterlife/prompts/service.py` | `set_video_references` |
| `backend/src/alterlife/domain/production.py` | `PinnedFrame`, `FlowExportItem.pinned_frames`, `video_mode` no pacote |
| `backend/src/alterlife/production/flow.py` | pacote de vídeo com modo, quadros fixados, abertura, limite; desatualização quando o quadro aprovado muda |
| `backend/src/alterlife/production/queue_sources.py` | anexos a partir dos quadros fixados e do modo do pacote |
| `backend/src/alterlife/domain/asset_queue.py` | campos novos da tarefa, evento `not_located`, ações de recuperação, título do resultado |
| `backend/src/alterlife/production/asset_queue.py` | modo da fila vindo do pacote, conferência completa dos anexos, registro de mídias, não localizada, recuperação |
| `backend/src/alterlife/pipeline/service.py` | quadro inicial antes do pacote de vídeo (D3) |
| `backend/src/alterlife/api/app.py` | rotas novas (escolha do vídeo, mídias do Flow, registro pela ponte) |
| `extensao/alterlife-flow/direto.js` | anexar conferindo pelo id; escolha manual; reconstrução; título do bloco |
| `extensao/alterlife-flow/sidepanel/sidepanel.js` | campos novos, registro de mídias, `not_located`, título no relatório |
| `extensao/alterlife-flow/manifest.json` | versão `1.5.3-alterlife.22` |
| `frontend/src/api/types.ts`, `frontend/src/api/client.ts` | tipos e chamadas novas |
| `frontend/src/pages/scene/ScenePage.tsx` | imagens do vídeo por cena, com contagem; quadro final “só para Frames”; vídeo em Elementos |
| `frontend/src/pages/library/AssetQueuePanel.tsx` | modo vindo do pacote; não localizada e ações; anexos “reusada/enviada” e preferida |
| Testes | `backend/tests/test_midia_flow.py`, `test_migracao_0030.py`, `test_video_elementos.py` (novos); ajustes em `test_fila_cenas.py`, `test_fila_pacotes.py`, `test_esteira.py`; `frontend/tests/extensao-direto.test.ts`, `fila-video.test.tsx`, `tela-da-cena.test.tsx`; `scripts/tests/flow-reuso-painel.test.cjs` (novo) |

---

### Tarefa 1: Migração 0030 com carga inicial

**Arquivos:**
- Criar: `backend/src/alterlife/storage/migrations/0030_reuso_midia_flow_e_modo_do_pacote.sql`
- Teste: `backend/tests/test_migracao_0030.py` (novo)

**Interfaces:**
- Produz:
  - tabela `flow_media`, com as colunas do SQL abaixo;
  - `flow_exports.video_mode` (`'Frames' | 'Elementos' | NULL`);
  - `flow_exports.video_mode_origin` (`'pacote' | 'fila' | 'filas_divergentes' | 'sem_registro' | NULL`);
  - `asset_attempt_options.flow_title`;
  - `asset_run_items.recovery_json`.

- [ ] **Passo 1: escrever o teste que falha**

```python
"""Migração 0030 sobre um banco na versão 29 com filas e anexos como os de 03–04/10: nada se perde, nada se escolhe ao
acaso. Gerada + cópia do mesmo conteúdo ficam ligadas (copy_of) com a gerada preferida; duas enviadas sem gerada →
a mais antiga preferida; modo do pacote vem das filas (uma só → fila; divergentes → sem modo; nenhuma → sem_registro)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from alterlife.storage.database import Database, available_migrations

FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa"


def _insert(conn: sqlite3.Connection, table: str, **values) -> None:
    """Preenche as colunas NOT NULL sem padrão com valores neutros e grava os valores dados."""
    row = {}
    for _cid, name, kind, notnull, default, pk in conn.execute(f"PRAGMA table_info({table})"):  # noqa: S608
        if notnull and default is None and not pk:
            row[name] = 0 if "INT" in (kind or "").upper() else "x"
    row.update(values)
    cols = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))  # noqa: S608


def _run(conn, run_id, export_id, mode, source="scene_video", created="2026-10-04T01:00:00Z"):
    _insert(conn, "asset_runs", id=run_id, project_id="p1", export_id=export_id, status="done", max_attempts=1,
            expected_settings_json=json.dumps({"mode": "Vídeo", "video_mode": mode}), actor="t",
            created_at=created, updated_at=created, source=source, flow_project=FLOW)  # fmt: skip
    _insert(conn, "asset_run_items", id=f"i-{run_id}", run_id=run_id, item_code="B01", position=1, state="finished")


def _attempt(conn, attempt_id, run_id, created, attached=None):
    _insert(conn, "asset_attempts", id=attempt_id, run_item_id=f"i-{run_id}", number=1, state="done",
            created_at=created, updated_at=created, references_json="[]",
            attached_json=json.dumps(attached) if attached is not None else None)  # fmt: skip


def _banco_v29(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:29]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    _insert(conn, "projects", id="p1")
    for code, kind in (("v-fila", "video"), ("v-div", "video"), ("v-sem", "video"), ("img", "image")):
        _insert(conn, "flow_exports", id=code, project_id="p1", code=code, media_kind=kind, manifest_json="{}",
                package_relative_path="x.zip", package_sha256="0", actor="t", created_at="2026-10-04T00:00:00Z")  # fmt: skip
    _run(conn, "r1", "v-fila", "Frames")
    _run(conn, "r2", "v-div", "Frames")
    _run(conn, "r3", "v-div", "Elementos")
    # Quadro gerado no Flow (id g-1) e depois subido como cópia (c-1) no vídeo; a sala subiu duas vezes (s-1, s-2).
    _run(conn, "rq", "img", None, source="scene_image", created="2026-10-04T00:30:00Z")
    _attempt(conn, "aq", "rq", "2026-10-04T00:30:00Z")
    _insert(conn, "asset_attempt_options", attempt_id="aq", option_key="https://flow-content.google/image/g-1",
            ordinal=1, file_id="g-1", edit_id="e-1", sha256="sha-quadro", mime="image/jpeg", result_id="res-1",
            created_at="2026-10-04T00:31:00Z")  # fmt: skip
    _attempt(conn, "a1", "r1", "2026-10-04T01:00:00Z", [
        {"index": 0, "sha256": "sha-quadro", "name": "alterlife-quadro-inicio-cena-01-x.jpg", "file_id": "c-1",
         "metodo": "soltar no espaço Início"},
        {"index": 1, "sha256": "sha-sala", "name": "alterlife-sala-principal-x.jpg", "file_id": "s-1",
         "metodo": "soltar na caixa"}])  # fmt: skip
    _attempt(conn, "a2", "r2", "2026-10-04T02:00:00Z", [
        {"index": 0, "sha256": "sha-sala", "name": "alterlife-sala-dia-x.jpg", "file_id": "s-2", "metodo": "soltar na caixa"},
        {"index": 1, "sha256": "sha-quadro", "name": "alterlife-quadro-inicio-cena-01-x.jpg", "file_id": "c-1",
         "metodo": "já no projeto (nome exato)"}])  # fmt: skip
    conn.commit()
    conn.close()
    return path


def test_carga_inicial_guarda_original_e_copias_com_preferida_explicita(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    media = {r["file_id"]: r for r in conn.execute("SELECT * FROM flow_media")}
    assert set(media) == {"g-1", "c-1", "s-1", "s-2"}  # c-1 aparece duas vezes nos anexos: uma linha só
    assert media["g-1"]["origin"] == "gerada" and media["g-1"]["edit_id"] == "e-1" and media["g-1"]["result_id"] == "res-1"
    assert media["c-1"]["origin"] == "enviada" and media["c-1"]["copy_of"] == "g-1"
    assert media["c-1"]["flow_title"] == "alterlife-quadro-inicio-cena-01-x.jpg"
    assert media["g-1"]["preferred"] == 1 and media["c-1"]["preferred"] == 0
    assert media["g-1"]["preference_reason"] == "regra: original gerada pelo Flow"
    assert media["s-1"]["preferred"] == 1 and media["s-2"]["preferred"] == 0 and media["s-2"]["copy_of"] == "s-1"
    assert media["s-1"]["preference_reason"] == "regra: primeira enviada (sem original gerada)"
    assert all(r["flow_project"] == FLOW and r["source"] == "carga_inicial" and r["project_id"] == "p1"
               for r in media.values())  # fmt: skip


def test_modo_do_pacote_vem_das_filas_e_ambiguos_ficam_sinalizados(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    got = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT id, video_mode, video_mode_origin FROM flow_exports")}
    assert got["v-fila"] == ("Frames", "fila")
    assert got["v-div"] == (None, "filas_divergentes")
    assert got["v-sem"] == (None, "sem_registro")
    assert got["img"] == (None, None)


def test_manifestos_e_anexos_anteriores_nao_mudam(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    conn = sqlite3.connect(path)
    before = (conn.execute("SELECT id, manifest_json FROM flow_exports ORDER BY id").fetchall(),
              conn.execute("SELECT id, attached_json FROM asset_attempts ORDER BY id").fetchall())  # fmt: skip
    conn.close()
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    after = (conn.execute("SELECT id, manifest_json FROM flow_exports ORDER BY id").fetchall(),
             conn.execute("SELECT id, attached_json FROM asset_attempts ORDER BY id").fetchall())  # fmt: skip
    assert before == after
```

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd backend && PATH="/c/ProgramData/chocolatey/bin:$PATH" .venv/Scripts/python.exe -m pytest tests/test_migracao_0030.py -q`
Esperado: FALHA. `available_migrations()[:29]` é a lista inteira e `flow_media` não existe.

- [ ] **Passo 3: escrever a migração**

```sql
-- Reuso das imagens já no Flow e modo do vídeo no pacote (04/10/2026). Desenho: docs/planejamento/
-- reuso-de-midia-e-video-em-elementos-2026-10-04.md (rev. 2). Nada é apagado; manifestos e anexos anteriores não mudam.

-- 1. Mídias do Flow: UMA LINHA POR MÍDIA (file_id) em cada projeto do Flow. Várias mídias podem ter o mesmo conteúdo
--    (sha256 = versão da imagem no estúdio): a original gerada e as cópias enviadas. Exatamente uma preferida por
--    (projeto do Flow, conteúdo); na busca, todas as do grupo valem.
CREATE TABLE flow_media (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,          -- projeto do estúdio que registrou (histórico)
    flow_project TEXT NOT NULL,
    file_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('gerada', 'enviada')),
    copy_of TEXT,                      -- nas cópias: a mídia que já existia com o mesmo conteúdo
    edit_id TEXT,
    flow_title TEXT,                   -- último título visto no Flow (nas enviadas, o nome do arquivo)
    attempt_id TEXT,                   -- tentativa da fila que gerou ou subiu
    result_id TEXT,                    -- resultado importado (geradas)
    preferred INTEGER NOT NULL DEFAULT 0 CHECK (preferred IN (0, 1)),
    preference_reason TEXT,
    preference_actor TEXT,             -- quem trocou a preferida (vazio = regra)
    last_found_at TEXT,
    last_search_json TEXT,
    source TEXT NOT NULL CHECK (source IN ('resultado', 'anexo', 'carga_inicial', 'copia_autorizada')),
    created_at TEXT NOT NULL,
    UNIQUE (flow_project, file_id)
);
CREATE UNIQUE INDEX flow_media_one_preferred ON flow_media (flow_project, sha256) WHERE preferred = 1;
CREATE INDEX flow_media_by_content ON flow_media (flow_project, sha256);

-- Carga inicial (só lê as tabelas de origem). Geradas: resultados de imagem importados pela fila.
INSERT OR IGNORE INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, edit_id, attempt_id, result_id,
                                  source, created_at)
SELECT lower(hex(randomblob(16))), r.project_id, COALESCE(a.flow_project, r.flow_project), o.file_id, o.sha256,
       'gerada', o.edit_id, o.attempt_id, o.result_id, 'carga_inicial', o.created_at
FROM asset_attempt_options o
JOIN asset_attempts a ON a.id = o.attempt_id
JOIN asset_run_items i ON i.id = a.run_item_id
JOIN asset_runs r ON r.id = i.run_id
WHERE o.file_id IS NOT NULL AND o.sha256 IS NOT NULL AND COALESCE(a.flow_project, r.flow_project) IS NOT NULL
  AND (o.mime LIKE 'image/%' OR (o.mime IS NULL AND o.option_key LIKE '%/image/%'))
ORDER BY o.created_at, o.file_id;

-- Enviadas: anexos conferidos na caixa (o mesmo id reaparece em “já no projeto”: fica a primeira linha).
INSERT OR IGNORE INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, flow_title, attempt_id,
                                  source, created_at)
SELECT lower(hex(randomblob(16))), r.project_id, COALESCE(a.flow_project, r.flow_project),
       json_extract(j.value, '$.file_id'), json_extract(j.value, '$.sha256'), 'enviada',
       json_extract(j.value, '$.name'), a.id, 'carga_inicial', a.created_at
FROM asset_attempts a
JOIN asset_run_items i ON i.id = a.run_item_id
JOIN asset_runs r ON r.id = i.run_id, json_each(a.attached_json) j
WHERE a.attached_json IS NOT NULL AND json_extract(j.value, '$.file_id') IS NOT NULL
  AND json_extract(j.value, '$.sha256') IS NOT NULL AND COALESCE(a.flow_project, r.flow_project) IS NOT NULL
ORDER BY a.created_at, j.key;

-- Cópias: ligadas à gerada do mesmo conteúdo; sem gerada, à enviada mais antiga antes dela.
UPDATE flow_media SET copy_of = COALESCE(
    (SELECT g.file_id FROM flow_media g WHERE g.flow_project = flow_media.flow_project AND g.sha256 = flow_media.sha256
       AND g.origin = 'gerada' ORDER BY g.created_at, g.file_id LIMIT 1),
    (SELECT e.file_id FROM flow_media e WHERE e.flow_project = flow_media.flow_project AND e.sha256 = flow_media.sha256
       AND e.origin = 'enviada' AND (e.created_at < flow_media.created_at
            OR (e.created_at = flow_media.created_at AND e.file_id < flow_media.file_id))
     ORDER BY e.created_at, e.file_id LIMIT 1))
WHERE origin = 'enviada';

-- Preferida pela regra: a original gerada; sem gerada, a primeira enviada (empate: o menor id, determinístico).
UPDATE flow_media SET preferred = 1,
    preference_reason = CASE origin WHEN 'gerada' THEN 'regra: original gerada pelo Flow'
                                    ELSE 'regra: primeira enviada (sem original gerada)' END
WHERE id IN (SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY flow_project, sha256
        ORDER BY CASE origin WHEN 'gerada' THEN 0 ELSE 1 END, created_at, file_id) AS n FROM flow_media) WHERE n = 1);

-- 2. Modo do vídeo NO PACOTE (o texto de Elementos tem abertura própria). Pacotes anteriores: o modo das filas que os
--    usaram; filas em modos diferentes ou nenhuma fila → sem modo, sinalizado (nada é classificado pelo padrão da época).
ALTER TABLE flow_exports ADD COLUMN video_mode TEXT CHECK (video_mode IS NULL OR video_mode IN ('Frames', 'Elementos'));
ALTER TABLE flow_exports ADD COLUMN video_mode_origin TEXT CHECK (video_mode_origin IS NULL OR video_mode_origin IN
    ('pacote', 'fila', 'filas_divergentes', 'sem_registro'));
UPDATE flow_exports SET
    video_mode = (SELECT MIN(json_extract(r.expected_settings_json, '$.video_mode')) FROM asset_runs r
                  WHERE r.export_id = flow_exports.id AND r.source = 'scene_video'),
    video_mode_origin = 'fila'
WHERE media_kind = 'video' AND (SELECT COUNT(DISTINCT COALESCE(json_extract(r.expected_settings_json, '$.video_mode'), '?'))
       FROM asset_runs r WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') = 1
  AND (SELECT MIN(COALESCE(json_extract(r.expected_settings_json, '$.video_mode'), '?')) FROM asset_runs r
       WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') <> '?';
UPDATE flow_exports SET video_mode_origin = 'filas_divergentes'
WHERE media_kind = 'video' AND video_mode_origin IS NULL
  AND (SELECT COUNT(*) FROM asset_runs r WHERE r.export_id = flow_exports.id AND r.source = 'scene_video') > 0;
UPDATE flow_exports SET video_mode_origin = 'sem_registro' WHERE media_kind = 'video' AND video_mode_origin IS NULL;

-- 3. Título do resultado no Flow (rodapé do bloco) e recuperação de item (não localizada, termos, cópia, escolha manual).
ALTER TABLE asset_attempt_options ADD COLUMN flow_title TEXT;
ALTER TABLE asset_run_items ADD COLUMN recovery_json TEXT;
```

- [ ] **Passo 4: rodar e ver passar**

Run: o mesmo comando do Passo 2. Esperado: 3 testes passam.

- [ ] **Passo 5: suíte de migrações sem regressão**

Run: `... -m pytest tests/test_migracao_etapa2.py tests/test_core.py -q`. Esperado: tudo passa.

- [ ] **Passo 6: commit**

```bash
git add backend/src/alterlife/storage/migrations/0030_reuso_midia_flow_e_modo_do_pacote.sql backend/tests/test_migracao_0030.py
git commit -m "Migração 0030: mídias do Flow (original e cópias, preferida explícita) e modo do vídeo no pacote, com carga inicial

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Tarefa 2: Serviço das mídias do Flow

**Arquivos:**
- Criar: `backend/src/alterlife/domain/flow_media.py`, `backend/src/alterlife/production/flow_media.py`
- Modificar: `backend/src/alterlife/api/app.py`, com as rotas `GET /api/projects/{project_id}/flow-media` e
  `POST /api/flow-media/{media_id}/preferida`
- Teste: `backend/tests/test_midia_flow.py` (novo)

**Interfaces:**
- Consome: a tabela `flow_media` (Tarefa 1).
- Produz:
  - `media_group(conn, flow_project: str, sha256: str) -> list[FlowMediaView]`: a preferida primeiro, depois as
    geradas e depois as enviadas, cada grupo por data;
  - `record_media(conn, *, project_id, flow_project, file_id, sha256, origin, source, now, attempt_id=None,
    result_id=None, edit_id=None, flow_title=None) -> FlowMediaView`;
  - `mark_found(conn, flow_project: str, file_id: str, now: str) -> None`;
  - `record_search(conn, flow_project: str, sha256: str, search: dict, now: str) -> None`;
  - `set_preferred(db, media_id: str, actor: str, note: str | None = None) -> FlowMediaView`;
  - `list_media(db, project_id: str, sha256: str | None = None) -> list[FlowMediaView]`.

- [ ] **Passo 1: teste que falha**

```python
"""Mídias do Flow: grupo do mesmo conteúdo com original e cópias; uma preferida; troca registrada com autoria; o mesmo
id com outro conteúdo é recusado; outro projeto do Flow e outra versão (sha256) não reaproveitam nada."""

from __future__ import annotations

import pytest

from alterlife.domain.errors import InvalidOperation
from alterlife.production.flow_media import list_media, media_group, record_media, set_preferred
from test_prompts import piloto  # noqa: F401 - fixture

F1, F2 = "flow-a", "flow-b"
NOW = "2026-10-04T10:00:00Z"


def _rec(conn, project, file_id, sha, origin, flow=F1, at=NOW, **kw):
    return record_media(conn, project_id=project, flow_project=flow, file_id=file_id, sha256=sha, origin=origin,
                        source="anexo" if origin == "enviada" else "resultado", now=at, **kw)  # fmt: skip


def test_grupo_com_original_e_copia_e_uma_preferida(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        copy = _rec(conn, piloto, "c-1", "sha-1", "enviada", flow_title="alterlife-x.jpg")
        assert copy.preferred and copy.preference_reason == "regra: primeira enviada (sem original gerada)"
        gen = _rec(conn, piloto, "g-1", "sha-1", "gerada", at="2026-10-04T10:05:00Z", edit_id="e-1")
        group = media_group(conn, F1, "sha-1")
    # A original chegou depois e ninguém escolheu: pela regra, ela passa a preferida; a cópia fica equivalente.
    assert [m.file_id for m in group] == ["g-1", "c-1"]
    assert group[0].preferred and not group[1].preferred and group[1].copy_of is None
    assert gen.copy_of is None
    with db.transaction() as conn:
        assert [m.file_id for m in media_group(conn, F2, "sha-1")] == []  # outro projeto do Flow
        assert media_group(conn, F1, "sha-2") == []  # outra versão da imagem


def test_troca_de_preferida_registrada_e_respeitada(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    chosen = set_preferred(db, c.id, "Coletex", "a cópia tem nome legível")
    assert chosen.preferred and chosen.preference_actor == "Coletex"
    assert "Coletex" in chosen.preference_reason and "nome legível" in chosen.preference_reason
    with db.transaction() as conn:
        _rec(conn, piloto, "g-2", "sha-1", "gerada")  # nova gerada não toma a preferida escolhida por alguém
        assert media_group(conn, F1, "sha-1")[0].file_id == "c-1"
    assert [m.file_id for m in list_media(db, piloto, "sha-1")][0] == "c-1"


def test_mesmo_id_com_outro_conteudo_e_recusado(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "x-1", "sha-1", "enviada")
        with pytest.raises(InvalidOperation) as err:
            _rec(conn, piloto, "x-1", "sha-2", "enviada")
    assert err.value.code == "flow_media_conflict"


def test_rota_lista_e_troca_preferida(settings, db, piloto):  # noqa: F811
    from fastapi.testclient import TestClient

    from alterlife.api.app import create_app
    from test_fila_flow import BASE

    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    client = TestClient(create_app(settings), base_url=BASE)
    listed = client.get(f"/api/projects/{piloto}/flow-media", params={"sha256": "sha-1"}).json()
    assert [m["file_id"] for m in listed] == ["g-1", "c-1"]
    out = client.post(f"/api/flow-media/{c.id}/preferida", json={"note": "teste"})
    assert out.status_code == 200 and out.json()["preferred"] is True
```

- [ ] **Passo 2: ver falhar.** `... -m pytest tests/test_midia_flow.py -q`. Esperado: `ModuleNotFoundError: alterlife.production.flow_media`.

- [ ] **Passo 3: domínio** (`backend/src/alterlife/domain/flow_media.py`)

```python
"""Mídia do Flow já existente num projeto do Flow (gerada lá ou enviada pela fila), ligada ao conteúdo no estúdio."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FlowMediaView(BaseModel):
    id: str
    project_id: str
    flow_project: str
    file_id: str = Field(description="Id da mídia no Flow (/image/<id>), lido no anexo ou no resultado.")
    sha256: str = Field(description="Versão da imagem no estúdio (conteúdo exato).")
    origin: Literal["gerada", "enviada"]
    copy_of: str | None = None
    edit_id: str | None = None
    flow_title: str | None = None
    attempt_id: str | None = None
    result_id: str | None = None
    preferred: bool
    preference_reason: str | None = None
    preference_actor: str | None = None
    last_found_at: str | None = None
    last_search: dict | None = None
    source: Literal["resultado", "anexo", "carga_inicial", "copia_autorizada"]
    created_at: str


class FlowMediaPreferred(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=300)
```

- [ ] **Passo 4: serviço** (`backend/src/alterlife/production/flow_media.py`)

```python
"""Mídias do Flow por (projeto do Flow, conteúdo): a original gerada e as cópias enviadas, com uma preferida.

Na busca, todas as do grupo valem (mesmo conteúdo); a preferida só define a ordem. Versão nova (sha256 novo) começa sem
mídias; outro projeto do Flow não reaproveita. Nada aqui fala com o Flow.
"""

from __future__ import annotations

import json
import sqlite3
import uuid

from ..domain.errors import InvalidOperation, NotFound
from ..domain.flow_media import FlowMediaView
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history

RULE_GENERATED = "regra: original gerada pelo Flow"
RULE_FIRST_SENT = "regra: primeira enviada (sem original gerada)"
_ORDER = "ORDER BY preferred DESC, CASE origin WHEN 'gerada' THEN 0 ELSE 1 END, created_at, file_id"


def _view(row: sqlite3.Row) -> FlowMediaView:
    data = dict(row)
    data["preferred"] = bool(data["preferred"])
    data["last_search"] = json.loads(data.pop("last_search_json")) if row["last_search_json"] else None
    return FlowMediaView(**data)


def media_group(conn: sqlite3.Connection, flow_project: str, sha256: str) -> list[FlowMediaView]:
    rows = conn.execute(
        f"SELECT * FROM flow_media WHERE flow_project = ? AND sha256 = ? {_ORDER}", (flow_project, sha256)  # noqa: S608
    ).fetchall()
    return [_view(r) for r in rows]


def _make_preferred(conn: sqlite3.Connection, media_id: str, reason: str, actor: str | None) -> None:
    row = conn.execute("SELECT flow_project, sha256 FROM flow_media WHERE id = ?", (media_id,)).fetchone()
    conn.execute("UPDATE flow_media SET preferred = 0 WHERE flow_project = ? AND sha256 = ?", tuple(row))
    conn.execute(
        "UPDATE flow_media SET preferred = 1, preference_reason = ?, preference_actor = ? WHERE id = ?",
        (reason, actor, media_id),
    )


def record_media(conn: sqlite3.Connection, *, project_id: str, flow_project: str, file_id: str, sha256: str,
                 origin: str, source: str, now: str, attempt_id: str | None = None, result_id: str | None = None,
                 edit_id: str | None = None, flow_title: str | None = None) -> FlowMediaView:  # fmt: skip
    """Registra (ou confirma) uma mídia. O mesmo id com outro conteúdo é recusado: id do Flow identifica a mídia."""
    found = conn.execute(
        "SELECT * FROM flow_media WHERE flow_project = ? AND file_id = ?", (flow_project, file_id)
    ).fetchone()
    if found is not None:
        if found["sha256"] != sha256:
            raise InvalidOperation(
                f"O id {file_id} do Flow já está ligado a outra imagem (conteúdo {found['sha256'][:10]}…). Nada foi "
                "registrado; confira o anexo.",
                code="flow_media_conflict", file_id=file_id,
            )  # fmt: skip
        conn.execute(
            "UPDATE flow_media SET last_found_at = ?, flow_title = COALESCE(?, flow_title), "
            "edit_id = COALESCE(edit_id, ?), result_id = COALESCE(result_id, ?) WHERE id = ?",
            (now, flow_title, edit_id, result_id, found["id"]),
        )
        return _view(conn.execute("SELECT * FROM flow_media WHERE id = ?", (found["id"],)).fetchone())
    others = media_group(conn, flow_project, sha256)
    generated = next((m for m in others if m.origin == "gerada"), None)
    copy_of = None if origin == "gerada" else (generated or (others[0] if others else None))
    media_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, copy_of, edit_id, flow_title, "
        "attempt_id, result_id, last_found_at, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (media_id, project_id, flow_project, file_id, sha256, origin, copy_of.file_id if copy_of else None, edit_id,
         flow_title, attempt_id, result_id, now, source, now),
    )  # fmt: skip
    if not others:
        _make_preferred(conn, media_id, RULE_GENERATED if origin == "gerada" else RULE_FIRST_SENT, None)
    elif origin == "gerada" and not generated and not any(m.preference_actor for m in others):
        # A original apareceu depois das cópias e ninguém escolheu: a regra a põe como preferida.
        _make_preferred(conn, media_id, RULE_GENERATED, None)
    return _view(conn.execute("SELECT * FROM flow_media WHERE id = ?", (media_id,)).fetchone())


def mark_found(conn: sqlite3.Connection, flow_project: str, file_id: str, now: str) -> None:
    conn.execute(
        "UPDATE flow_media SET last_found_at = ? WHERE flow_project = ? AND file_id = ?", (now, flow_project, file_id)
    )


def record_search(conn: sqlite3.Connection, flow_project: str, sha256: str, search: dict, now: str) -> None:
    """Guarda a última busca do grupo (motivo, termos, candidatas). Não marca nada como perdido."""
    conn.execute(
        "UPDATE flow_media SET last_search_json = ? WHERE flow_project = ? AND sha256 = ?",
        (dumps({**search, "at": now}), flow_project, sha256),
    )


def set_preferred(db: Database, media_id: str, actor: str, note: str | None = None) -> FlowMediaView:
    now = utc_now()
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM flow_media WHERE id = ?", (media_id,)).fetchone()
        if row is None:
            raise NotFound("Mídia do Flow não encontrada.", media_id=media_id)
        reason = f"escolha de {actor}" + (f": {note.strip()}" if note and note.strip() else "")
        _make_preferred(conn, media_id, reason, actor)
        record_history(
            conn, row["project_id"], "flow_media_preferred",
            f"Mídia preferida no Flow para a imagem {row['sha256'][:10]}…: {row['flow_title'] or row['file_id']} "
            f"({row['origin']}). {reason}.",
            actor, subject_type="flow_media", subject_id=media_id, now=now,
        )  # fmt: skip
        return _view(conn.execute("SELECT * FROM flow_media WHERE id = ?", (media_id,)).fetchone())


def list_media(db: Database, project_id: str, sha256: str | None = None) -> list[FlowMediaView]:
    with db.read() as conn:
        where, args = ("project_id = ?", [project_id]) if sha256 is None else ("project_id = ? AND sha256 = ?",
                                                                                [project_id, sha256])  # fmt: skip
        rows = conn.execute(f"SELECT * FROM flow_media WHERE {where} {_ORDER}", args).fetchall()  # noqa: S608
        return [_view(r) for r in rows]
```

- [ ] **Passo 5: rotas** (em `create_app`, perto das rotas de `flow-results`):

```python
    @app.get(
        "/api/projects/{project_id}/flow-media", tags=["produção"], response_model=list[FlowMediaView],
        operation_id="list_flow_media", responses=ERRORS,
        summary="Mídias já no Flow (original e cópias) por versão da imagem; a preferida primeiro",
    )  # fmt: skip
    def list_flow_media(project_id: str, sha256: str | None = None) -> list[FlowMediaView]:
        return flow_media.list_media(db, project_id, sha256)

    @app.post(
        "/api/flow-media/{media_id}/preferida", tags=["produção"], response_model=FlowMediaView,
        operation_id="set_flow_media_preferred", responses=ERRORS,
        summary="Torna esta mídia a preferida do grupo (mesmo conteúdo); registra quem trocou",
    )  # fmt: skip
    def flow_media_preferred(media_id: str, body: FlowMediaPreferred) -> FlowMediaView:
        return flow_media.set_preferred(db, media_id, actor, body.note)
```

Imports no topo de `app.py`: `from ..domain.flow_media import FlowMediaPreferred, FlowMediaView` e
`from ..production import flow_media`.

- [ ] **Passo 6: ver passar.** `... -m pytest tests/test_midia_flow.py -q` → 4 passam.
- [ ] **Passo 7: commit:** “Serviço das mídias do Flow: grupo por conteúdo, preferida explícita, troca registrada”, mais o rodapé.

---

### Tarefa 3: Imagens do elenco que vão no vídeo, escolhidas por cena

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/domain/prompts.py`: `PromptDependencies.video_reference_ids`,
    `VideoReferencesUpdate`, `PromptView.video_references`;
  - `backend/src/alterlife/prompts/flow_refs.py`: `video_pairs`, `carry_selection`;
  - `backend/src/alterlife/prompts/service.py`: `set_video_references` e `video_references` na visão;
  - `backend/src/alterlife/api/app.py`: `PUT /api/prompts/{prompt_id}/video-references`.
- Teste: `backend/tests/test_video_elementos.py` (novo; recebe também os testes das Tarefas 4 e 5)

**Interfaces:**
- Produz:
  - `PromptDependencies.video_reference_ids: list[str] | None` (None ou vazio = só o quadro A);
  - `video_pairs(deps) -> list[tuple[CastVersion, ReferenceVersion]]`, na ordem da escolha;
  - `set_video_references(db, prompt_id, data: VideoReferencesUpdate, actor) -> PromptView`;
  - `PromptView.video_references: list[FlowReference]`.

- [ ] **Passo 1: teste que falha** (início de `backend/tests/test_video_elementos.py`)

```python
"""Vídeo em Elementos: imagens do elenco escolhidas por cena; pacote com modo e quadros fixados; abertura aprovada;
limite decidido pelo usuário; fila com o modo do pacote. Extensão simulada; nada fala com o Flow."""

from __future__ import annotations

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision
from alterlife.prompts.service import get_prompt, record_prompt_decision
from test_fila_cenas import _cena
from test_fila_flow import BASE
from test_prompts import piloto  # noqa: F401 - fixture


def _ref_ids(prompt) -> list[str]:
    return [ref.reference_id for cast in prompt.dependencies.cast for ref in cast.references]


def test_escolha_das_imagens_do_video_e_revisao_nova_do_roteiro(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    assert prompt.dependencies.video_reference_ids is None and prompt.video_references == []
    ids = _ref_ids(prompt)[:1]
    out = client.put(f"/api/prompts/{prompt.id}/video-references",
                     json={"expected_revision": prompt.revision, "reference_ids": ids})  # fmt: skip
    assert out.status_code == 200, out.text
    view = out.json()
    assert view["revision"] == prompt.revision + 1 and view["review"]["state"] == "draft"
    assert [r["reference_id"] for r in view["video_references"]] == ids
    repeated = client.put(f"/api/prompts/{prompt.id}/video-references",
                          json={"expected_revision": view["revision"], "reference_ids": ids + ids})  # fmt: skip
    assert repeated.json()["detail"]["code"] == "video_reference_repeated"
    unknown = client.put(f"/api/prompts/{prompt.id}/video-references",
                         json={"expected_revision": view["revision"], "reference_ids": ["nao-existe"]})  # fmt: skip
    assert unknown.json()["detail"]["code"] == "video_reference_unknown"
```

- [ ] **Passo 2: ver falhar.** `... -m pytest tests/test_video_elementos.py -q`: `video_reference_ids` não existe.

- [ ] **Passo 3: domínio** (`domain/prompts.py`). Em `PromptDependencies`, depois de `essential_entity_ids`:

```python
    video_reference_ids: list[str] | None = Field(
        default=None,
        max_length=8,
        description=(
            "Vídeo em Elementos: imagens do elenco que vão JUNTO do quadro inicial aprovado, em ordem. Vazio ou "
            "omitido = só o quadro inicial. O total (quadro + estas) acima do confirmado do modelo bloqueia a "
            "preparação até a pessoa escolher quais conservar."
        ),
    )
```

Em `PromptView`, depois de `flow_references_auto`:

```python
    video_references: list[FlowReference] = Field(
        default_factory=list, description="Vídeo em Elementos: imagens do elenco que vão junto do quadro inicial."
    )
```

Depois de `FlowReferencesUpdate`:

```python
class VideoReferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    reference_ids: list[str] = Field(
        default_factory=list, max_length=8, description="Imagens do elenco, em ordem; vazio = só o quadro inicial."
    )
```

- [ ] **Passo 4: `flow_refs.py`**. Acrescentar `video_pairs` e `video_references`, e estender `carry_selection`:

```python
def video_pairs(deps: PromptDependencies) -> list[tuple[CastVersion, ReferenceVersion]]:
    """Vídeo em Elementos: as imagens escolhidas para ir junto do quadro inicial (vazio = só o quadro)."""
    by_id = {ref.reference_id: (cast, ref) for cast in deps.cast for ref in _usable(cast, manual=True)}
    return [by_id[i] for i in (deps.video_reference_ids or []) if i in by_id]


def video_references(deps: PromptDependencies) -> list[FlowReference]:
    essentials = set(essential_ids(deps))
    return [
        FlowReference(
            reference_id=ref.reference_id, reference_revision=ref.reference_revision, asset_id=ref.asset_id,
            sha256=ref.sha256, caption=ref.caption, entity_id=cast.entity_id, entity_name=cast.entity_name,
            entity_kind=cast.entity_kind, variant_name=cast.variant_name,
            role_label=role_label(cast, cast.entity_id in essentials, ref), essential=cast.entity_id in essentials,
            use="apoio_identidade" if ref.scope == "principal" else "aparencia",
        )
        for cast, ref in video_pairs(deps)
    ]  # fmt: skip
```

Em `carry_selection`, antes do `return`:

```python
    if old.video_reference_ids is not None:
        update["video_reference_ids"] = [i for i in old.video_reference_ids if i in present_refs]
```

- [ ] **Passo 5: serviço** (`prompts/service.py`). Seguir `set_flow_references`:

```python
def set_video_references(
    db: Database, prompt_id: str, data: VideoReferencesUpdate, actor: str = "revisor local"
) -> PromptView:
    """Vídeo em Elementos: quais imagens do elenco vão junto do quadro inicial. Cria revisão nova, em rascunho."""
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        ids = data.reference_ids
        if len(set(ids)) != len(ids):
            raise InvalidOperation("A mesma imagem aparece duas vezes na escolha.", code="video_reference_repeated")
        known = {ref.reference_id for cast in deps.cast for ref in cast.references}
        if unknown := [i for i in ids if i not in known]:
            raise InvalidOperation(
                "Só imagens do elenco desta cena (nas versões usadas pelo roteiro) podem ir ao vídeo.",
                code="video_reference_unknown", references=unknown,
            )  # fmt: skip
        new_deps = deps.model_copy(update={"video_reference_ids": ids or None})
        if new_deps == deps:
            return prompt_view_in(conn, prompt_id)
        now = utc_now()
        revision = _write_revision(
            conn, prompt, fields, new_deps, change_kind="video_references", changed=[],
            provenance={"method": "video_references"}, base_state=ReviewState.DRAFT, actor=actor, note=None, now=now,
        )  # fmt: skip
        view = prompt_view_in(conn, prompt_id)
        summary = "; ".join(r.role_label for r in view.video_references) or "só o quadro inicial"
        record_history(
            conn, prompt["project_id"], "prompt_video_references",
            f"Roteiro do bloco {deps.block_position:02d}: imagens que vão no vídeo (Elementos) — {summary}.",
            actor, subject_type=SubjectType.PROMPT.value, subject_id=prompt_id, subject_revision=revision,
            details={"reference_ids": ids}, now=now,
        )  # fmt: skip
        return view
```

Em `_view`, ao montar `PromptView`, passar `video_references=video_references(deps)`. Importar `video_references` de
`flow_refs` e acrescentar `"set_video_references"` ao `__all__`.

- [ ] **Passo 6: rota** (`app.py`, ao lado de `prompt_flow_references`):

```python
    @app.put(
        "/api/prompts/{prompt_id}/video-references", tags=["prompts"], response_model=PromptView,
        operation_id="set_prompt_video_references", responses=ERRORS,
        summary="Vídeo em Elementos: imagens do elenco que vão junto do quadro inicial (vazio = só o quadro); nova revisão",
    )  # fmt: skip
    def prompt_video_references(prompt_id: str, body: VideoReferencesUpdate) -> PromptView:
        return prompts.set_video_references(db, prompt_id, body, actor)
```

- [ ] **Passo 7: ver passar** `test_video_elementos.py` e rodar `tests/test_prompts.py tests/test_propostas.py -q`, sem regressão.
- [ ] **Passo 8: commit:** “Roteiro: imagens do elenco que vão no vídeo em Elementos, escolhidas por cena (revisão nova)”, mais o rodapé.

---

### Tarefa 4: Pacote de vídeo com modo, quadros fixados, abertura e limite

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/domain/production.py`: `PinnedFrame`, `FlowExportItem.pinned_frames`,
    `FlowExportView.video_mode/video_mode_origin`, `FlowExportCreate.video_mode`;
  - `backend/src/alterlife/production/flow.py`: `ELEMENTS_FROM_START`, `pin_frame`, `create_flow_export`,
    `_export_view`, `_mark_stale`.
- Teste: `backend/tests/test_video_elementos.py`

**Interfaces:**
- Consome: `video_pairs` e `video_reference_ids` (Tarefa 3); `approved_frame` (`queue_sources.py`, já existe).
- Produz:
  - `PinnedFrame(role: Literal["inicio","fim"], result_id: str, sha256: str, export_code: str, item_code: str,
    attempt_id: str | None, decided_at: str | None, decided_by: str | None, decision: str)`;
  - `FlowExportItem.pinned_frames: list[PinnedFrame]` (vazio nos pacotes anteriores);
  - `FlowExportView.video_mode` e `video_mode_origin`;
  - `pin_frame(conn, block_id, which) -> PinnedFrame | None`;
  - código de erro `reference_choice_required`.

- [ ] **Passo 1: testes que falham** (acrescentar a `test_video_elementos.py`)

```python
from alterlife.production.flow import ELEMENTS_FROM_START
from test_fila_cenas import _deliver, _export, _queue, _results, _send, _start, IMAGE
from test_biblioteca import png


def _aprovar_quadro(client, ext, project, prompt, which="inicio", color=(200, 120, 120)):
    """Quadro da cena pela fila de imagem (grátis, simulada), aprovado para uso provisório."""
    frame = _export(client, project, media_kind="image", frame=which, block_ids=[prompt.block_id])
    run = _queue(client, ext, project, frame, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, IMAGE, 0)
    _results(ext, task, f"quadro-{which}-{color[0]}", task["text"])
    delivered = _deliver(client, ext, task, f"quadro-{which}-{color[0]}", png(768, 1376, color))
    result = next(r for r in client.get(f"/api/projects/{project}/flow/results").json() if r["id"] == delivered["result_id"])
    ok = client.post(f"/api/flow-results/{result['id']}/decision", json={
        "expected_revision": result["revision"], "decision": "provisional", "note": f"quadro {which} aprovado",
        "replace": True})  # fmt: skip (o segundo quadro aprovado substitui o anterior, como na tela da cena)
    assert ok.status_code == 200, ok.text
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")
    return result


def test_pacote_em_elementos_fixa_o_quadro_aprovado_e_traz_a_abertura(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    early = client.post(f"/api/projects/{piloto}/flow/exports",
                        json={"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    assert early.status_code == 422 and "Sem quadro inicial aprovado" in early.text  # nenhum item: nada exportado
    frame = _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    assert video["video_mode"] == "Elementos" and video["video_mode_origin"] == "pacote"
    item = video["items"][0]
    assert [p["role"] for p in item["pinned_frames"]] == ["inicio"]
    pin = item["pinned_frames"][0]
    assert pin["result_id"] == frame["id"] and pin["sha256"] == frame["sha256"] and pin["attempt_id"]
    title, _, rest = item["text"].partition("\n")
    assert rest.startswith(ELEMENTS_FROM_START)
    assert "Imagem de apoio de" not in item["text"]  # nenhuma imagem do elenco vai: nenhuma linha “a imagem anexada”
    assert item["reference_versions"] == []


def test_aprovacao_posterior_nao_substitui_o_quadro_do_pacote(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt, color=(200, 120, 120))
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    newer = _aprovar_quadro(client, ext, piloto, prompt, color=(90, 200, 90))  # outro quadro aprovado depois
    listed = {x["id"]: x for x in client.get(f"/api/projects/{piloto}/flow/exports").json()}
    item = listed[video["id"]]["items"][0]
    assert item["pinned_frames"][0]["sha256"] != newer["sha256"]  # o pacote guarda o que foi fixado
    assert "quadro inicial aprovado mudou" in item["stale_reason"]


def test_frames_fixa_inicio_e_fim_e_texto_sem_abertura(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt, "inicio")
    refused = client.post(f"/api/projects/{piloto}/flow/exports", json={
        "media_kind": "video", "video_mode": "Frames", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    assert refused.status_code == 422 and "Sem quadro final aprovado" in refused.text
    _aprovar_quadro(client, ext, piloto, prompt, "fim", color=(120, 120, 200))
    video = _export(client, piloto, media_kind="video", video_mode="Frames", model="video-omni",
                    block_ids=[prompt.block_id])  # fmt: skip
    item = video["items"][0]
    assert video["video_mode"] == "Frames" and [p["role"] for p in item["pinned_frames"]] == ["inicio", "fim"]
    assert ELEMENTS_FROM_START not in item["text"]


def _omni_com_limite(monkeypatch, n):
    """Força o confirmado do Omni (capability() lê _BY_KEY; video_model() lê CAPABILITIES): os dois são trocados."""
    from dataclasses import replace

    from alterlife.domain import flow_capabilities as caps

    patched = tuple(replace(c, confirmed_references=n) if c.key == "video-omni" else c for c in caps.CAPABILITIES)
    monkeypatch.setattr(caps, "CAPABILITIES", patched)
    monkeypatch.setattr(caps, "_BY_KEY", {c.key: c for c in patched})


def test_excesso_de_imagens_pede_escolha_e_nada_sai_sozinho(settings, db, store, piloto, monkeypatch):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    ids = [ref.reference_id for cast in prompt.dependencies.cast for ref in cast.references]
    assert ids, "a cena de teste tem ao menos uma imagem do elenco"
    view = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": prompt.revision, "reference_ids": ids[:1]}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    _omni_com_limite(monkeypatch, 1)  # quadro + 1 imagem = 2 > 1 confirmada
    out = client.post(f"/api/projects/{piloto}/flow/exports",
                      json={"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    detail = out.json()["detail"]
    assert out.status_code == 422 and detail["code"] == "reference_choice_required"
    assert "Escolha quais conservar" in detail["message"] and "quadro inicial + 1" in detail["message"]
```

- [ ] **Passo 2: ver falhar** (`video_mode`, `pinned_frames` e `ELEMENTS_FROM_START` não existem).

- [ ] **Passo 3: domínio** (`domain/production.py`). Acima de `FlowExportItem`:

```python
class PinnedFrame(BaseModel):
    """Quadro da cena fixado no pacote, na versão exata (resultado, tentativa da fila, decisão)."""

    role: Literal["inicio", "fim"]
    result_id: str
    sha256: str
    export_code: str = Field(description="Pacote do quadro que gerou este resultado.")
    item_code: str
    attempt_id: str | None = Field(default=None, description="Tentativa da fila que trouxe o resultado (se veio da fila).")
    decided_at: str | None = None
    decided_by: str | None = None
    decision: str = Field(description="approved | provisional (uso provisório), como estava ao montar o pacote.")
```

Em `FlowExportItem`, ao final:

```python
    pinned_frames: list[PinnedFrame] = Field(
        default_factory=list,
        description="Quadros fixados no pacote (vídeo: o inicial e, em Frames, o final; quadro final: o inicial de "
        "partida). Vazio nos pacotes anteriores a 04/10/2026.",
    )
```

Em `FlowExportView`, ao final:

```python
    video_mode: Literal["Frames", "Elementos"] | None = Field(
        default=None, description="Vídeo: modo registrado no pacote (o texto de Elementos tem abertura própria)."
    )
    video_mode_origin: Literal["pacote", "fila", "filas_divergentes", "sem_registro"] | None = Field(
        default=None,
        description="pacote: escolhido ao montar; fila: pacotes anteriores, pelo modo das filas; filas_divergentes e "
        "sem_registro: pacotes anteriores sem modo único — sinalizados.",
    )
```

Em `FlowExportCreate`:

```python
    video_mode: Literal["Frames", "Elementos"] | None = Field(
        default=None, description="Só vídeo: Elementos (padrão) ou Frames (quadro inicial E final aprovados)."
    )
```

e, no validador `_frame_only_image`, acrescentar:

```python
        if self.video_mode is not None and self.media_kind != "video":
            raise ValueError("Frames/Elementos só vale para pacote de vídeo.")
```

- [ ] **Passo 4: `production/flow.py`**. Constante, ao lado de `FRAME_END_FROM_START`:

```python
# Vídeo em Elementos: a 1ª imagem anexada é o quadro inicial aprovado (texto aprovado por Coletex em 04/10/2026).
ELEMENTS_FROM_START = (
    "A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição, "
    "cenário, luz, roupas e identidade dos personagens. O vídeo não precisa começar idêntico a ela; os personagens se "
    "movem com naturalidade, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade."
)
```

Função nova (perto de `_original_name`):

```python
def pin_frame(conn: sqlite3.Connection, block_id: str, which: str) -> PinnedFrame | None:
    """O quadro aprovado mais recente da cena, como versão fixada (com a tentativa da fila que o trouxe)."""
    from .queue_sources import approved_frame  # noqa: PLC0415 - evita ciclo

    row = approved_frame(conn, block_id, which)
    if row is None:
        return None
    option = conn.execute(
        "SELECT attempt_id FROM asset_attempt_options WHERE result_id = ? ORDER BY created_at LIMIT 1", (row["id"],)
    ).fetchone()
    return PinnedFrame(
        role=which, result_id=row["id"], sha256=row["sha256"], export_code=row["export_code"],
        item_code=row["item_code"], attempt_id=option["attempt_id"] if option else None,
        decided_at=row["decided_at"], decided_by=row["decided_by"], decision=row["status"],
    )  # fmt: skip
```

`decision` guarda `generation_results.status` como estava ao montar. O uso provisório também é `approved`, com a etapa
de revisão “provisório” em `review_json`, que continua no resultado e é consultável pelo `result_id`.

Em `create_flow_export`:
1. Depois de `cap = capability(...)`:
   `video_mode = (data.video_mode or "Elementos") if data.media_kind == "video" else None`.
2. Para cada `entry`, logo depois do bloco que define `reason` (antes de `if reason or prompt is None`), com a
   leitura dos quadros:

```python
        pins: list[PinnedFrame] = []
        if reason is None and (video_mode or data.frame == "fim"):
            with db.read() as conn:
                wanted_frames = ("inicio", "fim") if video_mode == "Frames" else ("inicio",)
                for which in wanted_frames:
                    pin = pin_frame(conn, block.id, which)
                    if pin is None:
                        if data.frame == "fim":
                            break  # quadro final sem inicial: segue como hoje (aviso já existe), sem fixar
                        reason = (
                            f"Sem quadro {'inicial' if which == 'inicio' else 'final'} aprovado: gere e aprove na tela "
                            "da cena antes do pacote de vídeo"
                            + (" (Frames precisa de Início e Fim)" if video_mode == "Frames" else "")
                        )
                        pins = []
                        break
                    pins.append(pin)
```

3. Para vídeo em Elementos, trocar a origem das imagens: em vez de `chosen_pairs(...)`, usar
   `video_pairs(prompt.dependencies)`. Em Frames, nenhuma imagem do elenco: `pairs = []`. A linha atual fica assim:

```python
        if video_mode == "Elementos":
            pairs = video_pairs(prompt.dependencies)
        elif video_mode == "Frames":
            pairs = []
        else:
            pairs = chosen_pairs(prompt.dependencies)[0]
```

4. Limite em Elementos (D8), logo depois de montar `pairs`:

```python
        if video_mode == "Elementos" and data.model and 1 + len(pairs) > cap.confirmed_references:
            over.append((block.position, len(pairs), cap))
            continue
```

com `over: list[tuple[int, int, FlowCapability]] = []` declarado antes do laço. Depois do laço, antes de
`if undecided:`:

```python
    if over:
        scenes = "; ".join(
            f"cena {pos:02d}: quadro inicial + {n} = {n + 1} imagens; {c.label} tem {c.confirmed_references} confirmadas"
            for pos, n, c in over
        )
        raise InvalidOperation(
            f"Imagens demais para o vídeo ({scenes}). Escolha quais conservar na tela da cena (“Imagens que vão no "
            "vídeo”). Nada foi retirado nem exportado.",
            code="reference_choice_required", blocks=[pos for pos, _, _ in over],
        )  # fmt: skip
```

5. Texto do item (D7): trocar a expressão `text=...` por uma variável calculada antes de `items.append`:

```python
        text = frame_value if data.frame else (prompt.text if data.media_kind == "video" else prompt.image_text)
        if video_mode == "Elementos":
            # D7: as linhas “Imagem de apoio de X: a imagem anexada é…” do texto aprovado saem; entram as das imagens
            # que vão DE FATO no vídeo (mesma função do texto aprovado), logo depois da abertura aprovada.
            for line in support_lines(prompt.dependencies):
                text = text.replace(line + "\n", "", 1)
            sent = support_lines(
                prompt.dependencies.model_copy(update={"flow_reference_ids": [r.reference_id for _, r in pairs]})
            )
            title, _, rest = text.partition("\n")
            text = "\n".join([title, ELEMENTS_FROM_START, *sent, rest])
```

Sem pacote nenhum (todas as cenas de fora), a mensagem do erro `nothing_approved` passa a dizer o motivo de cada cena.
Assim “Sem quadro inicial aprovado” chega a quem pediu:

```python
    if not items:
        why = "; ".join(f"cena {s.block_position:02d}: {s.reason}" for s in skipped if s.reason != "sem prompt")
        raise InvalidOperation(
            "Nenhum prompt aprovado para exportar. Aprove os prompts na página Prompts antes de gerar no Flow."
            + (f" Fora deste pacote — {why}." if why else ""),
            code="nothing_approved",
            skipped=len(skipped),
        )
```

Depois, `FlowExportItem(..., text=text, pinned_frames=pins, ...)`. Para `data.frame == "fim"`, use também
`pinned_frames=pins`: o quadro inicial de partida fica fixado.

6. Manifesto: acrescentar `**({"video_mode": video_mode} if video_mode else {})`.
7. `INSERT INTO flow_exports`: acrescentar as colunas `video_mode` e `video_mode_origin`, com os valores `video_mode` e
   `"pacote" if video_mode else None`.
8. `_export_view`: `video_mode=row["video_mode"], video_mode_origin=row["video_mode_origin"]`.
9. `_mark_stale`: no começo do laço, antes das checagens de prompt:

```python
        if item.pinned_frames:
            from .queue_sources import approved_frame  # noqa: PLC0415

            for pin in item.pinned_frames:
                now_row = approved_frame(conn, item.block_id, pin.role)
                if now_row is None or now_row["id"] != pin.result_id:
                    item.stale_reason = (
                        f"o quadro {'inicial' if pin.role == 'inicio' else 'final'} aprovado mudou depois do pacote "
                        f"(fixado: {pin.sha256[:10]}…; agora: {now_row['sha256'][:10] + '…' if now_row else 'nenhum'}): "
                        "monte um pacote novo"
                    )
                    break
            if item.stale_reason:
                continue
```

Imports em `flow.py`: `PinnedFrame` de `..domain.production`; `video_pairs` e `support_lines` de
`..prompts.flow_refs`; `FlowCapability` de `..domain.flow_capabilities`.

- [ ] **Passo 5: ver passar** `test_video_elementos.py`.
- [ ] **Passo 6: ajustar `test_fila_cenas.py`** (o padrão mudou e o pacote de vídeo exige quadro aprovado):
  - o pacote de vídeo do teste `test_quadro_aprovado_vira_inicio_do_video_em_frames_com_custo_e_contrato` passa a ser
    montado **depois** dos dois quadros aprovados, com `video_mode="Frames"`;
  - a primeira tentativa de fila sem quadro vira a tentativa de **pacote** sem quadro: `422` com “Sem quadro inicial
    aprovado”;
  - o restante do teste fica igual.
- [ ] **Passo 7: suíte da produção.** `... -m pytest tests/test_flow.py tests/test_fila_cenas.py tests/test_video_elementos.py tests/test_pacote_referencias.py -q` → tudo passa.
- [ ] **Passo 8: commit:** “Pacote de vídeo: modo registrado (Elementos padrão), quadros fixados na versão exata, abertura aprovada, excesso decidido pelo usuário”, mais o rodapé.

---

### Tarefa 5: Fila com o modo do pacote e as versões fixadas

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/production/queue_sources.py`: `_scene_source`, `ref_problem`;
  - `backend/src/alterlife/domain/asset_queue.py`: `FlowSettings._video_rules` não preenche mais o modo;
  - `backend/src/alterlife/production/asset_queue.py`: `create_run`.
- Teste: `backend/tests/test_video_elementos.py`

**Interfaces:**
- Consome: `FlowExportView.video_mode` e `FlowExportItem.pinned_frames` (Tarefa 4).
- Produz:
  - `SourceRef.pinned: bool` (a imagem é um quadro fixado);
  - `Source.video_mode`;
  - erros `video_mode_mismatch`, `video_mode_unknown` e `reference_choice_required` na criação da fila.

- [ ] **Passo 1: testes que falham**

```python
VIDEO_E = {"mode": "Vídeo", "aspect": "9:16", "count": 1, "model": "Omni 1.1 Flash", "resolution": "720p",
           "duration_s": 4}  # fmt: skip


def test_fila_usa_o_modo_e_o_quadro_do_pacote(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    wrong = client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": video["id"], "item_codes": ["B01"],
                        "source": "scene_video", "expected": {**VIDEO_E, "video_mode": "Frames"}})  # fmt: skip
    assert wrong.json()["detail"]["code"] == "video_mode_mismatch"
    run = _queue(client, ext, piloto, video, "scene_video", {**VIDEO_E, "video_mode": "Elementos"}, 7)
    assert run["expected"]["video_mode"] == "Elementos"
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert [r["slot"] for r in task["references"]] == [None]  # Elementos: chip comum, sem espaço Início/Fim
    assert task["references"][0]["sha256"] == frame["sha256"] and task["text"].split("\n")[1].startswith("A primeira")


def test_pacote_anterior_sem_versoes_fixadas_nao_abre_fila(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    with db.transaction() as conn:  # simula um pacote de antes de 04/10: sem modo e sem quadros fixados no manifesto
        row = conn.execute("SELECT manifest_json FROM flow_exports WHERE id = ?", (video["id"],)).fetchone()
        manifest = __import__("json").loads(row["manifest_json"])
        for item in manifest["items"]:
            item.pop("pinned_frames", None)
        conn.execute("UPDATE flow_exports SET manifest_json = ?, video_mode = NULL, video_mode_origin = 'sem_registro' "
                     "WHERE id = ?", (__import__("json").dumps(manifest), video["id"]))  # fmt: skip
    out = client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": video["id"], "item_codes": ["B01"],
                      "source": "scene_video", "expected": {**VIDEO_E, "video_mode": "Frames"}})  # fmt: skip
    assert out.status_code == 422 and "monte um pacote novo" in out.text and "sem versões fixadas" in out.text


def test_excesso_na_criacao_da_fila_pelo_modelo_escolhido(settings, db, store, piloto, monkeypatch):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    ids = [ref.reference_id for cast in prompt.dependencies.cast for ref in cast.references]
    view = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": prompt.revision, "reference_ids": ids[:1]}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    video = _export(client, piloto, media_kind="video", block_ids=[prompt.block_id])  # sem modelo: não bloqueia aqui
    _omni_com_limite(monkeypatch, 1)  # o auxiliar da Tarefa 4, no mesmo arquivo
    out = client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": video["id"],
                      "item_codes": ["B01"], "source": "scene_video", "expected": {**VIDEO_E}})  # fmt: skip
    assert out.json()["detail"]["code"] == "reference_choice_required"
```

`video_model()` lê `CAPABILITIES` na hora da chamada. Confirme com `grep -n "def video_model" -A8
backend/src/alterlife/domain/flow_capabilities.py`. Se `asset_queue.py` tiver importado `CAPABILITIES` por nome, o
monkeypatch precisa valer também ali: `monkeypatch.setattr(asset_queue, "CAPABILITIES", patched)`.

- [ ] **Passo 2: ver falhar.**

- [ ] **Passo 3: `FlowSettings._video_rules`**: trocar `self.video_mode = self.video_mode or "Frames"` por nada. O
  modo fica `None` até a fila resolvê-lo pelo pacote. Filas antigas têm `"Frames"` gravado e continuam lendo `"Frames"`.
  Atualizar a `description` do campo para “Vídeo: vem do pacote (Elementos padrão nos pacotes novos)”.

- [ ] **Passo 4: `queue_sources.py`**
  - `SourceRef` ganha `pinned: bool = False`, incluído em `as_dict`.
  - `Source` ganha `video_mode: str | None = None`.
  - `_scene_source(db, project_id, export_id, kind, video_mode)` passa a ignorar o `video_mode` recebido quando o
    pacote tem modo. O modo efetivo é `export.video_mode or video_mode`.
  - Para `kind == "scene_video"`:

```python
            if not item.pinned_frames and problem is None:
                problem = (
                    "Pacote anterior a 04/10/2026, sem versões fixadas dos quadros: monte um pacote novo (o quadro "
                    "aprovado não é escolhido na hora, para não trocar a imagem em silêncio)."
                )
            mode = export.video_mode or video_mode
            for pin in item.pinned_frames:
                if mode == "Elementos" and pin.role != "inicio":
                    continue
                refs.append(SourceRef(
                    index=len(refs), entity_name=f"{FRAME_SLOTS[pin.role]} da cena {item.block_position:02d}",
                    variant_name=None,
                    role_label=("Quadro inicial aprovado (referência principal)" if mode == "Elementos"
                                else f"{FRAME_SLOTS[pin.role]} (Frames)"),
                    sha256=pin.sha256,
                    upload_name=_upload(f"quadro {pin.role} cena {item.block_position:02d}", pin.sha256, None),
                    result_id=pin.result_id, slot=pin.role if mode == "Frames" else None, pinned=True,
                ))  # fmt: skip
            if mode == "Elementos":
                for r in item.reference_versions:
                    refs.append(SourceRef(
                        index=len(refs), entity_name=r.entity_name, variant_name=r.variant_name,
                        role_label=r.role_label, sha256=r.sha256, asset_id=r.asset_id,
                        upload_name=_upload(f"{r.entity_name} {r.variant_name or 'principal'}", r.sha256, r.file),
                    ))  # fmt: skip
```

  O ramo antigo de Frames, que chamava `approved_frame` na hora, **sai**. No ramo do quadro final (imagem `fim`), se
  `item.pinned_frames` existir, use o pin em vez de `approved_frame` (mesmo `SourceRef`, com `pinned=True`). Sem pin, o
  ramo atual continua valendo para pacotes `fim` anteriores, com o aviso já existente.
  - `return Source(kind, export.id, export.code, items, frame=export.frame, video_mode=export.video_mode or video_mode)`.

  `_upload` usa o sufixo de `file`; com `None`, sai `.jpg`, como já acontece.

- [ ] **Passo 5: `create_run`** (`asset_queue.py`). Antes de `load_source`, com o pacote de vídeo:

```python
    expected = data.expected
    if data.source == "scene_video":
        with db.read() as conn:
            row = conn.execute("SELECT video_mode, video_mode_origin FROM flow_exports WHERE id = ?",
                               (data.export_id,)).fetchone()  # fmt: skip
        package_mode = row["video_mode"] if row else None
        if package_mode and expected.video_mode and expected.video_mode != package_mode:
            raise InvalidOperation(
                f"O pacote é de vídeo em {package_mode}; a fila não troca o modo. Monte um pacote novo em "
                f"{expected.video_mode} se quiser.", code="video_mode_mismatch",
            )  # fmt: skip
        if not package_mode and not expected.video_mode:
            raise InvalidOperation(
                "Pacote sem modo registrado (anterior a 04/10/2026): monte um pacote novo.", code="video_mode_unknown"
            )
        expected = expected.model_copy(update={"video_mode": package_mode or expected.video_mode})
```

Depois, usar `expected` no lugar de `data.expected`: em `load_source(..., expected.video_mode)`, no
`INSERT ... dumps(expected.model_dump())` e no texto do histórico.

Limite por modelo, depois do laço de `_problems`:

```python
    if data.source == "scene_video" and expected.video_mode == "Elementos":
        cap = video_model(expected.model)
        over = [f"{c}: {len(by_code[c].refs)} imagens (quadro inicial + {len(by_code[c].refs) - 1})"
                for c in codes if by_code.get(c) and cap and len(by_code[c].refs) > cap.confirmed_references]  # fmt: skip
        if over:
            raise InvalidOperation(
                f"Imagens demais para {cap.flow_label} ({cap.confirmed_references} confirmadas): " + "; ".join(over)
                + ". Escolha quais conservar na tela da cena. Nada foi retirado.",
                code="reference_choice_required",
            )  # fmt: skip
```

Import: `from ..domain.flow_capabilities import video_model`.

- [ ] **Passo 6: ver passar** e rodar `test_fila_cenas.py test_fila_pacotes.py test_video_elementos.py -q`.
- [ ] **Passo 7: commit:** “Fila de vídeo: modo vem do pacote; só quadros fixados (pacotes anteriores pedem pacote novo); excesso pelo modelo escolhido”, mais o rodapé.

---

### Tarefa 6: Ponte — mídias conhecidas na tarefa, registro de cada anexo e conferência completa antes do envio

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/domain/asset_queue.py`: `KnownMedia`, campos novos de `AssetBridgeReference`,
    `AssetMediaSeen`;
  - `backend/src/alterlife/production/asset_queue.py`: `_task`, `record_flow_media`, `attachment_problems`,
    `record_event` (ready_to_send);
  - `backend/src/alterlife/api/app.py`: `POST /api/ponte/pacotes/tentativas/{attempt_id}/midia-flow`.
- Testes:
  - `backend/tests/test_midia_flow.py`;
  - ajustar `_ready` em `test_fila_pacotes.py` e `_prepare` em `test_fila_cenas.py`. Os dois passam a registrar a
    mídia e a mandar `position`.

**Interfaces:**
- Consome: `media_group`, `record_media` e `mark_found` (Tarefa 2).
- Produz:
  - `AssetBridgeReference.known_media: list[KnownMedia]` (`file_id`, `title`, `origin`, `preferred`);
  - `search_terms: list[str]`;
  - `copy_allowed: bool`;
  - `manual_pick: bool`;
  - `AssetMediaSeen(index: int, sha256: str, file_id: str, title: str | None, how: Literal["enviada", "reusada",
    "achada_pelo_nome", "escolha_manual"])`;
  - `attachment_problems(refs, attached, accepted: dict[int, set[str]]) -> list[str]` (função pura);
  - cada item de `attached` em `ready_to_send` passa a exigir `index`, `sha256`, `file_id`, `position` e `slot`.

- [ ] **Passo 1: testes que falham** (em `test_midia_flow.py`)

```python
from alterlife.production.asset_queue import attachment_problems


def test_conferencia_completa_dos_anexos_e_pura():
    refs = [{"index": 0, "sha256": "a", "slot": None}, {"index": 1, "sha256": "b", "slot": None}]
    ok = [{"index": 0, "sha256": "a", "file_id": "g-1", "position": 0, "slot": None},
          {"index": 1, "sha256": "b", "file_id": "x-1", "position": 1, "slot": None}]  # fmt: skip
    accepted = {0: {"g-1", "c-1"}, 1: {"x-1"}}
    assert attachment_problems(refs, ok, accepted) == []
    swapped = [{**ok[0], "position": 1}, {**ok[1], "position": 0}]
    assert any("ordem" in p for p in attachment_problems(refs, swapped, accepted))
    stranger = [{**ok[0], "file_id": "outra"}, ok[1]]
    assert any("id outra" in p for p in attachment_problems(refs, stranger, accepted))
    slot = [{**ok[0], "slot": "inicio"}, ok[1]]
    assert any("função" in p for p in attachment_problems(refs, slot, accepted))
    assert any("quantidade" in p for p in attachment_problems(refs, ok[:1], accepted))


def test_tarefa_leva_as_midias_conhecidas_e_anexo_registra_o_id(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import GOOD, _create, _event, _probe, _setup, _start
    from test_fila_flow import FLOW_PROJECT

    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    ref = task["references"][0]
    assert ref["known_media"] == [] and ref["copy_allowed"] is False and ref["manual_pick"] is False
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)["ok"]
    seen = ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow",
                    {"index": 0, "sha256": ref["sha256"], "file_id": "up-1", "title": ref["upload_name"], "how": "enviada"})  # fmt: skip
    assert seen.status_code == 200 and seen.json()["origin"] == "enviada" and seen.json()["preferred"] is True
    attached = [{"index": 0, "sha256": ref["sha256"], "name": ref["upload_name"], "file_id": "up-1", "position": 0,
                 "slot": None, "metodo": "soltar na caixa", "como": "enviada"}]  # fmt: skip
    assert _event(ext, task, "ready_to_send", attached=attached)["ok"]
    # Próxima tentativa do mesmo conteúdo no mesmo projeto do Flow: a tarefa já traz a mídia conhecida.
    with db.read() as conn:
        from alterlife.production.flow_media import media_group

        assert [m.file_id for m in media_group(conn, FLOW_PROJECT, ref["sha256"])] == ["up-1"]


def test_id_fora_do_grupo_nao_envia(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import GOOD, _create, _event, _probe, _setup, _start

    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    _start(client, run)
    task = ext.post("pacotes/proxima").json()["task"]
    ref = task["references"][0]
    _event(ext, task, "checking")
    _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)
    attached = [{"index": 0, "sha256": ref["sha256"], "file_id": "nunca-registrado", "position": 0, "slot": None}]
    answer = _event(ext, task, "ready_to_send", attached=attached)
    assert answer["abort"] and "nunca-registrado" in answer["message"] and "Nada foi enviado" in answer["message"]
```

- [ ] **Passo 2: ver falhar.**

- [ ] **Passo 3: domínio** (`domain/asset_queue.py`)

```python
class KnownMedia(BaseModel):
    file_id: str
    title: str | None = None
    origin: Literal["gerada", "enviada"]
    preferred: bool


class AssetMediaSeen(BaseModel):
    """Anexo confirmado na caixa: a mídia do Flow (id lido no anexo) e como entrou."""

    index: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)
    file_id: str = Field(min_length=4, max_length=80)
    title: str | None = Field(default=None, max_length=300)
    how: Literal["enviada", "reusada", "achada_pelo_nome", "escolha_manual"]
```

Nos testes, o `sha256` de `ref["sha256"]` já tem 64 caracteres. Em `AssetBridgeReference`, acrescentar:

```python
    known_media: list[KnownMedia] = Field(
        default_factory=list, description="Mídias deste conteúdo já no projeto do Flow (a preferida primeiro)."
    )
    search_terms: list[str] = Field(default_factory=list, description="Termos digitados pela pessoa para buscar.")
    copy_allowed: bool = Field(default=False, description="Subir uma cópia nova foi autorizado (registrado).")
    manual_pick: bool = Field(default=False, description="Esperar a pessoa incluir à mão (o id é conferido).")
```

- [ ] **Passo 4: `_task`.** Montar as referências com o grupo do projeto da fila e a recuperação do item:

```python
    recovery = json.loads(item["recovery_json"] or "{}")
    flow_project = run["flow_project"]

    def known(sha: str) -> list[KnownMedia]:
        if not flow_project:
            return []
        return [KnownMedia(file_id=m.file_id, title=m.flow_title, origin=m.origin, preferred=m.preferred)
                for m in media_group(conn, flow_project, sha)]  # fmt: skip
```

e, em cada `AssetBridgeReference(...)`:
`known_media=known(r["sha256"]), search_terms=recovery.get("terms", {}).get(str(r["index"]), []),
copy_allowed=str(r["index"]) in recovery.get("copy_allowed", {}),
manual_pick=str(r["index"]) in recovery.get("manual_pick", {})`.

- [ ] **Passo 5: função pura e registro**

```python
def attachment_problems(refs: list[dict], attached: list[dict], accepted: dict[int, set[str]]) -> list[str]:
    """Lista completa dos anexos (antes do envio): quantidade, conteúdo, id dentro do grupo, função e ordem."""
    out: list[str] = []
    if len(attached) != len(refs):
        out.append(f"quantidade: esperadas {len(refs)}, na caixa {len(attached)}")
    by_index = {r["index"]: r for r in refs}
    for a in attached:
        ref = by_index.get(int(a.get("index", -1)))
        if ref is None or a.get("sha256") != ref["sha256"]:
            out.append(f"anexo {a.get('index')}: não é uma imagem deste pedido")
            continue
        if (a.get("slot") or None) != (ref.get("slot") or None):
            out.append(f"anexo {ref['index']}: função {a.get('slot') or 'elemento'} (esperada {ref.get('slot') or 'elemento'})")
        if not a.get("file_id") or a["file_id"] not in accepted.get(ref["index"], set()):
            out.append(f"anexo {ref['index']}: id {a.get('file_id') or '(vazio)'} não é desta imagem no projeto do Flow")
    order = [int(a.get("index", -1)) for a in sorted(attached, key=lambda a: a.get("position", 1_000))]
    if order != sorted(order) or any("position" not in a for a in attached):
        out.append("ordem dos anexos diferente da do pacote")
    return out


def record_flow_media(db: Database, link_id: str, attempt_id: str, seen: AssetMediaSeen) -> FlowMediaView:
    """A extensão confirmou um anexo na caixa: registra a mídia (enviada agora) ou a confirma (reusada)."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] not in ASSET_PRE_SEND:
            raise InvalidOperation("Mídias só são registradas durante o preparo.", code="attempt_state")
        ref = next((r for r in json.loads(attempt["references_json"]) if r["index"] == seen.index), None)
        if ref is None or ref["sha256"] != seen.sha256:
            raise InvalidOperation("Este anexo não é uma imagem desta tentativa.", code="reference_unknown")
        _, run = _item_run(conn, attempt)
        origin = "enviada" if seen.how == "enviada" else None
        group = media_group(conn, run["flow_project"], seen.sha256)
        if origin is None and seen.file_id not in {m.file_id for m in group}:
            # Achada pelo nome (cópia anterior ao registro) ou escolhida à mão: entra no grupo como enviada.
            origin = "enviada"
        source = "copia_autorizada" if seen.how == "enviada" and group else "anexo"
        return record_media(conn, project_id=run["project_id"], flow_project=run["flow_project"],
                            file_id=seen.file_id, sha256=seen.sha256, origin=origin or "enviada", source=source,
                            now=now, attempt_id=attempt_id, flow_title=seen.title)  # fmt: skip
```

Uma `escolha_manual` com id fora do grupo **não** chega aqui: a extensão recusa antes (Tarefa 10). Mesmo assim,
`record_flow_media` com `how="escolha_manual"` e grupo não vazio deve recusar id fora do grupo. Acrescente antes do
`return`:

```python
        if seen.how == "escolha_manual" and group and seen.file_id not in {m.file_id for m in group}:
            raise InvalidOperation("A imagem escolhida à mão não é desta versão: nada foi registrado.",
                                   code="manual_pick_wrong")  # fmt: skip
```

- [ ] **Passo 6: `record_event` → `ready_to_send`.** Trocar a comparação atual, que só olhava pares
  `(index, sha256)`, por:

```python
            refs = json.loads(attempt["references_json"])
            accepted = {r["index"]: {m.file_id for m in media_group(conn, run["flow_project"], r["sha256"])}
                        for r in refs}  # fmt: skip
            problems = attachment_problems(refs, event.attached or [], accepted)
            if problems:
                message = ("Os anexos na caixa não conferem com o pacote: " + "; ".join(problems)
                           + ". Nada foi enviado; a caixa será esvaziada.")  # fmt: skip
                _finish(conn, attempt, "error", message, now, stage="anexos",
                        pause="Anexos não conferidos no Flow. Nada foi enviado.")  # fmt: skip
                return AssetEventAnswer(ok=False, state="error", abort=True, message=message)
            for a in event.attached or []:
                mark_found(conn, run["flow_project"], a["file_id"], now)
```

- [ ] **Passo 7: rota da ponte**

```python
    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/midia-flow", tags=["ponte da extensão"],
        response_model=FlowMediaView, operation_id="bridge_asset_flow_media", responses=ERRORS,
        summary="Anexo confirmado na caixa: a mídia do Flow (id do anexo) — enviada agora ou reusada",
    )  # fmt: skip
    def bridge_asset_flow_media(attempt_id: str, body: AssetMediaSeen, request: Request) -> FlowMediaView:
        return asset_queue.record_flow_media(db, linked(request), attempt_id, body)
```

- [ ] **Passo 8: ajustar os auxiliares dos testes existentes.**
  - `_ready` (`test_fila_pacotes.py`) e `_prepare` (`test_fila_cenas.py`): antes do `ready_to_send`, registram cada
    anexo com `ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow", {...how: "enviada"})`.
  - Os anexos mandam `position: ref["index"]` e `slot: ref["slot"]`.
  - Os ids dos anexos continuam os mesmos dos testes (`ref-0`, `anexo-0`), que já cumprem `min_length=4`.

- [ ] **Passo 9: suítes.** `... -m pytest tests/test_midia_flow.py tests/test_fila_pacotes.py tests/test_fila_cenas.py tests/test_video_elementos.py -q` → tudo passa.
- [ ] **Passo 10: commit:** “Ponte: mídias conhecidas na tarefa, registro de cada anexo (id do Flow) e conferência de id, função e ordem antes do envio”, mais o rodapé.

---

### Tarefa 7: “Não localizada nesta busca” e recuperação

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/domain/asset_queue.py`: `NotLocated`, `AssetEvent.state` com `not_located`,
    `AssetEvent.not_located`, `AssetItemAction`, labels, `ASSET_FINAL`;
  - `backend/src/alterlife/production/asset_queue.py`: `record_event`, `_actions`, `item_action`, `_run_view`.
- Teste: `backend/tests/test_midia_flow.py`

**Interfaces:**
- Produz:
  - evento `not_located`, com `not_located: {index, reason, terms, candidates}`;
  - estado final da tentativa `not_located`, rotulado “não localizada nesta busca (nada enviado)”;
  - item `blocked` com `recovery_json.not_located`;
  - ações `search_again` (`index` e `term` opcional), `allow_copy` (`index`), `manual_pick` (`index`) e `skip`;
  - `AssetRunItemView.recovery: dict | None`.

- [ ] **Passo 1: testes que falham**

```python
def _ate_anexar(settings, db, store, piloto):
    from test_fila_pacotes import GOOD, _create, _event, _probe, _setup, _start

    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    _start(client, run)
    task = ext.post("pacotes/proxima").json()["task"]
    _event(ext, task, "checking")
    _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)
    return client, ext, task


def test_nao_localizada_pausa_o_item_sem_concluir_perda_e_oferece_saidas(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import _event

    client, ext, task = _ate_anexar(settings, db, store, piloto)
    miss = {"index": 0, "reason": "limite", "terms": ["Figure leaves babies"],
            "candidates": [{"title": "Figure leaves babies at d…", "file_id": "outra-1"}]}  # fmt: skip
    answer = _event(ext, task, "not_located", not_located=miss)
    assert answer["ok"] and answer["state"] == "not_located"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert item["state"] == "blocked" and item["recovery"]["not_located"]["reason"] == "limite"
    assert set(item["actions"]) == {"search_again", "allow_copy", "manual_pick", "skip"}
    assert item["attempts"][-1]["state"] == "not_located" and not item["attempts"][-1]["may_have_spent"]
    assert "não localizada nesta busca" in item["attempts"][-1]["state_label"]
    # “Procurar de novo” com termo digitado: volta à fila; a próxima tarefa leva o termo.
    url = f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao"
    again = client.post(url, json={"action": "search_again", "index": 0, "term": "Hooded figure",
                                   "expected_revision": run["revision"]}).json()  # fmt: skip
    assert again["items"][0]["state"] == "waiting"
    client.post(f"/api/filas-pacote/{run['id']}/acao", json={"action": "start", "expected_revision": again["revision"],
                "confirm_spend": True, "flow_project": "11111111-2222-3333-4444-555555555555"})  # fmt: skip
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["references"][0]["search_terms"] == ["Hooded figure"]


def test_copia_nova_so_com_autorizacao_registrada(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import _event

    client, ext, task = _ate_anexar(settings, db, store, piloto)
    _event(ext, task, "not_located", not_located={"index": 0, "reason": "sem_candidata", "terms": ["x"], "candidates": []})
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    out = client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                      json={"action": "allow_copy", "index": 0, "expected_revision": run["revision"]}).json()  # fmt: skip
    assert out["items"][0]["recovery"]["copy_allowed"]["0"]["by"]
    history = client.get(f"/api/projects/{piloto}/history").json()
    assert any("cópia nova autorizada" in h["summary"] for h in history)
```

Confira o nome real da rota de histórico com `grep -n '"/api/projects/{project_id}/history' backend/src/alterlife/api/app.py`.
Se for outra, ajuste o teste.

- [ ] **Passo 2: ver falhar.**
- [ ] **Passo 3: domínio**
  - `AssetEvent.state` ganha `"not_located"`.
  - `AssetEvent` ganha `not_located: NotLocated | None = None`, com:

```python
class NotLocated(BaseModel):
    index: int = Field(ge=0)
    reason: Literal["limite", "sem_titulo", "sem_candidata", "falha_de_leitura", "escolha_manual_errada"]
    terms: list[str] = Field(default_factory=list, max_length=10)
    candidates: list[dict] = Field(default_factory=list, max_length=10)
```

  - `ASSET_ATTEMPT_LABELS["not_located"] = "não localizada nesta busca (nada enviado)"`.
  - `ASSET_FINAL` ganha `"not_located"`.
  - `AssetItemAction.action` ganha `"search_again"`, `"allow_copy"` e `"manual_pick"`, mais os campos
    `index: int | None = Field(default=None, ge=0)` e `term: str | None = Field(default=None, max_length=200)`.
  - `AssetRunItemView` ganha `recovery: dict | None = None`.
- [ ] **Passo 4: `record_event`.**
  - `ALLOWED_FROM["not_located"] = {"attaching"}`.
  - Ramo novo, antes do tratamento de erro genérico:

```python
        if event.state == "not_located":
            miss = event.not_located
            if miss is None:
                return AssetEventAnswer(ok=False, state=state, abort=True, message="Falta o motivo da busca.")
            refs = {r["index"]: r for r in json.loads(attempt["references_json"])}
            ref = refs.get(miss.index)
            if ref is None:
                return AssetEventAnswer(ok=False, state=state, abort=True, message="Imagem desconhecida nesta tentativa.")
            labels = {"limite": "5 candidatas conferidas, nenhuma com o id desta imagem",
                      "sem_titulo": "sem título conhecido para buscar", "sem_candidata": "a busca não trouxe nenhuma imagem",
                      "falha_de_leitura": "o seletor ou o anexo não deu para ler",
                      "escolha_manual_errada": "a imagem incluída à mão não é desta versão"}  # fmt: skip
            message = (f"Não localizei “{ref['entity_name']}” nesta busca ({labels[miss.reason]}; termos: "
                       f"{', '.join(miss.terms) or '—'}). Nada foi enviado; a imagem NÃO foi dada como perdida.")  # fmt: skip
            # _finish marca o item como “finished”: primeiro encerra a tentativa, depois o item fica “blocked”.
            _finish(conn, attempt, "not_located", message, now, stage="anexos")
            recovery = json.loads(item["recovery_json"] or "{}")
            recovery["not_located"] = {**miss.model_dump(), "entity_name": ref["entity_name"], "at": now}
            conn.execute("UPDATE asset_run_items SET state = 'blocked', blocked_reason = ?, recovery_json = ? WHERE id = ?",
                         (message, dumps(recovery), item["id"]))  # fmt: skip
            if run["flow_project"]:
                record_search(conn, run["flow_project"], ref["sha256"], miss.model_dump(), now)
            record_history(conn, run["project_id"], "asset_run_item_not_located", f"Item {item['item_code']}: {message}",
                           ACTOR, subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
            return AssetEventAnswer(ok=True, state="not_located", message=message)
```

- [ ] **Passo 5: `_actions` e `item_action`.**
  - Em `_actions`, no começo:

```python
    recovery = json.loads(item["recovery_json"] or "{}") if "recovery_json" in item.keys() else {}
    if item["state"] == "blocked" and recovery.get("not_located"):
        return ["search_again", "allow_copy", "manual_pick", "skip"]
```

  - Em `item_action`, os ramos novos (antes do `else` de `skip`):

```python
        elif data.action in ("search_again", "allow_copy", "manual_pick"):
            recovery = json.loads(item["recovery_json"] or "{}")
            index = data.index if data.index is not None else (recovery.get("not_located") or {}).get("index", 0)
            key = str(index)
            if data.action == "search_again":
                term = (data.term or "").strip()
                if term:
                    recovery.setdefault("terms", {}).setdefault(key, []).append(term)
                text = (f"Item {item['item_code']}: procurar de novo a imagem {index + 1}"
                        + (f" pelo termo “{term}”" if term else "") + " (nada enviado ainda).")  # fmt: skip
            elif data.action == "allow_copy":
                recovery.setdefault("copy_allowed", {})[key] = {"by": actor, "at": now}
                text = f"Item {item['item_code']}: cópia nova autorizada por {actor} para a imagem {index + 1}."
            else:
                recovery.setdefault("manual_pick", {})[key] = {"by": actor, "at": now}
                text = (f"Item {item['item_code']}: {actor} vai incluir à mão a imagem {index + 1} no Flow; o id do "
                        "anexo é conferido.")  # fmt: skip
            recovery["not_located"] = None
            conn.execute("UPDATE asset_run_items SET state = 'waiting', blocked_reason = NULL, recovery_json = ? "
                         "WHERE id = ?", (dumps(recovery), item_id))  # fmt: skip
            if run["status"] == "done":
                _set_run(conn, run, "paused", "Imagem a procurar de novo. Inicie a fila para continuar.", now)
            else:
                conn.execute(bump, (now, run_id))
```

  - `_run_view` monta `recovery=json.loads(item["recovery_json"]) if item["recovery_json"] else None`.
- [ ] **Passo 6: ver passar** e rodar `test_fila_pacotes.py test_fila_cenas.py -q`.
- [ ] **Passo 7: commit:** “Fila: “não localizada nesta busca” com motivo, sem concluir perda; procurar de novo, cópia autorizada, escolha manual”, mais o rodapé.

---

### Tarefa 8: Resultado gerado entra nas mídias do Flow, com o título

**Arquivos:**
- Modificar:
  - `domain/asset_queue.py`: `AssetResultSeen.title`;
  - `production/asset_queue.py`: `report_results` grava `flow_title`; `deliver_option` registra a mídia `gerada`.
- Teste: `backend/tests/test_midia_flow.py`

- [ ] **Passo 1: teste que falha**

```python
def test_resultado_de_imagem_vira_midia_gerada_preferida(settings, db, store, piloto):  # noqa: F811
    from test_fila_cenas import IMAGE, _cena, _export, _queue, _send, _start
    from test_fila_flow import FLOW_PROJECT
    from test_biblioteca import png

    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    run = _queue(client, ext, piloto, frame, "scene_image", IMAGE, 0)
    _start(client, run)
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, IMAGE, 0)
    seen = {"key": "q-1", "edit_id": "ed-1", "file_id": "arq-0001", "history_text": task["text"],
            "history_ref_count": len(task["references"]), "title": "Green six opens the door",
            "history_ref_ids": [f"anexo-{r['index']}" for r in task["references"]]}  # fmt: skip (os ids de _prepare)
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/resultados", {"results": [seen], "done": True}).json()["decision"] == "download"
    data = png(768, 1376, (10, 200, 10))
    got = client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos", content=data,
                      headers=ext.headers(**{"x-opcao": "q-1", "x-arquivo-id": "arq-0001"}))  # fmt: skip
    assert got.status_code in (200, 201), got.text
    with db.read() as conn:
        from alterlife.production.flow_media import media_group

        group = media_group(conn, FLOW_PROJECT, got.json()["sha256"])
    assert [(m.file_id, m.origin, m.flow_title, m.edit_id, m.preferred) for m in group] == [
        ("arq-0001", "gerada", "Green six opens the door", "ed-1", True)]
```

- [ ] **Passo 2: ver falhar.**
- [ ] **Passo 3:**
  - `AssetResultSeen` ganha `title: str | None = Field(default=None, max_length=300)`.
  - Em `report_results`, o `INSERT INTO asset_attempt_options` inclui `flow_title`, com `r.title`.
  - Em `deliver_option`, depois do `UPDATE asset_attempt_options ... sha256 = ?` e dentro da mesma transação:

```python
        option_row = conn.execute("SELECT * FROM asset_attempt_options WHERE attempt_id = ? AND option_key = ?",
                                  (attempt_id, option_key)).fetchone()  # fmt: skip
        attempt_row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
        _, run_row = _item_run(conn, attempt_row)
        flow_project = attempt_row["flow_project"] or run_row["flow_project"]
        if mime.startswith("image/") and option_row["file_id"] and flow_project:
            record_media(conn, project_id=run_row["project_id"], flow_project=flow_project,
                         file_id=option_row["file_id"], sha256=sha, origin="gerada", source="resultado", now=utc_now(),
                         attempt_id=attempt_id, result_id=result_id, edit_id=option_row["edit_id"],
                         flow_title=option_row["flow_title"])  # fmt: skip
```

- [ ] **Passo 4: ver passar** e rodar as suítes de fila.
- [ ] **Passo 5: commit:** “Resultado de imagem do Flow entra como mídia gerada (preferida), com o título do bloco”, mais o rodapé.

---

### Tarefa 9: Esteira — quadro inicial antes do pacote de vídeo (D3)

**Arquivos:**
- Modificar:
  - `backend/src/alterlife/pipeline/service.py`: produção da cena, novo `NextAction(kind="exportar_quadro")`,
    `_execute`;
  - `frontend/src/pages/scene/ScenePage.tsx`: rótulo `aguarda_quadro` em `PRODUCTION`;
  - `frontend/src/api/types.ts`: o novo `kind` e o novo estado.
- Teste: `backend/tests/test_esteira.py`, com `test_percurso_da_leitura_ao_pacote_sem_aprovacao_repetida` e
  `test_pacote_unico_do_trecho_e_pacote_substituido` ajustados.

**Interfaces:**
- Produz:
  - `production` com o estado novo `"aguarda_quadro"`;
  - ação `exportar_quadro`, que monta `FlowExportCreate(media_kind="image", frame="inicio", block_ids=[...])`;
  - `exportar` continua montando o vídeo, agora sem `video_mode` (= Elementos).

- [ ] **Passo 1: ajustar os testes primeiro.**
  - Em `test_percurso…`, a sequência termina com `seen[-1] == "exportar_quadro"`, e
    `scene["production"] == "aguarda_quadro"` com o resumo “Gere o quadro inicial no Flow e aprove na tela da cena”.
  - Em seguida, aprovar o quadro por importação manual, sem Flow:

```python
    frames = [x for x in client.get(f"/api/projects/{piloto}/flow/exports").json() if x["frame"] == "inicio"]
    code = frames[0]["code"]
    imported = client.post(f"/api/projects/{piloto}/flow/results", content=png(768, 1376, (120, 60, 60)),
                           headers={"x-nome-arquivo": f"AL-{code}-B{block.position:02d}_tentativa1.png"}).json()["result"]
    client.post(f"/api/flow-results/{imported['id']}/decision",
                json={"expected_revision": imported["revision"], "decision": "provisional", "note": "quadro ok"})
    _view, scene = _scene(client, piloto, block.id)
    assert scene["next"]["kind"] == "exportar"
    _run(client, piloto, scene)
    _view, scene = _scene(client, piloto, block.id)
    assert scene["production"] == "pacote_pronto"
```

  - Em `test_pacote_unico…`, `_walk` passa a parar em `aguarda_quadro`. Depois de aprovar o quadro de cada cena (o
    mesmo trecho acima, por cena), `_walk` de novo e as asserções de `pacote_pronto` seguem como estão.
- [ ] **Passo 2: ver falhar.**
- [ ] **Passo 3: `pipeline/service.py`.**
  - Em `build_pipeline`, calcular:
    - `frame_exports = [x for x in list_flow_exports(db, project_id) if x.frame == "inicio" and not x.superseded_by]`;
    - `frames_approved = {r.block_id for r in list_results(db, project_id) if r.frame == "inicio" and r.status == "approved"}`.
  - No ramo `elif production in ("sem_pacote", "pacote_desatualizado"):`, antes do `push` atual:

```python
            if block.id not in frames_approved:
                has_pack = any(any(i.block_id == block.id and not i.stale_reason for i in x.items) for x in frame_exports)
                if not has_pack:
                    push(Stage(key="producao", label="Produção", status="pronto", area="producao",
                               summary="Falta o quadro inicial: o vídeo (Elementos) parte dele"),
                         NextAction(kind="exportar_quadro", stage="producao",
                                    label="Montar o pacote do quadro inicial (imagem, grátis; nada é gerado)",
                                    summary=[f"Quadro inicial da cena {_pad(block.position)} a partir do roteiro aprovado"]))  # fmt: skip
                else:
                    production = "aguarda_quadro"
                    push(Stage(key="producao", label="Produção", status="externo", area="producao",
                               summary="Gere o quadro inicial no Flow e aprove na tela da cena"),
                         None, "Gere o quadro inicial (Fila do Flow) e aprove na tela da cena")  # fmt: skip
                continue_to_next_scene = True
```

  Use a forma de controle já usada no laço (`push` e depois seguir para a próxima cena). Se o laço não tiver `continue`
  ali, envolva o `push` atual num `else:`.
  - Acrescentar `"exportar_quadro"` às duas listas de `kind` (linhas 87–101) e, em `_execute`:

```python
    if kind == "exportar_quadro":
        mode = data.export_mode or view.export_defaults.get("mode") or "reconstruction"
        export = create_flow_export(db, store, project_id, FlowExportCreate(media_kind="image", frame="inicio",
                                    block_ids=ids, mode=mode), actor, actor_kind)  # fmt: skip
        return StepResult(kind=kind, scenes=positions, ok=True,
                          message=f"Pacote do quadro inicial {export.code} montado. Nada foi gerado.",
                          details=[f"{i.code}: quadro inicial" for i in export.items])  # fmt: skip
```

  O nome real do retorno de `_execute` deve ser conferido com `sed -n 1261,1300p backend/src/alterlife/pipeline/service.py`,
  usando o mesmo construtor do ramo `exportar_imagens`.
- [ ] **Passo 4: ver passar** `tests/test_esteira.py -q`.
- [ ] **Passo 5: commit:** “Esteira: quadro inicial antes do pacote de vídeo (o pacote fixa o quadro aprovado)”, mais o rodapé.

---

### Tarefa 10: Extensão — anexar conferindo pelo id (`direto.js`)

**Arquivos:**
- Modificar: `extensao/alterlife-flow/direto.js`, com as funções `anexarConferido`, `candidatas`, `idDoAnexo`,
  `reconstruir`, `tituloDoBloco`, `preparar` e `resultados`.
- Teste: `frontend/tests/extensao-direto.test.ts`

**Interfaces:**
- Consome: as referências de `AL_DIR_PREPARE`, que agora trazem `known_media`, `search_terms`, `copy_allowed` e
  `manual_pick` (enviados pelo painel, Tarefa 11).
- Produz:
  - `preparar` devolve `{ ok, attached: [{index, sha256, name, file_id, metodo, como, posicao, slot, titulo}], texto }`;
  - na falha, devolve `{ ok:false, error, attached:[…confirmados até ali…], nao_localizada?: {index, reason, terms, candidates} }`;
  - `como` vale `"reusada" | "enviada" | "achada_pelo_nome" | "escolha_manual"`;
  - `resultados().novos[].titulo` traz o título do rodapé do bloco.

- [ ] **Passo 1: testes que falham.** Acrescentar ao `describe` existente:

```ts
  const SELETOR = (linhas: { titulo: string; tipo?: string }[]) => `
    <div class="cdk-overlay-container"><flow-add-menu-popover-content>
      <input aria-label="Pesquisar recursos">
      <flow-add-menu-asset-list>${linhas.map((l, n) => `<button role="option"><flow-add-menu-asset-item><div><img src="https://flow.google.com/asb/tok${n}=s512-rw"></div>${l.titulo} ${l.tipo ?? "Imagem"}</flow-add-menu-asset-item></button>`).join("")}</flow-add-menu-asset-list>
      <flow-add-menu-detail-pane><button>Incluir no comando</button></flow-add-menu-detail-pane>
    </flow-add-menu-popover-content></div>`;

  /** Caixa onde “incluir” uma linha cria um anexo com o id da mídia daquela linha (o que o Flow faz). */
  function caixaComSeletor(linhas: { titulo: string; id: string }[]) {
    document.body.innerHTML = BOX;
    const box = document.querySelector("flow-base-prompt-box")!;
    box.insertAdjacentHTML("afterbegin", `<flow-add-menu><button aria-label="Adicionar elementos à caixa de comando">+</button></flow-add-menu><div class="chips"></div>`);
    box.querySelector("[aria-label='Adicionar elementos à caixa de comando']")!.addEventListener("click", () => {
      document.body.insertAdjacentHTML("beforeend", SELETOR(linhas));
      document.querySelectorAll("button[role='option']").forEach((b, n) => b.addEventListener("click", () => {
        const chip = `<flow-image-ingredient-chip><img src="https://flow-content.google/image/${linhas[n]!.id}"></flow-image-ingredient-chip>`;
        box.querySelector(".chips")!.insertAdjacentHTML("beforeend", chip);
        box.querySelectorAll("flow-image-ingredient-chip img").forEach((i) => {
          Object.defineProperty(i, "complete", { value: true }); Object.defineProperty(i, "naturalWidth", { value: 64 });
        });
      }));
    });
    // “Apagar comando”: esvazia anexos e texto (como o Flow).
    box.insertAdjacentHTML("beforeend", `<button aria-label="Apagar comando">x</button>`);
    box.querySelector("[aria-label='Apagar comando']")!.addEventListener("click", () => { box.querySelector(".chips")!.innerHTML = ""; });
    return box;
  }

  it("reusa a mídia do Flow: busca pelo título, inclui e só aceita o id do grupo (nada sobe)", async () => {
    caixaComSeletor([{ titulo: "Figure leaves babies at doorstep", id: "7e18655f-0000-0000-0000-000000000000" }]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [{
      index: 0, sha256: "a".repeat(64), name: "alterlife-quadro-fim-cena-01-0fc1cb7578.jpg", slot: null, dataUrl: "data:,",
      known_media: [{ file_id: "7e18655f-0000-0000-0000-000000000000", title: "Figure leaves babies at doorstep", origin: "gerada", preferred: true }],
      search_terms: [], copy_allowed: false, manual_pick: false }] });
    expect(r.ok).toBe(true);
    expect(r.attached[0]).toMatchObject({ como: "reusada", file_id: "7e18655f-0000-0000-0000-000000000000", posicao: 0 });
  });

  it("candidata errada: esvazia, reconstrói e tenta a seguinte; nenhuma certa em 5 → não localizada (nada sobe)", async () => {
    const erradas = Array.from({ length: 6 }, (_, n) => ({ titulo: "Couple finds babies at door", id: `0000000${n}-aaaa-bbbb-cccc-dddddddddddd` }));
    caixaComSeletor(erradas);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [{
      index: 0, sha256: "b".repeat(64), name: "x.jpg", slot: null, dataUrl: "data:,",
      known_media: [{ file_id: "f0f0f0f0-0000-0000-0000-000000000000", title: "Couple finds babies at door", origin: "gerada", preferred: true }],
      search_terms: [], copy_allowed: false, manual_pick: false }] });
    expect(r.ok).toBe(false);
    expect(r.nao_localizada).toMatchObject({ index: 0, reason: "limite" });
    expect(r.nao_localizada.candidates).toHaveLength(5);
    expect(document.querySelectorAll("flow-image-ingredient-chip")).toHaveLength(0); // caixa vazia ao desistir
  });

  it("sem título conhecido e sem termo: não localizada por sem_titulo, sem abrir o upload", async () => {
    caixaComSeletor([]);
    const r = await call(load(), { type: "AL_DIR_PREPARE", text: "pedido", refs: [{
      index: 0, sha256: "c".repeat(64), name: "x.jpg", slot: null, dataUrl: "data:,",
      known_media: [{ file_id: "ab12ab12-0000-0000-0000-000000000000", title: null, origin: "gerada", preferred: true }],
      search_terms: [], copy_allowed: false, manual_pick: false }] });
    expect(r.nao_localizada).toMatchObject({ reason: "sem_titulo" });
  });

  it("título do bloco da grade vem do rodapé, sem o ícone por ligadura", async () => {
    document.body.innerHTML = `<main><flow-image-tile><img src="https://flow.google.com/asb/novo=s512-rw"><flow-tile-hover-footer><div role="button"><mat-icon>image</mat-icon>Figure leaves babies at doorstep</div></flow-tile-hover-footer></flow-image-tile></main>`;
    const out = await call(load(), { type: "AL_DIR_RESULTS", baseline: [] });
    expect(out.novos[0].titulo).toBe("Figure leaves babies at doorstep");
  });
```

O rodapé do bloco foi **confirmado** na inspeção `inspecao-20261004-132729-84429e`: `flow-tile-hover-footer >
div[role="button"]`, com o texto “imageFigure leaves babies at doorstep”. **Ainda não se sabe** qual elemento desenha o
ícone; por isso `tituloDoBloco` também tira a palavra do ícone do começo do texto.

- [ ] **Passo 2: ver falhar.** `cd frontend && npx vitest run tests/extensao-direto.test.ts`.

- [ ] **Passo 3: implementar em `direto.js`.** Perto de `anexar`:

```js
  const MAX_CANDIDATAS = 5;

  /** Título do bloco da grade (rodapé), sem o ícone desenhado por ligadura (“image”, “play_circle”…). */
  function tituloDoBloco(tile) {
    const rodape = tile.querySelector("flow-tile-hover-footer [role='button'], flow-tile-hover-footer");
    if (!rodape) return null;
    const copia = rodape.cloneNode(true);
    copia.querySelectorAll("mat-icon, i, [class*='icon']").forEach((e) => e.remove());
    const t = norm(textOf(copia)).replace(/^(image|play_circle|videocam|movie)\s*/i, "");
    return t || null;
  }

  /** Linhas de IMAGEM do seletor para um termo (o Flow filtra pelo título; a linha termina com o tipo). */
  async function candidatas(termo) {
    const { seletor, busca } = await abrirSeletor();
    escrever(busca, termo);
    await sleep(600);
    await esperar(() => opcoes(seletor).every((o) => o.querySelector("img")?.complete !== false), 3000, 200);
    return { seletor, linhas: opcoes(seletor).filter((o) => /imagem$/i.test(norm(textOf(o)))) };
  }

  /** Id do anexo na posição `pos` da caixa (ou do espaço Início/Fim, em Frames). */
  function idDoAnexo(ref, pos) {
    const img = ref.slot ? quadro(caixa(), ref.slot)?.querySelector("img") : anexos(caixa())[pos]?.querySelector("img");
    return idDoArquivo(img && (img.currentSrc || img.src));
  }

  /** Esvazia a caixa (“Apagar comando”) e recoloca os anexos já conferidos, conferindo cada id de novo. */
  async function reconstruir(confirmados) {
    await caixaVazia();
    const refeitos = [];
    for (const c of confirmados) {
      const r = await anexarConferido(c.ref, refeitos.length, c.chave);
      if (r.nao_localizada || r.file_id !== c.file_id) throw new Error(`não consegui recolocar ${c.ref.name} (id ${c.file_id})`);
      refeitos.push({ ...c, ...r });
    }
    return refeitos;
  }

  class NaoLocalizada extends Error {
    constructor(info) { super(`não localizei a imagem ${info.index + 1} nesta busca (${info.reason})`); this.info = info; }
  }

  /**
   * Uma imagem: (1) escolha manual — espera a pessoa incluir e confere o id; (2) mídia conhecida no projeto — busca
   * pelos termos (digitados, depois os títulos do grupo), inclui cada candidata e confere o id do anexo; candidata
   * errada → reconstrói a caixa e passa à seguinte (até 5); (3) grupo vazio, ou cópia autorizada → o caminho de hoje
   * (nome exato do estúdio; senão, sobe). Nunca escolhe sem conferir o id; nunca sobe com id conhecido não localizado.
   */
  async function anexarConferido(ref, pos, chavePreferida, confirmados = []) {
    const ids = new Set((ref.known_media || []).map((m) => m.file_id));
    const antes = anexos(caixa()).length;
    const mais1 = () => (ref.slot ? quadroCheio(quadro(caixa(), ref.slot)) : anexos(caixa()).length === antes + 1);
    if (ref.manual_pick) {
      if (!(await esperar(mais1, 300000, 500))) throw new NaoLocalizada({ index: ref.index, reason: "falha_de_leitura", terms: [], candidates: [] });
      const id = idDoAnexo(ref, pos);
      if (ids.size && !ids.has(id)) {
        await caixaVazia();
        throw new NaoLocalizada({ index: ref.index, reason: "escolha_manual_errada", terms: [], candidates: [{ file_id: id }] });
      }
      return { file_id: id, como: "escolha_manual", metodo: "incluída à mão (id conferido)", titulo: null };
    }
    if (ids.size && !ref.copy_allowed) {
      const termos = [...(ref.search_terms || []), ...(ref.known_media || []).map((m) => m.title).filter(Boolean)];
      if (!termos.length) throw new NaoLocalizada({ index: ref.index, reason: "sem_titulo", terms: [], candidates: [] });
      const vistas = new Set();
      const conferidas = [];
      for (const termo of [...new Set(termos)]) {
        let linhas;
        try {
          ({ linhas } = await candidatas(termo));
        } catch {
          throw new NaoLocalizada({ index: ref.index, reason: "falha_de_leitura", terms: termos, candidates: conferidas });
        }
        const ordem = chavePreferida ? [...linhas].sort((a, b) => (chaveOpcao(b) === chavePreferida) - (chaveOpcao(a) === chavePreferida)) : linhas;
        for (const linha of ordem) {
          const chave = chaveOpcao(linha);
          if (vistas.has(chave)) continue;
          if (conferidas.length >= MAX_CANDIDATAS) {
            await fecharSeletor();
            await reconstruir(confirmados);
            throw new NaoLocalizada({ index: ref.index, reason: "limite", terms: termos, candidates: conferidas });
          }
          vistas.add(chave);
          const titulo = norm(textOf(linha)).replace(/\s*imagem$/i, "");
          await incluirOpcao(linha, ref, mais1);
          await esperar(() => idDoAnexo(ref, pos), 8000, 250);
          const id = idDoAnexo(ref, pos);
          conferidas.push({ title: titulo, file_id: id });
          if (id && ids.has(id)) {
            await fecharSeletor();
            return { file_id: id, como: "reusada", metodo: `reusada (id conferido; termo “${termo}”)`, titulo, chave };
          }
          await fecharSeletor();
          confirmados.splice(0, confirmados.length, ...(await reconstruir(confirmados)));
          ({ linhas } = await candidatas(termo));
        }
      }
      await fecharSeletor();
      throw new NaoLocalizada({ index: ref.index, reason: conferidas.length ? "limite" : "sem_candidata", terms: termos, candidates: conferidas });
    }
    const r = ref.slot ? await anexarQuadro(ref) : await anexar(ref);
    const como = r.subiu ? "enviada" : "achada_pelo_nome";
    return { file_id: r.file_id, como, metodo: r.metodo, titulo: ref.name };
  }
```

Trocar o laço de `preparar` (o que chamava `anexarQuadro`/`anexar`) por:

```js
    const anexados = [];
    try {
      for (const ref of ordem) {
        const r = await anexarConferido(ref, anexados.length, null, anexados);
        anexados.push({ index: ref.index, sha256: ref.sha256, name: ref.name, file_id: r.file_id, metodo: r.metodo,
          como: r.como, posicao: anexados.length, slot: ref.slot || null, titulo: r.titulo, ref, chave: r.chave });
      }
    } catch (e) {
      const limpos = anexados.map(({ ref, chave, ...a }) => a);
      if (e instanceof NaoLocalizada) return { ok: false, error: e.message, attached: limpos, nao_localizada: e.info };
      return { ok: false, error: String(e?.message || e), attached: limpos };
    }
```

No `return` de sucesso, use `attached: anexados.map(({ ref, chave, ...a }) => a)`. Em `resultados()`, acrescente
`titulo: tituloDoBloco(b.el)` a cada item de `novos`.

- [ ] **Passo 4: ver passar** (o arquivo inteiro: os 14 testes antigos e os 4 novos).
- [ ] **Passo 5: sintaxe.** `node --check extensao/alterlife-flow/direto.js`.
- [ ] **Passo 6: commit:** “Extensão: anexar conferindo pelo id do Flow (título → candidata → id do anexo), reconstrução conferida, escolha manual, não localizada”, mais o rodapé.

---

### Tarefa 11: Extensão — painel (`sidepanel.js`) e versão .22

**Arquivos:**
- Modificar: `extensao/alterlife-flow/sidepanel/sidepanel.js` (`enviarPacote`, `procurarPacote`) e
  `extensao/alterlife-flow/manifest.json`, com `"version_name": "1.5.3-alterlife.22"` (seguir o campo que as versões
  anteriores usaram).
- Teste: `scripts/tests/flow-reuso-painel.test.cjs` (novo, no estilo de `flow-video-download.test.cjs`)

- [ ] **Passo 1: teste que falha**

```js
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.resolve(__dirname, '../../extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
function load(name, deps) {
  const start = source.indexOf(`  async function ${name}(`);
  const end = source.indexOf('\n  /**', start);
  return new Function(...Object.keys(deps), source.slice(start, end) + `;return ${name};`)(...Object.values(deps));
}
const tarefa = { file_prefix: 'B01', text: 'pedido', attempt_id: 't1', expected: {}, references: [
  { index: 0, entity_name: 'Quadro', sha256: 'a'.repeat(64), upload_name: 'x.jpg', slot: null, url: '/r/0',
    known_media: [{ file_id: 'g-1', title: 'Figure', origin: 'gerada', preferred: true }], search_terms: [], copy_allowed: false, manual_pick: false }] };

test('não localizada: registra o que já entrou, avisa o estúdio e não envia', async () => {
  const chamadas = []; const eventos = [];
  const deps = {
    registrar: () => {}, situacao: () => {}, mostrarTarefa: () => {}, descreverConf: () => '', sniffMime: () => 'image/png',
    paraDataUrl: async () => 'data:,', lerOuAjustar: async () => ({ ok: true, settings: {} }),
    U: { sha256Hex: async () => 'a'.repeat(64) },
    chamar: async (url, opts) => { chamadas.push([url, opts?.json]); return new Uint8Array([1]); },
    eventoPacote: async (_t, state, extra) => { eventos.push({ state, ...extra }); return { ok: true }; },
    naAba: async (_a, m) => m.type === 'AL_DIR_PREPARE'
      ? { ok: false, error: 'não localizei', attached: [], nao_localizada: { index: 0, reason: 'limite', terms: ['Figure'], candidates: [] } }
      : { ok: true },
  };
  await load('enviarPacote', deps)(tarefa, { aba: 1 });
  assert.deepEqual(eventos.map((e) => e.state), ['checking', 'attaching', 'not_located']);
  assert.equal(eventos[2].not_located.reason, 'limite');
  assert.ok(!eventos.some((e) => e.state === 'ready_to_send' || e.state === 'sending'));
});

test('anexos confirmados: cada um é registrado (midia-flow) antes do ready_to_send, com posição e função', async () => {
  const ordem = [];
  const deps = {
    registrar: () => {}, situacao: () => {}, mostrarTarefa: () => {}, descreverConf: () => '', sniffMime: () => 'image/png',
    paraDataUrl: async () => 'data:,', lerOuAjustar: async () => ({ ok: true, settings: {} }),
    U: { sha256Hex: async () => 'a'.repeat(64) },
    chamar: async (url, opts) => { if (opts?.json) ordem.push(['midia', opts.json]); return new Uint8Array([1]); },
    eventoPacote: async (_t, state, extra) => { ordem.push([state, extra]); return { ok: state !== 'ready_to_send' }; },
    naAba: async (_a, m) => m.type === 'AL_DIR_PREPARE'
      ? { ok: true, texto: {}, attached: [{ index: 0, sha256: 'a'.repeat(64), name: 'x.jpg', file_id: 'g-1', metodo: 'reusada', como: 'reusada', posicao: 0, slot: null, titulo: 'Figure' }] }
      : { ok: true },
  };
  await load('enviarPacote', deps)(tarefa, { aba: 1 });
  const i = ordem.findIndex(([k]) => k === 'midia');
  const j = ordem.findIndex(([k]) => k === 'ready_to_send');
  assert.ok(i >= 0 && j > i);
  assert.deepEqual(ordem[i][1], { index: 0, sha256: 'a'.repeat(64), file_id: 'g-1', title: 'Figure', how: 'reusada' });
  assert.deepEqual(ordem[j][1].attached[0], { index: 0, sha256: 'a'.repeat(64), name: 'x.jpg', file_id: 'g-1', metodo: 'reusada', como: 'reusada', position: 0, slot: null });
});
```

- [ ] **Passo 2: ver falhar.** `node --test scripts/tests/flow-reuso-painel.test.cjs`.
- [ ] **Passo 3: implementar em `enviarPacote`.**
  - `refs.push({...})` passa a incluir `known_media: ref.known_media || [], search_terms: ref.search_terms || [],
    copy_allowed: !!ref.copy_allowed, manual_pick: !!ref.manual_pick`.
  - Se `ref.manual_pick`, chamar antes
    `mostrarTarefa(tarefa, \`Inclua à mão, na caixa do Flow, a imagem “${ref.entity_name}” (o id é conferido).\`)`.
  - Depois de `const preparo = await naAba(...)`:

```js
    const registrarMidias = async (lista) => {
      for (const a of lista || []) {
        await chamar(`/api/ponte/pacotes/tentativas/${tarefa.attempt_id}/midia-flow`, {
          json: { index: a.index, sha256: a.sha256, file_id: a.file_id, title: a.titulo || null, how: a.como },
        });
      }
    };
    if (!preparo.ok) {
      try { await registrarMidias(preparo.attached); } catch (e) { registrar(`${tarefa.file_prefix}: registro de mídia — ${e.message}`, "aviso"); }
      if (preparo.nao_localizada) {
        await eventoPacote(tarefa, "not_located", { not_located: preparo.nao_localizada, message: preparo.error });
        situacao(`${tarefa.file_prefix}: ${preparo.error}. Nada foi enviado; veja as saídas na Fila do Flow.`, "aviso");
        return;
      }
      await eventoPacote(tarefa, "error", { message: preparo.error || "Não consegui preparar a caixa do comando." });
      return;
    }
    await registrarMidias(preparo.attached);
```

  - O mapeamento de `anexos` vira
    `({ index: a.index, sha256: a.sha256, name: a.name, file_id: a.file_id, metodo: a.metodo, como: a.como, position: a.posicao, slot: a.slot })`.
  - Em `procurarPacote`, ao montar cada resultado para `relatar`, acrescentar `title` a partir de `r.novos`:
    `const titulos = Object.fromEntries((r.novos || []).map((n) => [n.key, n.titulo || null]));` e
    `title: titulos[key] ?? null`.
- [ ] **Passo 4: ver passar** o teste novo e `node --test scripts/tests/`, mais
  `npx vitest run tests/extensao-configuracao-painel.test.ts tests/extensao-configuracao-regressoes.test.ts`.
- [ ] **Passo 5: `node --check`** em `sidepanel.js`; versão `.22` no `manifest.json`; registro em `extensao/LEIA-ME.md`.
- [ ] **Passo 6: commit:** “Extensão .22: painel registra cada anexo (id do Flow), avisa “não localizada” e manda o título dos resultados”, mais o rodapé.

---

### Tarefa 12: Interface — cena, fila e tipos

**Arquivos:**
- Modificar:
  - `frontend/src/api/types.ts`, `frontend/src/api/client.ts`;
  - `frontend/src/pages/scene/ScenePage.tsx`;
  - `frontend/src/pages/library/AssetQueuePanel.tsx`.
- Testes: `frontend/tests/tela-da-cena.test.tsx`, `frontend/tests/fila-video.test.tsx`

**Interfaces:**
- Consome: as rotas das Tarefas 2, 3 e 7 e os campos das Tarefas 4 a 8.
- Produz:
  - `api.setVideoReferences(promptId, expectedRevision, referenceIds)`;
  - `api.listFlowMedia(projectId, sha256?)`;
  - `api.setFlowMediaPreferred(mediaId, note?)`;
  - `api.assetItemAction(runId, itemId, {action, index?, term?, expected_revision})`, que já existe, ganha os campos.

- [ ] **Passo 1: testes que falham.**
  - **`tela-da-cena.test.tsx`**, seguindo os *mocks* que o arquivo já usa:
    - com o quadro inicial aprovado e o roteiro com 2 imagens no elenco, a seção “Imagens que vão no vídeo (Elementos)”
      mostra 2 caixas desmarcadas e o texto “1 de 4 no Omni 1.1 Flash (o quadro inicial conta)”;
    - marcar uma chama `PUT /api/prompts/{id}/video-references` com `reference_ids: [id]`;
    - o quadro final aparece com o rótulo “opcional — só para vídeo em Frames”;
    - o botão do vídeo diz “Gerar vídeo no Flow (Elementos)” quando o pacote é de Elementos.
  - **`fila-video.test.tsx`:**
    - pacote com `video_mode: "Elementos"`: o seletor “Frames ou Elementos” some e aparece “Vídeo em Elementos (do pacote)”;
    - pacote com `video_mode: null` e `video_mode_origin: "sem_registro"` aparece com “modo não registrado (pacote
      anterior) — monte um pacote novo” e fica desabilitado;
    - item `blocked` com `recovery.not_located`:
      - mostra o motivo e os termos;
      - mostra os botões “Procurar de novo” (com um campo de termo), “Escolher no Flow”, “Subir uma cópia nova” e “Pular”;
      - “Procurar de novo” com o termo “Hooded figure” chama a ação `search_again` com `term`;
    - anexo `como: "reusada"` aparece como “reusada (id conferido)” e `como: "enviada"`, como “enviada (primeira vez)”.

  Escreva os testes com os mesmos auxiliares de *render* e *mock* de `fetch` do arquivo. Copie a estrutura de um teste
  vizinho e troque só os dados e as expectativas acima.
- [ ] **Passo 2: ver falhar.**
- [ ] **Passo 3: tipos e cliente.**
  - Em `types.ts`:
    - `FlowExport` ganha `video_mode?: "Frames" | "Elementos" | null` e `video_mode_origin?: "pacote" | "fila" |
      "filas_divergentes" | "sem_registro" | null`;
    - o item ganha `pinned_frames?: PinnedFrame[]`;
    - `PromptDependencies` ganha `video_reference_ids?: string[] | null`;
    - `Prompt` ganha `video_references: FlowReference[]`;
    - `AssetBridge` / `AssetRunItem` ganha `recovery?: {...} | null`;
    - `AssetItemAction` ganha `"search_again" | "allow_copy" | "manual_pick"`, com `index?` e `term?`;
    - `FlowMedia`, com os campos de `FlowMediaView`;
    - `PipelineScene.production` ganha `"aguarda_quadro"`;
    - o `kind` de `NextAction` ganha `"exportar_quadro"`.
  - Em `client.ts`, as três chamadas novas, no padrão das vizinhas.
- [ ] **Passo 4: `ScenePage.tsx`.**
  - `FRAMES[1].hint` passa a `"opcional — só para vídeo em Frames"`, e o texto da seção vira “Aprovado aqui, o quadro
    inicial é a referência principal do vídeo (Elementos)”.
  - Componente novo `VideoReferences`, dentro da seção de vídeo, para quando há quadro inicial aprovado:
    - lista as imagens do elenco do roteiro (`prompt.dependencies.cast[].references[]`) com caixa de marcar, marcadas
      conforme `video_reference_ids`;
    - mostra a contagem `${1 + marcadas} de ${confirmadas} no ${modelo}`, com `confirmadas` de
      `capabilities.find(c => c.key === "video-omni").confirmed_references`, e o aviso em vermelho quando passa;
    - ao marcar ou desmarcar, chama `api.setVideoReferences` e recarrega;
    - tem a nota “Mudar a escolha cria uma revisão nova do roteiro (aprove de novo).”
  - Nos rótulos do botão e da mensagem do vídeo, “(Frames)” passa a `(${videoPack.pack.video_mode ?? "modo não registrado"})`.
  - `PRODUCTION` ganha `aguarda_quadro: "Aguarda o quadro inicial aprovado"`.
  - Na seção de vídeo, com pacote atual:
    - `<details><summary>Texto do pacote (vai ao Flow sem mudança)</summary><pre data-testid="scene-video-text">{videoPack.item.text}</pre></details>`,
      em que a abertura de Elementos aparece como está;
    - logo abaixo, “Quadro fixado: {pin.export_code}/{pin.item_code} · {pin.decision} por {pin.decided_by}”.
  - Teste em `tela-da-cena.test.tsx`: o texto mostrado começa, depois do título, por “A primeira imagem anexada é o
    QUADRO INICIAL APROVADO”.
- [ ] **Passo 5: `AssetQueuePanel.tsx`.**
  - `videoDefault()` deixa de fixar `video_mode: "Frames"`; o modo vem do pacote escolhido
    (`pack.video_mode ?? null`).
  - O `<select aria-label="Frames ou Elementos">` sai. Em seu lugar, um texto: `Vídeo em ${pack.video_mode} (do pacote)`
    ou o aviso de modo não registrado, que desabilita “Criar a fila”.
  - `frameBlocked` passa a usar `(pack.video_mode === "Frames")` e o pacote fixado: um item sem `pinned_frames`
    aparece como bloqueado, com “pacote anterior sem versões fixadas: monte um pacote novo”.
  - Na lista de anexos de cada tentativa, `como` e um botão “Tornar preferida” para cada mídia do grupo, carregadas com
    `api.listFlowMedia(projectId, sha256)` sob demanda (`<details>`).
  - Item com `recovery?.not_located`:
    - mostra uma caixa com o motivo, os termos e as candidatas conferidas;
    - tem as quatro ações; “Procurar de novo” abre um `<input aria-label="Termo de busca no Flow">` opcional.
- [ ] **Passo 6: ver passar** os testes novos e rodar `npm run typecheck` e `npx vitest run`, a suíte inteira.
- [ ] **Passo 7: commit:** “Interface: imagens do vídeo por cena (com contagem), quadro final só para Frames, modo vindo do pacote, não localizada e mídias do Flow na fila”, mais o rodapé.

---

### Tarefa 13 (condicional): Inspeção só de leitura e releitura do título no editor

Só começa com a autorização de Coletex para **uma inspeção só de leitura** (nada gerado, nada enviado):
1. abrir no Flow uma imagem **gerada** (o editor `/edit/<id>`), clicar “Inspecionar” e voltar;
2. com um anexo qualquer na caixa, sem enviar, clicar “Inspecionar” e depois “Apagar comando”.

- **Se a inspeção mostrar o título no cabeçalho do editor:** implementar `AL_DIR_TITLE {edit_id}` (abre
  `/project/<p>/edit/<edit_id>`, lê o título e volta com `voltar()`), com teste no DOM simulado a partir da inspeção.
  “Procurar de novo”, com `edit_id` conhecido, usa o título lido como primeiro termo e atualiza `flow_media.flow_title`
  pela rota `midia-flow`.
- **Se a inspeção mostrar o botão de retirar um anexo:** trocar a reconstrução por retirada do anexo errado
  (`retirarAnexo(pos)`), mantendo a conferência completa antes do envio.
- **Sem inspeção:** nada desta tarefa entra; D5 e D6 continuam valendo e ficam registradas como pendências.

---

### Tarefa 14: Verificação final, cópia de dados e documentação

- [ ] **Passo 1: suítes completas.**
  - Backend: `cd backend && PATH="/c/ProgramData/chocolatey/bin:$PATH" .venv/Scripts/python.exe -m pytest -q`.
  - Interface: `cd frontend && npm run check`.
  - Painel: `node --test scripts/tests/`.
  - Anotar os números exatos. Uma falha não é declarada como “passou”.
- [ ] **Passo 2: Ruff** só nos arquivos Python tocados: `ruff format <lista>` e `ruff check <lista>`.
- [ ] **Passo 3: migração numa cópia dos dados reais.**
  - Criar `pesquisa/etapa1-reuso/copia-dados` com o procedimento das cópias anteriores: backup do SQLite + `projects/`.
    É uma pasta nova; nunca sobrescrever.
  - Contar as linhas do histórico no banco real **antes**.
  - Subir na porta 8797 com `ALTERLIFE_DATA_DIR` apontando para a cópia; a migração roda.
  - Conferir na cópia:
    - `flow_media`: os 9 grupos gerada → cópia têm `copy_of` e a gerada é a preferida;
    - a sala `1148bcad78…` tem 2 enviadas, e a mais antiga (`f4f7bf9e`) é a preferida;
    - o quadro final da cena 01 aparece com `7e18655f` (gerada, preferida) e `097b141c` (cópia);
    - os 17 pacotes de vídeo: 4 `Frames/fila` e 13 `sem_registro`;
    - nenhum manifesto mudou (comparar o `sha256` de `manifest_json` antes e depois).
  - Contar o histórico do banco real **depois**: o número tem de ser igual.
- [ ] **Passo 4: interface na cópia.**
  - Abrir na 8797 a tela de uma cena com quadro aprovado (cena 09).
  - Conferir a seção “Imagens que vão no vídeo” e o rótulo do quadro final.
  - Na Fila do Flow, conferir que o pacote antigo `b0e0a5` aparece com “Frames (das filas)” e bloqueado para fila nova.
  - Captura de tela no desktop e em tela menor.
  - **Sem** abrir o Flow.
- [ ] **Passo 5: documentação.**
  - `docs/STATUS.md`: seção da Etapa 1 com o que foi implementado, o que foi testado em simulação (números) e o que
    **não** foi observado no Flow (D5 e D6, se a Tarefa 13 não correu), mais o próximo passo.
  - `docs/planejamento/aprendizados-novela-inteira-2026-10-04.md`: marcar com evidência só os itens desta etapa;
    nenhum outro muda.
  - `extensao/LEIA-ME.md`: a versão .22.
- [ ] **Passo 6: commit** da documentação. **Sem push.**

**Critérios de aceite da etapa 1**, todos em simulação; o Flow real é uma etapa à parte:
1. **Imagem reusada:** uma imagem com mídia conhecida no projeto do Flow é anexada **sem subir**, e o id do anexo é
   conferido (Tarefas 6 e 10).
2. **Candidata errada:** nunca fica na caixa. Depois de 5, o item fica “não localizada nesta busca”, com motivo; nada
   sobe e nada é dado como perdido (Tarefas 7 e 10).
3. **Cópia nova:** só sobe com autorização registrada e entra no grupo como `enviada`, com `copy_of` (Tarefas 2, 6 e 7).
4. **Conferência antes do envio:** id, função e ordem de cada anexo; qualquer diferença impede o envio (Tarefa 6).
5. **Pacote de vídeo novo:** sai em Elementos, com o quadro A fixado (resultado, tentativa, decisão) e a abertura
   aprovada. Frames exige A e B fixados. Uma aprovação posterior deixa o pacote desatualizado e não troca a imagem
   (Tarefa 4).
6. **Pacotes e filas anteriores:** ficam como eram. O modo vem das filas, e os ambíguos são sinalizados (Tarefa 1).
7. **Imagens acima do confirmado:** bloqueiam e pedem escolha, sem retirar nada (Tarefas 4 e 5).
8. **Regressões preservadas:** 15, 16 e 18, com a suíte inteira passando.

---

## Sequência depois da etapa 1 (direção e reconciliação de 04/10/2026)

**Fontes:**
- `entrega-claude/DIRECAO-ROTEIRO-LAYOUT-AUTOMACAO-2026-10-04.md` (direção);
- `entrega-claude/RECONCILIACAO-CONTEXTO-APRENDIZADOS-PESQUISA-2026-10-04.md` (20 aprendizados, pesquisa do
  Antigravity, decisões anteriores).

Cada etapa abaixo terá **desenho e plano próprios**. Nada daqui é implementado nesta etapa. Simplificar é apresentar
melhor, sem perder dado.

**Etapa 2 — mapa do roteiro e da jornada** (com as cenas existentes; a cena 07 é o caso de revisão; nenhuma mídia nova):
- Matriz **campo atual → origem → lugar na interface → uso pela automação/agente**.
- Lacunas da direção de cena:
  - função na história;
  - situação inicial, ação e situação final;
  - por personagem: objetivo, emoção, subtexto, expressão, olhar, gesto, postura e reação;
  - continuidade;
  - falas e política de áudio;
  - câmera;
  - dúvidas e evidências.
- Decisões anteriores que entram no desenho:
  - valores **não informado / não verificado / não se aplica**;
  - observação × interpretação × escolha criativa;
  - identidade persistente × aparência × estado de atuação;
  - expressão legível conforme o plano;
  - revisão automática com evidência por critério;
  - falhas recorrentes por personagem e tipo de geração;
  - texto por operação a partir do roteiro completo.
- **Aprendizados de destino:**
  - **6** (continuidade de cenário e luz entre cenas);
  - **8** (correção da leitura volta à transcrição);
  - **11** (nomes equivalentes como sugestão revisável);
  - **12** (conflito entre glossário e áudio por cena);
  - **14** (ficha criada a partir da leitura, sem aprovar sozinha);
  - **17** (referência pela aparência mais próxima).
- **Pesquisa (manual do Antigravity, com os limites da reconciliação):**
  - roteirista, planejador de tomadas e compilador como responsabilidades, não como três agentes;
  - bíblia de personagens e locais = Biblioteca existente;
  - ação central e estados inicial e final sem igualdade literal em todo corte;
  - Last-Frame Chain opcional, que **não** reinstala o quadro B obrigatório.
- **Afirmações recusadas como regra:**
  - 512×768 não é 9:16;
  - 6–8 passos não estão validados;
  - o “fix definitivo” do fundo cinza é hipótese;
  - cotas narrativas configuráveis;
  - “8k” e “identity-lock” não garantem nada;
  - Omni ≠ Veo;
  - o Colab fica suspenso.

**Etapa 3 — visão geral do roteiro e área de trabalho da cena:**
- Lista lateral, área central conforme a tarefa, detalhes em seções nomeadas e próxima ação com o bloqueio junto.
- Tentativa selecionada com miniatura, versão, estado e autoria (o caso da cena 07 sem rosto ou bigode aprovada por engano).
- Protótipo com conteúdo real: uma cena pronta, uma com referências pendentes e uma com erro ou recusa.
- Conferido renderizado no desktop e em tela menor.

**Etapa 4 — fatia implementada** de roteiro e organização da cena, reusando contratos e serviços e preservando o
histórico.

**Etapa 5 — políticas e retomada da automação, com ou sem agente:**
- Permissão de executar separada de permissão de aprovar.
- Revisão por cena, por lote ou delegada, com critérios, orçamento e revogação.
- Serviços e ferramentas para as ações comuns, sem JSON improvisado (aprendizado **9**).
- Pendências da fila:
  - recusa de vídeo como falha explicável, sem repetir o envio incerto (**20**);
  - fila terminada que se encerra (**2**);
  - conexão × escuta visíveis (**3**);
  - exceção de um item sem confundir os demais.
- Recusa por política: registrar o motivo e oferecer composição alternativa legítima, sem prometer aceite nem contornar
  a política (**19**).
- Áudio:
  - critérios de fala e sincronia conforme o áudio usado (**4**);
  - a mesma política na importação manual e na automática (**5**).
- Montagem: exportação final 720p no estúdio, ligada à versão da linha do tempo (**1**).
- Leitura e evidências: folha de quadros com ids e instantes (**7**); ids resolvidos para preenchimento (**13**).
- Histórico: reimportar o mesmo conteúdo informa o vínculo existente (**10**). A `flow_media` desta etapa já registra
  mídia por conteúdo e serve de base.
- Testes primeiro sem envio real. Geração real é etapa separada, por decisão de Coletex.

**Regressões a preservar em todas as etapas:** 15, 16 e 18.

**Pendências antigas** (cartaz, validações Windows, “Corrigir no Flow”, *bypass*): cada uma é classificada, por decisão
explícita, como concluída, substituída, adiada ou descartada, com a justificativa. Nada é apagado por causa de mudança
de layout.

**Registro de cada entrega:** implementado · verificado em simulação · observado no Flow · aceito artisticamente.
