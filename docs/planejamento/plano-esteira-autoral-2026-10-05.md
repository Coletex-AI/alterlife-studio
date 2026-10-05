# Esteira da obra autoral — plano de implementação (05/10/2026, revisão 2)

> **Para quem executar:** use `superpowers:executing-plans` tarefa por tarefa, num worktree criado com
> `superpowers:using-git-worktrees`. Os passos usam caixas (`- [ ]`) para acompanhar.

**Estado: plano, não implementado, aguarda autorização de Coletex.**
- Especificação: `lacuna-esteira-autoral-2026-10-05.md`.
- Base: `main` em `6861b2f`: Fase 1 autoral integrada e aplicada ao principal, banco v33.
- **Revisão 2** responde ao parecer `entrega-claude/REVISAO-PLANO-ESTEIRA-AUTORAL-2026-10-05.md`:
  - **EA1:** contrato único “fonte alterada × aprovação atualizada”, igual no Roteiro e na Esteira (Tarefas 1 e 2);
  - **EA2:** testes de retirada e nova aprovação, aparência alterada ou retirada, item removido e revisão aprovada
    seguida de outra (Tarefa 3);
  - **D-E3:** o ensaio separa o que vai pelo MCP do que vai pela instância de agente (Tarefa 6).

**Objetivo:** a Esteira acompanha a cena da obra autoral do roteiro autoral aprovado até “pacote pronto para gerar”,
com o próximo passo certo em cada situação, sem inventar conteúdo nem aprovar sozinha. O Roteiro e a Esteira dizem a
mesma coisa sobre a validade das fontes.

**Arquitetura:**
- Uma função de `authored/script.py`, `split_changes`, separa as mudanças das fontes do roteiro autoral em **fonte
  alterada** e **aprovação atualizada**.
- A vista do roteiro passa a trazer as duas listas para a revisão mais nova, a mostrada e a aprovada. A página Roteiro,
  a aprovação do roteiro e a Esteira leem dessas listas, sem reclassificar.
- Na Esteira (`pipeline/service.py`), a obra autoral troca só a **origem**: no lugar da leitura aceita entra o roteiro
  autoral aprovado.
- Título, Biblioteca, Imagens, Prompt, Aprovação e Produção continuam nos mecanismos de hoje, com três ajustes de
  Prompt e um aviso na Biblioteca, só na obra autoral. As regras da origem ficam em `pipeline/authored.py`, que só lê.
- A execução em lote (`run_pipeline`) não muda.

**Tecnologia:** FastAPI + SQLite (Python 3.14, venv em `backend/.venv`), React 19 + Vitest, Playwright 1.63 (venv) no
ensaio.

## Restrições globais

- Interface e mensagens em português do Brasil.
- Em projeto com vídeo, a Esteira fica **idêntica**: mesma saída de `build_pipeline` para todos os projetos com vídeo
  da cópia, e os testes atuais sem mudança.
- A exceção “aprovação atualizada” vale **só para as fontes do roteiro autoral**. Fichas dramáticas, sinopse e
  autorização final da fila continuam com FD1/FD2. `test_ficha_protecao_fontes.py`, `test_ficha_dramatica.py` e
  `test_sinopse.py` rodam sem mudança.
- As fontes gravadas numa revisão nunca são reescritas: estado e decisão ficam como foram lidos.
- Nenhuma etapa inventa conteúdo nem aprova sozinha. A Esteira não renova fontes e não propõe roteiro.
- Sem geração, sem Flow, sem chamadas pagas e sem push. Pacotes só simulados; o quadro A do ensaio é uma imagem
  sintética importada.
- Nada no banco principal: o ensaio usa uma cópia nova dos dados na 8797. Integração pela política (ramo → aceite →
  `main`). Esta fase não tem migração.
- Decisões dos ensaios ficam registradas como “agente, ensaio técnico” e nunca são atribuídas a Coletex.
- Formatar com ruff e prettier **só os arquivos tocados**: há arquivos sem formatação na `main`.
- Código Python com `\` vai por Edit/Write, nunca por heredoc no Bash.
- Registrar o método em `docs/metodo-execucao-e-skills/projetos/obra-autoral-piloto.md`: etapa, ferramentas, skills
  realmente usadas, falhas e correções, ponto de retomada.

## Contrato das fontes do roteiro autoral (EA1)

**Classificação**, feita uma vez em `split_changes` e usada por todos:

| Mudança desde a leitura (mesmo item ou aparência citados) | Classe |
|---|---|
| Outra revisão (texto da ficha ou da aparência mudou) | **fonte alterada** |
| Item ou aparência retirados da Biblioteca | **fonte alterada** |
| Mesma revisão, aprovação retirada ou recusada (agora não está aprovado) | **fonte alterada** |
| Mesma revisão, agora aprovado (era pendente, ou foi aprovado de novo depois de retirado) | **aprovação atualizada** |

**O que cada tela mostra e o que fica permitido:**

| Situação | Página Roteiro | Aprovar a revisão proposta | Renovar as fontes | Esteira |
|---|---|---|---|---|
| Nenhuma mudança | sem selo de validade | permitido | não aparece | origem “ok” |
| Só aprovação atualizada | selo neutro “Aprovação atualizada em N fonte(s)” e quadro informativo com a lista; **sem** “Precisa de revisão” | **permitido**; o histórico da decisão registra as aprovações atualizadas | **não aparece**: não há o que renovar | origem “ok”, aviso “Aprovação atualizada: …” nas cenas que citam o item |
| Fonte alterada (revisão, retirada da aprovação) | “Precisa de revisão”, a lista e as cenas que citam cada fonte | recusado (`authored_sources_changed`) | aparece | trava **só as cenas que citam a fonte**; as outras seguem com aviso de que o roteiro tem fonte alterada que elas não citam |
| Fonte alterada por item ou aparência **retirados** | igual, com o texto “tire-o da cena ou escolha outro” | recusado | **não aparece**: renovar com o mesmo texto seria recusado (`unknown_item` / `variant_mismatch`) | trava quem cita, com “Tire o item da cena ou escolha outro no Roteiro autoral” |
| Revisão aprovada com fonte alterada e uma proposta posterior **sem** fonte alterada | quadro “A revisão aprovada N, que a Esteira segue, tem fontes alteradas… Aprovar a revisão M proposta resolve” | permitido para a proposta | aparece para a mostrada só se ela precisar | trava quem cita, com “Aprove no Roteiro autoral a revisão M proposta…” |
| Proposta posterior com fonte alterada que a aprovada não cita | “Precisa de revisão” na proposta | recusado para a proposta | aparece | **não muda**: a Esteira segue as fontes da aprovada |

**Item só no elenco da história:** o item pode estar em `story.cast` sem aparecer em nenhuma cena. Se ele virar fonte
alterada, o Roteiro mostra “Precisa de revisão”, e o quadro diz “não citado em nenhuma cena” em vez de uma lista vazia.
Na Esteira, todas as cenas seguem com o aviso de fonte alterada que elas não citam. É intencional: a regra é “trava só
quem cita”, e nenhuma cena cita o item.

**Propor com uma leitura velha continua recusado**, mesmo quando a única mudança é a aprovação de um item. A proposta
grava as fontes que foram lidas. Aceitar uma leitura velha obrigaria a gravar um estado que ninguém leu, e o parecer
pede para não reescrever o que foi lido. A pessoa ou o agente relê **uma vez**. Isso não é ciclo: depois da proposta,
aprovar itens não pede nova leitura nem renovação.

**Por que não há ciclo:** o roteiro aprovado ou proposto cita um item pendente. O item é aprovado, pela Biblioteca ou
no conjunto da Esteira. Daí em diante:
- a página Roteiro mostra só o aviso;
- a aprovação da proposta continua permitida;
- a Esteira segue;
- nenhuma revisão nova é exigida.

O ensaio da Tarefa 6 percorre esse caminho até o pacote.

**Por que a exceção não vai às fichas e à sinopse:** a ficha dramática e a sinopse são escritas a partir do conteúdo
**aprovado** das fontes, e FD1/FD2 exigem perceber toda mudança de decisão. O roteiro autoral pode ser aprovado com
itens ainda pendentes (plano autoral: “a história pode ser decidida antes do visual final”). A aprovação posterior do
item é, portanto, o caminho esperado, e o aviso basta para ela ser percebida.

**Achado lateral (fica registrado; não muda neste recorte):** `delete_entity` e `delete_variant`
(`library/service.py:505`, `685`) tiram ou esvaziam vínculos de cenas autorais sem a guarda `authored_owned`. O roteiro
aprovado continua citando o item, então o Roteiro mostra “Precisa de revisão” e a Esteira trava a cena até a cena ser
ajustada. A materialização da revisão nova refaz os vínculos. Recomendo manter assim; uma guarda própria seria outro
recorte.

## Decisões para Coletex (junto com a autorização)

| # | Decisão | Recomendação | Por quê |
|---|---|---|---|
| D-E1 | Onde decidir a proposta “pelo roteiro autoral”, que surge quando alguém editou um campo do roteiro de produção à mão | Na página **Prompts**, como hoje: a Esteira mostra a proposta e os campos, trava a cena e leva até lá | A página Prompts já compara, aceita e descarta; uma ação na Esteira duplicaria a decisão |
| D-E2 | O que trava quando uma fonte do roteiro aprovado muda | O contrato acima: fonte alterada trava só as cenas que citam o item; aprovação atualizada é aviso, nas duas telas; a aprovação da proposta fica permitida com aviso; propor com leitura velha continua recusado | Sem a distinção, aprovar um item desatualizaria o roteiro que o cita e cada aprovação pediria renovação. Com ela, Roteiro e Esteira dizem a mesma coisa |
| D-E3 | Esteira pelo agente | Pela instância de agente (REST da Esteira, `actor_kind = agent`). O MCP cadastra itens, propõe e lê o roteiro. O ensaio mostra, passo a passo, o canal usado. Autonomia completa pelo MCP é frente própria | O MCP não tem ferramenta da Esteira |

**Fora deste recorte:**
- Fase 2 (montagem e exportação);
- R-1 (aprovar a leitura da referência) e R-2 (escolher a história);
- ferramenta da Esteira no MCP;
- guarda `authored_owned` nas remoções da Biblioteca;
- renovar as fontes pela Esteira;
- gerar mídia.

## Mapa de arquivos

| Arquivo | Mudança | Responsabilidade |
|---|---|---|
| `backend/src/alterlife/authored/script.py` | modificar | `split_changes`; `_recorded_changes` devolve as duas listas; `script_view_in` preenche as listas de cada revisão; `decide_script` recusa só fonte alterada e registra as aprovações atualizadas |
| `backend/src/alterlife/domain/authored.py` (`AuthoredScriptView`, linha ~217) | modificar | Campos `approval_updates`, `shown_approval_updates`, `approved_changes`, `approved_needs_review`, `approved_approval_updates` |
| `backend/tests/test_obra_autoral_fontes.py` | criar | Contrato EA1 no roteiro autoral |
| `backend/src/alterlife/mcp/server.py` (`get_authored_script`, linha ~651) | modificar (só a descrição da ferramenta) | Diz ao agente que `needs_review`/`changes` trazem só fonte alterada e que `approval_updates`, `shown_approval_updates` e `approved_*` são aviso |
| `backend/tests/test_obra_autoral_mcp.py` | modificar (novo teste) | Os campos novos aparecem na resposta de `get_authored_script` |
| `frontend/src/api/types.ts` (`AuthoredScriptView`, linha ~2894) | modificar | Os campos novos (opcionais) |
| `frontend/src/pages/script/AuthoredScript.tsx` | modificar | Selo e quadro “Aprovação atualizada”; cenas que citam cada fonte alterada; sem Renovar quando há item retirado; quadro da revisão aprovada seguida pela Esteira |
| `frontend/tests/obra-autoral.test.tsx` | modificar | 3 testes do contrato na página Roteiro |
| `backend/src/alterlife/pipeline/authored.py` | criar | Origem da obra autoral a partir das listas da vista; itens sem aprovação; campos do roteiro vazios |
| `backend/src/alterlife/pipeline/service.py` | modificar | Trilha autoral em `build_pipeline` |
| `backend/tests/test_obra_autoral_esteira.py` | criar | Origem, EA2, Biblioteca, Prompt e percurso até o pacote |
| `backend/tests/test_obra_autoral_consumidores.py:163-171` | modificar | O teste do encaminhamento provisório passa a esperar a origem nova |
| `frontend/src/pages/pipeline/shared.tsx:44-50` | modificar | `areaLink` leva a área `roteiro` à página do Roteiro |
| `frontend/tests/esteira.test.tsx` | modificar | Link do Roteiro autoral e cena travada na origem |
| `pesquisa/esteira-autoral-<data>/` | criar | Cópia, comparação da Esteira com vídeo, ensaios, capturas, relatório |

---

### Tarefa 1: contrato das fontes no roteiro autoral (EA1, backend)

**Arquivos:**
- Modificar: `backend/src/alterlife/authored/script.py` (`_recorded_changes` ~110, `script_view_in` ~151,
  `decide_script` ~391)
- Modificar: `backend/src/alterlife/domain/authored.py` (`AuthoredScriptView`)
- Modificar: `backend/src/alterlife/mcp/server.py` (descrição de `get_authored_script`, linha ~651)
- Criar: `backend/tests/test_obra_autoral_fontes.py`
- Modificar: `backend/tests/test_obra_autoral_mcp.py` (novo teste)

**Interfaces:**
- Produz:
  - `split_changes(changes, current) -> tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]`;
  - `_recorded_changes(conn, project_id, sources) -> tuple[list, list]`, que passa a devolver
    (alteradas, atualizadas);
  - `AuthoredScriptView` com `changes`/`needs_review` e `shown_changes`/`shown_needs_review` **só com fontes
    alteradas**, mais `approval_updates`, `shown_approval_updates`, `approved_changes`, `approved_needs_review` e
    `approved_approval_updates`.

- [ ] **Passo 0: worktree e linha de base**

Com a skill `superpowers:using-git-worktrees`: worktree em
`C:\Users\Coletex\Desktop\AlterLife Studio\worktrees\esteira-autoral`, ramo `claude/esteira-autoral`, a partir de
`main`. Linha de base numa árvore congelada (`git archive main | tar -x -C <pasta>`). Rodar a suíte inteira e guardar
a saída em `pesquisa/esteira-autoral-<data>/linha-de-base-backend.txt`.

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
Expected: tudo passa (807 na `main` de 05/10).

- [ ] **Passo 1: escrever os testes que falham**

Criar `backend/tests/test_obra_autoral_fontes.py`:

```python
"""EA1 (parecer da Esteira autoral): “fonte alterada” × “aprovação atualizada” nas fontes do roteiro autoral.

Aprovação atualizada (mesma revisão, agora aprovada) é aviso: não pede revisão, não impede aprovar a proposta e não
pede renovação. As fontes gravadas continuam como foram lidas. Propor com leitura velha continua recusado. Fichas
dramáticas e sinopse não mudam (FD1/FD2: test_ficha_protecao_fontes.py roda sem mudança)."""

from __future__ import annotations

import pytest

from alterlife.authored import script as authored
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityPatch
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import library_view, record_library_decision, update_entity
from obra_autoral_apoio import cena, decidir, elenco, fontes, projeto_vazio, propor


def _entity(db, store, project_id: str, entity_id: str):
    return next(x for x in library_view(db, store, project_id).entities if x.id == entity_id)


def _decide_item(db, store, project_id: str, entity_id: str, decision: Decision) -> None:
    e = _entity(db, store, project_id, entity_id)
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, e.id, e.revision, decision, "Coletex", "teste")


@pytest.fixture
def pendente(db, store):
    """Elenco aprovado, menos a Dona Melancia (aprovação retirada antes da leitura), citada nas cenas de exemplo."""
    e = elenco(db, store, projeto_vazio(db))
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    return e


def test_aprovacao_depois_da_proposta_e_aviso_e_nao_impede_aprovar(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, pendente.project_id)
    assert not view.needs_review and view.changes == []
    assert [c.ref_id for c in view.approval_updates] == [pendente.ids["melancia"]]
    view = decidir(db, pendente.project_id)  # sem renovar
    assert view.current.status == "approved" and not view.approved_needs_review
    gravada = next(s for s in view.current.sources if s.ref_id == pendente.ids["melancia"])
    assert gravada.state != "approved"  # a fonte gravada continua como foi lida
    with db.read() as conn:
        row = conn.execute(
            "SELECT details_json FROM history WHERE project_id = ? AND event_kind = 'authored_script_decided' "
            "ORDER BY rowid DESC LIMIT 1",
            (pendente.project_id,),
        ).fetchone()
    assert "Dona Melancia" in row["details_json"]  # a decisão registra a aprovação atualizada


def test_aprovacao_depois_da_aprovacao_do_roteiro_e_aviso_sem_ciclo(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    decidir(db, pendente.project_id)
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, pendente.project_id)
    assert not view.shown_needs_review and not view.approved_needs_review
    assert [c.ref_id for c in view.approved_approval_updates] == [pendente.ids["melancia"]]
    assert len(view.revisions) == 1  # nada foi renovado nem proposto sozinho


def test_retirar_a_aprovacao_e_fonte_alterada(db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6)])
    decidir(db, e.project_id)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    view = authored.script_view(db, e.project_id)
    assert view.approved_needs_review and view.approved_changes[0].kind == "estado"
    assert view.approved_approval_updates == []


def test_aprovada_de_novo_na_mesma_revisao_volta_a_aviso_com_historico(db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6)])
    decidir(db, e.project_id)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, e.project_id)
    assert not view.approved_needs_review
    assert view.approved_approval_updates[0].ref_id == e.ids["melancia"]
    with db.read() as conn:
        decisions = [r["decision"] for r in conn.execute(
            "SELECT decision FROM approvals WHERE subject_id = ? ORDER BY seq", (e.ids["melancia"],))]  # fmt: skip
    assert decisions[-3:] == ["approved", "revoked", "approved"]  # histórico intacto


def test_texto_mudou_e_fonte_alterada_e_aprovar_continua_recusado(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    caixa = _entity(db, store, pendente.project_id, pendente.ids["caixa"])
    update_entity(db, store, caixa.id, caixa.revision, EntityPatch(identity_spec="Caixa azul."), "Coletex")
    view = authored.script_view(db, pendente.project_id)
    assert view.needs_review and view.changes[0].kind == "revisao"
    with pytest.raises(InvalidOperation) as exc:
        decidir(db, pendente.project_id)
    assert exc.value.code == "authored_sources_changed"


def test_proposta_com_leitura_velha_continua_recusada(db, store, pendente) -> None:
    lidas = fontes(db, pendente.project_id)
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    with pytest.raises(InvalidOperation) as exc:
        propor(db, pendente, [cena(pendente, "A", 6)], sources=lidas)
    assert exc.value.code == "authored_sources_changed"  # relê uma vez: a proposta grava o que foi lido
```

Em `backend/tests/test_obra_autoral_mcp.py`, acrescentar (os auxiliares `run`, `ok`, `library_view`, `elenco`,
`cena`, `propor` e `decidir` já estão no arquivo):

```python
def test_get_authored_script_separa_fonte_alterada_de_aprovacao_atualizada(server, db, store) -> None:
    """EA1 pelo MCP: needs_review/changes só com fonte alterada; approval_updates e approved_* chegam como aviso."""
    from alterlife.domain.models import Decision, SubjectType  # noqa: PLC0415
    from alterlife.library.service import record_library_decision  # noqa: PLC0415

    e = elenco(db, store, projeto_vazio(db))
    melancia = next(x for x in library_view(db, store, e.project_id).entities if x.id == e.ids["melancia"])
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, melancia.id, melancia.revision, Decision.REVOKED,
                            "Coletex", "teste")  # fmt: skip
    propor(db, e, [cena(e, "A", 6)])  # cita a Dona Melancia pendente
    decidir(db, e.project_id)
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, melancia.id, melancia.revision, Decision.APPROVED,
                            "Coletex", "teste")  # fmt: skip

    async def go():
        async with Client(server) as client:
            return ok(await client.call_tool("get_authored_script", {"project_id": e.project_id}))

    view = run(go())
    assert view["needs_review"] is False and view["changes"] == []
    assert view["approved_needs_review"] is False and view["approved_changes"] == []
    assert [c["ref_id"] for c in view["approval_updates"]] == [e.ids["melancia"]]
    assert [c["ref_id"] for c in view["approved_approval_updates"]] == [e.ids["melancia"]]
    assert "shown_approval_updates" in view
```

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_fontes.py tests/test_obra_autoral_mcp.py`
Expected:
- falham os testes de aviso, o de aprovação refeita e o teste novo do MCP, porque hoje toda mudança de estado pede
  revisão e `approval_updates` não existe;
- os dois testes de recusa passam já: são controles.

- [ ] **Passo 3: implementar**

Em `domain/authored.py`, no fim de `AuthoredScriptView`:

```python
    approval_updates: list[AuthoredSourceChange] = Field(
        default_factory=list,
        description="EA1: fontes da revisão mais nova que só passaram a aprovadas (mesma revisão): aviso, não pede "
        "revisão.",
    )
    shown_approval_updates: list[AuthoredSourceChange] = Field(default_factory=list)
    approved_changes: list[AuthoredSourceChange] = Field(
        default_factory=list, description="Fontes alteradas da revisão APROVADA (a que a Esteira segue)."
    )
    approved_needs_review: bool = False
    approved_approval_updates: list[AuthoredSourceChange] = Field(default_factory=list)
```

Atualizar a descrição de `changes` e `shown_changes` para dizer “só fontes alteradas (EA1)”.

Em `authored/script.py`, antes de `_recorded_changes`:

```python
def split_changes(
    changes: list[AuthoredSourceChange], current: list[AuthoredSource]
) -> tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]:
    """EA1: separa “fonte alterada” de “aprovação atualizada”.

    Aprovação atualizada = mesma revisão, só o estado ou a decisão mudou, e o item está aprovado agora (pendente que
    foi aprovado, ou aprovado de novo depois de retirado). Vale só para o roteiro autoral: fichas dramáticas, sinopse e
    autorização da fila continuam tratando toda mudança de estado como mudança (FD1/FD2). Todo o resto é fonte
    alterada: outra revisão, item ou aparência retirados, aprovação retirada ou recusada."""
    now = {(s.kind, s.ref_id): s for s in current}
    altered: list[AuthoredSourceChange] = []
    updated: list[AuthoredSourceChange] = []
    for change in changes:
        source = now.get((change.source_kind, change.ref_id))
        if change.kind == "estado" and source is not None and source.state == "approved":
            updated.append(change)
        else:
            altered.append(change)
    return altered, updated
```

Em `_recorded_changes`, trocar o `return changes` final por `return split_changes(changes, current)` e a anotação de
retorno por `tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]`. Um item retirado não está em `current`,
então fica entre as alteradas.

Trocar o corpo de `script_view_in` por:

```python
def script_view_in(conn: sqlite3.Connection, project_id: str) -> AuthoredScriptView:
    project_row(conn, project_id)
    revisions = [_revision(r) for r in script_rows(conn, project_id)]
    current = revisions[0] if revisions else None
    approved = next((r for r in revisions if r.status == "approved"), None)
    shown = approved if current is not None and current.status == "rejected" else current
    found: dict[int, tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]] = {}

    def check(rev: AuthoredScriptRevision | None):
        if rev is None:
            return [], []
        if rev.revision not in found:
            found[rev.revision] = _recorded_changes(conn, project_id, rev.sources)
        return found[rev.revision]

    changes, updates = check(current)
    shown_changes, shown_updates = check(shown)
    approved_changes, approved_updates = check(approved)
    return AuthoredScriptView(
        project_id=project_id, origin_kind=project_origin(conn, project_id), current=current, approved=approved,
        shown=shown, changes=changes, needs_review=bool(changes), approval_updates=updates,
        shown_changes=shown_changes, shown_needs_review=bool(shown_changes), shown_approval_updates=shown_updates,
        approved_changes=approved_changes, approved_needs_review=bool(approved_changes),
        approved_approval_updates=approved_updates,
        current_sources=library_sources(load_library(conn, project_id)), revisions=revisions,
    )  # fmt: skip
```

Em `decide_script`:
- antes de `if data.decision == "approved":`, declarar `updates: list[AuthoredSourceChange] = []`;
- no ramo de aprovação, trocar a linha por `changes, updates = _recorded_changes(conn, project_id, latest.sources)`
  e manter a recusa só para `changes`;
- trocar o `record_history` da decisão por:

```python
        record_history(
            conn, project_id, "authored_script_decided",
            f"Roteiro autoral: revisão {latest.revision} {STATUS_LABELS[data.decision]}"
            + (f" ({data.note})" if data.note else "")
            + (f"; aprovação atualizada desde a leitura: {', '.join(c.label for c in updates)}" if updates else "")
            + ".",
            actor, subject_type="authored_script", subject_id=project_id, subject_revision=latest.revision,
            details={"decided_kind": kind, "approval_updates": [c.model_dump() for c in updates]}, now=now,
        )  # fmt: skip
```

`propose_script` **não muda**: a leitura precisa bater exatamente (ver o contrato).

Em `mcp/server.py`, trocar a `description` de `get_authored_script` (o código da ferramenta não muda; os campos novos
saem pela própria vista):

```python
        description=(
            "Roteiro autoral de um projeto sem vídeo (obra autoral): origin_kind (vazio, autoral ou video), a revisão "
            "mais nova, a aprovada (materializada; é a que a Esteira segue), a mostrada e current_sources: cadastro e "
            "aparências de cada item da Biblioteca, com versão, estado e decisão de agora. Validade das fontes: "
            "needs_review/changes, shown_needs_review/shown_changes e approved_needs_review/approved_changes trazem só "
            "FONTE ALTERADA (outra revisão, item ou aparência retirados, aprovação retirada ou recusada): aí é preciso "
            "renovar as fontes ou ajustar a cena. approval_updates, shown_approval_updates e approved_approval_updates "
            "são só AVISO (o item passou a aprovado na mesma revisão): não peça para renovar nem proponha de novo por "
            "isso. Ao propor, envie em sources_read as fontes dos itens que a revisão cita, como vieram; leitura velha "
            "é recusada (releia)."
        ),
```

- [ ] **Passo 4: rodar e ver passar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_fontes.py tests/test_obra_autoral_roteiro.py tests/test_obra_autoral_api.py tests/test_obra_autoral_mcp.py tests/test_ficha_protecao_fontes.py tests/test_ficha_dramatica.py tests/test_sinopse.py`
Expected: PASS. Os testes das fichas e da sinopse passam sem mudança, o que mostra que a exceção não vazou para elas.
Se algum teste autoral existente esperar mudança de estado em `changes`, listar no registro com o motivo antes de
mudá-lo.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd backend && .venv/Scripts/python.exe -m ruff format tests/test_obra_autoral_fontes.py
.venv/Scripts/python.exe -m ruff check src/alterlife/authored/script.py src/alterlife/domain/authored.py src/alterlife/mcp/server.py tests/test_obra_autoral_fontes.py tests/test_obra_autoral_mcp.py
git add src/alterlife/authored/script.py src/alterlife/domain/authored.py src/alterlife/mcp/server.py tests/test_obra_autoral_fontes.py tests/test_obra_autoral_mcp.py
git commit -m "Roteiro autoral: fonte alterada × aprovação atualizada (EA1); aprovar a proposta com aviso, sem reescrever o lido"
```

---

### Tarefa 2: contrato das fontes na página Roteiro (EA1, interface)

**Arquivos:**
- Modificar: `frontend/src/api/types.ts` (`AuthoredScriptView`)
- Modificar: `frontend/src/pages/script/AuthoredScript.tsx` (validade ~318-330, selos ~463-508, botões ~1065-1102,
  quadro de revisão ~1104-1121)
- Modificar: `frontend/tests/obra-autoral.test.tsx`

**Interfaces:**
- Usa: os campos da Tarefa 1.
- Produz: os `data-testid` `authored-approval-updated`, `authored-approval-updates` e `authored-approved-stale`,
  usados no ensaio.

- [ ] **Passo 1: escrever os testes que falham**

Em `frontend/tests/obra-autoral.test.tsx`, novo `describe` no fim do arquivo:

```tsx
describe("EA1: fonte alterada × aprovação atualizada no Roteiro", () => {
  const approved1 = revision({ status: "approved", status_label: "aprovada", decided_by: "Revisor (agente)", decided_kind: "agent", materialized_at: "2026-10-05T12:10:00Z" }); // prettier-ignore
  const update = {
    kind: "estado" as const, source_kind: "identidade" as const, ref_id: "me", label: "Cadastro do personagem “Dona Melancia”",
    recorded_revision: 1, current_revision: 1, message: "Cadastro do personagem “Dona Melancia”: era a revisar e agora está aprovado (mesma revisão 1).",
  }; // prettier-ignore
  const removed = {
    kind: "retirado" as const, source_kind: "aparencia" as const, ref_id: "manha", label: "Aparência “manhã” de “Entrada da escola”",
    recorded_revision: 1, current_revision: null, message: "Aparência “manhã” de “Entrada da escola”: não está mais ativo na Biblioteca.",
  }; // prettier-ignore

  it("aprovação atualizada é aviso: sem “precisa de revisão” e sem Renovar", async () => {
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: approved1, approved: approved1, shown: approved1, approval_updates: [update],
             shown_approval_updates: [update], approved_approval_updates: [update] }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    expect(await screen.findByTestId("authored-approval-updated")).toHaveTextContent("Aprovação atualizada em 1 fonte");
    expect(screen.getByTestId("authored-approval-updates")).toHaveTextContent("Dona Melancia");
    expect(screen.getByTestId("authored-approval-updates")).toHaveTextContent("nada a renovar");
    expect(screen.queryByTestId("authored-stale")).not.toBeInTheDocument();
    expect(screen.queryByTestId("authored-renew")).not.toBeInTheDocument();
  });

  it("item ou aparência retirados: mostra as cenas que citam e não oferece renovar com o mesmo texto", async () => {
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: approved1, approved: approved1, shown: approved1, changes: [removed], needs_review: true,
             shown_changes: [removed], shown_needs_review: true, approved_changes: [removed], approved_needs_review: true }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    const box = await screen.findByTestId("authored-needs-review");
    expect(box).toHaveTextContent("cenas c01, c02");
    expect(box).toHaveTextContent("tire-o da cena ou escolha outro");
    expect(screen.queryByTestId("authored-renew")).not.toBeInTheDocument();
  });

  it("aprovada seguida pela Esteira com fonte alterada e proposta em dia: aprovar a proposta resolve", async () => {
    const proposed2 = revision({ revision: 2 });
    const changed = { ...update, kind: "revisao" as const, ref_id: "cx", label: "Cadastro do objeto “Caixa de bolo”", current_revision: 2,
                      message: "Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1)." }; // prettier-ignore
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: proposed2, approved: approved1, shown: proposed2, approved_changes: [changed],
             approved_needs_review: true, revisions: [proposed2, approved1] }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    const box = await screen.findByTestId("authored-approved-stale");
    expect(box).toHaveTextContent("A revisão aprovada 1, que a Esteira segue, tem fontes alteradas");
    expect(box).toHaveTextContent("Aprovar a revisão 2 proposta resolve");
    expect(screen.getByRole("button", { name: /Aprovar a revisão 2/ })).toBeInTheDocument();
  });
});
```

As duas cenas de `revision()` usam o cenário `en` na aparência `manha`, por isso “cenas c01, c02”.

- [ ] **Passo 2: rodar e ver falhar**

Run: `cd frontend && npx vitest run tests/obra-autoral.test.tsx`
Expected: os 3 testes novos falham (não há selo, quadro, lista de cenas nem quadro da aprovada); os 23 antigos
passam.

- [ ] **Passo 3: implementar**

Em `types.ts`, dentro de `AuthoredScriptView`:

```ts
  approval_updates?: AuthoredSourceChange[];
  shown_approval_updates?: AuthoredSourceChange[];
  approved_changes?: AuthoredSourceChange[];
  approved_needs_review?: boolean;
  approved_approval_updates?: AuthoredSourceChange[];
```

Em `AuthoredScript.tsx`, logo depois de `shownChanges` (linha ~329):

```tsx
  const shownUpdates =
    (shownIsCurrent ? view?.approval_updates : view?.shown_approval_updates) ?? [];
  // Item ou aparência retirados: renovar com o mesmo texto seria recusado (o item não existe mais).
  const shownRemoved = shownChanges.some((c) => c.kind === "retirado");
  // A revisão aprovada (a que a Esteira segue), quando não é a mostrada.
  const followed = view?.approved && view.approved.revision !== shown?.revision ? view.approved : null;
  const followedStale = !!followed && !!view?.approved_needs_review;
  const citing = (refId: string) =>
    (shown?.scenes ?? [])
      .filter((s) => [...s.cast, ...s.props, ...(s.setting ? [s.setting] : [])].some((r) => r.entity_id === refId || r.variant_id === refId))
      .map((s) => s.key)
      .filter((k): k is string => !!k);
```

Nos selos, depois do selo `authored-stale`:

```tsx
          {!shownStale && shownUpdates.length > 0 && (
            <span className="ws-badge ws-badge--gray" data-testid="authored-approval-updated">
              Aprovação atualizada em {shownUpdates.length} fonte{shownUpdates.length > 1 ? "s" : ""}
            </span>
          )}
```

No botão de renovar, trocar a condição `{shownStale && !dirty && (` por `{shownStale && !dirty && !shownRemoved && (`.

No quadro `authored-needs-review`, trocar o item da lista e o parágrafo final:

```tsx
            {shownChanges.map((c) => {
              const keys = citing(c.ref_id);
              return (
                <li key={`${c.source_kind}-${c.ref_id}`}>
                  {c.message}
                  {keys.length > 0 ? ` — cenas ${keys.join(", ")}` : " — não citado em nenhuma cena"}
                </li>
              );
            })}
          </ul>
          <p>
            {shownRemoved
              ? "Item ou aparência retirado da Biblioteca: tire-o da cena ou escolha outro antes de propor. Renovar com o mesmo texto seria recusado."
              : shown?.status === "proposed"
                ? "Esta proposta não pode ser aprovada assim: renove as fontes (fica uma revisão nova, proposta, com o mesmo texto) ou recuse esta."
                : "O texto mostrado foi escrito sobre as versões acima. Para registrá-lo sobre as versões de agora, renove as fontes: fica uma revisão nova, proposta, com o mesmo texto. Nada é aprovado sozinho."}
          </p>
```

Depois do quadro `authored-needs-review`, dois quadros novos:

```tsx
      {!shownStale && shownUpdates.length > 0 && (
        <Callout tone="info" title="Itens aprovados depois da leitura (mesma revisão)" testId="authored-approval-updates">
          <ul>
            {shownUpdates.map((c) => (
              <li key={`${c.source_kind}-${c.ref_id}`}>{c.message}</li>
            ))}
          </ul>
          <p>As fontes gravadas continuam como foram lidas. Não há nada a renovar: aprovar o item não muda o texto do roteiro.</p>
        </Callout>
      )}
      {followedStale && followed && (
        <Callout tone="warning" title={`A revisão aprovada ${followed.revision}, que a Esteira segue, tem fontes alteradas`} testId="authored-approved-stale">
          <ul>
            {(view?.approved_changes ?? []).map((c) => (
              <li key={`${c.source_kind}-${c.ref_id}`}>{c.message}</li>
            ))}
          </ul>
          <p>
            {pending && !view?.needs_review
              ? `Aprovar a revisão ${current?.revision} proposta resolve: ela foi escrita sobre as fontes atuais.`
              : "Na Esteira, as cenas que citam essas fontes ficam travadas até uma revisão nova ser aprovada."}
          </p>
        </Callout>
      )}
```

Conferir os textos no tema claro e no escuro: `callout--info` já existe em `components/ui.tsx`.

- [ ] **Passo 4: rodar e ver passar**

Run: `cd frontend && npx vitest run tests/obra-autoral.test.tsx && npm run check`
Expected: PASS (26 testes no arquivo); o `check` passa inteiro.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd frontend && npx prettier --check src/pages/script/AuthoredScript.tsx src/api/types.ts tests/obra-autoral.test.tsx
git add src/pages/script/AuthoredScript.tsx src/api/types.ts tests/obra-autoral.test.tsx
git commit -m "Roteiro autoral: selo de aprovação atualizada, cenas que citam a fonte e sem renovar item retirado (EA1)"
```

Rodar `prettier --write` só nos arquivos que já passavam no `--check` da `main`.

---

### Tarefa 3: origem da obra autoral na Esteira, com os controles de D-E2 (EA2)

**Arquivos:**
- Criar: `backend/src/alterlife/pipeline/authored.py`
- Modificar: `backend/src/alterlife/pipeline/service.py:697-777`
- Criar: `backend/tests/test_obra_autoral_esteira.py`
- Modificar: `backend/tests/test_obra_autoral_consumidores.py:163-171`

**Interfaces:**
- Usa:
  - `script_view_in` com os campos da Tarefa 1;
  - `BlockView.scene_key` (`domain/models.py:387`);
  - `update_variant(db, store, variant_id, expected_revision, VariantPatch, actor)`;
  - `delete_variant(db, variant_id, expected_revision, actor)`;
  - `delete_entity(db, entity_id, expected_revision, actor)` (`library/service.py`).
- Produz:
  - `load_origin(conn, project_id) -> AuthoredOrigin`;
  - `origin_state(origin, scene_key) -> OriginState`;
  - `unapproved_items(cast) -> list[str]` e `script_gaps(prompt) -> list[str]`, para a Tarefa 4.

- [ ] **Passo 1: escrever os testes que falham**

Criar `backend/tests/test_obra_autoral_esteira.py`:

```python
"""Esteira da obra autoral (plano da Esteira autoral, rev. 2): a cena vem do roteiro autoral APROVADO; Biblioteca,
imagens, prompt, aprovação e produção pelos mecanismos de hoje. Contrato EA1: fonte alterada trava só quem a cita;
aprovação atualizada é aviso. Nada é gerado; pacotes só simulados (quadro A por imagem sintética importada)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityPatch, ReferenceAttach, VariantPatch
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    delete_entity,
    delete_variant,
    library_view,
    record_library_decision,
    update_entity,
    update_variant,
    upload_reference_image,
)
from obra_autoral_apoio import blocos, cena, cenas_atuais, decidir, elenco, projeto_vazio, propor

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _com_imagens(db, store, e) -> None:
    """Imagem aprovada para os itens das cenas (na aparência usada), como no ponto 4 da Fase 1."""
    from test_biblioteca import png

    cor = 10
    for key, variant in (("framboesa", "aluna"), ("melancia", None), ("entrada", "manha"), ("entrada", "tarde"),
                         ("caixa", None)):  # fmt: skip
        cor += 30
        asset = upload_reference_image(
            db, store, e.project_id, png(64, 64, (cor, 80, 120)), f"{key}-{variant}.png", "Coletex"
        ).asset
        ref = attach_reference(db, store, e.ids[key], ReferenceAttach(
            asset_id=asset.id, variant_id=e.variants.get(variant) if variant else None, caption=key), "Coletex")  # fmt: skip
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )


def _entity(db, store, project_id: str, entity_id: str):
    return next(x for x in library_view(db, store, project_id).entities if x.id == entity_id)


def _rev(db, store, project_id: str, entity_id: str) -> int:
    return _entity(db, store, project_id, entity_id).revision


def _variant_rev(db, store, project_id: str, entity_id: str, variant_id: str) -> int:
    return next(v for v in _entity(db, store, project_id, entity_id).variants if v.id == variant_id).revision


def _decide(db, store, project_id: str, entity_id: str, decision: Decision) -> None:
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity_id, _rev(db, store, project_id, entity_id),
                            decision, "Coletex", "teste")  # fmt: skip


@pytest.fixture
def obra(db, store):
    """c01: entrada de manhã, com a caixa de bolo. c02: entrada de tarde, sem objeto. Assim cada mudança de fonte
    tem uma cena que a cita e outra que não."""
    e = elenco(db, store, projeto_vazio(db))
    _com_imagens(db, store, e)
    tarde = {"entity_id": e.ids["entrada"], "variant_id": e.variants["tarde"]}
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6, [("Oi.", 1, 2)]),
                   cena(e, "A mãe entrega a caixa", 4, props=[], setting=tarde)])  # fmt: skip
    decidir(db, e.project_id)
    return e


def _scene(client, db, project_id: str, key: str) -> dict:
    block_id = blocos(db, project_id)[key]["id"]
    view = client.get(f"/api/projects/{project_id}/pipeline").json()
    return next(s for s in view["scenes"] if s["block_id"] == block_id)


def _origens(client, db, project_id: str) -> dict[str, dict]:
    return {k: _scene(client, db, project_id, k)["stages"][0] for k in ("c01", "c02")}


def _stage(scene: dict, key: str) -> dict:
    return next(s for s in scene["stages"] if s["key"] == key)


def _run(client, project_id: str, scene: dict) -> dict:
    out = client.post(
        f"/api/projects/{project_id}/pipeline/run",
        json={"block_ids": [scene["block_id"]], "expected": {scene["block_id"]: scene["next"]["kind"]}},
    )
    assert out.status_code == 200, out.text
    return out.json()


# ---------------------------------------------------------------- origem


def test_origem_e_o_roteiro_autoral_aprovado(client, db, obra) -> None:
    scene = _scene(client, db, obra.project_id, "c01")
    origem = scene["stages"][0]
    assert (origem["key"], origem["label"], origem["status"], origem["area"]) == (
        "leitura", "Roteiro autoral", "ok", "roteiro"
    )  # fmt: skip
    assert origem["summary"].startswith("Roteiro autoral aprovado (rev. 1")
    titulo = _stage(scene, "titulo")
    assert titulo["status"] == "ok" and titulo["summary"] == "Framboesa esconde a mãe"


def test_revisao_proposta_nao_vale_ate_aprovar(client, db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[0]["title"] = "Título novo ainda não aprovado"
    propor(db, obra, scenes)
    scene = _scene(client, db, obra.project_id, "c01")
    assert _stage(scene, "titulo")["summary"] == "Framboesa esconde a mãe"
    assert any("Revisão 2 proposta" in w for w in scene["stages"][0]["warnings"])


def test_texto_mudou_trava_so_quem_cita_e_renovar_destrava(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, obra.project_id, caixa),
                  EntityPatch(identity_spec="Caixa de papelão com laço azul."), "Coletex")  # fmt: skip
    c01 = _scene(client, db, obra.project_id, "c01")
    origem = c01["stages"][0]
    assert origem["status"] == "bloqueado" and origem["summary"].startswith("Fonte alterada desde a aprovação")
    assert any("Caixa de bolo" in d for d in origem["details"])
    assert c01["next"] is None and "Renove as fontes" in c01["blocker"]
    assert {s["status"] for s in c01["stages"][1:]} == {"espera"}
    c02 = _scene(client, db, obra.project_id, "c02")["stages"][0]
    assert c02["status"] == "ok" and any("esta cena segue" in w for w in c02["warnings"])
    assert authored.script_view(db, obra.project_id).approved_needs_review  # o Roteiro diz o mesmo
    # Renovação legítima (o conteúdo mudou): mesmo texto, fontes de agora, aprovada pela decisão do roteiro.
    propor(db, obra, cenas_atuais(authored.script_view(db, obra.project_id)))
    decidir(db, obra.project_id)
    assert _origens(client, db, obra.project_id)["c01"]["status"] == "ok"


# ---------------------------------------------------------------- EA2


def test_retirar_a_aprovacao_trava_so_quem_cita_sem_renovar_nem_aprovar(client, db, store, obra) -> None:
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.REVOKED)
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and o["c02"]["status"] == "ok"
    assert any("Caixa de bolo" in w and "esta cena segue" in w for w in o["c02"]["warnings"])
    assert len(authored.script_view(db, obra.project_id).revisions) == 1  # nada renovado
    caixa = _entity(db, store, obra.project_id, obra.ids["caixa"])
    assert caixa.review.state != "approved"  # nada aprovado sozinho


def test_aprovar_de_novo_na_mesma_revisao_segue_com_aviso(client, db, store, obra) -> None:
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.REVOKED)
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.APPROVED)
    c01 = _origens(client, db, obra.project_id)["c01"]
    assert c01["status"] == "ok"
    assert any(w.startswith("Aprovação atualizada:") and "Caixa de bolo" in w for w in c01["warnings"])
    view = authored.script_view(db, obra.project_id)
    assert not view.approved_needs_review and view.approved_approval_updates  # o Roteiro diz o mesmo


def test_aparencia_alterada_trava_so_quem_a_usa(client, db, store, obra) -> None:
    manha = obra.variants["manha"]
    update_variant(db, store, manha, _variant_rev(db, store, obra.project_id, obra.ids["entrada"], manha),
                   VariantPatch(variant_spec="Luz da manhã com neblina."), "Coletex")  # fmt: skip
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and any("manhã" in d for d in o["c01"]["details"])
    assert o["c02"]["status"] == "ok"  # usa a aparência “tarde” do mesmo cenário


def test_aparencia_retirada_pede_ajustar_a_cena(client, db, store, obra) -> None:
    manha = obra.variants["manha"]
    delete_variant(db, manha, _variant_rev(db, store, obra.project_id, obra.ids["entrada"], manha), "Coletex")
    c01 = _scene(client, db, obra.project_id, "c01")
    assert c01["stages"][0]["status"] == "bloqueado"
    assert "Tire o item da cena ou escolha outro" in c01["blocker"]
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"


def test_item_removido_trava_so_quem_o_cita(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    delete_entity(db, caixa, _rev(db, store, obra.project_id, caixa), "Coletex")
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and any("não está mais ativo" in d for d in o["c01"]["details"])
    assert o["c02"]["status"] == "ok"


def test_esteira_segue_as_fontes_da_aprovada_e_nao_as_da_posterior(client, db, store, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["cast"] = [*scenes[1]["cast"], {"entity_id": obra.ids["ameixa"], "variant_id": None}]  # só a rev. 2
    propor(db, obra, scenes)
    ameixa = obra.ids["ameixa"]
    update_entity(db, store, ameixa, _rev(db, store, obra.project_id, ameixa),
                  EntityPatch(identity_spec="Ameixa de chapéu."), "Coletex")  # fmt: skip
    view = authored.script_view(db, obra.project_id)
    assert view.needs_review and not view.approved_needs_review
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"  # proposta: não mistura
    decidir(db, obra.project_id, "rejected")
    view = authored.script_view(db, obra.project_id)
    assert view.shown.revision == 1 and not view.shown_needs_review
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"  # recusada: não mistura


def test_aprovada_com_fonte_alterada_e_proposta_em_dia_pede_aprovar_a_proposta(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, obra.project_id, caixa),
                  EntityPatch(identity_spec="Caixa azul."), "Coletex")  # fmt: skip
    propor(db, obra, cenas_atuais(authored.script_view(db, obra.project_id)))  # escrita sobre as fontes de agora
    view = authored.script_view(db, obra.project_id)
    assert not view.needs_review and view.approved_needs_review
    c01 = _scene(client, db, obra.project_id, "c01")
    assert c01["stages"][0]["status"] == "bloqueado"
    assert "Aprove no Roteiro autoral a revisão 2 proposta" in c01["blocker"]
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
Expected: os 10 testes novos e `test_esteira_da_obra_autoral_nao_pede_leitura` falham. A origem ainda diz “A Esteira
ainda não acompanha a obra autoral”.

- [ ] **Passo 3: implementar**

Criar `backend/src/alterlife/pipeline/authored.py`:

```python
"""Trilha da Esteira para a obra autoral (``origin_kind = "autoral"``): a cena vem do roteiro autoral APROVADO, não de
uma leitura. Só lê: não grava, não renova e não aprova nada.

Regras (plano da Esteira autoral, rev. 2; contrato EA1):
- vale a revisão aprovada; uma revisão proposta depois dela é aviso até ser aprovada;
- a classificação das fontes vem da vista do roteiro (``approved_changes`` / ``approved_approval_updates``), a mesma
  que a página Roteiro mostra: a Esteira não reclassifica;
- fonte alterada trava só as cenas que citam o item ou a aparência; as outras seguem, com aviso;
- aprovação atualizada é aviso;
- Ação e Câmera vêm do roteiro autoral (D-P3): vazias, a cena volta ao Roteiro, sem pergunta de direção na Esteira.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from ..authored.script import script_view_in
from ..domain.authored import AuthoredScriptRevision, AuthoredSourceChange, PlannedScene

SCRIPT_FIELDS = ("action", "camera")  # vêm do roteiro autoral; Identidade e Estilo vêm das fichas


@dataclass(frozen=True)
class AuthoredOrigin:
    approved: AuthoredScriptRevision | None
    altered: list[AuthoredSourceChange]  # fontes alteradas da revisão aprovada
    updated: list[AuthoredSourceChange]  # aprovações atualizadas da revisão aprovada (aviso)
    proposed: int | None = None  # revisão proposta depois da aprovada, aguardando decisão
    proposed_ok: bool = False  # a proposta foi escrita sobre as fontes de agora (sem fonte alterada)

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
    return AuthoredOrigin(view.approved, view.approved_changes, view.approved_approval_updates, proposed,
                          proposed is not None and not view.needs_review)  # fmt: skip


def _cited(scene: PlannedScene) -> set[str]:
    refs = [*scene.cast, *scene.props, *([scene.setting] if scene.setting else [])]
    return {r.entity_id for r in refs} | {r.variant_id for r in refs if r.variant_id}


def origin_state(origin: AuthoredOrigin, scene_key: str | None) -> OriginState:
    scene = origin.scene(scene_key)
    if scene is None or origin.approved is None:
        why = "Cena fora do roteiro autoral aprovado: confira o Roteiro autoral"
        return OriginState("bloqueado", why, why=why)
    rev = origin.approved.revision
    cited = _cited(scene)
    stop = [c for c in origin.altered if c.ref_id in cited]
    if stop:
        if any(c.kind == "retirado" for c in stop):
            how = ("Tire o item da cena ou escolha outro no Roteiro autoral (renovar com o mesmo texto não serve: o "
                   "item saiu da Biblioteca).")  # fmt: skip
        elif origin.proposed_ok:
            how = (f"Aprove no Roteiro autoral a revisão {origin.proposed} proposta (escrita sobre as fontes "
                   "atuais), ou recuse e renove.")  # fmt: skip
        else:
            how = "Renove as fontes no Roteiro autoral (mesmo texto) e aprove, ou ajuste a cena."
        messages = [c.message for c in stop]
        return OriginState(
            "bloqueado",
            f"Fonte alterada desde a aprovação (rev. {rev}): veja o Roteiro autoral",
            details=[*messages, how],
            why="Roteiro autoral: " + " ".join(messages[:3]) + " " + how,
        )
    warnings = [f"Aprovação atualizada: {c.message}" for c in origin.updated if c.ref_id in cited]
    elsewhere = [c.label for c in origin.altered if c.ref_id not in cited]
    if elsewhere:
        warnings.append(
            "O roteiro autoral aprovado tem fonte alterada que esta cena não cita (" + ", ".join(elsewhere)
            + "); esta cena segue."
        )
    if origin.proposed is not None:
        warnings.append(
            f"Revisão {origin.proposed} proposta aguardando decisão no Roteiro autoral; a Esteira segue a rev. {rev}."
        )
    who = f", decidido por {origin.approved.decided_by}" if origin.approved.decided_by else ""
    return OriginState("ok", f"Roteiro autoral aprovado (rev. {rev}{who})", warnings=warnings)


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
`ptitles[block.id]`, o título do roteiro autoral.

- [ ] **Passo 4: rodar e ver passar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py tests/test_obra_autoral_fontes.py tests/test_esteira.py`
Expected: PASS; `test_esteira.py` sem mudança.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd backend && .venv/Scripts/python.exe -m ruff format src/alterlife/pipeline/authored.py tests/test_obra_autoral_esteira.py
.venv/Scripts/python.exe -m ruff check src/alterlife/pipeline/authored.py src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py
git add src/alterlife/pipeline/authored.py src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py tests/test_obra_autoral_consumidores.py
git commit -m "Esteira autoral: origem pelo roteiro aprovado, mesma classificação do Roteiro (EA1) e controles de D-E2 (EA2)"
```

`service.py` não passa por `ruff format` (pode estar sem formatação na `main`); só por `ruff check`.

---

### Tarefa 4: Biblioteca e Prompt na obra autoral, e o percurso até “pacote pronto”

**Arquivos:**
- Modificar: `backend/src/alterlife/pipeline/service.py`. Na seção “3. Biblioteca”, o ramo `else` final (linhas
  ~877-879). Na seção “4. Prompt”, as linhas ~886-950.
- Modificar: `backend/tests/test_obra_autoral_esteira.py`

**Interfaces:**
- Usa: `unapproved_items(cast)` e `script_gaps(prompt)` (Tarefa 3); `prompts.AUTHORED_AGENT`
  (`prompts/service.py:106`); `ProposalView.agent` (`domain/prompts.py:492`); `quadro_aprovado.aprovar_quadro_montado`.
- Produz: a Esteira autoral completa para o ensaio (Tarefa 6).

- [ ] **Passo 1: escrever os testes que falham**

Acrescentar a `backend/tests/test_obra_autoral_esteira.py`:

```python
# ---------------------------------------------------------------- Biblioteca, Prompt e percurso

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


def test_item_pendente_aprovado_no_conjunto_nao_trava_roteiro_nem_esteira(client, db, store) -> None:
    """EA1, sem ciclo: roteiro aprovado citando item pendente → conjunto aprova o item → Roteiro e Esteira só avisam."""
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
    origem = _scene(client, db, e.project_id, "c01")["stages"][0]
    assert origem["status"] == "ok" and any(w.startswith("Aprovação atualizada:") for w in origem["warnings"])
    view = authored.script_view(db, e.project_id)
    assert not view.needs_review and view.approval_updates and len(view.revisions) == 1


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
câmera vazia vira escolha “campo”. O percurso pode passar já com a Tarefa 3; se passar, fica como regressão.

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
`needs_reading` deixa de valer na obra autoral porque não há leitura; Ação vazia cai em `gaps`.

- [ ] **Passo 4: rodar e ver passar**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_obra_autoral_esteira.py tests/test_esteira.py tests/test_obra_autoral_consumidores.py`
Expected: PASS.

- [ ] **Passo 5: suíte inteira e commit**

Run: `cd backend && export PATH="/c/ProgramData/chocolatey/bin:$PATH" && .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
Expected: tudo passa (linha de base + 21 novos: 6 de fontes, 1 do MCP e 14 da Esteira). Rodar sem editar a árvore enquanto a
suíte roda.

```bash
cd backend && .venv/Scripts/python.exe -m ruff format tests/test_obra_autoral_esteira.py
.venv/Scripts/python.exe -m ruff check src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py
git add src/alterlife/pipeline/service.py tests/test_obra_autoral_esteira.py
git commit -m "Esteira autoral: itens sem aprovação no conjunto, proposta pelo roteiro autoral e campos do roteiro vazios"
```

---

### Tarefa 5: Esteira na interface — a etapa do Roteiro autoral leva à página do Roteiro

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
        { key: "leitura", label: "Roteiro autoral", status: "bloqueado", area: "roteiro", summary: "Fonte alterada desde a aprovação (rev. 1): veja o Roteiro autoral", details: ["Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1)."], warnings: [] },
        { key: "titulo", label: "Título", status: "espera", summary: "Depende do roteiro autoral", details: [], warnings: [] },
      ],
      blocker: "Roteiro autoral: Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1). Renove as fontes no Roteiro autoral (mesmo texto) e aprove, ou ajuste a cena.",
    }); // prettier-ignore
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
Expected: PASS; o `check` (typecheck, vitest e build) passa inteiro.

- [ ] **Passo 5: formatar só o tocado e commitar**

```bash
cd frontend && npx prettier --check src/pages/pipeline/shared.tsx tests/esteira.test.tsx
git add src/pages/pipeline/shared.tsx tests/esteira.test.tsx
git commit -m "Esteira autoral: a etapa do Roteiro autoral leva à página do Roteiro"
```

---

### Tarefa 6: Esteira com vídeo idêntica, ensaio em cópia (MCP e instância de agente; interface) e relatório

**Arquivos:**
- Criar em `pesquisa/esteira-autoral-<data>/`:
  - `01-copia-de-ensaio.py`, `02-esteira-video.py`, `03-ensaio-mcp-e-agente.py`, `04-ensaio-interface.py` e
    `05-conferir-preservacao.py`;
  - `RELATORIO-ENSAIO.md`, `registro-execucao.md` e `capturas/`.
- Modificar: `docs/metodo-execucao-e-skills/projetos/obra-autoral-piloto.md` (etapa nova) e `docs/STATUS.md`.

**Interfaces:**
- Usa: o código do worktree (Tarefas 1–5) e, como base para adaptar, os roteiros da Fase 1 em
  `pesquisa/autoral-nativo-2026-10-05/`: `01-copia-de-ensaio.py`, `02-conferir-preservacao.py`, `impressao.py`,
  `03-ensaio-mcp.py` e `06-ensaio-interface-completo.py`.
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

- [ ] **Passo 4: ensaio pelo MCP e pela instância de agente (D-E3)**

Adaptar `03-ensaio-mcp.py`. Cada passo grava em `ensaio-mcp-e-agente.json` o **canal** usado:

| # | Passo | Canal |
|---|---|---|
| 1 | Projeto vazio | REST da 8797 (a mesma ação do assistente da tela) |
| 2 | 3 personagens (a Dona Melancia **sem aprovação**), 1 cenário com aparências “manhã” e “tarde”, 1 objeto, imagens sintéticas | **MCP** (`propose_library_item`); aprovações da Biblioteca pela REST da instância de agente |
| 3 | Roteiro autoral de 2 cenas (exemplo “O bolo da mãe”, só dado de ensaio), c01 citando a Dona Melancia | **MCP** (`get_authored_script`, `propose_authored_script`) |
| 4 | Aprovação do roteiro | REST da instância de agente (decisão “agente, ensaio técnico”) |
| 5 | Esteira, uma ação por vez, sempre a do resumo | REST da instância de agente (`/pipeline`, `/pipeline/run`) |
| 6 | Quadro A sintético importado e aprovado (`POST /flow/results`, decisão `provisional`, como em `quadro_aprovado.py`) | REST da instância de agente |
| 7 | Leituras de conferência (roteiro, roteiros de produção) | **MCP** (`get_authored_script`, `list_prompts`) |

**Percurso EA1, sem ciclo:**
1. Roteiro aprovado citando a Dona Melancia pendente.
2. Na Esteira, a c01 mostra o aviso da Biblioteca e a próxima ação `aprovar_conjunto`; o lote aprova o item.
3. Pelo MCP, `get_authored_script` mostra a aprovação atualizada, `needs_review` falso e nenhuma revisão nova.
4. Na Esteira, a origem “ok” com o aviso “Aprovação atualizada”.
5. Seguir até `aguarda_quadro` → quadro A sintético → `exportar` → `pacote_pronto`.

**Renovação legítima:**
1. Editar a identidade da caixa de bolo na Biblioteca.
2. A c01 trava na Esteira e a c02 segue com aviso; o roteiro mostra a mesma fonte alterada.
3. Renovar as fontes pela REST, com o mesmo texto e as fontes relidas pelo MCP, e aprovar.
4. A c01 destrava. O roteiro de produção da c01 fica com revisão nova, e a Esteira pede a aprovação em conjunto de
   novo; nada é aprovado sozinho.

**Conferir:**
- as ações vistas, sem nenhuma ação de leitura;
- o tipo de quem decidiu cada passo (`actor_kind = agent`);
- a proposta pelo roteiro autoral leva a Prompts;
- nada foi gerado: só pacotes e imagens sintéticas.

O relatório **não** diz que a jornada é executável só pelo MCP. Os passos 4–6 vão pela instância de agente.

- [ ] **Passo 5: ensaio pela interface**

Adaptar `06-ensaio-interface-completo.py` (Playwright do venv), com toda escrita e decisão por cliques:
- projeto vazio pelo assistente;
- Biblioteca e roteiro autoral pela tela, com um item pendente citado;
- na Esteira, marcar a cena, conferir o resumo do lote e executar a aprovação em conjunto;
- abrir o Roteiro: selo `authored-approval-updated` e quadro `authored-approval-updates`, sem `authored-stale` nem
  `authored-renew`;
- voltar à Esteira e executar até `aguarda_quadro`;
- na tela da cena, importar o quadro A sintético e aprovar;
- exportar e conferir “Pacote pronto para gerar … vídeo ainda não gerado”;
- editar um item na Biblioteca: no Roteiro, “Precisa de revisão” com as cenas que citam a fonte; na Esteira, só essa
  cena travada; renovar pela tela e aprovar;
- conferir a coluna “Situação na Esteira” do Roteiro e o “próximo passo” da tela da cena.

Capturas da Esteira, do Roteiro (com o aviso e com a fonte alterada) e da tela da cena, no computador (1440) e no
celular (390), temas claro e escuro. Conferir que não há rolagem lateral no celular e juntar os erros do console.
Gravar `ensaio-interface.json` e `capturas/`.

- [ ] **Passo 6: preservação**

Adaptar `02-conferir-preservacao.py`. Condições:
- toda linha que existia na cópia antes continua igual;
- linhas novas só nos projetos do ensaio;
- banco real igual a `estado-real-antes.json`.

Gravar `preservacao.json`.

- [ ] **Passo 7: relatório, registro do método e STATUS**

`RELATORIO-ENSAIO.md` traz:
- critérios 1–5 da lacuna e o contrato EA1, cada item com a evidência (arquivo e números);
- a tabela de canais (MCP × instância de agente);
- o que ficou de fora;
- testes realmente rodados, com a contagem.

No registro do método: a etapa, as ferramentas, as skills realmente invocadas, as falhas com as correções e o ponto
de retomada. No `STATUS`: a entrada nova no topo, apontando a cópia na 8797 para avaliação. Commit no ramo; sem push.
Parar e aguardar a avaliação de Coletex. A integração segue a política (aceite → `main` → encerrar ramo e worktree);
sem migração, não há aplicação ao banco.

---

## Revisão do plano contra a especificação e o parecer

| Critério | Onde |
|---|---|
| 1. Esteira com vídeo idêntica | Tarefa 4, passo 5 (suíte inteira, `test_esteira.py` sem mudança); Tarefa 6, passo 2 (`build_pipeline` igual em todos os projetos com vídeo da cópia) |
| 2. Próximo passo certo: item sem aprovação | `test_item_pendente_aprovado_no_conjunto_nao_trava_roteiro_nem_esteira` |
| 2. Aparência sem imagem | `_images_stage`, reaproveitada sem mudança (testes atuais); ensaio com item sem imagem |
| 2. Roteiro de produção desatualizado | ramo `dependencies`/`_new_images`, sem mudança; renovação legítima no ensaio (Tarefa 6, passo 4) |
| 2. Proposta pendente | `test_proposta_pelo_roteiro_autoral_aparece_para_decidir_em_prompts` (D-E1) |
| 2. Quadro A ausente e pacote desatualizado | `test_percurso_do_roteiro_aprovado_ao_pacote_pronto`; produção sem mudança |
| 3. Nada inventa nem aprova sozinho | nenhuma ação nova; testes conferem que não há revisão nova nem item aprovado sozinho (`len(revisions) == 1`, estado do item) |
| 4. Ensaio em cópia, até “pacote pronto” por pacote simulado | Tarefa 6, passos 4–5, com os canais separados (D-E3) |
| 5. Português, computador e celular, claro e escuro | Tarefa 6, passo 5 |
| **EA1** mesma classificação nas duas telas | `split_changes` única; vista com as listas por revisão; Esteira lê `approved_*`; testes de fontes (Tarefa 1), Roteiro (Tarefa 2) e Esteira conferindo a vista junto (`approved_needs_review`) |
| EA1 operações permitidas e bloqueadas | contrato; `test_aprovacao_depois_da_proposta_e_aviso_e_nao_impede_aprovar`, `test_texto_mudou_e_fonte_alterada_e_aprovar_continua_recusado`, `test_proposta_com_leitura_velha_continua_recusada` |
| EA1 sem reescrever o lido | estado gravado conferido depois da aprovação; histórico da decisão com as aprovações atualizadas |
| EA1 sem ampliar a fichas, sinopse ou fila | `split_changes` só no roteiro autoral; testes de ficha e sinopse sem mudança (Tarefa 1, passo 4) |
| EA1 sem ciclo | `test_aprovacao_depois_da_aprovacao_do_roteiro_e_aviso_sem_ciclo`, `test_item_pendente_aprovado_no_conjunto…`; percurso EA1 no ensaio |
| EA1 renovação legítima | `test_texto_mudou_trava_so_quem_cita_e_renovar_destrava`; ensaio |
| **EA2** retirada de aprovação | `test_retirar_a_aprovacao_trava_so_quem_cita_sem_renovar_nem_aprovar`; `test_retirar_a_aprovacao_e_fonte_alterada` |
| EA2 nova aprovação na mesma revisão | `test_aprovar_de_novo_na_mesma_revisao_segue_com_aviso`; `test_aprovada_de_novo_na_mesma_revisao_volta_a_aviso_com_historico` |
| EA2 aparência alterada ou retirada; item removido | `test_aparencia_alterada_trava_so_quem_a_usa`, `test_aparencia_retirada_pede_ajustar_a_cena`, `test_item_removido_trava_so_quem_o_cita`; Roteiro sem Renovar para retirado (Tarefa 2) |
| EA2 aprovada com posterior recusada ou proposta | `test_esteira_segue_as_fontes_da_aprovada_e_nao_as_da_posterior`; `test_aprovada_com_fonte_alterada_e_proposta_em_dia_pede_aprovar_a_proposta`; Roteiro `authored-approved-stale` (Tarefa 2) |
| **D-E3** canais | tabela da Tarefa 6, passo 4 |
| EA1 no MCP | descrição de `get_authored_script` (Tarefa 1, passo 3); `test_get_authored_script_separa_fonte_alterada_de_aprovacao_atualizada` |
| EA1 item só no elenco da história | contrato (“trava só quem cita”); Roteiro mostra “não citado em nenhuma cena” (Tarefa 2, passo 3) |

**Riscos conhecidos:**
- Cena autoral com origem travada mostra `sem_pacote` mesmo se já tiver pacote. É o mesmo comportamento da cena com
  vídeo sem leitura, e o pacote volta a aparecer quando a origem destrava.
- O percurso do teste da Tarefa 4 pode incluir `atualizar_prompt` se a imagem aprovada não estiver na revisão do
  roteiro de produção. Por isso o teste confere só o primeiro e o último passo, e a ausência de ações de leitura.
- A mudança de `changes`/`needs_review` (só fontes alteradas) muda um contrato da Fase 1. Se algum teste autoral
  antigo depender da regra anterior, ele é listado no registro com o motivo antes de ser ajustado.
