"""Sinopse da história que está sendo produzida: propor (nova revisão, com as versões exatas dos roteiros de
produção de agora), decidir (aprovar ou recusar a revisão mais nova) e ler, com o sinal de “precisa de revisão”
quando algum roteiro usado mudou. Ver ``domain/story_synopsis.py``. Não altera roteiros nem aprovações."""

from __future__ import annotations

import hashlib
import json
import sqlite3

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.story_synopsis import (
    STATUS_LABELS,
    SourceChange,
    StorySynopsisView,
    SynopsisDecision,
    SynopsisExcerpt,
    SynopsisPropose,
    SynopsisRevision,
    SynopsisSource,
)
from ..prompts import service as prompts
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storyboard.queries import active_blocks, project_row


def _revision(row: sqlite3.Row) -> SynopsisRevision:
    return SynopsisRevision(
        revision=row["revision"], logline=row["logline"], synopsis=row["synopsis"],
        source_map=[SynopsisExcerpt(**e) for e in json.loads(row["source_map_json"])],
        sources=[SynopsisSource(**s) for s in json.loads(row["sources_json"])],
        author=row["author"], author_kind=row["author_kind"], note=row["note"], created_at=row["created_at"],
        status=row["status"], status_label=STATUS_LABELS[row["status"]], decided_by=row["decided_by"],
        decided_kind=row["decided_kind"], decided_at=row["decided_at"], decision_note=row["decision_note"],
    )  # fmt: skip


def _rows(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM story_synopses WHERE project_id = ? ORDER BY revision DESC", (project_id,)
    ).fetchall()


def _changes(conn: sqlite3.Connection, project_id: str, sources: list[SynopsisSource]) -> list[SourceChange]:
    """Roteiros de produção que mudaram desde a revisão: outra revisão, roteiro retirado ou cena nova com roteiro."""
    positions = {b["id"]: i + 1 for i, b in enumerate(active_blocks(conn, project_id))}
    current = {
        r["block_id"]: r
        for r in conn.execute(
            "SELECT id, block_id, revision FROM prompts WHERE project_id = ?", (project_id,)
        )
        if r["block_id"] in positions
    }
    out: list[SourceChange] = []
    recorded = {s.block_id: s for s in sources}
    for source in sources:
        now = current.get(source.block_id)
        if now is None or now["id"] != source.prompt_id:
            out.append(SourceChange(
                kind="retirado", block_id=source.block_id, position=source.position, prompt_id=source.prompt_id,
                recorded_revision=source.prompt_revision, current_revision=None,
                message=f"Cena {source.position:02d}: o roteiro usado não é mais o desta cena.",
            ))  # fmt: skip
        elif now["revision"] != source.prompt_revision:
            out.append(SourceChange(
                kind="revisao", block_id=source.block_id, position=positions.get(source.block_id, source.position),
                prompt_id=source.prompt_id, recorded_revision=source.prompt_revision, current_revision=now["revision"],
                message=(f"Cena {positions.get(source.block_id, source.position):02d}: roteiro na revisão "
                         f"{now['revision']} (a sinopse usou a {source.prompt_revision})."),
            ))  # fmt: skip
    for block_id, now in current.items():
        if block_id not in recorded:
            out.append(SourceChange(
                kind="novo", block_id=block_id, position=positions[block_id], prompt_id=now["id"],
                recorded_revision=None, current_revision=now["revision"],
                message=f"Cena {positions[block_id]:02d}: roteiro que a sinopse não considerou.",
            ))  # fmt: skip
    return sorted(out, key=lambda c: c.position or 0)


def synopsis_view(db: Database, project_id: str) -> StorySynopsisView:
    with db.read() as conn:
        project_row(conn, project_id)
        revisions = [_revision(r) for r in _rows(conn, project_id)]
        current = revisions[0] if revisions else None
        approved = next((r for r in revisions if r.status == "approved"), None)
        # A mais nova decide a proposta/aprovação; a MOSTRADA é a mais nova, ou a aprovada anterior quando a mais nova
        # foi recusada. Cada uma é conferida pelas próprias fontes (revisão S1 do Codex, 04/10/2026).
        shown = approved if current is not None and current.status == "rejected" else current
        changes = _changes(conn, project_id, current.sources) if current else []
        shown_changes = (
            changes if shown is current else (_changes(conn, project_id, shown.sources) if shown else [])
        )
    return StorySynopsisView(
        project_id=project_id, current=current, approved=approved, changes=changes,
        needs_review=bool(changes), shown=shown, shown_changes=shown_changes,
        shown_needs_review=bool(shown_changes), revisions=revisions,
    )  # fmt: skip


def approved_in_use(conn: sqlite3.Connection, project_id: str) -> tuple[int, bool] | None:
    """A sinopse aprovada mais nova e se ela precisa de revisão (algum roteiro dela mudou). Usada como fonte pela
    ficha dramática (FD2 da revisão do Codex): a validade muda sem mudar o número da revisão."""
    row = conn.execute(
        "SELECT * FROM story_synopses WHERE project_id = ? AND status = 'approved' ORDER BY revision DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    if row is None:
        return None
    return row["revision"], bool(_changes(conn, project_id, _revision(row).sources))


def _sources(db: Database, project_id: str) -> list[SynopsisSource]:
    """As versões exatas de todos os roteiros de produção do projeto agora (o que a sinopse está resumindo)."""
    board = prompts.prompts_board(db, project_id)
    return [
        SynopsisSource(
            block_id=e.block_id, position=e.position, prompt_id=e.prompt.id, prompt_revision=e.prompt.revision,
            review_state=e.prompt.review.state.value if hasattr(e.prompt.review.state, "value") else str(e.prompt.review.state),
            text_sha256=hashlib.sha256(e.prompt.text.encode("utf-8")).hexdigest(),
        )
        for e in board.entries
        if e.prompt is not None
    ]  # fmt: skip


def propose_synopsis(
    db: Database, project_id: str, data: SynopsisPropose, actor: str, actor_kind: str
) -> StorySynopsisView:
    sources = _sources(db, project_id)
    if not sources:
        raise InvalidOperation(
            "O projeto ainda não tem roteiros de produção: não há o que resumir.", code="no_scripts"
        )
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        project_row(conn, project_id)
        rows = _rows(conn, project_id)
        latest = rows[0]["revision"] if rows else 0
        if data.expected_revision != latest:
            raise RevisionConflict(
                f"A sinopse está na revisão {latest} (o pedido esperava a {data.expected_revision}). Nada foi gravado.",
                current_revision=latest,
            )
        revision = latest + 1
        conn.execute(
            "INSERT INTO story_synopses (project_id, revision, logline, synopsis, source_map_json, sources_json, "
            "author, author_kind, note, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'proposed')",
            (project_id, revision, data.logline.strip(), data.synopsis.strip(),
             dumps([e.model_dump() for e in data.source_map]), dumps([s.model_dump() for s in sources]),
             actor, kind, data.note, now),
        )  # fmt: skip
        record_history(
            conn, project_id, "story_synopsis_proposed",
            f"Sinopse da adaptação: revisão {revision} proposta ({len(sources)} roteiros de produção como fonte).",
            actor, subject_type="story_synopsis", subject_id=project_id, subject_revision=revision, now=now,
        )  # fmt: skip
    return synopsis_view(db, project_id)


def decide_synopsis(
    db: Database, project_id: str, data: SynopsisDecision, actor: str, actor_kind: str
) -> StorySynopsisView:
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        project_row(conn, project_id)
        rows = _rows(conn, project_id)
        if not rows:
            raise NotFound("O projeto ainda não tem sinopse.", project_id=project_id)
        latest = _revision(rows[0])
        if data.expected_revision != latest.revision:
            raise RevisionConflict(
                f"A sinopse está na revisão {latest.revision} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=latest.revision,
            )
        if latest.status != "proposed":
            raise InvalidOperation(
                f"A revisão {latest.revision} já foi {latest.status_label}: proponha uma revisão nova.",
                code="synopsis_decided",
            )
        changes = _changes(conn, project_id, latest.sources)
        if data.decision == "approved" and changes:
            raise InvalidOperation(
                "Os roteiros usados mudaram depois desta revisão: registre uma revisão nova da sinopse com os "
                "roteiros atuais antes de aprovar. " + " ".join(c.message for c in changes[:5]),
                code="synopsis_sources_changed",
                changes=[c.model_dump() for c in changes],
            )
        conn.execute(
            "UPDATE story_synopses SET status = ?, decided_by = ?, decided_kind = ?, decided_at = ?, decision_note = ? "
            "WHERE project_id = ? AND revision = ?",
            (data.decision, actor, kind, now, data.note, project_id, latest.revision),
        )
        record_history(
            conn, project_id, "story_synopsis_decided",
            f"Sinopse da adaptação: revisão {latest.revision} {STATUS_LABELS[data.decision]}"
            + (f" ({data.note})" if data.note else "") + ".",
            actor, subject_type="story_synopsis", subject_id=project_id, subject_revision=latest.revision, now=now,
        )  # fmt: skip
    return synopsis_view(db, project_id)
