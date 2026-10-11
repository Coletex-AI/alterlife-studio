"""Biblioteca do projeto: itens, variantes, imagens de referência, vínculos aos blocos e decisões humanas.

Regras:
- editar ou remover confere a revisão esperada (conflito → nada é gravado);
- cada alteração cria nova revisão com instantâneo completo (histórico imutável);
- remover é lógico: o registro sai da biblioteca, mas fica no histórico e nas revisões dos prompts que o usaram;
- imagens são guardadas pelo conteúdo (SHA-256) na pasta do projeto; o navegador nunca envia caminhos;
- vínculos de elenco são da adaptação: não mudam a revisão do bloco do storyboard nem sua aprovação.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from dataclasses import dataclass

from ..authored.origin import ensure_not_authored
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.library import (
    KIND_LABELS,
    MAX_NAME_CHARS,
    BlockCast,
    BlockCastUpdate,
    EntityBlocksUpdate,
    EntityCreate,
    EntityKind,
    EntityPatch,
    EntityView,
    LibraryOrigin,
    LibraryView,
    PilotExampleFrame,
    PilotExampleView,
    PilotSuggestionsView,
    ReferenceAttach,
    ReferencePatch,
    ReferenceView,
    SuggestionsApplied,
    SuggestionVariantView,
    SuggestionView,
    UploadResult,
    VariantCreate,
    VariantPatch,
    VariantView,
)
from ..domain.models import (
    Availability,
    Decision,
    DecisionInfo,
    ReviewInfo,
    ReviewState,
    RevisionEntry,
    SubjectType,
)
from ..domain.revisions import check_item_decision, check_revision, derive_item_review, is_repeated_decision
from ..projects.service import _linked_roots, live_availability
from ..storage.approvals import decision_summary, insert_decision
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.queries import active_blocks, project_row, subject_decisions
from .images import clean_original_name, inspect_image
from .queries import (
    LibraryData,
    cast_members,
    entity_view,
    image_asset,
    image_available,
    load_library,
    reference_view,
    sorted_entity_ids,
    variant_view,
)
from .suggestions import BY_KEY, EXAMPLE_ENTITY_KEY, EXAMPLE_FRAMES, PILOT_SOURCE_ID, SUGGESTIONS

ENTITY_FIELDS = ("kind", "name", "identity_spec", "style_spec", "notes")
VARIANT_FIELDS = ("name", "variant_spec", "notes")
REFERENCE_FIELDS = ("asset_id", "caption", "variant_id")
FIELD_LABELS = {
    "kind": "tipo",
    "name": "nome",
    "identity_spec": "identidade",
    "style_spec": "estilo",
    "notes": "notas",
    "variant_spec": "o que muda",
    "asset_id": "imagem",
    "caption": "legenda",
    "variant_id": "variante",
    "deleted": "remoção",
}


def _labels(fields) -> str:
    return ", ".join(FIELD_LABELS.get(f, f) for f in fields)


def _touch_project(conn: sqlite3.Connection, project_id: str, now: str) -> None:
    conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))


def _check_expected(row: sqlite3.Row, expected: int, what: str) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(
            f"{what} foi alterado (revisão atual {row['revision']}, esperada {expected}). "
            "Nada foi gravado; recarregue para ver a versão atual.",
            current_revision=row["revision"],
        )


# ------------------------------------------------------------------ registros ativos


def _entity_row(conn: sqlite3.Connection, entity_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM library_entities WHERE id = ?", (entity_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound("Item da biblioteca não encontrado (pode ter sido removido).", entity_id=entity_id)
    return row


def _variant_row(conn: sqlite3.Connection, variant_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM library_variants WHERE id = ?", (variant_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound("Variante não encontrada (pode ter sido removida).", variant_id=variant_id)
    _entity_row(conn, row["entity_id"])
    return row


def _reference_row(conn: sqlite3.Connection, reference_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM library_references WHERE id = ?", (reference_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound(
            "Imagem de referência não encontrada (pode ter sido removida).", reference_id=reference_id
        )
    _entity_row(conn, row["entity_id"])
    return row


def _entity_label(row: sqlite3.Row) -> str:
    return f"{KIND_LABELS[EntityKind(row['kind'])]} “{row['name']}”"


def _variant_label(variant: sqlite3.Row, entity: sqlite3.Row) -> str:
    return f"Variante “{variant['name']}” de “{entity['name']}”"


def _reference_label(reference: sqlite3.Row, entity: sqlite3.Row) -> str:
    caption = f" “{reference['caption']}”" if reference["caption"] else ""
    return f"Imagem{caption} de “{entity['name']}”"


def _variant_of(conn: sqlite3.Connection, variant_id: str | None, entity_id: str) -> sqlite3.Row | None:
    if variant_id is None:
        return None
    row = conn.execute("SELECT * FROM library_variants WHERE id = ?", (variant_id,)).fetchone()
    if row is None or row["deleted"] or row["entity_id"] != entity_id:
        raise InvalidOperation("A variante escolhida não pertence a este item.", code="unknown_variant")
    return row


# ------------------------------------------------------------------ estados e revisões


def _entity_state(row: sqlite3.Row) -> dict:
    return {
        "kind": row["kind"],
        "name": row["name"],
        "identity_spec": row["identity_spec"],
        "style_spec": row["style_spec"],
        "notes": row["notes"],
        "deleted": bool(row["deleted"]),
    }


def _variant_state(row: sqlite3.Row) -> dict:
    return {
        "entity_id": row["entity_id"],
        "name": row["name"],
        "variant_spec": row["variant_spec"],
        "notes": row["notes"],
        "deleted": bool(row["deleted"]),
    }


def _reference_state(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    asset = conn.execute("SELECT sha256 FROM assets WHERE id = ?", (row["asset_id"],)).fetchone()
    return {
        "entity_id": row["entity_id"],
        "variant_id": row["variant_id"],
        "asset_id": row["asset_id"],
        "sha256": asset["sha256"] if asset else None,
        "caption": row["caption"],
        "deleted": bool(row["deleted"]),
    }


def _write_entity(conn, row, state, *, change_kind, changed, actor, note, now) -> int:
    revision = row["revision"] + 1
    conn.execute(
        "UPDATE library_entities SET kind = ?, name = ?, identity_spec = ?, style_spec = ?, notes = ?, "
        "base_state = ?, revision = ?, deleted = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (
            state["kind"],
            state["name"],
            state["identity_spec"],
            state["style_spec"],
            state["notes"],
            ReviewState.DRAFT.value,
            revision,
            1 if state["deleted"] else 0,
            now,
            row["id"],
            row["revision"],
        ),
    )
    conn.execute(
        "INSERT INTO library_entity_revisions (entity_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], revision, change_kind, dumps(changed), dumps(state), actor, note, now),
    )
    return revision


def _write_variant(conn, row, state, *, change_kind, changed, actor, note, now) -> int:
    revision = row["revision"] + 1
    conn.execute(
        "UPDATE library_variants SET name = ?, variant_spec = ?, notes = ?, base_state = ?, revision = ?, "
        "deleted = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (
            state["name"],
            state["variant_spec"],
            state["notes"],
            ReviewState.DRAFT.value,
            revision,
            1 if state["deleted"] else 0,
            now,
            row["id"],
            row["revision"],
        ),
    )
    conn.execute(
        "INSERT INTO library_variant_revisions (variant_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], revision, change_kind, dumps(changed), dumps(state), actor, note, now),
    )
    return revision


def _write_reference(conn, row, state, *, change_kind, changed, actor, note, now) -> int:
    revision = row["revision"] + 1
    conn.execute(
        "UPDATE library_references SET variant_id = ?, asset_id = ?, caption = ?, base_state = ?, revision = ?, "
        "deleted = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (
            state["variant_id"],
            state["asset_id"],
            state["caption"],
            ReviewState.DRAFT.value,
            revision,
            1 if state["deleted"] else 0,
            now,
            row["id"],
            row["revision"],
        ),
    )
    conn.execute(
        "INSERT INTO library_reference_revisions (reference_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], revision, change_kind, dumps(changed), dumps(state), actor, note, now),
    )
    return revision


def _revision_entries(rows) -> list[RevisionEntry]:
    return [
        RevisionEntry(
            revision=row["revision"],
            change_kind=row["change_kind"],
            changed_fields=json.loads(row["changed_fields_json"]),
            snapshot=json.loads(row["snapshot_json"]),
            actor=row["actor"],
            note=row["note"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


# ------------------------------------------------------------------ leitura


def _label_key(label: str) -> str:
    """Rótulos “01” e “1” são o mesmo bloco do pacote."""
    label = label.strip()
    return str(int(label)) if label.isdigit() else label


def _is_pilot_project(conn: sqlite3.Connection, project_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM imports WHERE project_id = ? AND source_url LIKE ? LIMIT 1",
        (project_id, f"%{PILOT_SOURCE_ID}%"),
    ).fetchone()
    return row is not None


def _added_suggestion_keys(conn: sqlite3.Connection, project_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT suggestion_key FROM library_entities WHERE project_id = ? AND deleted = 0 "
        "AND suggestion_key IS NOT NULL",
        (project_id,),
    )
    return {row["suggestion_key"] for row in rows}


def suggestions_available(conn: sqlite3.Connection, project_id: str) -> bool:
    """Há sugestões do piloto ainda não acrescentadas (só em projeto importado do piloto)."""
    return _is_pilot_project(conn, project_id) and bool(
        {s.key for s in SUGGESTIONS} - _added_suggestion_keys(conn, project_id)
    )


def library_view(db: Database, store: MediaStore, project_id: str) -> LibraryView:
    with db.read() as conn:
        project_row(conn, project_id)
        data = load_library(conn, project_id)
        entities = [entity_view(data, store, entity_id) for entity_id in sorted_entity_ids(data)]
        counts = {state: 0 for state in ReviewState}
        for entity in entities:
            counts[entity.review.state] += 1
        available = suggestions_available(conn, project_id)
        return LibraryView(
            project_id=project_id, entities=entities, counts=counts, suggestions_available=available
        )


def get_entity(db: Database, store: MediaStore, entity_id: str) -> EntityView:
    with db.read() as conn:
        row = _entity_row(conn, entity_id)
        return entity_view(load_library(conn, row["project_id"]), store, entity_id)


def _entity_view_in(conn: sqlite3.Connection, store: MediaStore, entity_id: str) -> EntityView:
    row = conn.execute("SELECT project_id FROM library_entities WHERE id = ?", (entity_id,)).fetchone()
    return entity_view(load_library(conn, row["project_id"]), store, entity_id)


def entity_revisions(db: Database, entity_id: str) -> list[RevisionEntry]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM library_entities WHERE id = ?", (entity_id,)).fetchone() is None:
            raise NotFound("Item da biblioteca não encontrado.", entity_id=entity_id)
        rows = conn.execute(
            "SELECT * FROM library_entity_revisions WHERE entity_id = ? ORDER BY revision DESC", (entity_id,)
        ).fetchall()
    return _revision_entries(rows)


def variant_revisions(db: Database, variant_id: str) -> list[RevisionEntry]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM library_variants WHERE id = ?", (variant_id,)).fetchone() is None:
            raise NotFound("Variante não encontrada.", variant_id=variant_id)
        rows = conn.execute(
            "SELECT * FROM library_variant_revisions WHERE variant_id = ? ORDER BY revision DESC",
            (variant_id,),
        ).fetchall()
    return _revision_entries(rows)


def reference_revisions(db: Database, reference_id: str) -> list[RevisionEntry]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM library_references WHERE id = ?", (reference_id,)).fetchone() is None:
            raise NotFound("Imagem de referência não encontrada.", reference_id=reference_id)
        rows = conn.execute(
            "SELECT * FROM library_reference_revisions WHERE reference_id = ? ORDER BY revision DESC",
            (reference_id,),
        ).fetchall()
    return _revision_entries(rows)


# ------------------------------------------------------------------ itens


def _insert_entity(
    conn: sqlite3.Connection,
    project_id: str,
    data: EntityCreate,
    *,
    actor: str,
    origin: LibraryOrigin,
    suggestion_key: str | None,
    base_state: ReviewState,
    now: str,
    revision_note: str | None = None,
) -> str:
    entity_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO library_entities (id, project_id, kind, name, identity_spec, style_spec, notes, origin, "
        "suggestion_key, base_state, revision, deleted, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
        (
            entity_id,
            project_id,
            data.kind.value,
            data.name,
            data.identity_spec,
            data.style_spec,
            data.notes,
            origin.value,
            suggestion_key,
            base_state.value,
            now,
            now,
        ),
    )
    state = {
        "kind": data.kind.value,
        "name": data.name,
        "identity_spec": data.identity_spec,
        "style_spec": data.style_spec,
        "notes": data.notes,
        "deleted": False,
    }
    note = revision_note if revision_note is not None else ("sugestão do piloto" if origin == LibraryOrigin.PILOT_SUGGESTION else None)
    conn.execute(
        "INSERT INTO library_entity_revisions (entity_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, 1, 'created', ?, ?, ?, ?, ?)",
        (entity_id, dumps(list(ENTITY_FIELDS)), dumps(state), actor, note, now),
    )
    label = f"{KIND_LABELS[data.kind]} “{data.name}”"
    record_history(
        conn,
        project_id,
        "library_entity_created",
        f"{label} criado na biblioteca" + (" (sugestão do piloto, em rascunho)." if origin == LibraryOrigin.PILOT_SUGGESTION else "."),
        actor,
        subject_type=SubjectType.LIBRARY_ENTITY.value,
        subject_id=entity_id,
        subject_revision=1,
        details={"origin": origin.value, "suggestion_key": suggestion_key},
        now=now,
    )
    return entity_id


def create_entity(
    db: Database, store: MediaStore, project_id: str, data: EntityCreate, actor: str = "revisor local",
    *, revision_note: str | None = None,
) -> EntityView:
    """create_entity do plano: cria um personagem, cenário ou objeto em rascunho (revisão 1)."""
    with db.transaction() as conn:
        project_row(conn, project_id)
        now = utc_now()
        entity_id = _insert_entity(
            conn,
            project_id,
            data,
            actor=actor,
            origin=LibraryOrigin.USER,
            suggestion_key=None,
            base_state=ReviewState.DRAFT,
            now=now,
            revision_note=revision_note,
        )
        _touch_project(conn, project_id, now)
        return _entity_view_in(conn, store, entity_id)


def _edit_entity(conn, row, changes: dict, *, actor: str, note: str | None, now: str) -> int | None:
    """Grava a revisão nova do item se algo mudou; devolve a revisão (None se nada mudou)."""
    current = _entity_state(row)
    new = dict(current)
    new.update({k: (v.value if isinstance(v, EntityKind) else v) for k, v in changes.items()})
    changed = [f for f in ENTITY_FIELDS if new[f] != current[f]]
    if not changed:
        return None
    revision = _write_entity(conn, row, new, change_kind="edited", changed=changed, actor=actor, note=note, now=now)
    record_history(
        conn,
        row["project_id"],
        "library_entity_updated",
        f"{_entity_label(row)} editado: {_labels(changed)}.",
        actor,
        subject_type=SubjectType.LIBRARY_ENTITY.value,
        subject_id=row["id"],
        subject_revision=revision,
        details={"changed": changed},
        now=now,
    )
    return revision


def update_entity(
    db: Database,
    store: MediaStore,
    entity_id: str,
    expected_revision: int,
    patch: EntityPatch,
    actor: str = "revisor local",
) -> EntityView:
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _entity_row(conn, entity_id)
        _check_expected(row, expected_revision, _entity_label(row))
        now = utc_now()
        if _edit_entity(conn, row, changes, actor=actor, note=None, now=now) is not None:
            _touch_project(conn, row["project_id"], now)
        return _entity_view_in(conn, store, entity_id)


def propose_entity_edit(
    db: Database,
    store: MediaStore,
    entity_id: str,
    expected_revision: int,
    patch: EntityPatch,
    appearance: VariantCreate | None,
    actor: str,
    note: str,
) -> tuple[EntityView, int]:
    """Proposta do agente (MCP): edita o texto do item e cria ou edita uma aparência pelo nome, numa transação.
    Tudo fica em rascunho (aprovação anterior fica desatualizada); revisão lida mudou → conflito, nada gravado.
    Devolve a vista e a revisão do item depois da proposta."""
    changes = patch.changed_fields()
    if "kind" in changes:
        raise InvalidOperation("A proposta não troca o tipo do item.", code="kind_change")
    if not changes and appearance is None:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _entity_row(conn, entity_id)
        _check_expected(row, expected_revision, _entity_label(row))
        now = utc_now()
        revision = _edit_entity(conn, row, changes, actor=actor, note=note, now=now)
        variant_changed = False
        if appearance is not None:
            wanted = appearance.name.strip().casefold()
            existing = next((v for v in conn.execute(
                "SELECT * FROM library_variants WHERE entity_id = ? AND deleted = 0", (entity_id,)
            ) if v["name"].strip().casefold() == wanted), None)  # fmt: skip
            if existing is None:
                _insert_variant(conn, _entity_row(conn, entity_id), appearance, actor=actor, origin=LibraryOrigin.USER,
                                base_state=ReviewState.DRAFT, now=now, revision_note=note)  # fmt: skip
                variant_changed = True
            else:
                current = _variant_state(existing)
                new = {**current, "variant_spec": appearance.variant_spec, "notes": appearance.notes or current["notes"]}
                changed = [f for f in VARIANT_FIELDS if new[f] != current[f]]
                if changed:
                    variant_revision = _write_variant(conn, existing, new, change_kind="edited", changed=changed,
                                                      actor=actor, note=note, now=now)  # fmt: skip
                    record_history(
                        conn, row["project_id"], "library_variant_updated",
                        f"{_variant_label(existing, row)} editada: {_labels(changed)}.", actor,
                        subject_type=SubjectType.LIBRARY_VARIANT.value, subject_id=existing["id"],
                        subject_revision=variant_revision, details={"changed": changed}, now=now,
                    )  # fmt: skip
                    variant_changed = True
        if revision is None and not variant_changed:
            raise InvalidOperation("A proposta é igual ao que já está gravado.", code="nothing_changed")
        _touch_project(conn, row["project_id"], now)
        return _entity_view_in(conn, store, entity_id), revision or row["revision"]


def delete_entity(db: Database, entity_id: str, expected_revision: int, actor: str = "revisor local") -> None:
    """Remoção lógica: o item sai da biblioteca e do elenco dos blocos, mas fica no histórico."""
    with db.transaction() as conn:
        row = _entity_row(conn, entity_id)
        label = _entity_label(row)
        _check_expected(row, expected_revision, label)
        state = _entity_state(row)
        state["deleted"] = True
        now = utc_now()
        revision = _write_entity(
            conn, row, state, change_kind="deleted", changed=["deleted"], actor=actor, note=None, now=now
        )
        positions = {b["id"]: p for p, b in enumerate(active_blocks(conn, row["project_id"]), start=1)}
        linked = sorted(
            positions[link["block_id"]]
            for link in conn.execute(
                "SELECT block_id FROM block_library_links WHERE entity_id = ?", (entity_id,)
            )
            if link["block_id"] in positions
        )
        conn.execute("DELETE FROM block_library_links WHERE entity_id = ?", (entity_id,))
        where = f" Saiu do elenco dos blocos {', '.join(f'{p:02d}' for p in linked)}." if linked else ""
        record_history(
            conn,
            row["project_id"],
            "library_entity_deleted",
            f"{label} removido da biblioteca.{where}",
            actor,
            subject_type=SubjectType.LIBRARY_ENTITY.value,
            subject_id=entity_id,
            subject_revision=revision,
            details={"blocks": linked},
            now=now,
        )
        _touch_project(conn, row["project_id"], now)


# ------------------------------------------------------------------ variantes


def _insert_variant(
    conn: sqlite3.Connection,
    entity: sqlite3.Row,
    data: VariantCreate,
    *,
    actor: str,
    origin: LibraryOrigin,
    base_state: ReviewState,
    now: str,
    revision_note: str | None = None,
) -> str:
    variant_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO library_variants (id, project_id, entity_id, name, variant_spec, notes, origin, base_state, "
        "revision, deleted, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
        (
            variant_id,
            entity["project_id"],
            entity["id"],
            data.name,
            data.variant_spec,
            data.notes,
            origin.value,
            base_state.value,
            now,
            now,
        ),
    )
    state = {
        "entity_id": entity["id"],
        "name": data.name,
        "variant_spec": data.variant_spec,
        "notes": data.notes,
        "deleted": False,
    }
    conn.execute(
        "INSERT INTO library_variant_revisions (variant_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, 1, 'created', ?, ?, ?, ?, ?)",
        (
            variant_id,
            dumps(list(VARIANT_FIELDS)),
            dumps(state),
            actor,
            revision_note if revision_note is not None else ("sugestão do piloto" if origin == LibraryOrigin.PILOT_SUGGESTION else None),
            now,
        ),
    )
    record_history(
        conn,
        entity["project_id"],
        "library_variant_created",
        f"Variante “{data.name}” criada para “{entity['name']}”.",
        actor,
        subject_type=SubjectType.LIBRARY_VARIANT.value,
        subject_id=variant_id,
        subject_revision=1,
        details={"entity_id": entity["id"]},
        now=now,
    )
    return variant_id


def _variant_name_taken(
    conn: sqlite3.Connection, entity_id: str, name: str, except_id: str | None = None
) -> bool:
    """Nomes de variante são únicos no item, sem diferenciar maiúsculas nem espaços nas pontas."""
    wanted = name.strip().casefold()
    return any(
        row["name"].strip().casefold() == wanted
        for row in conn.execute(
            "SELECT id, name FROM library_variants WHERE entity_id = ? AND deleted = 0", (entity_id,)
        )
        if row["id"] != except_id
    )


def add_entity_variant(
    db: Database, store: MediaStore, entity_id: str, data: VariantCreate, actor: str = "revisor local",
    *, revision_note: str | None = None,
) -> VariantView:
    """add_entity_variant do plano: o mesmo item ganha uma variante (ex.: outro figurino), em rascunho."""
    with db.transaction() as conn:
        entity = _entity_row(conn, entity_id)
        if _variant_name_taken(conn, entity_id, data.name):
            raise InvalidOperation(
                f"“{entity['name']}” já tem uma variante chamada “{data.name}”.", code="variant_exists"
            )
        now = utc_now()
        variant_id = _insert_variant(
            conn, entity, data, actor=actor, origin=LibraryOrigin.USER, base_state=ReviewState.DRAFT, now=now,
            revision_note=revision_note,
        )
        _touch_project(conn, entity["project_id"], now)
        data_view = load_library(conn, entity["project_id"])
        return variant_view(data_view, data_view.variants[variant_id])


def update_variant(
    db: Database,
    store: MediaStore,
    variant_id: str,
    expected_revision: int,
    patch: VariantPatch,
    actor: str = "revisor local",
) -> VariantView:
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _variant_row(conn, variant_id)
        entity = _entity_row(conn, row["entity_id"])
        label = _variant_label(row, entity)
        _check_expected(row, expected_revision, label)
        current = _variant_state(row)
        new = dict(current)
        new.update(changes)
        changed = [f for f in VARIANT_FIELDS if new[f] != current[f]]
        if changed:
            if "name" in changed and _variant_name_taken(conn, row["entity_id"], new["name"], variant_id):
                raise InvalidOperation(
                    f"“{entity['name']}” já tem uma variante chamada “{new['name']}”.", code="variant_exists"
                )
            now = utc_now()
            revision = _write_variant(
                conn, row, new, change_kind="edited", changed=changed, actor=actor, note=None, now=now
            )
            record_history(
                conn,
                row["project_id"],
                "library_variant_updated",
                f"{label} editada: {_labels(changed)}.",
                actor,
                subject_type=SubjectType.LIBRARY_VARIANT.value,
                subject_id=variant_id,
                subject_revision=revision,
                details={"changed": changed},
                now=now,
            )
            _touch_project(conn, row["project_id"], now)
        data = load_library(conn, row["project_id"])
        return variant_view(data, data.variants[variant_id])


def delete_variant(
    db: Database, variant_id: str, expected_revision: int, actor: str = "revisor local"
) -> None:
    """Remoção lógica. Blocos que usavam a variante continuam com o item, sem variante."""
    with db.transaction() as conn:
        row = _variant_row(conn, variant_id)
        entity = _entity_row(conn, row["entity_id"])
        label = _variant_label(row, entity)
        _check_expected(row, expected_revision, label)
        state = _variant_state(row)
        state["deleted"] = True
        now = utc_now()
        revision = _write_variant(
            conn, row, state, change_kind="deleted", changed=["deleted"], actor=actor, note=None, now=now
        )
        conn.execute(
            "UPDATE block_library_links SET variant_id = NULL, updated_at = ? WHERE variant_id = ?",
            (now, variant_id),
        )
        record_history(
            conn,
            row["project_id"],
            "library_variant_deleted",
            f"{label} removida.",
            actor,
            subject_type=SubjectType.LIBRARY_VARIANT.value,
            subject_id=variant_id,
            subject_revision=revision,
            now=now,
        )
        _touch_project(conn, row["project_id"], now)


# ------------------------------------------------------------------ imagens


def upload_reference_image(
    db: Database,
    store: MediaStore,
    project_id: str,
    content: bytes,
    original_name: str | None = None,
    actor: str = "revisor local",
    provenance_extra: dict | None = None,
) -> UploadResult:
    """Guarda uma imagem da adaptação pelo conteúdo. A mesma imagem (mesmo SHA-256) não é duplicada.

    ``provenance_extra`` acrescenta a origem (ex.: imagem gerada a partir de um pacote de referências); numa imagem
    que já existia, a origem é acrescentada sem apagar a anterior.
    """
    info = inspect_image(content)
    digest = hashlib.sha256(content).hexdigest()
    name = clean_original_name(original_name)
    relative = f"library/{digest}{info.extension}"
    with db.transaction() as conn:
        project_row(conn, project_id)
        target = store.project_dir(project_id) / "library" / f"{digest}{info.extension}"
        existing = conn.execute(
            "SELECT * FROM assets WHERE project_id = ? AND kind = 'reference_image' AND sha256 = ?",
            (project_id, digest),
        ).fetchone()
        if existing is not None and provenance_extra:
            merged = {**json.loads(existing["provenance_json"] or "{}"), **provenance_extra}
            conn.execute("UPDATE assets SET provenance_json = ? WHERE id = ?", (dumps(merged), existing["id"]))
            existing = conn.execute("SELECT * FROM assets WHERE id = ?", (existing["id"],)).fetchone()
        if existing is not None and image_available(store, existing).value == "available":
            return UploadResult(asset=image_asset(store, existing), created=False)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".tmp_{uuid.uuid4().hex[:12]}")
        try:
            temporary.write_bytes(content)
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()
        now = utc_now()
        if existing is not None:
            # O registro existia, mas o arquivo tinha sumido da pasta: o conteúdo é o mesmo, então só volta.
            conn.execute("UPDATE assets SET availability = 'available' WHERE id = ?", (existing["id"],))
            row = conn.execute("SELECT * FROM assets WHERE id = ?", (existing["id"],)).fetchone()
            return UploadResult(asset=image_asset(store, row), created=False)
        asset_id = str(uuid.uuid4())
        provenance = {"kind": "user_upload", "original_name": name, "uploaded_at": now, "actor": actor, **(provenance_extra or {})}
        conn.execute(
            "INSERT INTO assets (id, project_id, import_id, kind, variant, storage, relative_path, sha256, size_bytes, "
            "source_media_id, source_time_us, width, height, mime_type, availability, provenance_json, revision, "
            "created_at) VALUES (?, ?, NULL, 'reference_image', NULL, 'project', ?, ?, ?, NULL, NULL, ?, ?, ?, "
            "'available', ?, 1, ?)",
            (
                asset_id,
                project_id,
                relative,
                digest,
                len(content),
                info.width,
                info.height,
                info.mime_type,
                dumps(provenance),
                now,
            ),
        )
        record_history(
            conn,
            project_id,
            "reference_image_uploaded",
            f"Imagem carregada para a biblioteca: {name or digest[:12]} ({info.width}×{info.height}).",
            actor,
            subject_type="asset",
            subject_id=asset_id,
            details={"sha256": digest, "size_bytes": len(content), "mime_type": info.mime_type},
            now=now,
        )
        _touch_project(conn, project_id, now)
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        return UploadResult(asset=image_asset(store, row), created=True)


def _reference_asset(
    conn: sqlite3.Connection, store: MediaStore, asset_id: str, project_id: str
) -> sqlite3.Row:
    asset = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
    if asset is None or asset["project_id"] != project_id:
        raise InvalidOperation("Imagem não encontrada neste projeto.", code="unknown_asset")
    if asset["kind"] != "reference_image":
        raise InvalidOperation(
            "Frames observados do vídeo original não são imagens da adaptação. Carregue uma imagem para usar "
            "como referência.",
            code="not_a_reference_image",
        )
    if image_available(store, asset).value != "available":
        raise InvalidOperation("O arquivo da imagem não está mais na pasta do projeto.", code="file_missing")
    return asset


def _insert_reference(
    conn: sqlite3.Connection, store: MediaStore, entity: sqlite3.Row, data: ReferenceAttach, *, actor: str,
    revision_note: str | None, now: str,
) -> str:
    asset = _reference_asset(conn, store, data.asset_id, entity["project_id"])
    entity_id = entity["id"]
    variant = _variant_of(conn, data.variant_id, entity_id)
    duplicate = conn.execute(
        "SELECT 1 FROM library_references WHERE entity_id = ? AND deleted = 0 AND asset_id = ? "
        "AND variant_id IS ?",
        (entity_id, asset["id"], variant["id"] if variant else None),
    ).fetchone()
    if duplicate:
        raise InvalidOperation("Esta imagem já está ligada a este item.", code="reference_exists")
    reference_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO library_references (id, project_id, entity_id, variant_id, asset_id, caption, base_state, "
        "revision, deleted, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
        (
            reference_id,
            entity["project_id"],
            entity_id,
            variant["id"] if variant else None,
            asset["id"],
            data.caption,
            ReviewState.DRAFT.value,
            now,
            now,
        ),
    )
    state = {
        "entity_id": entity_id,
        "variant_id": variant["id"] if variant else None,
        "asset_id": asset["id"],
        "sha256": asset["sha256"],
        "caption": data.caption,
        "deleted": False,
    }
    conn.execute(
        "INSERT INTO library_reference_revisions (reference_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, 1, 'attached', ?, ?, ?, ?, ?)",
        (reference_id, dumps(list(REFERENCE_FIELDS)), dumps(state), actor, revision_note, now),
    )
    where = f" (variante “{variant['name']}”)" if variant else ""
    record_history(
        conn,
        entity["project_id"],
        "library_reference_attached",
        f"Imagem ligada a “{entity['name']}”{where}.",
        actor,
        subject_type=SubjectType.LIBRARY_REFERENCE.value,
        subject_id=reference_id,
        subject_revision=1,
        details={"asset_id": asset["id"], "sha256": asset["sha256"]},
        now=now,
    )
    return reference_id


def attach_reference(
    db: Database, store: MediaStore, entity_id: str, data: ReferenceAttach, actor: str = "revisor local",
    *, revision_note: str | None = None,
) -> ReferenceView:
    """attach_reference do plano: liga uma imagem carregada ao item (ou a uma variante), em rascunho."""
    with db.transaction() as conn:
        entity = _entity_row(conn, entity_id)
        now = utc_now()
        reference_id = _insert_reference(
            conn, store, entity, data, actor=actor, revision_note=revision_note, now=now
        )
        _touch_project(conn, entity["project_id"], now)
        data_view = load_library(conn, entity["project_id"])
        return reference_view(data_view, store, data_view.references[reference_id])


def create_entity_with_image(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, kind: EntityKind, asset_id: str, actor: str
) -> tuple[str, str]:
    """Item novo em rascunho com uma imagem enviada, na transação de quem chama (P12: o agente preenche depois).
    O nome provisório vem do arquivo; nada é aprovado."""
    project_row(conn, project_id)
    asset = _reference_asset(conn, store, asset_id, project_id)
    original = json.loads(asset["provenance_json"] or "{}").get("original_name") or "imagem"
    name = f"{KIND_LABELS[kind]} da imagem {os.path.splitext(original)[0]}"[:MAX_NAME_CHARS].strip()
    now = utc_now()
    entity_id = _insert_entity(
        conn, project_id, EntityCreate(kind=kind, name=name), actor=actor, origin=LibraryOrigin.USER,
        suggestion_key=None, base_state=ReviewState.DRAFT, now=now,
        revision_note="criado por “Enviar imagem e preencher”; o agente preenche os campos",
    )  # fmt: skip
    entity = _entity_row(conn, entity_id)
    reference_id = _insert_reference(
        conn, store, entity, ReferenceAttach(asset_id=asset_id, caption="Imagem enviada para preencher o cadastro"),
        actor=actor, revision_note=None, now=now,
    )  # fmt: skip
    _touch_project(conn, project_id, now)
    return entity_id, reference_id


def update_reference(
    db: Database,
    store: MediaStore,
    reference_id: str,
    expected_revision: int,
    patch: ReferencePatch,
    actor: str = "revisor local",
) -> ReferenceView:
    """Trocar a imagem, a legenda ou a variante cria nova revisão (prompts que usavam a anterior desatualizam)."""
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _reference_row(conn, reference_id)
        entity = _entity_row(conn, row["entity_id"])
        label = _reference_label(row, entity)
        _check_expected(row, expected_revision, label)
        current = _reference_state(conn, row)
        new = dict(current)
        if "asset_id" in changes:
            asset = _reference_asset(conn, store, changes["asset_id"], row["project_id"])
            new["asset_id"] = asset["id"]
            new["sha256"] = asset["sha256"]
        if "caption" in changes:
            new["caption"] = changes["caption"]
        if "variant_id" in changes:
            variant = _variant_of(conn, changes["variant_id"], row["entity_id"])
            new["variant_id"] = variant["id"] if variant else None
        changed = [f for f in REFERENCE_FIELDS if new[f] != current[f]]
        if changed:
            now = utc_now()
            revision = _write_reference(
                conn,
                row,
                new,
                change_kind="replaced" if "asset_id" in changed else "edited",
                changed=changed,
                actor=actor,
                note=None,
                now=now,
            )
            record_history(
                conn,
                row["project_id"],
                "library_reference_updated",
                f"{label}: "
                + ("imagem trocada." if "asset_id" in changed else f"{_labels(changed)} alterada."),
                actor,
                subject_type=SubjectType.LIBRARY_REFERENCE.value,
                subject_id=reference_id,
                subject_revision=revision,
                details={"changed": changed, "sha256": new["sha256"]},
                now=now,
            )
            _touch_project(conn, row["project_id"], now)
        data = load_library(conn, row["project_id"])
        return reference_view(data, store, data.references[reference_id])


def detach_reference(
    db: Database, reference_id: str, expected_revision: int, actor: str = "revisor local"
) -> None:
    with db.transaction() as conn:
        row = _reference_row(conn, reference_id)
        entity = _entity_row(conn, row["entity_id"])
        label = _reference_label(row, entity)
        _check_expected(row, expected_revision, label)
        state = _reference_state(conn, row)
        state["deleted"] = True
        now = utc_now()
        revision = _write_reference(
            conn, row, state, change_kind="detached", changed=["deleted"], actor=actor, note=None, now=now
        )
        record_history(
            conn,
            row["project_id"],
            "library_reference_detached",
            f"{label} removida (o arquivo continua guardado no projeto).",
            actor,
            subject_type=SubjectType.LIBRARY_REFERENCE.value,
            subject_id=reference_id,
            subject_revision=revision,
            now=now,
        )
        _touch_project(conn, row["project_id"], now)


# ------------------------------------------------------------------ elenco dos blocos


def _block(conn: sqlite3.Connection, block_id: str) -> tuple[sqlite3.Row, int]:
    row = conn.execute("SELECT * FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound("Bloco não encontrado (pode ter sido unido a outro).", block_id=block_id)
    position = next(
        i for i, b in enumerate(active_blocks(conn, row["project_id"]), start=1) if b["id"] == block_id
    )
    return row, position


def set_block_cast(
    db: Database, block_id: str, update: BlockCastUpdate, actor: str = "revisor local"
) -> BlockCast:
    """Define quem e o que aparece no bloco (substitui o elenco anterior). Não muda a revisão do bloco."""
    with db.transaction() as conn:
        block, position = _block(conn, block_id)
        project_id = block["project_id"]
        ensure_not_authored(conn, project_id, "Mudar os itens da cena")
        wanted: dict[str, str | None] = {}
        names: dict[str, str] = {}
        for link in update.links:
            entity = _entity_row(conn, link.entity_id)
            if entity["project_id"] != project_id:
                raise InvalidOperation("Item de outro projeto.", code="unknown_entity")
            variant = _variant_of(conn, link.variant_id, entity["id"])
            wanted[entity["id"]] = variant["id"] if variant else None
            names[entity["id"]] = entity["name"]
        current = {
            row["entity_id"]: row["variant_id"]
            for row in conn.execute("SELECT * FROM block_library_links WHERE block_id = ?", (block_id,))
        }
        added = [e for e in wanted if e not in current]
        removed = [e for e in current if e not in wanted]
        changed = [e for e in wanted if e in current and current[e] != wanted[e]]
        if added or removed or changed:
            now = utc_now()
            for entity_id in removed:
                conn.execute(
                    "DELETE FROM block_library_links WHERE block_id = ? AND entity_id = ?",
                    (block_id, entity_id),
                )
            for entity_id in changed:
                conn.execute(
                    "UPDATE block_library_links SET variant_id = ?, updated_at = ? WHERE block_id = ? AND entity_id = ?",
                    (wanted[entity_id], now, block_id, entity_id),
                )
            for entity_id in added:
                conn.execute(
                    "INSERT INTO block_library_links (project_id, block_id, entity_id, variant_id, created_at, "
                    "updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (project_id, block_id, entity_id, wanted[entity_id], now, now),
                )
            removed_names = [
                conn.execute("SELECT name FROM library_entities WHERE id = ?", (e,)).fetchone()["name"]
                for e in removed
            ]
            parts = []
            if added:
                parts.append("entrou " + ", ".join(f"“{names[e]}”" for e in added))
            if removed:
                parts.append("saiu " + ", ".join(f"“{n}”" for n in removed_names))
            if changed:
                parts.append("variante trocada em " + ", ".join(f"“{names[e]}”" for e in changed))
            record_history(
                conn,
                project_id,
                "block_cast_updated",
                f"Elenco do bloco {position:02d} “{block['title']}”: {'; '.join(parts)}.",
                actor,
                subject_type=SubjectType.STORYBOARD_BLOCK.value,
                subject_id=block_id,
                details={"added": added, "removed": removed, "variant_changed": changed},
                now=now,
            )
            _touch_project(conn, project_id, now)
        return BlockCast(block_id=block_id, members=cast_members(load_library(conn, project_id), block_id))


def set_entity_blocks(
    db: Database, store: MediaStore, entity_id: str, update: EntityBlocksUpdate, actor: str = "revisor local"
) -> EntityView:
    """Define em quais blocos o item aparece (e com qual variante), sem mexer no resto do elenco."""
    with db.transaction() as conn:
        entity = _entity_row(conn, entity_id)
        project_id = entity["project_id"]
        ensure_not_authored(conn, project_id, "Mudar onde o item aparece")
        blocks = active_blocks(conn, project_id)
        positions = {b["id"]: p for p, b in enumerate(blocks, start=1)}
        wanted: dict[str, str | None] = {}
        for link in update.blocks:
            if link.block_id not in positions:
                raise InvalidOperation(
                    "Bloco inexistente neste projeto.", code="unknown_block", block_id=link.block_id
                )
            variant = _variant_of(conn, link.variant_id, entity_id)
            wanted[link.block_id] = variant["id"] if variant else None
        current = {
            row["block_id"]: row["variant_id"]
            for row in conn.execute("SELECT * FROM block_library_links WHERE entity_id = ?", (entity_id,))
            if row["block_id"] in positions
        }
        added = [b for b in wanted if b not in current]
        removed = [b for b in current if b not in wanted]
        changed = [b for b in wanted if b in current and current[b] != wanted[b]]
        if added or removed or changed:
            now = utc_now()
            for block_id in removed:
                conn.execute(
                    "DELETE FROM block_library_links WHERE block_id = ? AND entity_id = ?",
                    (block_id, entity_id),
                )
            for block_id in changed:
                conn.execute(
                    "UPDATE block_library_links SET variant_id = ?, updated_at = ? WHERE block_id = ? AND entity_id = ?",
                    (wanted[block_id], now, block_id, entity_id),
                )
            for block_id in added:
                conn.execute(
                    "INSERT INTO block_library_links (project_id, block_id, entity_id, variant_id, created_at, "
                    "updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (project_id, block_id, entity_id, wanted[block_id], now, now),
                )

            def listing(ids: list[str]) -> str:
                return ", ".join(f"{positions[b]:02d}" for b in sorted(ids, key=positions.__getitem__))

            parts = []
            if added:
                parts.append(f"entrou nos blocos {listing(added)}")
            if removed:
                parts.append(f"saiu dos blocos {listing(removed)}")
            if changed:
                parts.append(f"variante trocada nos blocos {listing(changed)}")
            record_history(
                conn,
                project_id,
                "entity_blocks_updated",
                f"{_entity_label(entity)}: {'; '.join(parts)}.",
                actor,
                subject_type=SubjectType.LIBRARY_ENTITY.value,
                subject_id=entity_id,
                details={"added": added, "removed": removed, "variant_changed": changed},
                now=now,
            )
            _touch_project(conn, project_id, now)
        return entity_view(load_library(conn, project_id), store, entity_id)


def block_cast(db: Database, block_id: str) -> BlockCast:
    with db.read() as conn:
        block, _ = _block(conn, block_id)
        return BlockCast(
            block_id=block_id, members=cast_members(load_library(conn, block["project_id"]), block_id)
        )


# ------------------------------------------------------------------ estrutura do storyboard (dividir/unir)


def copy_block_links(conn: sqlite3.Connection, from_block_id: str, to_block_id: str, now: str) -> int:
    """Ao dividir um bloco, a parte nova nasce com o mesmo elenco."""
    rows = conn.execute("SELECT * FROM block_library_links WHERE block_id = ?", (from_block_id,)).fetchall()
    for row in rows:
        conn.execute(
            "INSERT OR IGNORE INTO block_library_links (project_id, block_id, entity_id, variant_id, created_at, "
            "updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (row["project_id"], to_block_id, row["entity_id"], row["variant_id"], now, now),
        )
    return len(rows)


def move_block_links(conn: sqlite3.Connection, from_block_id: str, into_block_id: str, now: str) -> int:
    """Ao unir blocos, o elenco do que sai entra no que fica (a variante já escolhida no que fica prevalece)."""
    rows = conn.execute("SELECT * FROM block_library_links WHERE block_id = ?", (from_block_id,)).fetchall()
    moved = 0
    for row in rows:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO block_library_links (project_id, block_id, entity_id, variant_id, created_at, "
            "updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (row["project_id"], into_block_id, row["entity_id"], row["variant_id"], now, now),
        )
        moved += cursor.rowcount
    conn.execute("DELETE FROM block_library_links WHERE block_id = ?", (from_block_id,))
    return moved


# ------------------------------------------------------------------ sugestões do piloto


def _pilot_example(conn: sqlite3.Connection, store: MediaStore | None, project_id: str) -> PilotExampleView:
    """Frames observados do piloto que mostram duas aparências da 6 verde (40 s e 52 s), pelo ID do asset."""
    roots = _linked_roots(conn, project_id)
    frames = []
    for label, time_us, file_name in EXAMPLE_FRAMES:
        row = conn.execute(
            "SELECT * FROM assets WHERE project_id = ? AND kind = 'observed_frame' AND source_time_us = ? "
            "ORDER BY relative_path LIMIT 1",
            (project_id, time_us),
        ).fetchone()
        if row is None:
            availability = Availability.MISSING
        elif store is None:
            availability = Availability(row["availability"])
        else:
            availability = live_availability(store, row, roots)
        frames.append(
            PilotExampleFrame(
                label=label,
                time_us=time_us,
                file_name=file_name,
                asset_id=row["id"] if row is not None else None,
                availability=availability,
            )
        )
    return PilotExampleView(entity_key=EXAMPLE_ENTITY_KEY, frames=frames)


def pilot_suggestions(db: Database, project_id: str, store: MediaStore | None = None) -> PilotSuggestionsView:
    with db.read() as conn:
        project_row(conn, project_id)
        if not _is_pilot_project(conn, project_id):
            return PilotSuggestionsView(
                available=False,
                reason="As sugestões existem só para projetos importados do piloto 7647297738756967710.",
                items=[],
            )
        added = _added_suggestion_keys(conn, project_id)
        items = [
            SuggestionView(
                key=s.key,
                kind=s.kind,
                name=s.name,
                identity_spec=s.identity_spec,
                style_spec=s.style_spec,
                notes=s.notes,
                variants=[
                    SuggestionVariantView(key=v.key, name=v.name, variant_spec=v.variant_spec)
                    for v in s.variants
                ],
                block_labels=[label for label, _ in s.blocks],
                already_added=s.key in added,
            )
            for s in SUGGESTIONS
        ]
        return PilotSuggestionsView(
            available=any(not i.already_added for i in items),
            reason=None,
            items=items,
            example=_pilot_example(conn, store, project_id),
        )


def apply_pilot_suggestions(
    db: Database,
    store: MediaStore,
    project_id: str,
    keys: list[str],
    link_blocks: bool,
    actor: str = "revisor local",
) -> SuggestionsApplied:
    """Acrescenta as sugestões escolhidas como rascunho. Nada entra sem esta chamada explícita."""
    unknown = [key for key in keys if key not in BY_KEY]
    if unknown:
        raise InvalidOperation(f"Sugestão desconhecida: {', '.join(unknown)}.", code="unknown_suggestion")
    with db.transaction() as conn:
        project_row(conn, project_id)
        if not _is_pilot_project(conn, project_id):
            raise InvalidOperation(
                "As sugestões existem só para projetos importados do piloto 7647297738756967710.",
                code="not_pilot_project",
            )
        added_before = _added_suggestion_keys(conn, project_id)
        blocks_by_label: dict[str, list[str]] = {}
        for block in active_blocks(conn, project_id):
            if block["original_label"]:
                blocks_by_label.setdefault(_label_key(block["original_label"]), []).append(block["id"])
        now = utc_now()
        created: list[str] = []
        skipped: list[str] = []
        missing_labels: set[str] = set()
        links = 0
        for key in keys:
            if key in added_before:
                skipped.append(key)
                continue
            suggestion = BY_KEY[key]
            entity_id = _insert_entity(
                conn,
                project_id,
                EntityCreate(
                    kind=suggestion.kind,
                    name=suggestion.name,
                    identity_spec=suggestion.identity_spec,
                    style_spec=suggestion.style_spec,
                    notes=suggestion.notes,
                ),
                actor=actor,
                origin=LibraryOrigin.PILOT_SUGGESTION,
                suggestion_key=key,
                base_state=ReviewState.NEEDS_REVIEW,
                now=now,
            )
            entity = conn.execute("SELECT * FROM library_entities WHERE id = ?", (entity_id,)).fetchone()
            variants: dict[str, str] = {}
            for variant in suggestion.variants:
                variants[variant.key] = _insert_variant(
                    conn,
                    entity,
                    VariantCreate(name=variant.name, variant_spec=variant.variant_spec, notes=variant.notes),
                    actor=actor,
                    origin=LibraryOrigin.PILOT_SUGGESTION,
                    base_state=ReviewState.NEEDS_REVIEW,
                    now=now,
                )
            if link_blocks:
                for label, variant_key in suggestion.blocks:
                    block_ids = blocks_by_label.get(_label_key(label))
                    if not block_ids:
                        missing_labels.add(label)
                        continue
                    for block_id in block_ids:
                        cursor = conn.execute(
                            "INSERT OR IGNORE INTO block_library_links (project_id, block_id, entity_id, variant_id, "
                            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                project_id,
                                block_id,
                                entity_id,
                                variants.get(variant_key) if variant_key else None,
                                now,
                                now,
                            ),
                        )
                        links += cursor.rowcount
            created.append(entity_id)
        if created:
            record_history(
                conn,
                project_id,
                "pilot_suggestions_added",
                f"Sugestões do piloto acrescentadas em rascunho: {len(created)} itens"
                + (f", {links} vínculos a blocos." if link_blocks else "."),
                actor,
                details={"keys": [k for k in keys if k not in skipped], "links": links},
                now=now,
            )
            _touch_project(conn, project_id, now)
        data = load_library(conn, project_id)
        return SuggestionsApplied(
            created=[entity_view(data, store, entity_id) for entity_id in created],
            skipped=skipped,
            links_created=links,
            missing_block_labels=sorted(missing_labels),
        )


# ------------------------------------------------------------------ decisões humanas


@dataclass
class LibraryDecision:
    project_id: str
    recorded: bool
    decision: DecisionInfo
    review: ReviewInfo


def record_library_decision(
    db: Database,
    store: MediaStore,
    subject_type: SubjectType,
    subject_id: str,
    subject_revision: int,
    decision: Decision,
    human_actor: str,
    note: str | None = None,
) -> LibraryDecision:
    """Decisão humana sobre a revisão exata de um item, variante ou imagem da biblioteca."""
    actor = (human_actor or "").strip()
    if not actor:
        raise InvalidOperation("Decisões precisam identificar o revisor humano.")
    note = (note or "").strip() or None
    if subject_type == SubjectType.LIBRARY_REFERENCE and decision == Decision.APPROVED:
        # Imagem gerada fora a partir de um pacote: item desatualizado ou orientação errada não aprova.
        from .asset_prompts import reference_block  # noqa: PLC0415 - evita ciclo

        reason = reference_block(db, store, subject_id)
        if reason:
            raise InvalidOperation(
                f"A verificação técnica bloqueia a aprovação desta imagem: {reason}.", code="technical_block"
            )
    with db.transaction() as conn:
        if subject_type == SubjectType.LIBRARY_ENTITY:
            row = _entity_row(conn, subject_id)
            what, feminine = _entity_label(row), False
            missing = (
                None
                if row["identity_spec"].strip()
                else (
                    "Descreva a identidade antes de aprovar: é ela que os prompts usam.",
                    "identity_missing",
                )
            )
        elif subject_type == SubjectType.LIBRARY_VARIANT:
            row = _variant_row(conn, subject_id)
            what, feminine = _variant_label(row, _entity_row(conn, row["entity_id"])), True
            missing = (
                None
                if row["variant_spec"].strip()
                else ("Descreva o que muda nesta variante antes de aprovar.", "variant_spec_missing")
            )
        elif subject_type == SubjectType.LIBRARY_REFERENCE:
            row = _reference_row(conn, subject_id)
            what, feminine = _reference_label(row, _entity_row(conn, row["entity_id"])), True
            asset = conn.execute("SELECT * FROM assets WHERE id = ?", (row["asset_id"],)).fetchone()
            missing = (
                None
                if image_available(store, asset).value == "available"
                else ("O arquivo da imagem não está mais na pasta do projeto.", "file_missing")
            )
        else:
            raise InvalidOperation("Assunto não pertence à biblioteca.", code="invalid_subject")

        decisions = subject_decisions(conn, subject_type.value, subject_id)
        latest = decisions[-1] if decisions else None
        check_revision(subject_revision, row["revision"], what)
        review = derive_item_review(row["revision"], ReviewState(row["base_state"]), decisions)
        check_item_decision(decision, review.state)
        if decision == Decision.APPROVED and missing is not None:
            raise InvalidOperation(missing[0], code=missing[1])
        recorded = not is_repeated_decision(decision, subject_revision, latest)
        if recorded:
            now = utc_now()
            insert_decision(
                conn,
                project_id=row["project_id"],
                subject_type=subject_type.value,
                subject_id=subject_id,
                subject_revision=subject_revision,
                decision=decision,
                actor=actor,
                note=note,
                summary=decision_summary(what, subject_revision, decision, actor, feminine),
                now=now,
            )
            _touch_project(conn, row["project_id"], now)
            decisions = subject_decisions(conn, subject_type.value, subject_id)
        review = derive_item_review(row["revision"], ReviewState(row["base_state"]), decisions)
        return LibraryDecision(
            project_id=row["project_id"], recorded=recorded, decision=decisions[-1], review=review
        )


__all__ = [
    "LibraryData",
    "add_entity_variant",
    "apply_pilot_suggestions",
    "attach_reference",
    "block_cast",
    "copy_block_links",
    "create_entity",
    "delete_entity",
    "delete_variant",
    "detach_reference",
    "entity_revisions",
    "get_entity",
    "library_view",
    "move_block_links",
    "pilot_suggestions",
    "record_library_decision",
    "reference_revisions",
    "set_block_cast",
    "set_entity_blocks",
    "update_entity",
    "update_reference",
    "update_variant",
    "upload_reference_image",
    "variant_revisions",
]
