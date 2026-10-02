"""Títulos das cenas pela leitura narrativa aceita: prévia (atual × proposto) e aplicação só do que a pessoa marcar.

Trocar o título cria uma revisão nova da cena (em rascunho, para aprovar de novo); a revisão anterior fica no
histórico; o prompt da cena fica desatualizado até ser atualizado (o título entra no cabeçalho do texto).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import DomainError
from ..domain.models import BlockPatch
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storyboard.service import update_block
from .service import narrative_view


class TitleProposal(BaseModel):
    block_id: str
    position: int
    block_revision: int
    current: str
    proposed: str
    reading_proposal_id: str | None = None
    agent: str | None = None


class TitleChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_id: str
    expected_revision: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)


class TitlesApply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[TitleChoice] = Field(min_length=1, max_length=500)


class TitlesApplyResult(BaseModel):
    changed: list[str]
    failed: list[str]
    message: str


def title_proposals(db: Database, project_id: str) -> list[TitleProposal]:
    view = narrative_view(db, project_id)
    with db.read() as conn:
        revisions = {
            r["id"]: r["revision"]
            for r in conn.execute(
                "SELECT id, revision FROM storyboard_blocks WHERE project_id = ? AND deleted = 0",
                (project_id,),
            )
        }
    return [
        TitleProposal(
            block_id=b.block_id, position=b.position, block_revision=revisions[b.block_id], current=b.current_title,
            proposed=b.reading.title, reading_proposal_id=b.proposal_id, agent=b.agent,
        )
        for b in view.blocks
        if b.reading is not None and b.reading.title.strip() and b.reading.title.strip() != b.current_title.strip()
    ]  # fmt: skip


def apply_titles(
    db: Database, project_id: str, data: TitlesApply, actor: str, actor_kind: str
) -> TitlesApplyResult:
    proposals = {p.block_id: p for p in title_proposals(db, project_id)}
    changed: list[str] = []
    failed: list[str] = []
    for choice in data.items:
        proposal = proposals.get(choice.block_id)
        if proposal is None:
            failed.append(f"{choice.block_id[:8]}: sem título proposto pela leitura para esta cena")
            continue
        try:
            update_block(
                db, choice.block_id, choice.expected_revision, BlockPatch(title=choice.title), actor=actor,
                note=f"Título pela leitura narrativa ({(proposal.reading_proposal_id or '?')[:8]}, de {proposal.agent}).",
                provenance={"via": "leitura narrativa", "reading_proposal_id": proposal.reading_proposal_id,
                            "actor_kind": actor_kind, "previous_title": proposal.current},
            )  # fmt: skip
            changed.append(f"Cena {proposal.position:02d}: “{proposal.current}” → “{choice.title}”")
        except DomainError as exc:
            failed.append(f"Cena {proposal.position:02d}: {exc}")
    who = "agente" if actor_kind == "agent" else "usuário"
    message = f"{len(changed)} título(s) trocado(s) por {actor} ({who}); as cenas voltam para revisão." + (
        f" {len(failed)} não trocado(s)." if failed else ""
    )
    with db.transaction() as conn:
        record_history(
            conn, project_id, "narrative_titles_applied", message, actor, subject_type="project", subject_id=project_id,
            details={"actor_kind": actor_kind, "changed": changed, "failed": failed}, now=utc_now(),
        )  # fmt: skip
    return TitlesApplyResult(changed=changed, failed=failed, message=message)
