"""Leitura da biblioteca com estados de revisão derivados (nada de estado gravado como verdade própria).

Também monta o elenco atual de cada bloco — itens, variantes e imagens com as versões e os estados de agora —,
que os prompts usam para registrar e conferir as versões exatas.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from ..domain.library import (
    CastMember,
    EntityBlock,
    EntityKind,
    EntityView,
    ImageAsset,
    LibraryOrigin,
    ReferenceBrief,
    ReferenceView,
    VariantView,
)
from ..domain.models import Availability, DecisionInfo, ReviewInfo, ReviewState, SubjectType
from ..domain.revisions import derive_item_review
from ..storage.media import MediaStore, UnsafePath
from ..storyboard.queries import active_blocks, decisions_by_subject

KIND_ORDER = {EntityKind.CHARACTER.value: 0, EntityKind.SETTING.value: 1, EntityKind.PROP.value: 2}


@dataclass
class LibraryData:
    """Instantâneo da biblioteca de um projeto (só itens ativos), com as decisões humanas."""

    project_id: str
    entities: dict[str, sqlite3.Row]
    variants: dict[str, sqlite3.Row]
    references: dict[str, sqlite3.Row]
    assets: dict[str, sqlite3.Row]
    links: list[sqlite3.Row]
    decisions: dict[tuple[str, str], list[DecisionInfo]]
    blocks: list[sqlite3.Row]
    _reviews: dict[tuple[str, str], ReviewInfo] = field(default_factory=dict)

    def review(self, subject_type: SubjectType, row: sqlite3.Row) -> ReviewInfo:
        key = (subject_type.value, row["id"])
        if key not in self._reviews:
            self._reviews[key] = derive_item_review(
                row["revision"], ReviewState(row["base_state"]), self.decisions.get(key, [])
            )
        return self._reviews[key]

    def entity_review(self, entity_id: str) -> ReviewInfo:
        return self.review(SubjectType.LIBRARY_ENTITY, self.entities[entity_id])

    def variant_review(self, variant_id: str) -> ReviewInfo:
        return self.review(SubjectType.LIBRARY_VARIANT, self.variants[variant_id])

    def reference_review(self, reference_id: str) -> ReviewInfo:
        return self.review(SubjectType.LIBRARY_REFERENCE, self.references[reference_id])

    def block_position(self, block_id: str) -> int | None:
        for position, block in enumerate(self.blocks, start=1):
            if block["id"] == block_id:
                return position
        return None


def load_library(
    conn: sqlite3.Connection,
    project_id: str,
    decisions: dict[tuple[str, str], list[DecisionInfo]] | None = None,
    blocks: list[sqlite3.Row] | None = None,
) -> LibraryData:
    entities = {
        row["id"]: row
        for row in conn.execute(
            "SELECT * FROM library_entities WHERE project_id = ? AND deleted = 0", (project_id,)
        )
    }
    variants = {
        row["id"]: row
        for row in conn.execute(
            "SELECT * FROM library_variants WHERE project_id = ? AND deleted = 0 ORDER BY created_at, name",
            (project_id,),
        )
        if row["entity_id"] in entities
    }
    references = {
        row["id"]: row
        for row in conn.execute(
            "SELECT * FROM library_references WHERE project_id = ? AND deleted = 0 ORDER BY created_at, id",
            (project_id,),
        )
        if row["entity_id"] in entities
    }
    assets = {
        row["id"]: row
        for row in conn.execute(
            "SELECT * FROM assets WHERE project_id = ? AND kind = 'reference_image'", (project_id,)
        )
    }
    links = conn.execute(
        "SELECT * FROM block_library_links WHERE project_id = ? ORDER BY created_at", (project_id,)
    ).fetchall()
    return LibraryData(
        project_id=project_id,
        entities=entities,
        variants=variants,
        references=references,
        assets=assets,
        links=links,
        decisions=decisions if decisions is not None else decisions_by_subject(conn, project_id),
        blocks=blocks if blocks is not None else active_blocks(conn, project_id),
    )


# ---------------------------------------------------------------- imagens


def image_available(store: MediaStore, row: sqlite3.Row) -> Availability:
    if row["availability"] != Availability.AVAILABLE.value:
        return Availability.MISSING
    try:
        path = store.resolve(
            project_id=row["project_id"],
            storage=row["storage"],
            relative_path=row["relative_path"],
            linked_root=None,
        )
    except UnsafePath:
        return Availability.MISSING
    return Availability.AVAILABLE if path.is_file() else Availability.MISSING


def image_asset(store: MediaStore, row: sqlite3.Row) -> ImageAsset:
    provenance = json.loads(row["provenance_json"])
    return ImageAsset(
        id=row["id"],
        file_name=Path(row["relative_path"]).name,
        original_name=provenance.get("original_name"),
        mime_type=row["mime_type"],
        sha256=row["sha256"],
        size_bytes=row["size_bytes"],
        width=row["width"],
        height=row["height"],
        availability=image_available(store, row),
        created_at=row["created_at"],
    )


# ---------------------------------------------------------------- vistas


def variant_view(data: LibraryData, row: sqlite3.Row) -> VariantView:
    return VariantView(
        id=row["id"],
        entity_id=row["entity_id"],
        name=row["name"],
        variant_spec=row["variant_spec"],
        notes=row["notes"],
        origin=LibraryOrigin(row["origin"]),
        revision=row["revision"],
        review=data.variant_review(row["id"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def reference_view(data: LibraryData, store: MediaStore, row: sqlite3.Row) -> ReferenceView:
    return ReferenceView(
        id=row["id"],
        entity_id=row["entity_id"],
        variant_id=row["variant_id"],
        caption=row["caption"],
        asset=image_asset(store, data.assets[row["asset_id"]]),
        revision=row["revision"],
        review=data.reference_review(row["id"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def entity_view(data: LibraryData, store: MediaStore, entity_id: str) -> EntityView:
    row = data.entities[entity_id]
    positions = {
        block["id"]: (position, block["title"]) for position, block in enumerate(data.blocks, start=1)
    }
    blocks = sorted(
        (
            EntityBlock(
                block_id=link["block_id"],
                position=positions[link["block_id"]][0],
                title=positions[link["block_id"]][1],
                variant_id=link["variant_id"] if link["variant_id"] in data.variants else None,
            )
            for link in data.links
            if link["entity_id"] == entity_id and link["block_id"] in positions
        ),
        key=lambda item: item.position,
    )
    return EntityView(
        id=row["id"],
        project_id=row["project_id"],
        kind=EntityKind(row["kind"]),
        name=row["name"],
        identity_spec=row["identity_spec"],
        style_spec=row["style_spec"],
        notes=row["notes"],
        origin=LibraryOrigin(row["origin"]),
        suggestion_key=row["suggestion_key"],
        revision=row["revision"],
        review=data.entity_review(entity_id),
        variants=[variant_view(data, v) for v in data.variants.values() if v["entity_id"] == entity_id],
        references=[
            reference_view(data, store, r) for r in data.references.values() if r["entity_id"] == entity_id
        ],
        blocks=blocks,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def sorted_entity_ids(data: LibraryData) -> list[str]:
    return [
        row["id"]
        for row in sorted(
            data.entities.values(),
            key=lambda r: (KIND_ORDER[r["kind"]], r["name"].casefold(), r["created_at"]),
        )
    ]


# ---------------------------------------------------------------- elenco dos blocos


def cast_members(data: LibraryData, block_id: str) -> list[CastMember]:
    """Elenco atual do bloco: itens e variantes ativos, com as imagens que um prompt usaria agora."""
    members: list[CastMember] = []
    for link in data.links:
        if link["block_id"] != block_id or link["entity_id"] not in data.entities:
            continue
        entity = data.entities[link["entity_id"]]
        variant = data.variants.get(link["variant_id"]) if link["variant_id"] else None
        references = [
            ReferenceBrief(
                id=ref["id"],
                asset_id=ref["asset_id"],
                revision=ref["revision"],
                state=data.reference_review(ref["id"]).state,
                caption=ref["caption"],
                variant_id=ref["variant_id"],
            )
            for ref in data.references.values()
            if ref["entity_id"] == entity["id"]
            and (ref["variant_id"] is None or (variant is not None and ref["variant_id"] == variant["id"]))
        ]
        members.append(
            CastMember(
                entity_id=entity["id"],
                kind=EntityKind(entity["kind"]),
                name=entity["name"],
                entity_revision=entity["revision"],
                entity_state=data.entity_review(entity["id"]).state,
                variant_id=variant["id"] if variant else None,
                variant_name=variant["name"] if variant else None,
                variant_revision=variant["revision"] if variant else None,
                variant_state=data.variant_review(variant["id"]).state if variant else None,
                references=[ref for ref in references if ref.state != ReviewState.REJECTED],
            )
        )
    members.sort(key=lambda m: (KIND_ORDER[m.kind.value], m.name.casefold()))
    return members


def blocks_by_entity_variant(data: LibraryData) -> dict[str, dict[str | None, list[int]]]:
    """Posições dos blocos em que cada item aparece, separadas pela aparência (variante) do vínculo."""
    positions = {block["id"]: position for position, block in enumerate(data.blocks, start=1)}
    found: dict[str, dict[str | None, list[int]]] = defaultdict(lambda: defaultdict(list))
    for link in data.links:
        if link["block_id"] in positions and link["entity_id"] in data.entities:
            found[link["entity_id"]][link["variant_id"]].append(positions[link["block_id"]])
    return {e: {v: sorted(ps) for v, ps in by.items()} for e, by in found.items()}


def blocks_by_entity(data: LibraryData) -> dict[str, list[int]]:
    """Posições dos blocos (ativos) em que cada item aparece."""
    positions = {block["id"]: position for position, block in enumerate(data.blocks, start=1)}
    found: dict[str, list[int]] = defaultdict(list)
    for link in data.links:
        if link["block_id"] in positions and link["entity_id"] in data.entities:
            found[link["entity_id"]].append(positions[link["block_id"]])
    return {entity_id: sorted(values) for entity_id, values in found.items()}
