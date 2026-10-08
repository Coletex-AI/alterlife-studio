"""Travas de identidade antes do vídeo (F2-24): conferência registrada e trava na reaprovação.

Por quê (Coletex, 08/10/2026, ep. 4): o quadro A da C03 foi aprovado com o Seu Abacaxi de cabeça fina e o Limão com
outro formato, sem comparar lado a lado com as referências; o da C04 foi reaprovado pelo agente operador depois de o
revisor tê-lo rejeitado. “ISSO NÃO PODE ACONTECER.”

- **Conferência de identidade:** aprovar (ou usar em provisório) uma imagem de cena exige, para CADA personagem do
  elenco (na revisão do roteiro do pacote que a gerou), ok/falha + nota. Falta de algum = recusa
  (``identity_check_required``); uma falha = recusa (``identity_check_failed``). A folha de identidade mostra o quadro e
  a referência aprovada de cada personagem lado a lado (``identity_sheet``; JPEG em ``identity_sheet_image``).
- **Reaprovação:** um resultado rejeitado só volta a ser aprovado pelo próprio autor da rejeição (mesmo nome, tipo e,
  se agente, o mesmo agente do cabeçalho ``X-Alterlife-Agente``) ou por uma pessoa, com nota. Outro agente — ou um
  agente sem o cabeçalho (não identificado) — é recusado (``rejection_locked``).
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path

from ..config import Settings
from ..domain.errors import InvalidOperation, ToolFailed, ToolUnavailable
from ..domain.library import EntityKind
from ..domain.production import FlowExportItem, IdentityCharacter, IdentityReference, IdentitySheet
from ..domain.prompts import CastVersion
from ..media.ffmpeg import ToolTimeout, run_ffmpeg
from ..media.probe import find_ffmpeg
from ..prompts.service import prompt_snapshot
from ..request_agent import AGENT_HEADER, same_agent
from ..storage.database import Database
from ..storage.media import MediaStore
from .returns import IdentityCheck, IdentityCheckIn

IDENTITY_REQUIRED = "identity_check_required"
IDENTITY_FAILED = "identity_check_failed"
REJECTION_LOCKED = "rejection_locked"
OVERRIDE_NOTE_REQUIRED = "rejection_override_note_required"

CHECKLIST = (
    "Confira POR PERSONAGEM, lado a lado com a referência aprovada: formato e proporção da cabeça; rosto (olhos, "
    "sobrancelhas, bigode, boca); COR (pele, fruta); roupa e cor de cada peça; acessório único. Registre ok/falha e a "
    "nota de cada um. Uma falha = não aprova o quadro: rejeite e gere um quadro NOVO."
)
SHEET_HEIGHT = 640


# ------------------------------------------------------------------ elenco e referências


def characters_of(conn: sqlite3.Connection, item: sqlite3.Row | None) -> list[CastVersion]:
    """Personagens do elenco na revisão EXATA do roteiro do item do pacote (a que gerou a imagem), na ordem do elenco."""
    if item is None:
        return []
    snapshot = prompt_snapshot(conn, item["prompt_id"], item["prompt_revision"])
    if snapshot is None:
        return []
    return [c for c in snapshot[2].cast if c.entity_kind == EntityKind.CHARACTER]


def _export_item(conn: sqlite3.Connection, export_id: str, code: str) -> FlowExportItem | None:
    row = conn.execute("SELECT manifest_json FROM flow_exports WHERE id = ?", (export_id,)).fetchone()
    entry = next((i for i in json.loads(row["manifest_json"]).get("items", []) if i.get("code") == code), None) if row else None  # fmt: skip
    return FlowExportItem(**entry) if entry else None


def _approved_reference(conn: sqlite3.Connection, reference_id: str) -> bool:
    last = conn.execute(
        "SELECT decision FROM approvals WHERE subject_type = 'library_reference' AND subject_id = ? "
        "ORDER BY seq DESC LIMIT 1",
        (reference_id,),
    ).fetchone()
    return last is not None and last["decision"] == "approved"


def _asset_url(asset_id: str) -> str:
    return f"/api/assets/{asset_id}/content"


def references_for(
    conn: sqlite3.Connection, character: CastVersion, export_item: FlowExportItem | None
) -> list[IdentityReference]:
    """As imagens aprovadas do personagem que foram ao pacote do quadro; sem nenhuma, as aprovadas da revisão do
    roteiro (a da própria aparência primeiro)."""
    sent = [
        r
        for r in (export_item.reference_versions if export_item else [])
        if r.entity_id == character.entity_id
    ]
    if sent:
        return [
            IdentityReference(reference_id=r.reference_id, asset_id=r.asset_id, sha256=r.sha256, caption=r.caption,
                              appearance=r.appearance_of, in_package=True, url=_asset_url(r.asset_id))
            for r in sent
        ]  # fmt: skip
    own_first = sorted(character.references, key=lambda r: r.scope == "principal")
    return [
        IdentityReference(reference_id=r.reference_id, asset_id=r.asset_id, sha256=r.sha256, caption=r.caption,
                          appearance="principal" if r.scope == "principal" else character.variant_name,
                          in_package=False, url=_asset_url(r.asset_id))
        for r in own_first
        if _approved_reference(conn, r.reference_id)
    ]  # fmt: skip


# ------------------------------------------------------------------ conferência na decisão


def identity_record(
    given: list[IdentityCheckIn], characters: list[CastVersion], approving: bool
) -> list[dict]:
    """Valida a conferência de identidade e devolve o que gravar (na ordem do elenco). Aprovar exige todos os
    personagens e nenhuma falha; rejeitar aceita a conferência parcial (fica registrada)."""
    names = {c.entity_id: c.entity_name for c in characters}
    ids = [g.entity_id for g in given]
    if len(ids) != len(set(ids)):
        raise InvalidOperation("Personagem repetido na conferência de identidade.", code="identity_duplicate")
    if unknown := [i for i in ids if i not in names]:
        raise InvalidOperation(
            "Conferência de identidade de quem não está no elenco desta cena (na revisão do roteiro do pacote): "
            + ", ".join(unknown) + ".",
            code="identity_unknown_character", unknown=unknown,
        )  # fmt: skip
    if approving:
        if missing := [names[i] for i in names if i not in ids]:
            raise InvalidOperation(
                "Aprovar uma imagem de cena exige a conferência de identidade de CADA personagem do elenco, lado a lado "
                f"com a referência aprovada (ok/falha + nota). Falta: {', '.join(missing)}. A folha está em "
                "GET /api/flow-results/{id}/identity (e identity-sheet.jpg).",
                code=IDENTITY_REQUIRED, missing=missing,
            )  # fmt: skip
        if failed := [names[g.entity_id] for g in given if g.status == "falha"]:
            raise InvalidOperation(
                f"Identidade com falha: {', '.join(failed)}. Personagem diferente da referência aprovada não aprova o "
                "quadro: rejeite e gere um quadro NOVO.",
                code=IDENTITY_FAILED, failed=failed,
            )  # fmt: skip
    order = {c.entity_id: n for n, c in enumerate(characters)}
    return [
        IdentityCheck(
            entity_id=g.entity_id, entity_name=names[g.entity_id], status=g.status, note=g.note
        ).model_dump()
        for g in sorted(given, key=lambda g: order[g.entity_id])
    ]


# ------------------------------------------------------------------ trava na reaprovação


def rejection_author(row: sqlite3.Row) -> dict | None:
    """Quem rejeitou o resultado, se a rejeição ainda vale (mesmo depois de religar o arquivo a outro item)."""
    stored = json.loads(row["review_json"]) if row["review_json"] else {}
    if row["status"] != "rejected" and stored.get("mode") != "rejeitado":
        return None
    if stored.get("author"):
        return stored["author"]
    # Rejeição anterior à F2-24 (sem o agente registrado) ou religada a outro item (sem quem decidiu).
    return {"by": row["decided_by"], "kind": row["decided_kind"], "agent": None, "at": row["decided_at"]}


def describe_author(author: dict) -> str:
    kind = {"agent": "agente", "human": "pessoa"}.get(author.get("kind") or "", "tipo não registrado")
    agent = f": {author['agent']}" if author.get("agent") else ""
    return f"{author.get('by') or 'revisor não registrado'} ({kind}{agent})"


def check_reapproval(
    author: dict | None, actor: str, actor_kind: str, agent: str | None, note: str | None
) -> bool:
    """Recusa a aprovação de um resultado rejeitado por outro ator. Devolve se é uma pessoa desfazendo a rejeição de
    outro (com nota). O próprio autor reconsidera sem trava."""
    if author is None:
        return False
    same = author.get("by") == actor and author.get("kind") == actor_kind
    if same and actor_kind == "agent":
        same = same_agent(author.get("agent"), agent)
    if same:
        return False
    who = describe_author(author)
    if actor_kind == "agent":
        this = (
            f"este pedido é do agente {agent}"
            if agent
            else f"este pedido não traz o cabeçalho {AGENT_HEADER} (agente não identificado)"
        )
        raise InvalidOperation(
            f"Resultado rejeitado por {who}. Um agente não desfaz a rejeição de outro revisor — {this}. Só uma pessoa "
            "(com nota) ou o próprio autor da rejeição reconsidera; o caminho é um resultado NOVO.",
            code=REJECTION_LOCKED, rejected_by=author, agent=agent,
        )  # fmt: skip
    if not (note or "").strip():
        raise InvalidOperation(
            f"Resultado rejeitado por {who}. Para desfazer a rejeição de outro revisor, escreva uma nota (por quê).",
            code=OVERRIDE_NOTE_REQUIRED, rejected_by=author,
        )  # fmt: skip
    return True


# ------------------------------------------------------------------ folha de identidade


def identity_sheet(db: Database, result_id: str) -> IdentitySheet:
    from .flow import _item, _positions, _row  # noqa: PLC0415 - flow importa este módulo
    from .queue_sources import frame_now_problem  # noqa: PLC0415 - evita ciclo

    with db.read() as conn:
        row = _row(conn, result_id)
        item = _item(conn, row["export_id"], row["item_code"])
        image = row["media_kind"] == "image"
        cast = characters_of(conn, item) if image else []
        export_item = _export_item(conn, item["export_id"], item["item_code"]) if item is not None else None
        stored = json.loads(row["review_json"]) if row["review_json"] else {}
        decided = row["status"] in ("approved", "rejected", "superseded")
        checks = {c["entity_id"]: IdentityCheck(**c) for c in stored.get("identity") or []} if decided else {}
        characters = [
            IdentityCharacter(entity_id=c.entity_id, entity_name=c.entity_name, variant_name=c.variant_name,
                              references=references_for(conn, c, export_item), check=checks.get(c.entity_id))
            for c in cast
        ]  # fmt: skip
        frame = item["export_frame"] if item is not None else None
        if frame:
            problem = frame_now_problem(conn, result_id, item["block_id"], frame)
        else:
            problem = None if row["status"] == "approved" else f"não está aprovado ({row['status']})"
        block_id = item["block_id"] if item is not None else None
        position = _positions(conn, row["project_id"]).get(block_id) if block_id else None
    complete = all(c.check is not None for c in characters)
    return IdentitySheet(
        result_id=result_id, project_id=row["project_id"], block_id=block_id, block_position=position, frame=frame,
        media_kind=row["media_kind"], status=row["status"], result_url=f"/api/flow-results/{result_id}/content",
        sheet_url=f"/api/flow-results/{result_id}/identity-sheet.jpg", required=bool(characters),
        characters=characters, complete=complete,
        passed=not characters or (complete and all(c.check.status == "ok" for c in characters if c.check)),
        approved_now=problem is None, problem=problem, checklist=CHECKLIST,
    )  # fmt: skip


def identity_sheet_image(db: Database, store: MediaStore, settings: Settings, result_id: str) -> bytes:
    """A folha como imagem (JPEG): o quadro à esquerda e a referência de cada personagem, na ordem do elenco, todos
    com a mesma altura. A ordem e os nomes estão em ``identity_sheet``."""
    from ..media.compat import frame_file  # noqa: PLC0415
    from .flow import result_file  # noqa: PLC0415

    sheet = identity_sheet(db, result_id)
    if sheet.media_kind != "image":
        raise InvalidOperation(
            "A folha de identidade é de imagem (quadro).", code="identity_sheet_image_only"
        )
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        raise ToolUnavailable(
            "FFmpeg não encontrado: a folha montada precisa dele. As imagens estão em GET /api/flow-results/{id}/identity."
        )
    paths = [result_file(db, store, result_id)[0]]
    paths += [frame_file(db, store, r.asset_id)[0] for c in sheet.characters for r in c.references]
    chains = "".join(
        f"[{n}:v]scale=-2:{SHEET_HEIGHT},setsar=1,pad=iw+12:ih:0:0:white[v{n}];" for n in range(len(paths))
    )
    stack = "".join(f"[v{n}]" for n in range(len(paths))) + (
        f"hstack=inputs={len(paths)}" if len(paths) > 1 else "null"
    )
    with tempfile.TemporaryDirectory(prefix="alterlife-identidade-") as folder:
        out = Path(folder) / "folha.jpg"
        args = ["-v", "error", "-y", *[a for p in paths for a in ("-i", str(p))],
                "-filter_complex", chains + stack, "-frames:v", "1", "-q:v", "3", str(out)]  # fmt: skip
        try:
            run = run_ffmpeg(ffmpeg, args, settings.ffmpeg_timeout_s)
        except ToolTimeout as exc:
            raise ToolFailed(str(exc)) from exc
        if run.returncode != 0 or not out.is_file():
            raise ToolFailed(f"O FFmpeg não montou a folha de identidade: {run.stderr_tail}")
        return out.read_bytes()
