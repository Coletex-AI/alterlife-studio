"""Referência por aparência: imagem DA aparência × imagem principal usada só como apoio de identidade.

Uma aparência sem imagem própria (ex.: “Menina”) só tem, no elenco da cena, a imagem principal do item (ex.: a
jabuticaba adulta). Ela não é a imagem da aparência — idade, roupa, estatura e proporções podem ser outras. Quem revisa
decide, uma vez por aparência (vale para todas as cenas):

- ``apoio``: a imagem principal vai ao Flow como APOIO DE IDENTIDADE (rosto, cores, acabamento); o resto vem do texto;
- ``remover``: a imagem não vai; a aparência vai só pelo texto;
- ``preparar``: preparar a imagem certa da aparência (o prompt de imagem usa a principal só como apoio, sem copiar
  altura e proporções); o vídeo da cena espera essa imagem aprovada.

A decisão vale para a aparência enquanto ela não tiver imagem própria; as imagens principais avaliadas ficam
registradas. Nenhuma decisão declara consistência visual — isso só o resultado gerado e revisado mostra.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation, NotFound
from ..domain.models import ReviewState
from ..domain.prompts import AppearanceSupport
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storyboard.queries import decisions_by_subject
from .queries import LibraryData, load_library

Choice = Literal["apoio", "remover", "preparar"]
CHOICES: dict[str, str] = {
    "apoio": "Usar como apoio de identidade (rosto, cores, acabamento); idade, roupa e proporções pelo texto",
    "remover": "Retirar a imagem: a aparência vai só pelo texto",
    "preparar": "Preparar a imagem certa desta aparência (o vídeo da cena espera a imagem aprovada)",
}
SHORT: dict[str, str] = {
    "apoio": "usar como apoio de identidade",
    "remover": "retirar a imagem",
    "preparar": "preparar a imagem certa",
}


class AppearanceReferenceDecide(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: str
    variant_id: str
    decision: Choice
    note: str | None = Field(default=None, max_length=1000)


def principal_refs(library: LibraryData, entity_id: str) -> list[sqlite3.Row]:
    """Imagens da aparência principal do item que podem ir à geração (não rejeitadas), na ordem da Biblioteca."""
    return [
        r
        for r in library.references.values()
        if r["entity_id"] == entity_id
        and r["variant_id"] is None
        and library.reference_review(r["id"]).state != ReviewState.REJECTED
    ]


def own_refs(library: LibraryData, entity_id: str, variant_id: str) -> list[sqlite3.Row]:
    return [
        r
        for r in library.references.values()
        if r["entity_id"] == entity_id
        and r["variant_id"] == variant_id
        and library.reference_review(r["id"]).state != ReviewState.REJECTED
    ]


def needs_decision(library: LibraryData, entity_id: str, variant_id: str | None) -> list[str]:
    """Imagens principais que estariam no lugar da aparência (vazio = nada a decidir: aparência principal, imagem
    própria ou nenhuma imagem)."""
    if not variant_id or own_refs(library, entity_id, variant_id):
        return []
    return [r["id"] for r in principal_refs(library, entity_id)]


def load_decisions(conn: sqlite3.Connection, project_id: str) -> dict[tuple[str, str], sqlite3.Row]:
    return {
        (r["entity_id"], r["variant_id"]): r
        for r in conn.execute(
            "SELECT * FROM appearance_reference_decisions WHERE project_id = ?", (project_id,)
        )
    }


def support_for(
    decisions: dict[tuple[str, str], sqlite3.Row], entity_id: str, variant_id: str, principal_ids: list[str]
) -> AppearanceSupport | None:
    """A decisão vigente da aparência. Vale enquanto a aparência não tiver imagem própria (com imagem própria não há o
    que decidir); mais imagens principais (outro ângulo da mesma identidade) não mudam o juízo “a principal não é esta
    aparência”. As imagens avaliadas ficam no registro."""
    row = decisions.get((entity_id, variant_id))
    if row is None or not principal_ids:
        return None
    return AppearanceSupport(
        decision=row["decision"], reference_ids=json.loads(row["reference_ids_json"]), note=row["note"],
        actor=row["actor"], actor_kind=row["actor_kind"], at=row["created_at"],
    )  # fmt: skip


def decide(
    db: Database, project_id: str, data: AppearanceReferenceDecide, actor: str, actor_kind: str
) -> AppearanceSupport:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    with db.transaction() as conn:
        library = load_library(conn, project_id, decisions=decisions_by_subject(conn, project_id))
        entity = library.entities.get(data.entity_id)
        variant = library.variants.get(data.variant_id)
        if entity is None or variant is None or variant["entity_id"] != entity["id"]:
            raise NotFound("Aparência não encontrada neste projeto.")
        principal = needs_decision(library, entity["id"], variant["id"])
        if not principal:
            raise InvalidOperation(
                f"A aparência “{variant['name']}” de “{entity['name']}” não está no lugar de uma imagem principal "
                "(ela já tem imagem própria, ou o item não tem imagem principal): nada a decidir.",
                code="nothing_to_decide",
            )
        now = utc_now()
        conn.execute(
            "INSERT INTO appearance_reference_decisions (project_id, entity_id, variant_id, decision, reference_ids_json, "
            "note, actor, actor_kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (entity_id, variant_id) "
            "DO UPDATE SET decision = excluded.decision, reference_ids_json = excluded.reference_ids_json, "
            "note = excluded.note, actor = excluded.actor, actor_kind = excluded.actor_kind, created_at = excluded.created_at",
            (project_id, entity["id"], variant["id"], data.decision, json.dumps(principal), data.note or "", actor,
             actor_kind, now),
        )  # fmt: skip
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, project_id, "appearance_reference_decided",
            f"Imagem principal de “{entity['name']}” na aparência “{variant['name']}”: {SHORT[data.decision]} "
            f"(decisão de {actor}, {who}).",
            actor, subject_type="library_variant", subject_id=variant["id"],
            details={"decision": data.decision, "reference_ids": principal, "note": data.note, "actor_kind": actor_kind},
            now=now,
        )  # fmt: skip
    return AppearanceSupport(
        decision=data.decision,
        reference_ids=principal,
        note=data.note or "",
        actor=actor,
        actor_kind=actor_kind,
        at=now,
    )
