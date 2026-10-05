# Esteira da obra autoral — plano de implementação (05/10/2026)

> **Para quem executar:** use `superpowers:executing-plans` tarefa por tarefa, num worktree criado com
> `superpowers:using-git-worktrees`. Os passos usam caixas (`- [ ]`) para acompanhar.

**Estado: plano, não implementado, aguarda autorização de Coletex.** Especificação: `lacuna-esteira-autoral-2026-10-05.md`.
Base: `main` em `73650d9` (Fase 1 autoral integrada e aplicada ao principal, banco v33).

**Objetivo:** a Esteira acompanha a cena da obra autoral do roteiro autoral aprovado até “pacote pronto para gerar”,
com o próximo passo certo em cada situação, sem inventar conteúdo nem aprovar sozinha.

**Arquitetura:**
- Em `pipeline/service.py`, a obra autoral troca só a **origem**: no lugar da leitura aceita entra o roteiro autoral
  aprovado (`origin_kind = "autoral"`).
- Título, Biblioteca, Imagens, Prompt, Aprovação e Produção continuam nos mecanismos de hoje, com três ajustes de
  Prompt e um aviso na Biblioteca, só na obra autoral.
- As regras da origem ficam num arquivo novo e pequeno, `pipeline/authored.py`, que só lê. A execução em lote
  (`run_pipeline`) não muda: as ações de leitura nunca são oferecidas na obra autoral.

**Tecnologia:** FastAPI + SQLite (Python 3.14, venv em `backend/.venv`), React 19 + Vitest, Playwright 1.63 (venv) no
ensaio.

## Restrições globais

- Interface e mensagens em português do Brasil.
- Em projeto com vídeo, a Esteira fica **idêntica**: mesma saída de `build_pipeline` para todos os projetos com vídeo
  da cópia, e os testes atuais sem mudança.
- Nenhuma etapa inventa conteúdo nem aprova sozinha. Proposta pendente e decisão ficam com a pessoa ou com o agente
  delegado.
- Sem geração, sem Flow, sem chamadas pagas e sem push. Pacotes só simulados; o quadro A do ensaio é uma imagem
  sintética importada.
- Nada no banco principal: o ensaio usa uma cópia nova dos dados na 8797. A integração e a aplicação seguem a política
  (ramo → aceite → `main`). Esta fase não tem migração.
- Decisões dos ensaios ficam registradas como “agente, ensaio técnico” e nunca são atribuídas a Coletex.
- Formatar com ruff e prettier **só os arquivos tocados**: há arquivos sem formatação na `main`.
- Código Python com `\` vai por Edit/Write, nunca por heredoc no Bash.
- Registrar o método em `docs/metodo-execucao-e-skills/projetos/obra-autoral-piloto.md`: etapa, ferramentas, skills
  realmente usadas, falhas e correções, ponto de retomada.

## Decisões para Coletex (junto com a autorização)

| # | Decisão | Recomendação | Por quê |
|---|---|---|---|
| D-E1 | Onde decidir a proposta “pelo roteiro autoral”, que surge quando alguém editou um campo do roteiro de produção à mão | Na página **Prompts**, como hoje: a Esteira mostra a proposta e os campos, trava a cena e leva até lá | A página Prompts já compara e aceita ou descarta. Uma ação nova na Esteira duplicaria essa decisão. |
| D-E2 | Quando uma fonte do roteiro aprovado mudou, o que trava | Travam só as **cenas que citam o item**, e só se o item mudou de texto (outra revisão), saiu da Biblioteca ou deixou de estar aprovado. Item que **passou a aprovado** (ou foi aprovado de novo) é aviso | As fontes guardam também o estado. Sem esta regra, aprovar um item no conjunto desatualizaria o roteiro que o cita, e cada aprovação pediria uma renovação. |
| D-E3 | Esteira pelo agente | Pela instância de agente (REST da Esteira com `actor_kind = agent`), como hoje. O MCP continua sendo usado para cadastrar itens, propor o roteiro e ler | O MCP não tem ferramenta da Esteira. Criar uma é outro recorte. |

**Fora deste recorte:**
- Fase 2 (montagem e exportação);
- R-1 (aprovar a leitura da referência) e R-2 (escolher a história);
- ferramenta da Esteira no MCP;
- renovar as fontes pela Esteira (continua na página Roteiro autoral);
- gerar mídia.

## Mapa de arquivos

| Arquivo | Mudança | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/authored/script.py` | modificar (função nova no fim da seção “leitura”) | `approved_changes`: fontes da revisão aprovada que mudaram |
| `backend/src/alterlife/pipeline/authored.py` | criar | Origem da obra autoral: revisão aprovada, mudanças por cena (D-E2), avisos; itens sem aprovação; campos do roteiro vazios |
| `backend/src/alterlife/pipeline/service.py` | modificar | Trilha autoral em `build_pipeline` (origem, aviso na Biblioteca, três ramos de Prompt) |
| `backend/tests/test_obra_autoral_esteira.py` | criar | Testes da trilha autoral |
| `backend/tests/test_obra_autoral_consumidores.py:163-171` | modificar | O teste do encaminhamento provisório passa a esperar a origem nova |
| `frontend/src/pages/pipeline/shared.tsx:44-50` | modificar | `areaLink` leva a área `roteiro` à página do Roteiro |
| `frontend/tests/esteira.test.tsx` | modificar (novo `it`) | Link do Roteiro autoral e cena autoral travada na origem |
| `pesquisa/esteira-autoral-<data>/` | criar | Cópia, comparação da Esteira com vídeo, ensaios, capturas, relatório |

---

### Tarefa 1: origem da obra autoral (roteiro aprovado, mudanças das fontes, revisão proposta)

**Arquivos:**
- Criar: `backend/src/alterlife/pipeline/authored.py`
- Modificar: `backend/src/alterlife/authored/script.py` (depois de `script_view`, linha ~172)
- Modificar: `backend/src/alterlife/pipeline/service.py:697-777`
- Criar: `backend/tests/test_obra_autoral_esteira.py`
- Modificar: `backend/tests/test_obra_autoral_consumidores.py:163-171`

**Interfaces:**
- Usa: `script_rows`, `_revision`, `_recorded_changes`, `script_view_in` (`authored/script.py`); `AuthoredSourceChange`,
  `AuthoredScriptRevision`, `PlannedScene` (`domain/authored.py`); `BlockView.scene_key` (`domain/models.py:387`).
- Produz:
  - `approved_changes(conn, project_id) -> list[AuthoredSourceChange]`;
  - `load_origin(conn, project_id) -> AuthoredOrigin`;
  - `origin_state(origin, scene_key) -> OriginState`, em que `OriginState` tem `status` (`"ok"` ou `"bloqueado"`),
    `summary`, `details`, `warnings` e `why`;
  - `unapproved_items(cast) -> list[str]` e `script_gaps(prompt) -> list[str]`, usadas na Tarefa 2.

- [ ] **Passo 0: worktree e linha de base**

Com a skill `superpowers:using-git-worktrees`: worktree em
`C:\Users\Coletex\Desktop\AlterLife Studio\worktrees\esteira-autoral`, ramo `claude/esteira-autoral`, a partir de
`main`. Linha de base numa árvore congelada (`git archive main | tar -x -C <pasta>`). Rodar a suíte inteira e guardar
a saída em `pesquisa/esteira-autoral-<data>/linha-de-base-backend.txt`.

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
Expected: tudo passa (807 na `main` de 05/10).

- [ ] **Passo 1: escrever os testes que falham**

Criar `backend/tests/test_obra_autoral_esteira.py`:

```python
"""Esteira da obra autoral (plano da Esteira autoral, 05/10/2026): a cena vem do roteiro autoral APROVADO; Biblioteca,
imagens, prompt, aprovação e produção pelos mecanismos de hoje. Nada é gerado; pacotes só simulados (quadro A por
imagem sintética importada)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityPatch, ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    library_view,
    record_library_decision,
    update_entity,
    upload_reference_image,
)
from obra_autoral_apoio import blocos, cena, cenas_atuais, decidir, elenco, projeto_vazio, propor

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _com_imagens(db, store, e) -> None:
    """Imagem aprovada para os itens das cenas de exemplo (na aparência usada), como no ponto 4 da Fase 1."""
    from test_biblioteca import png

    cor = 10
    for key, variant in (("framboesa", "aluna"), ("melancia", None), ("entrada", "manha"), ("caixa", None)):
        cor += 30
        asset = upload_reference_image(
            db, store, e.project_id, png(64, 64, (cor, 80, 120)), f"{key}.png", "Coletex"
        ).asset
        ref = attach_reference(db, store, e.ids[key], ReferenceAttach(
            asset_id=asset.id, variant_id=e.variants.get(variant) if variant else None, caption=key), "Coletex")  # fmt: skip
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )


def _rev(db, store, project_id: str, entity_id: str) -> int:
    return next(x for x in library_view(db, store, project_id).entities if x.id == entity_id).revision


@pytest.fixture
def obra(db, store):
    """c01 cita a caixa de bolo; c02 não cita (para conferir que a mudança de uma fonte só trava quem a cita)."""
    e = elenco(db, store, projeto_vazio(db))
    _com_imagens(db, store, e)
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6, [("Oi.", 1, 2)]),
                   cena(e, "A mãe entrega a caixa", 4, props=[])])  # fmt: skip
    decidir(db, e.project_id)
    return e


def _scene(client, db, project_id: str, key: str) -> dict:
    block_id = blocos(db, project_id)[key]["id"]
    view = client.get(f"/api/projects/{project_id}/pipeline").json()
    return next(s for s in view["scenes"] if s["block_id"] == block_id)


def _stage(scene: dict, key: str) -> dict:
    return next(s for s in scene["stages"] if s["key"] == key)


def _run(client, project_id: str, scene: dict) -> dict:
    out = client.post(
        f"/api/projects/{project_id}/pipeline/run",
        json={"block_ids": [scene["block_id"]], "expected": {scene["block_id"]: scene["next"]["kind"]}},
    )
    assert out.status_code == 200, out.text
    return out.json()


def test_origem_e_o_roteiro_autoral_aprovado(client, db, obra) -> None:
    scene = _scene(client, db, obra.project_id, "c01")
    origem = scene["stages"][0]
    assert (origem["key"], origem["label"], origem["status"], origem["area"]) == (
        "leitura", "Roteiro autoral", "ok", "roteiro"
    )  # fmt: skip
    assert origem["summary"].startswith("Roteiro autoral aprovado (rev. 1")
    titulo = _stage(scene, "titulo")
    assert titulo["status"] == "ok" and titulo["summary"] == "Framboesa esconde a mãe"
    assert [s["key"] for s in scene["stages"]][:3] == ["leitura", "titulo", "biblioteca"]


def test_revisao_proposta_nao_vale_ate_aprovar(client, db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[0]["title"] = "Título novo ainda não aprovado"
    propor(db, obra, scenes)
    scene = _scene(client, db, obra.project_id, "c01")
    assert _stage(scene, "titulo")["summary"] == "Framboesa esconde a mãe"
    assert any("Revisão 2 proposta" in w for w in scene["stages"][0]["warnings"])


def test_fonte_que_mudou_de_texto_trava_so_a_cena_que_a_cita(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, obra.project_id, caixa),
                  EntityPatch(identity_spec="Caixa de papelão com laço azul."), "Coletex")  # fmt: skip
    c01 = _scene(client, db, obra.project_id, "c01")
    origem = c01["stages"][0]
    assert origem["status"] == "bloqueado" and "renove as fontes" in origem["summary"]
    assert any("Caixa de bolo" in d for d in origem["details"])
    assert c01["next"] is None and "Renove as fontes" in c01["blocker"]
    assert {s["status"] for s in c01["stages"][1:]} == {"espera"}
    c02 = _scene(client, db, obra.project_id, "c02")
    assert c02["stages"][0]["status"] == "ok"  # não cita a caixa

    # Renovar as fontes (mesmo texto) e aprovar destrava; a Esteira não renova sozinha.
    propor(db, obra, cenas_atuais(authored.script_view(db, obra.project_id)))
    decidir(db, obra.project_id)
    c01 = _scene(client, db, obra.project_id, "c01")
    assert c01["stages"][0]["status"] == "ok"
```

Em `backend/tests/test_obra_autoral_consumidores.py`, trocar o fim de `test_esteira_da_obra_autoral_nao_pede_leitura`
(linhas 168-171):

```python
    for scene in view.scenes:
        first = scene.stages[0]
        assert first.label == "Roteiro autoral" and "leia pelo MCP" not in first.summary
        assert first.summary.startswith("Roteiro autoral aprovado (rev. 1")
```

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py`
Expected: os 3 testes novos e `test_esteira_da_obra_autoral_nao_pede_leitura` falham. A origem ainda diz “A Esteira
ainda não acompanha a obra autoral”.

- [ ] **Passo 3: implementar**

Em `backend/src/alterlife/authored/script.py`, logo depois de `script_view`:

```python
def approved_changes(conn: sqlite3.Connection, project_id: str) -> list[AuthoredSourceChange]:
    """Fontes da revisão APROVADA mais nova que mudaram desde a aprovação (a Esteira segue a revisão aprovada)."""
    row = next((r for r in script_rows(conn, project_id) if r["status"] == "approved"), None)
    return _recorded_changes(conn, project_id, _revision(row).sources) if row is not None else []
```

Conferir que `AuthoredSourceChange` já está importado no topo do arquivo (é usado em `source_changes`).

Criar `backend/src/alterlife/pipeline/authored.py`:

```python
"""Trilha da Esteira para a obra autoral (``origin_kind = "autoral"``): a cena vem do roteiro autoral APROVADO, não de
uma leitura. Só lê: não grava, não renova e não aprova nada.

Regras (plano da Esteira autoral, D-E1 a D-E3):
- vale a revisão aprovada; uma revisão proposta depois dela é aviso até ser aprovada;
- fonte do roteiro aprovado que mudou de texto (outra revisão), saiu da Biblioteca ou deixou de estar aprovada trava
  as cenas que citam o item: renovar as fontes no Roteiro autoral e aprovar (D-E2);
- fonte que só passou a aprovada (ou foi aprovada de novo) é aviso: aprovar o item no conjunto não pode travar o
  roteiro que o cita;
- Ação e Câmera vêm do roteiro autoral (D-P3): vazias, a cena volta ao Roteiro, sem pergunta de direção na Esteira.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from ..authored.script import approved_changes, script_view_in
from ..domain.authored import AuthoredScriptRevision, AuthoredSourceChange, PlannedScene

SCRIPT_FIELDS = ("action", "camera")  # vêm do roteiro autoral; Identidade e Estilo vêm das fichas


@dataclass(frozen=True)
class AuthoredOrigin:
    approved: AuthoredScriptRevision | None
    proposed: int | None  # revisão proposta depois da aprovada, aguardando decisão
    changes: list[AuthoredSourceChange]
    states: dict[str, str | None]  # ref_id (item ou aparência) → estado de agora

    def scene(self, key: str | None) -> PlannedScene | None:
        if self.approved is None or key is None:
            return None
        return next((s for s in self.approved.scenes if s.key == key), None)


@dataclass(frozen=True)
class OriginState:
    status: str  # "ok" | "bloqueado"
    summary: str
    details: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    why: str | None = None


def load_origin(conn: sqlite3.Connection, project_id: str) -> AuthoredOrigin:
    view = script_view_in(conn, project_id)
    current = view.current
    proposed = current.revision if current is not None and current.status == "proposed" else None
    states = {s.ref_id: s.state for s in view.current_sources}
    return AuthoredOrigin(view.approved, proposed, approved_changes(conn, project_id), states)


def blocks_scene(change: AuthoredSourceChange, states: dict[str, str | None]) -> bool:
    """D-E2: mudança de estado só trava se o item deixou de estar aprovado; o resto (revisão, retirado) trava."""
    if change.kind == "estado":
        return states.get(change.ref_id) != "approved"
    return True


def origin_state(origin: AuthoredOrigin, scene_key: str | None) -> OriginState:
    scene = origin.scene(scene_key)
    if scene is None or origin.approved is None:
        why = "Cena fora do roteiro autoral aprovado: confira o Roteiro autoral"
        return OriginState("bloqueado", why, why=why)
    rev = origin.approved
    refs = [*scene.cast, *scene.props, *([scene.setting] if scene.setting else [])]
    cited = {r.entity_id for r in refs} | {r.variant_id for r in refs if r.variant_id}
    mine = [c for c in origin.changes if c.ref_id in cited]
    stop = [c for c in mine if blocks_scene(c, origin.states)]
    if stop:
        return OriginState(
            "bloqueado",
            f"Fontes da cena mudaram desde a aprovação (rev. {rev.revision}): renove as fontes no Roteiro autoral",
            details=[c.message for c in stop],
            why="Roteiro autoral: " + " ".join(c.message for c in stop[:3])
            + " Renove as fontes (mesmo texto) e aprove, ou ajuste a cena.",
        )
    warnings = [c.message for c in mine]
    if origin.proposed is not None:
        warnings.append(
            f"Revisão {origin.proposed} proposta aguardando decisão no Roteiro autoral; a Esteira segue a rev. "
            f"{rev.revision}."
        )
    who = f", decidido por {rev.decided_by}" if rev.decided_by else ""
    return OriginState("ok", f"Roteiro autoral aprovado (rev. {rev.revision}{who})", warnings=warnings)


def unapproved_items(cast) -> list[str]:
    """Itens da cena ainda sem aprovação: entram na aprovação em conjunto (a Esteira não aprova sozinha)."""
    out = []
    for m in cast:
        if getattr(m.entity_state, "value", m.entity_state) != "approved":
            out.append(f"{m.name}: cadastro ainda sem aprovação — vai na aprovação em conjunto.")
        if m.variant_id and getattr(m.variant_state, "value", m.variant_state) != "approved":
            out.append(f"{m.name} [{m.variant_name}]: aparência ainda sem aprovação — vai na aprovação em conjunto.")
    return out


def script_gaps(prompt) -> list[str]:
    """Campos do roteiro de produção que vêm do roteiro autoral e estão vazios."""
    return [name for name in SCRIPT_FIELDS if not getattr(prompt.fields, name).strip()]
```

Em `backend/src/alterlife/pipeline/service.py`:

1. Importar, junto dos outros imports relativos:

```python
from .authored import load_origin, origin_state, script_gaps, unapproved_items
```

2. Em `build_pipeline`, logo depois do bloco `with db.read() as conn:` que carrega `decisions` e `ptitles`:

```python
    authored = ws.project.origin_kind == "autoral"
    if authored:
        with db.read() as conn:
            origin = load_origin(conn, project_id)
```

3. Trocar o ramo `elif ws.project.origin_kind == "autoral":` inteiro (linhas 759-777, o encaminhamento provisório)
   por:

```python
        elif authored:
            # Obra autoral: a cena vem do roteiro autoral aprovado (não há leitura). Daqui em diante valem os
            # mecanismos de hoje (plano da Esteira autoral).
            state = origin_state(origin, block.scene_key)
            push(Stage(key="leitura", label="Roteiro autoral", status=state.status, area="roteiro",  # type: ignore[arg-type]
                       summary=state.summary, details=state.details, warnings=state.warnings), None, state.why)  # fmt: skip
            if state.status != "ok":
                for key, label in (("titulo", "Título"), ("biblioteca", "Biblioteca"), ("prompt", "Prompt"),
                                   ("aprovacao", "Aprovação"), ("producao", "Produção")):  # fmt: skip
                    stages.append(Stage(key=key, label=label, status="espera", summary="Depende do roteiro autoral"))  # type: ignore[arg-type]
                scenes.append(SceneView(block_id=block.id, position=block.position, title=block.title,
                                        production_title=ptitles[block.id], start_us=block.source_start_us,
                                        end_us=block.source_end_us, stages=stages, blocker=track.blocker, next=None,
                                        production="sem_pacote"))  # fmt: skip
                continue
```

O título não muda: na obra autoral, `title_proposals` não tem nada, e o ramo `else` de “2. Título” já mostra
`ptitles[block.id]`, que é o título do roteiro autoral.

- [ ] **Passo 4: rodar e ver passar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py tests/test_esteira.py`
Expected: PASS em todos. `test_esteira.py` sem mudança.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd backend && .venv/Scripts/python.exe -m ruff format src/alterlife/pipeline/authored.py tests/test_obra_autoral_esteira.py
.venv/Scripts/python.exe -m ruff check src/alterlife/pipeline/authored.py src/alterlife/pipeline/service.py src/alterlife/authored/script.py tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py
git add src/alterlife/pipeline/authored.py src/alterlife/pipeline/service.py src/alterlife/authored/script.py tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py
git commit -m "Esteira autoral: origem pelo roteiro autoral aprovado, fontes que mudaram travam só quem as cita (D-E2)"
```

`service.py` e `script.py` não passam por `ruff format` (podem estar sem formatação na `main`); só por `ruff check`.

---

### Tarefa 2: Biblioteca e Prompt na obra autoral, e o percurso até “pacote pronto”

**Arquivos:**
- Modificar: `backend/src/alterlife/pipeline/service.py`. Na seção “3. Biblioteca”, o ramo `else` final (linhas
  ~877-879). Na seção “4. Prompt”, as linhas ~886-950.
- Modificar: `backend/tests/test_obra_autoral_esteira.py`

**Interfaces:**
- Usa: `unapproved_items(cast)` e `script_gaps(prompt)` (Tarefa 1); `prompts.AUTHORED_AGENT`
  (`prompts/service.py:106`); `ProposalView.agent` (`domain/prompts.py:492`); `quadro_aprovado.aprovar_quadro_montado`.
- Produz: nenhuma interface nova; a Esteira autoral fica completa para o ensaio (Tarefa 4).

- [ ] **Passo 1: escrever os testes que falham**

Acrescentar a `backend/tests/test_obra_autoral_esteira.py`:

```python
LEITURA = {"aplicar_titulo", "aplicar_adaptacao", "aplicar_biblioteca", "propor_prompt", "aceitar_proposta"}


def test_percurso_do_roteiro_aprovado_ao_pacote_pronto(client, db, obra) -> None:
    from quadro_aprovado import aprovar_quadro_montado

    scene = _scene(client, db, obra.project_id, "c01")
    assert _stage(scene, "biblioteca")["status"] == "ok" and _stage(scene, "imagens")["status"] == "ok"
    seen = []
    for _ in range(8):
        scene = _scene(client, db, obra.project_id, "c01")
        if scene["next"] is None:
            break
        seen.append(scene["next"]["kind"])
        result = _run(client, obra.project_id, scene)
        assert all(step["ok"] for step in result["steps"]), result
    assert seen[0] == "aprovar_conjunto" and seen[-1] == "exportar_quadro" and not LEITURA & set(seen)
    assert scene["production"] == "aguarda_quadro" and scene["next"] is None
    aprovar_quadro_montado(client, obra.project_id, scene["block_id"])  # imagem sintética; nada é gerado
    scene = _scene(client, db, obra.project_id, "c01")
    assert scene["next"]["kind"] == "exportar"
    assert all(step["ok"] for step in _run(client, obra.project_id, scene)["steps"])
    scene = _scene(client, db, obra.project_id, "c01")
    assert scene["production"] == "pacote_pronto" and "ainda não gerado" in scene["stages"][-1]["summary"]


def test_item_sem_aprovacao_vai_ao_conjunto_e_aprovar_nao_trava_a_origem(client, db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    _com_imagens(db, store, e)
    caixa = e.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, e.project_id, caixa),
                  EntityPatch(identity_spec="Caixa de papelão com laço azul."), "Coletex")  # fmt: skip
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6)])  # a fonte gravada: caixa sem aprovação
    decidir(db, e.project_id)
    scene = _scene(client, db, e.project_id, "c01")
    assert any("Caixa de bolo: cadastro ainda sem aprovação" in w for w in _stage(scene, "biblioteca")["warnings"])
    assert scene["next"]["kind"] == "aprovar_conjunto"
    assert any("Caixa de bolo" in line for line in scene["next"]["summary"])
    _run(client, e.project_id, scene)
    scene = _scene(client, db, e.project_id, "c01")
    origem = scene["stages"][0]
    assert origem["status"] == "ok"  # passar a aprovado é aviso, não trava (D-E2)
    assert any("Caixa de bolo" in w for w in origem["warnings"])


def test_proposta_pelo_roteiro_autoral_aparece_para_decidir_em_prompts(client, db, obra) -> None:
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.prompts import service as prompts
    from obra_autoral_apoio import roteiros

    p = roteiros(db, obra.project_id)["c02"]
    prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(camera="Close no rosto da mãe (direção)."))
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["camera"] = "Plano aberto."
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    scene = _scene(client, db, obra.project_id, "c02")
    prompt = _stage(scene, "prompt")
    assert prompt["status"] == "bloqueado" and prompt["area"] == "prompts"
    assert prompt["summary"].startswith("Proposta pelo roteiro autoral por decidir")
    assert any("Câmera" in d for d in prompt["details"])
    assert scene["next"] is None and "página Prompts" in scene["blocker"]
    assert roteiros(db, obra.project_id)["c02"].fields.camera == "Close no rosto da mãe (direção)."  # nada sobrescrito


def test_camera_vazia_volta_ao_roteiro_autoral_sem_pergunta_de_direcao(client, db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[0]["camera"] = ""
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    scene = _scene(client, db, obra.project_id, "c01")
    prompt = _stage(scene, "prompt")
    assert prompt["status"] == "bloqueado" and prompt["area"] == "roteiro" and "Câmera" in prompt["summary"]
    assert scene["next"] is None and "Roteiro autoral" in scene["blocker"]
    assert not [c for c in scene["choices"] if c["kind"] == "campo" and c["key"] == "camera"]
```

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py`
Expected: o aviso da Biblioteca, a proposta e a câmera vazia falham. Hoje a proposta cai em “de outra origem” e a
câmera vazia vira escolha “campo”. O percurso pode passar já com a Tarefa 1; se passar, fica como regressão.

- [ ] **Passo 3: implementar**

Em `pipeline/service.py`, seção “3”, trocar o ramo `else` final da Biblioteca:

```python
        else:
            push(Stage(key="biblioteca", label="Biblioteca", status="ok", summary="Elenco vinculado", details=[cast_line],
                       warnings=[*missing, *(unapproved_items(cast) if authored else [])], area="biblioteca"))  # fmt: skip
```

Na seção “4”, logo depois de `others = [...]`, acrescentar:

```python
        authored_pending = [p for p in others if p.agent == prompts.AUTHORED_AGENT] if authored else []
        gaps = script_gaps(prompt) if authored and prompt is not None else []
```

e trocar a cadeia `if prompt is None: … elif others:` por esta, mantendo o `else:` final como está:

```python
        if prompt is None and authored:
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="roteiro",
                       summary="Sem roteiro de produção: ele nasce da aprovação do roteiro autoral"))  # fmt: skip
        elif prompt is None:
            push(Stage(key="prompt", label="Prompt", status="pronto", summary="Sem prompt", area="prompts"),
                 NextAction(kind="propor_prompt", stage="prompt", label="Criar o prompt pela leitura",
                            summary=["Prompt novo com Ação e Falas da leitura e Identidade e Estilo das fichas"]))  # fmt: skip
        elif current_reading:
            # (corpo atual, sem mudança)
        elif "dependencies" in kinds or (new_images := _new_images(prompt, cast)):
            # (corpo atual, sem mudança)
        elif authored_pending:
            p = authored_pending[0]
            names = ", ".join(FIELD_LABELS.get(f, "Duração planejada" if f == "planned_duration_us" else f)
                              for f in p.fields)  # fmt: skip
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="prompts",
                       summary="Proposta pelo roteiro autoral por decidir (campo editado na direção)",
                       details=[f"Campos: {names} (proposta {p.id[:8]})",
                                "Compare e aceite ou descarte na página Prompts: nada foi sobrescrito."],
                       warnings=p_warn),
                 None, f"Prompt: decida na página Prompts a proposta pelo roteiro autoral ({names})")  # fmt: skip
        elif gaps:
            names = ", ".join(FIELD_LABELS[g] for g in gaps)
            push(Stage(key="prompt", label="Prompt", status="bloqueado", area="roteiro",
                       summary=f"{names} vazia(s) no roteiro autoral", warnings=p_warn),
                 None, f"Prompt: complete {names} da cena no Roteiro autoral (fonte da verdade, D-P3)")  # fmt: skip
        elif needs_reading and not authored:
            # (corpo atual, sem mudança)
        elif others:
            # (corpo atual, sem mudança)
        else:
            # (corpo atual, sem mudança)
```

Os ramos marcados “sem mudança” ficam exatamente como estão hoje: só se acrescentam as condições `authored`.
`needs_reading` deixa de valer na obra autoral porque não há leitura: Ação vazia cai em `gaps`.

- [ ] **Passo 4: rodar e ver passar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py tests/test_esteira.py tests/test_obra_autoral_consumidores.py`
Expected: PASS.

- [ ] **Passo 5: suíte inteira e commit**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
Expected: tudo passa (linha de base + 7 novos). Rodar sem editar a árvore enquanto a suíte roda.

```bash
cd backend && .venv/Scripts/python.exe -m ruff format tests/test_obra_autoral_esteira.py
.venv/Scripts/python.exe -m ruff check src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py
git add src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py
git commit -m "Esteira autoral: itens sem aprovação no conjunto, proposta pelo roteiro autoral e campos do roteiro vazios"
```

---

### Tarefa 3: interface — a etapa do Roteiro autoral leva à página do Roteiro

**Arquivos:**
- Modificar: `frontend/src/pages/pipeline/shared.tsx:44-50`
- Modificar: `frontend/tests/esteira.test.tsx` (novo `it` no `describe` existente)

**Interfaces:**
- Usa: `paths.script(id)` (`frontend/src/navigation.tsx:129`).
- Produz: `areaLink(projectId, "roteiro")` → `#/projeto/<id>/roteiro`.

A tela da cena (`sceneLogic.ts:targetFor`) e o lote (`packMates`) já leem `stages[0].status === "ok"`. Com a origem
“ok”, a cena autoral passa a ter próximo passo sem mudança neles.

- [ ] **Passo 1: escrever o teste que falha**

Em `frontend/tests/esteira.test.tsx`, importar `areaLink` de `../src/pages/pipeline/shared` e acrescentar ao
`describe("esteira por cena")`:

```tsx
  it("obra autoral: a etapa do Roteiro autoral leva ao Roteiro e o motivo do bloqueio aparece", async () => {
    expect(areaLink(PROJECT, "roteiro")).toBe(paths.script(PROJECT));
    const authored = scene({
      block_id: "b1", position: 1, title: "Framboesa esconde a mãe",
      stages: [
        { key: "leitura", label: "Roteiro autoral", status: "bloqueado", area: "roteiro", summary: "Fontes da cena mudaram desde a aprovação (rev. 1): renove as fontes no Roteiro autoral", details: ["Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1)."], warnings: [] },
        { key: "titulo", label: "Título", status: "espera", summary: "Depende do roteiro autoral", details: [], warnings: [] },
      ],
      blocker: "Roteiro autoral: Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1). Renove as fontes (mesmo texto) e aprove, ou ajuste a cena.",
    });
    mockPage(view([authored]));
    renderApp(<PipelinePage projectId={PROJECT} />);
    const card = await screen.findByTestId("pipeline-scene");
    expect(within(card).getByTestId("pipeline-blocker")).toHaveTextContent("Renove as fontes");
    // o link fica dentro de “Etapas em detalhe” (<details> fechado): procurar pelo texto, não pelo papel acessível
    expect(within(card).getByText("abrir").closest("a")).toHaveAttribute("href", paths.script(PROJECT));
  });
```

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd frontend && npx vitest run tests/esteira.test.tsx`
Expected: FAIL. `areaLink` devolve `null` para `roteiro` e não há link “abrir”.

- [ ] **Passo 3: implementar**

Em `frontend/src/pages/pipeline/shared.tsx`, dentro de `areaLink`, antes do `return null`:

```ts
  if (area === "roteiro") return paths.script(projectId);
```

- [ ] **Passo 4: rodar e ver passar**

Run: `cd frontend && npx vitest run tests/esteira.test.tsx && npm run check`
Expected: PASS. O `check` (typecheck, vitest e build) passa inteiro.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd frontend && npx prettier --write src/pages/pipeline/shared.tsx tests/esteira.test.tsx
git add src/pages/pipeline/shared.tsx tests/esteira.test.tsx
git commit -m "Esteira autoral: a etapa do Roteiro autoral leva à página do Roteiro"
```

Se `prettier --check` acusar os dois arquivos já na `main`, não formatar: editar à mão no estilo do arquivo.

---

### Tarefa 4: Esteira com vídeo idêntica, ensaio em cópia (interface, MCP e agente) e relatório

**Arquivos:**
- Criar: `pesquisa/esteira-autoral-<data>/` com `01-copia-de-ensaio.py`, `02-esteira-video.py`,
  `03-ensaio-mcp-e-agente.py`, `04-ensaio-interface.py`, `05-conferir-preservacao.py`, `RELATORIO-ENSAIO.md`,
  `registro-execucao.md` e `capturas/`.
- Modificar: `docs/metodo-execucao-e-skills/projetos/obra-autoral-piloto.md` (etapa nova) e `docs/STATUS.md`.

**Interfaces:**
- Usa: o código do worktree (Tarefas 1–3) e, como base para adaptar, os roteiros da Fase 1 em
  `pesquisa/autoral-nativo-2026-10-05/`: `01-copia-de-ensaio.py`, `02-conferir-preservacao.py`, `impressao.py`,
  `03-ensaio-mcp.py`, `06-ensaio-interface-completo.py`.
- Produz: a cópia na 8797 para Coletex avaliar e o relatório.

- [ ] **Passo 1: cópia nova dos dados**

Adaptar `01-copia-de-ensaio.py` da Fase 1:
- pasta e caminhos novos;
- o código “antes” passa a ser o da `main` atual;
- banco pela API de backup do SQLite, só leitura do real; o principal pode seguir aberto na 8742;
- gravar `estado-real-antes.json` e `copia-antes.json`.

Não sobrescrever cópia anterior. Não há migração nesta fase: a cópia já está na v33.

- [ ] **Passo 2: critério 1, Esteira com vídeo idêntica**

Criar `02-esteira-video.py`:

```python
"""Critério 1 do plano da Esteira autoral: a Esteira dos projetos com vídeo fica idêntica.

Uso (na mesma cópia, sem servidor escrevendo nela):
  python 02-esteira-video.py <pasta src> <saida.json>      # uma vez com o src da main, outra com o do worktree
  python 02-esteira-video.py --comparar antes.json depois.json
Só lê. Termina com código 1 se algum projeto com vídeo mudar."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

if sys.argv[1] == "--comparar":
    before = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    after = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    diff = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    print(json.dumps({"projetos": len(before), "diferentes": diff}, ensure_ascii=False))
    sys.exit(1 if diff else 0)

sys.path.insert(0, sys.argv[1])
from alterlife.pipeline.service import build_pipeline  # noqa: E402
from alterlife.projects.service import list_projects  # noqa: E402
from alterlife.storage.database import Database  # noqa: E402
from alterlife.storage.media import MediaStore  # noqa: E402

data = HERE / "copia-dados"
db = Database(data / "studio.sqlite3")
store = MediaStore(data / "projects")
out = {
    p.id: build_pipeline(db, store, p.id).model_dump(mode="json")
    for p in list_projects(db)
    if p.origin_kind != "autoral"
}
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(out), "projetos com vídeo")
```

Run, com o Python do principal:
- `python 02-esteira-video.py "<repo>/backend/src" esteira-video-antes.json`;
- `python 02-esteira-video.py "<worktree>/backend/src" esteira-video-depois.json`;
- `python 02-esteira-video.py --comparar esteira-video-antes.json esteira-video-depois.json`.

Expected: `"diferentes": []` com todos os projetos com vídeo da cópia (8 no principal de 05/10). Rodar **antes** de
subir o servidor da cópia.

- [ ] **Passo 3: servidor da cópia**

Servidor na 8797 com o código do worktree, a pasta `copia-dados` e tipo de revisor “agente” (variáveis de ambiente,
como na Fase 1: `pesquisa/autoral-nativo-2026-10-05/servidor-8797.log`). Fechar a 8797 de ensaios anteriores, se
estiver aberta.

- [ ] **Passo 4: ensaio pelo MCP e pelo agente**

Adaptar `03-ensaio-mcp.py`:
- projeto vazio pela REST da 8797;
- pelo MCP (em processo, apontado para a cópia): 3 personagens, 1 cenário com aparência e 1 objeto, com imagem
  sintética, e o roteiro autoral de 2 cenas do exemplo (“O bolo da mãe”, só dado de ensaio);
- aprovação do roteiro pela REST, com o tipo “agente” (ensaio técnico).

Depois, pela REST da Esteira (`/pipeline` e `/pipeline/run`), uma ação por vez, sempre a do resumo, até
`aguarda_quadro`. Importar o quadro A com uma imagem sintética
(`POST /flow/results` com o prefixo do item, decisão `provisional`, como em `quadro_aprovado.py`), exportar e
conferir `pacote_pronto`.

Conferir e gravar em `ensaio-mcp-e-agente.json`:
- as ações vistas, sem nenhuma ação de leitura;
- quem decidiu cada passo (`actor_kind = agent`);
- a fonte que mudou trava só a cena que cita o item;
- a renovação destrava;
- a proposta pelo roteiro autoral leva a Prompts;
- nada foi gerado: só pacotes e imagens sintéticas.

- [ ] **Passo 5: ensaio pela interface**

Adaptar `06-ensaio-interface-completo.py` (Playwright do venv), com toda escrita e decisão por cliques:
- projeto vazio pelo assistente;
- Biblioteca e roteiro autoral pela tela;
- na Esteira, marcar a cena, conferir o resumo do lote e executar até `aguarda_quadro`;
- na tela da cena, importar o quadro A sintético e aprovar;
- de volta à Esteira, exportar e conferir “Pacote pronto para gerar … vídeo ainda não gerado”;
- conferir a coluna “Situação na Esteira” do Roteiro e o “próximo passo” da tela da cena.

Capturas da Esteira, do Roteiro e da tela da cena, no computador (1440) e no celular (390), temas claro e escuro.
Conferir que não há rolagem lateral no celular e juntar os erros do console. Gravar
`ensaio-interface.json` e `capturas/`.

- [ ] **Passo 6: preservação**

Adaptar `02-conferir-preservacao.py`. Condições:
- toda linha que existia na cópia antes continua igual;
- linhas novas só nos projetos do ensaio;
- banco real igual a `estado-real-antes.json`.

Gravar `preservacao.json`.

- [ ] **Passo 7: relatório, registro do método e STATUS**

`RELATORIO-ENSAIO.md` traz:
- critérios 1–5 da lacuna, cada um com a evidência (arquivo e números);
- o que ficou de fora (D-E1 a D-E3, “fora deste recorte”);
- testes realmente rodados, com a contagem.

No registro do método: a etapa, as ferramentas, as skills realmente invocadas, as falhas com as correções e o ponto
de retomada. No `STATUS`: a entrada nova no topo, apontando a cópia na 8797 para avaliação. Commit no ramo; sem push.
Parar e aguardar a avaliação de Coletex. A integração segue a política (aceite → `main` → encerrar ramo e worktree);
esta fase não tem migração, então não há aplicação ao banco.

---

## Revisão do plano contra a especificação

| Critério da lacuna | Onde |
|---|---|
| 1. Esteira com vídeo idêntica | Tarefa 2, passo 5 (suíte inteira, `test_esteira.py` sem mudança); Tarefa 4, passo 2 (`build_pipeline` igual em todos os projetos com vídeo da cópia) |
| 2. Próximo passo certo: item sem aprovação | Tarefa 2, `test_item_sem_aprovacao_vai_ao_conjunto_e_aprovar_nao_trava_a_origem` |
| 2. Aparência sem imagem | já coberta por `_images_stage`, reaproveitada sem mudança (testes atuais da Esteira de imagens). Ensaio da Tarefa 4 com um item sem imagem |
| 2. Roteiro de produção desatualizado | ramo `dependencies`/`_new_images`, sem mudança; ensaio da Tarefa 4 (imagem aprovada depois do roteiro → `atualizar_prompt`) |
| 2. Proposta pendente | Tarefa 2, `test_proposta_pelo_roteiro_autoral_aparece_para_decidir_em_prompts` (D-E1) |
| 2. Quadro A ausente e pacote desatualizado | Tarefa 2, `test_percurso_do_roteiro_aprovado_ao_pacote_pronto` (`exportar_quadro` → `aguarda_quadro` → `exportar`); produção sem mudança |
| Origem com validade (AF1) e renovação | Tarefa 1, `test_fonte_que_mudou_de_texto_trava_so_a_cena_que_a_cita` e `test_revisao_proposta_nao_vale_ate_aprovar` |
| 3. Nada inventa nem aprova sozinho | nenhuma ação nova; a proposta e os campos vazios só travam e apontam; o conjunto só aprova quando executado; renovar fica no Roteiro autoral |
| 4. Ensaio em cópia (interface e MCP), até “pacote pronto” por pacote simulado | Tarefa 4, passos 4–5 (a Esteira pelo agente vai pela REST, D-E3) |
| 5. Português, computador e celular, claro e escuro | Tarefa 4, passo 5 |

**Riscos conhecidos:**
- Cena autoral com origem travada mostra `sem_pacote` mesmo se já tiver pacote. É o mesmo comportamento da cena com
  vídeo sem leitura, e o pacote volta a aparecer quando a origem destrava.
- O percurso do teste da Tarefa 2 pode incluir `atualizar_prompt` se a imagem aprovada não estiver na revisão do
  roteiro de produção. Por isso o teste confere só o primeiro e o último passo, e a ausência de ações de leitura.
