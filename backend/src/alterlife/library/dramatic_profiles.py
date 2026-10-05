"""Ficha dramática do personagem: ler (com as fontes de agora e o que mudou), propor (nova revisão, conferindo as
versões que quem escreveu leu) e decidir (aprovar exige as fontes gravadas ainda atuais). Ver
``domain/dramatic_profile.py``. Só grava em ``character_profiles`` e no histórico: identidade, aparências,
imagens, roteiros, aprovações e pacotes não mudam."""

from __future__ import annotations

import json
import sqlite3

from ..domain.dramatic_profile import (
    CharacterProfilesView,
    DramaticProfileView,
    ProfileChange,
    ProfileDecision,
    ProfileFields,
    ProfileFieldSource,
    ProfilePropose,
    ProfileRevision,
    ProfileSource,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.story_synopsis import STATUS_LABELS
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storyboard.queries import active_blocks, project_row

KIND_ORDER = {"identidade": 0, "aparencia": 1, "papel": 2, "sinopse": 3, "roteiro": 4}


def _character(conn: sqlite3.Connection, entity_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM library_entities WHERE id = ? AND deleted = 0", (entity_id,)).fetchone()
    if row is None:
        raise NotFound("Personagem não encontrado na Biblioteca.", entity_id=entity_id)
    if row["kind"] != "character":
        raise InvalidOperation(
            "Só personagens têm ficha dramática (este item é cenário ou objeto).", code="not_a_character"
        )
    return row


def _sort_key(source: ProfileSource) -> tuple[int, int, str]:
    return (KIND_ORDER[source.kind], source.position or 0, source.label)


def current_sources(conn: sqlite3.Connection, entity: sqlite3.Row) -> list[ProfileSource]:
    """As fontes do personagem agora, com as versões exatas."""
    project_id, entity_id = entity["project_id"], entity["id"]
    out = [
        ProfileSource(
            kind="identidade",
            ref_id=entity_id,
            revision=entity["revision"],
            label=f"Cadastro “{entity['name']}”",
        )
    ]
    for v in conn.execute(
        "SELECT id, name, revision FROM library_variants WHERE entity_id = ? AND deleted = 0 ORDER BY created_at, name",
        (entity_id,),
    ):
        out.append(
            ProfileSource(
                kind="aparencia", ref_id=v["id"], revision=v["revision"], label=f"Aparência “{v['name']}”"
            )
        )
    for r in conn.execute(
        "SELECT id, original_name, revision FROM adaptation_roles WHERE entity_id = ? ORDER BY original_name",
        (entity_id,),
    ):
        out.append(ProfileSource(
            kind="papel", ref_id=r["id"], revision=r["revision"], label=f"Papel da adaptação “{r['original_name']}”"
        ))  # fmt: skip
    synopsis = conn.execute(
        "SELECT revision FROM story_synopses WHERE project_id = ? AND status = 'approved' ORDER BY revision DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    if synopsis is not None:
        out.append(
            ProfileSource(
                kind="sinopse", ref_id=project_id, revision=synopsis["revision"], label="Sinopse aprovada"
            )
        )
    positions = {b["id"]: i + 1 for i, b in enumerate(active_blocks(conn, project_id))}
    linked = {
        r["block_id"]
        for r in conn.execute("SELECT block_id FROM block_library_links WHERE entity_id = ?", (entity_id,))
        if r["block_id"] in positions
    }
    for p in conn.execute("SELECT id, block_id, revision FROM prompts WHERE project_id = ?", (project_id,)):
        if p["block_id"] in linked:
            position = positions[p["block_id"]]
            out.append(ProfileSource(
                kind="roteiro", ref_id=p["id"], revision=p["revision"], label=f"Cena {position:02d}: roteiro",
                position=position,
            ))  # fmt: skip
    return sorted(out, key=_sort_key)


def _changes(recorded: list[ProfileSource], current: list[ProfileSource]) -> list[ProfileChange]:
    """Fontes que mudaram: outra revisão, fonte que deixou de existir ou fonte nova não considerada."""
    now = {(s.kind, s.ref_id): s for s in current}
    then = {(s.kind, s.ref_id): s for s in recorded}
    out: list[tuple[ProfileSource, ProfileChange]] = []
    for key, old in then.items():
        new = now.get(key)
        label = (new or old).label or f"{old.kind} {old.ref_id}"
        if new is None:
            out.append((old, ProfileChange(
                kind="retirado", source_kind=old.kind, ref_id=old.ref_id, label=label, recorded_revision=old.revision,
                current_revision=None, message=f"{label}: não é mais fonte deste personagem (removida ou desligada).",
            )))  # fmt: skip
        elif new.revision != old.revision:
            out.append((new, ProfileChange(
                kind="revisao", source_kind=new.kind, ref_id=new.ref_id, label=label, recorded_revision=old.revision,
                current_revision=new.revision,
                message=f"{label}: na revisão {new.revision} (a ficha usou a {old.revision}).",
            )))  # fmt: skip
    for key, new in now.items():
        if key not in then:
            out.append((new, ProfileChange(
                kind="novo", source_kind=new.kind, ref_id=new.ref_id, label=new.label, recorded_revision=None,
                current_revision=new.revision, message=f"{new.label}: fonte que a ficha não considerou.",
            )))  # fmt: skip
    return [change for _, change in sorted(out, key=lambda pair: _sort_key(pair[0]))]


def _revision(row: sqlite3.Row) -> ProfileRevision:
    return ProfileRevision(
        revision=row["revision"], fields=ProfileFields(**json.loads(row["fields_json"])),
        field_sources=[ProfileFieldSource(**f) for f in json.loads(row["field_sources_json"])],
        sources=[ProfileSource(**s) for s in json.loads(row["sources_json"])],
        author=row["author"], author_kind=row["author_kind"], note=row["note"], created_at=row["created_at"],
        status=row["status"], status_label=STATUS_LABELS[row["status"]], decided_by=row["decided_by"],
        decided_kind=row["decided_kind"], decided_at=row["decided_at"], decision_note=row["decision_note"],
    )  # fmt: skip


def _rows(conn: sqlite3.Connection, entity_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM character_profiles WHERE entity_id = ? ORDER BY revision DESC", (entity_id,)
    ).fetchall()


def _view_in(conn: sqlite3.Connection, entity: sqlite3.Row) -> DramaticProfileView:
    revisions = [_revision(r) for r in _rows(conn, entity["id"])]
    sources = current_sources(conn, entity)
    current = revisions[0] if revisions else None
    approved = next((r for r in revisions if r.status == "approved"), None)
    # Como a sinopse (revisão S1 do Codex): a MOSTRADA é a mais nova, ou a aprovada anterior quando a mais nova foi
    # recusada; cada uma é conferida pelas próprias fontes.
    shown = approved if current is not None and current.status == "rejected" else current
    changes = _changes(current.sources, sources) if current else []
    shown_changes = changes if shown is current else (_changes(shown.sources, sources) if shown else [])
    return DramaticProfileView(
        project_id=entity["project_id"], entity_id=entity["id"], entity_name=entity["name"], current=current,
        approved=approved, shown=shown, changes=changes, needs_review=bool(changes), shown_changes=shown_changes,
        shown_needs_review=bool(shown_changes), current_sources=sources, revisions=revisions,
    )  # fmt: skip


def profile_view(db: Database, entity_id: str) -> DramaticProfileView:
    with db.read() as conn:
        return _view_in(conn, _character(conn, entity_id))


def project_profiles(db: Database, project_id: str) -> CharacterProfilesView:
    with db.read() as conn:
        project_row(conn, project_id)
        entities = conn.execute(
            "SELECT * FROM library_entities WHERE project_id = ? AND kind = 'character' AND deleted = 0 "
            "ORDER BY name COLLATE NOCASE, created_at",
            (project_id,),
        ).fetchall()
        return CharacterProfilesView(project_id=project_id, profiles=[_view_in(conn, e) for e in entities])


def _sources_changed(changes: list[ProfileChange], what: str) -> InvalidOperation:
    return InvalidOperation(
        f"{what} " + " ".join(c.message for c in changes[:6]),
        code="profile_sources_changed",
        changes=[c.model_dump() for c in changes],
    )


def propose_profile(
    db: Database, entity_id: str, data: ProfilePropose, actor: str, actor_kind: str
) -> DramaticProfileView:
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        entity = _character(conn, entity_id)
        rows = _rows(conn, entity_id)
        latest = rows[0]["revision"] if rows else 0
        if data.expected_revision != latest:
            raise RevisionConflict(
                f"A ficha de “{entity['name']}” está na revisão {latest} (o pedido esperava a "
                f"{data.expected_revision}). Nada foi gravado.",
                current_revision=latest,
            )
        sources = current_sources(conn, entity)
        read = [
            ProfileSource(kind=s.kind, ref_id=s.ref_id, revision=s.revision, label="")
            for s in data.sources_read
        ]
        changes = _changes(read, sources)
        if changes:
            raise _sources_changed(
                changes, "As fontes mudaram depois da leitura em que a ficha se baseou: releia e proponha de novo. "
                "Nada foi gravado.",
            )  # fmt: skip
        revision = latest + 1
        conn.execute(
            "INSERT INTO character_profiles (entity_id, revision, project_id, fields_json, field_sources_json, "
            "sources_json, author, author_kind, note, created_at, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'proposed')",
            (entity_id, revision, entity["project_id"], dumps(data.fields.model_dump()),
             dumps([f.model_dump() for f in data.field_sources]), dumps([s.model_dump() for s in sources]),
             actor, kind, data.note, now),
        )  # fmt: skip
        record_history(
            conn, entity["project_id"], "dramatic_profile_proposed",
            f"Ficha dramática de “{entity['name']}”: revisão {revision} proposta ({len(sources)} fontes conferidas).",
            actor, subject_type="dramatic_profile", subject_id=entity_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return _view_in(conn, entity)


def decide_profile(
    db: Database, entity_id: str, data: ProfileDecision, actor: str, actor_kind: str
) -> DramaticProfileView:
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        entity = _character(conn, entity_id)
        rows = _rows(conn, entity_id)
        if not rows:
            raise NotFound(f"“{entity['name']}” ainda não tem ficha dramática.", entity_id=entity_id)
        latest = _revision(rows[0])
        if data.expected_revision != latest.revision:
            raise RevisionConflict(
                f"A ficha está na revisão {latest.revision} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=latest.revision,
            )
        if latest.status != "proposed":
            raise InvalidOperation(
                f"A revisão {latest.revision} já foi {latest.status_label}: proponha uma revisão nova.",
                code="profile_decided",
            )
        if data.decision == "approved":
            changes = _changes(latest.sources, current_sources(conn, entity))
            if changes:
                raise _sources_changed(
                    changes, "As fontes mudaram depois desta revisão: registre uma revisão nova com as fontes atuais "
                    "antes de aprovar.",
                )  # fmt: skip
        conn.execute(
            "UPDATE character_profiles SET status = ?, decided_by = ?, decided_kind = ?, decided_at = ?, "
            "decision_note = ? WHERE entity_id = ? AND revision = ?",
            (data.decision, actor, kind, now, data.note, entity_id, latest.revision),
        )
        record_history(
            conn, entity["project_id"], "dramatic_profile_decided",
            f"Ficha dramática de “{entity['name']}”: revisão {latest.revision} {STATUS_LABELS[data.decision]}"
            + (f" ({data.note})" if data.note else "") + ".",
            actor, subject_type="dramatic_profile", subject_id=entity_id, subject_revision=latest.revision, now=now,
        )  # fmt: skip
        return _view_in(conn, entity)
