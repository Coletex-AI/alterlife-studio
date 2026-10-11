"""Item de outro projeto copiado para este, com origem e versão registradas.

- A cópia é independente: ficha, aparências e imagens são criadas aqui. Por padrão fica em rascunho;
  no preparo de episódio, só arquivos idênticos conferidos por SHA-256 podem herdar aprovação.
- As imagens usam link físico por padrão; a herança usa cópia física para não partilhar mutações de bytes.
  A origem (inclusive se foi gerada) é preservada.
- Copiar o mesmo item de novo devolve a cópia que já existe (não duplica).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation
from ..domain.library import EntityCreate, EntityView, ReferenceAttach, VariantCreate
from ..domain.models import Decision, SubjectType
from ..library.service import (
    add_entity_variant,
    attach_reference,
    create_entity,
    delete_entity,
    get_entity,
    library_view,
)
from ..projects.service import resolve_file
from ..storage.approvals import insert_decision
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore


class CopyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_entity_id: str
    inherit_approval: bool = Field(default=False, description="Herdar só aprovações de arquivos conferidos por SHA-256.")
    name: str | None = Field(
        default=None, max_length=120, description="Nome da cópia neste projeto (vazio = o mesmo)."
    )


class OriginView(BaseModel):
    entity_id: str
    source_project_id: str
    source_project_name: str
    source_entity_id: str
    source_entity_name: str
    source_entity_revision: int
    copied_at: str
    actor: str
    actor_kind: str
    variants: list[dict] = Field(default_factory=list)
    references: list[dict] = Field(default_factory=list)


class CopyResult(BaseModel):
    entity: EntityView
    origin: OriginView
    created: bool


class CatalogItem(BaseModel):
    project_id: str
    project_name: str
    entity_id: str
    kind: str
    name: str
    state: str
    identity_spec: str
    variants: list[str]
    images: int = Field(description="Imagens aprovadas do item (todas as aparências).")


def library_catalog(
    db: Database, store: MediaStore, exclude_project_id: str | None = None
) -> list[CatalogItem]:
    with db.read() as conn:
        projects = conn.execute("SELECT id, name FROM projects ORDER BY name").fetchall()
    out: list[CatalogItem] = []
    for p in projects:
        if p["id"] == exclude_project_id:
            continue
        for e in library_view(db, store, p["id"]).entities:
            out.append(
                CatalogItem(
                    project_id=p["id"], project_name=p["name"], entity_id=e.id, kind=e.kind.value, name=e.name,
                    state=e.review.state.value, identity_spec=e.identity_spec, variants=[v.name for v in e.variants],
                    images=sum(1 for r in e.references if r.review.state.value == "approved"),
                )
            )  # fmt: skip
    return out


def _origin_view(conn: sqlite3.Connection, entity_id: str) -> OriginView | None:
    row = conn.execute(
        "SELECT o.*, p.name AS project_name, e.name AS entity_name FROM library_entity_origins o "
        "JOIN projects p ON p.id = o.source_project_id JOIN library_entities e ON e.id = o.source_entity_id "
        "WHERE o.entity_id = ?",
        (entity_id,),
    ).fetchone()
    if row is None:
        return None
    source = json.loads(row["source_json"])
    return OriginView(
        entity_id=entity_id, source_project_id=row["source_project_id"], source_project_name=row["project_name"],
        source_entity_id=row["source_entity_id"], source_entity_name=row["entity_name"],
        source_entity_revision=row["source_entity_revision"], copied_at=row["copied_at"], actor=row["actor"],
        actor_kind=row["actor_kind"], variants=source.get("variants", []), references=source.get("references", []),
    )  # fmt: skip


def origins(db: Database, project_id: str) -> list[OriginView]:
    with db.read() as conn:
        ids = [
            r["entity_id"]
            for r in conn.execute(
                "SELECT o.entity_id FROM library_entity_origins o JOIN library_entities e ON e.id = o.entity_id "
                "WHERE e.project_id = ? AND e.deleted = 0",
                (project_id,),
            )
        ]
        return [v for v in (_origin_view(conn, i) for i in ids) if v is not None]


def copy_entity(
    db: Database, store: MediaStore, project_id: str, data: CopyRequest, actor: str, actor_kind: str
) -> CopyResult:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    source = get_entity(db, store, data.source_entity_id)
    if source.project_id == project_id:
        raise InvalidOperation("O item já é deste projeto: use-o direto.", code="same_project")
    with db.read() as conn:
        existing = conn.execute(
            "SELECT o.entity_id FROM library_entity_origins o JOIN library_entities e ON e.id = o.entity_id "
            "WHERE e.project_id = ? AND e.deleted = 0 AND o.source_entity_id = ?",
            (project_id, source.id),
        ).fetchone()
        if existing:
            return CopyResult(
                entity=get_entity(db, store, existing["entity_id"]),
                origin=_origin_view(conn, existing["entity_id"]),
                created=False,
            )  # type: ignore[arg-type]
        source_project = conn.execute(
            "SELECT name FROM projects WHERE id = ?", (source.project_id,)
        ).fetchone()["name"]
        assets = {
            r["id"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM assets WHERE project_id = ? AND kind = 'reference_image'", (source.project_id,)
            )
        }
        imports_rows = {
            r["id"]: r["package_root"]
            for r in conn.execute(
                "SELECT id, package_root FROM imports WHERE project_id = ?", (source.project_id,)
            )
        }
    # 1. Os arquivos das imagens primeiro: se algum não estiver acessível, nada é criado.
    now = utc_now()
    files: list[tuple] = []
    for ref in source.references:
        row = assets.get(ref.asset.id)
        if row is None:
            continue
        source_path = resolve_file(store, row, imports_rows)
        if not source_path.is_file():
            raise InvalidOperation(
                f"A imagem “{ref.caption or ref.asset.id}” do item de origem não está acessível.",
                code="file_missing",
            )
        # A imagem da cópia fica na pasta deste projeto como LINK FÍSICO do arquivo de origem (sem ocupar espaço de
        # novo no mesmo disco; se não der, cópia): a cópia é independente — apagar a imagem na origem não a perde.
        target_rel = (
            row["relative_path"]
            if row["storage"] == "project"
            else f"library/{row['sha256']}{Path(row['relative_path']).suffix}"
        )
        target = store.resolve(
            project_id=project_id, storage="project", relative_path=target_rel, linked_root=None
        )
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            if data.inherit_approval:
                shutil.copy2(source_path, target)
            else:
                try:
                    os.link(source_path, target)
                except OSError:
                    shutil.copy2(source_path, target)
        files.append((ref, row, target_rel))
    # 2. Ficha, aparências e imagens; se algo falhar no meio, a ficha criada sai (nada fica pela metade).
    note = f"Copiado de “{source.name}” (projeto “{source_project}”, revisão {source.revision})."
    entity = create_entity(
        db, store, project_id,
        EntityCreate(kind=source.kind, name=(data.name or source.name).strip(), identity_spec=source.identity_spec,
                     style_spec=source.style_spec, notes=(note + (f"\n{source.notes}" if source.notes else ""))[:10000]),
        actor,
    )  # fmt: skip
    variants: dict[str, str] = {}
    variant_log = []
    refs_log = []
    try:
        for v in source.variants:
            made = add_entity_variant(
                db,
                store,
                entity.id,
                VariantCreate(name=v.name, variant_spec=v.variant_spec, notes=v.notes),
                actor,
            )
            variants[v.id] = made.id
            variant_log.append(
                {"source_id": v.id, "name": v.name, "revision": v.revision, "copy_id": made.id}
            )
        for ref, row, target_rel in files:
            new_asset = str(uuid.uuid4())
            with db.transaction() as conn:
                copy = {**row, "id": new_asset, "project_id": project_id, "storage": "project", "import_id": None,
                        "relative_path": target_rel, "source_media_id": None, "created_at": now}  # fmt: skip
                cols = list(copy)
                conn.execute(
                    f"INSERT INTO assets ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",  # noqa: S608 - colunas do banco
                    [copy[c] for c in cols],
                )
            made = attach_reference(
                db, store, entity.id,
                ReferenceAttach(asset_id=new_asset, variant_id=variants.get(ref.variant_id) if ref.variant_id else None,
                                caption=ref.caption),
                actor,
            )  # fmt: skip
            verified = False
            if data.inherit_approval:
                target = store.resolve(project_id=project_id, storage="project", relative_path=target_rel, linked_root=None)
                expected = row["sha256"]
                verified = bool(expected) and _sha256(resolve_file(store, row, imports_rows)) == expected == _sha256(target)
            refs_log.append({"source_id": ref.id, "revision": ref.revision, "state": ref.review.state.value,
                             "sha256": row["sha256"], "copy_id": made.id, "hash_verified": verified})  # fmt: skip
    except Exception:
        delete_entity(db, entity.id, get_entity(db, store, entity.id).revision, actor)
        raise
    copied = get_entity(db, store, entity.id)
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO library_entity_origins (entity_id, source_project_id, source_entity_id, source_entity_revision, "
            "source_json, actor, actor_kind, copied_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (entity.id, source.project_id, source.id, source.revision,
             dumps({"source_name": source.name, "variants": variant_log, "references": refs_log}), actor, actor_kind, now),
        )  # fmt: skip
        if data.inherit_approval:
            _inherit(conn, source, copied, variants, refs_log, actor, now)
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, project_id, "library_entity_copied",
            f"“{entity.name}” copiado de “{source.name}” (projeto “{source_project}”, revisão {source.revision}) por "
            f"{actor} ({who}): {len(variant_log)} aparência(s), {len(refs_log)} imagem(ns).",
            actor, subject_type="library_entity", subject_id=entity.id, details={"actor_kind": actor_kind},
            now=now,
        )  # fmt: skip
        origin = _origin_view(conn, entity.id)
    return CopyResult(entity=get_entity(db, store, entity.id), origin=origin, created=True)  # type: ignore[arg-type]


def _sha256(path: Path) -> str | None:
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        return None


def _inherit(conn, source, copied, variants, refs_log, actor, now) -> None:
    note = f"herdada do {source.project_id} (mesmo arquivo)"
    eligible = {r["copy_id"] for r in refs_log if r["hash_verified"] and r["state"] == "approved"}
    verified = {r["copy_id"] for r in refs_log if r["hash_verified"]}
    entity_same = (source.kind, source.name, source.identity_spec, source.style_spec) == (
        copied.kind, copied.name, copied.identity_spec, copied.style_spec
    )
    if not entity_same:
        return
    decisions = []
    if source.review.state.value == "approved" and refs_log and all(r["copy_id"] in verified for r in refs_log):
        decisions.append((SubjectType.LIBRARY_ENTITY, copied))
    for original in source.variants:
        variant = next(v for v in copied.variants if v.id == variants[original.id])
        refs = [r for r in copied.references if r.variant_id == variant.id]
        if original.review.state.value == "approved" and refs and all(r.id in verified for r in refs):
            decisions.append((SubjectType.LIBRARY_VARIANT, variant))
    decisions.extend((SubjectType.LIBRARY_REFERENCE, r) for r in copied.references if r.id in eligible)
    for subject_type, item in decisions:
        decision_id = insert_decision(
            conn, project_id=copied.project_id, subject_type=subject_type.value, subject_id=item.id,
            subject_revision=item.revision, decision=Decision.APPROVED, actor=actor, note=note,
            summary=f"“{item.id}”: aprovação {note}.", now=now,
        )
        conn.execute("INSERT INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, 'agent')", (decision_id,))
