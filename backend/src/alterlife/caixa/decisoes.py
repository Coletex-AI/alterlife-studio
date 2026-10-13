"""Para aprovar — decisões que antes só existiam na própria página (Coletex, 12/10: "decidir só em Para aprovar").

Roteiro autoral e sinopse com revisão proposta, prompt de cena pronto para aprovar, ficha dramática proposta e
proposta de voz para personagem. Só leitura: a linha traz a revisão exata e a tela chama a rota que já existe.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..authored.script import script_view_in
from ..domain.caixa import PendingAction
from ..domain.models import ReviewState, SubjectType
from ..domain.revisions import derive_item_review
from ..library import dramatic_profiles
from ..narrative import story_synopsis
from ..prompts import service as prompts
from ..storyboard.queries import active_blocks, decisions_by_subject

if TYPE_CHECKING:
    from .service import _Box

PROMPT_EXCERPT = 280


def _who(name: str | None, kind: str | None) -> str | None:
    if not name:
        return None
    return f"{name} ({'agente' if kind == 'agent' else 'pessoa'})"


def _seconds(us: int) -> str:
    return f"{us / 1e6:.0f} s".replace(".", ",")


def _roteiro(box: _Box, conn: sqlite3.Connection) -> None:
    for row in conn.execute(
        "SELECT project_id FROM authored_scripts a WHERE status = 'proposed' "
        "AND revision = (SELECT MAX(revision) FROM authored_scripts b WHERE b.project_id = a.project_id)"
    ).fetchall():
        view = script_view_in(conn, row["project_id"])
        current = view.current
        if current is None or current.status != "proposed":
            continue
        box.add("roteiro", f"{row['project_id']}:roteiro", f"Roteiro autoral · {current.story.title}", "revisor",
                "roteiro", row["project_id"], open_label="Abrir o roteiro", since=current.created_at,
                requested_by=_who(current.author, current.author_kind),
                detail=f"Revisão {current.revision}: {len(current.scenes)} cenas, {_seconds(current.total_us)}. "
                       "Aprovar cria ou atualiza as cenas, as falas e os roteiros de produção em rascunho.",
                blockers=[c.message for c in view.changes[:4]],
                action=PendingAction(kind="roteiro_autoral", subject_id=row["project_id"], revision=current.revision))  # fmt: skip


def _sinopse(box: _Box, conn: sqlite3.Connection) -> None:
    for row in conn.execute(
        "SELECT * FROM story_synopses a WHERE status = 'proposed' "
        "AND revision = (SELECT MAX(revision) FROM story_synopses b WHERE b.project_id = a.project_id)"
    ).fetchall():
        current = story_synopsis._revision(row)  # noqa: SLF001 - mesma leitura da página da História
        changes = story_synopsis._changes(conn, row["project_id"], current.sources)  # noqa: SLF001
        box.add("roteiro", f"{row['project_id']}:sinopse", "Sinopse da história", "revisor", "roteiro",
                row["project_id"], open_label="Abrir a sinopse", since=current.created_at,
                requested_by=_who(current.author, current.author_kind),
                detail=f"Revisão {current.revision}. Em uma frase: {current.logline}",
                blockers=[c.message for c in changes[:4]],
                action=PendingAction(kind="sinopse", subject_id=row["project_id"], revision=current.revision))  # fmt: skip


def _fichas_dramaticas(box: _Box, conn: sqlite3.Connection) -> None:
    for entity in conn.execute(
        "SELECT e.* FROM library_entities e JOIN character_profiles p ON p.entity_id = e.id AND e.deleted = 0 "
        "WHERE p.status = 'proposed' AND p.revision = "
        "(SELECT MAX(revision) FROM character_profiles q WHERE q.entity_id = e.id)"
    ).fetchall():
        view = dramatic_profiles._view_in(conn, entity)  # noqa: SLF001 - mesma leitura da ficha na Biblioteca
        current = view.current
        if current is None or current.status != "proposed":
            continue
        box.add("ficha_dramatica", f"{entity['id']}:ficha_dramatica", f"Ficha dramática de {entity['name']}",
                "revisor", "item_biblioteca", entity["project_id"], open_label=f"Abrir a ficha de {entity['name']}",
                since=current.created_at, requested_by=_who(current.author, current.author_kind),
                entity_id=entity["id"], entity_name=entity["name"],
                detail=f"Revisão {current.revision}. Aprovar confere as fontes de novo.",
                blockers=[c.message for c in view.changes[:4]],
                action=PendingAction(kind="ficha_dramatica", subject_id=entity["id"], revision=current.revision))  # fmt: skip


def _vozes(box: _Box, conn: sqlite3.Connection) -> None:
    for row in conn.execute(
        "SELECT p.*, e.name AS entity_name, e.project_id, v.name AS voice_name FROM character_voice_proposals p "
        "JOIN library_entities e ON e.id = p.entity_id AND e.deleted = 0 JOIN voices v ON v.id = p.voice_id "
        "WHERE p.state = 'pending' ORDER BY p.created_at"
    ).fetchall():
        box.add("voz", row["id"], f"Voz “{row['voice_name']}” para {row['entity_name']}", "pessoa", "vozes",
                row["project_id"], open_label="Abrir Vozes para ouvir", since=row["created_at"],
                requested_by=row["proposed_by"], entity_id=row["entity_id"], entity_name=row["entity_name"],
                detail=f"Motivo: {row['reason']}",
                action=PendingAction(kind="voz_personagem", subject_id=row["id"], revision=1))  # fmt: skip


def _cenas(box: _Box, conn: sqlite3.Connection) -> None:
    """Cena (bloco) ainda sem aprovação que já tem prompt: aprovar a cena é o que deixa o prompt seguir. Cenas de vídeo
    só analisado, sem prompt, continuam na revisão da análise (Estúdio) e não enchem a caixa."""
    decisions: dict[str, dict] = {}
    positions: dict[str, dict[str, int]] = {}
    for block in conn.execute(
        "SELECT b.* FROM storyboard_blocks b JOIN prompts p ON p.block_id = b.id WHERE b.deleted = 0 "
        "ORDER BY b.project_id, b.source_start_us, b.source_end_us"
    ).fetchall():
        pid = block["project_id"]
        if pid not in decisions:
            decisions[pid] = decisions_by_subject(conn, pid)
            positions[pid] = {r["id"]: i for i, r in enumerate(active_blocks(conn, pid), start=1)}
        review = derive_item_review(block["revision"], ReviewState(block["base_state"]),
                                    decisions[pid].get((SubjectType.STORYBOARD_BLOCK.value, block["id"]), []))  # fmt: skip
        if review.state == ReviewState.APPROVED:
            continue
        position = positions[pid].get(block["id"], 0)
        box.add("cena", block["id"], f"Cena {position:02d} · {block['title']}", "revisor", "estudio", pid,
                open_label="Abrir a cena no Estúdio", since=block["updated_at"], block_id=block["id"],
                detail=f"Revisão {block['revision']}. O prompt desta cena só pode ser aprovado com a cena aprovada.",
                action=PendingAction(kind="cena", subject_type="storyboard_block", subject_id=block["id"],
                                     revision=block["revision"]))  # fmt: skip


def _prompts(box: _Box, conn: sqlite3.Connection) -> None:
    """Só o prompt pronto para aprovar (sem nada a completar) e ainda sem decisão na revisão atual. Prompt com
    pendência é trabalho na página de Prompts, não decisão. As decisões vêm numa consulta por projeto; o cálculo
    completo do prompt só roda para os que estão em rascunho ou nunca revisados (P64: a caixa abre rápido)."""
    rows = conn.execute(
        "SELECT p.* FROM prompts p JOIN storyboard_blocks b ON b.id = p.block_id AND b.deleted = 0 "
        "ORDER BY p.project_id, b.source_start_us"
    ).fetchall()
    decisions: dict[str, dict] = {}
    contexts: dict = {}
    for prompt in rows:
        pid = prompt["project_id"]
        if pid not in decisions:
            decisions[pid] = decisions_by_subject(conn, pid)
        review = derive_item_review(prompt["revision"], ReviewState(prompt["base_state"]),
                                    decisions[pid].get((SubjectType.PROMPT.value, prompt["id"]), []))  # fmt: skip
        if review.state not in (ReviewState.DRAFT, ReviewState.NEEDS_REVIEW):
            continue
        view = prompts.prompt_view_shared(conn, prompt["id"], contexts)
        if not view.can_approve or view.review.state not in (ReviewState.DRAFT, ReviewState.NEEDS_REVIEW):
            continue
        position = view.dependencies.block_position
        text = view.text.strip()
        excerpt = text if len(text) <= PROMPT_EXCERPT else text[:PROMPT_EXCERPT].rsplit(" ", 1)[0] + "…"
        provenance = view.provenance if isinstance(view.provenance, dict) else {}
        box.add("prompt", prompt["id"], f"Prompt da cena {position:02d} · {view.dependencies.block_title}", "revisor",
                "prompts", pid, open_label="Abrir o texto completo", since=view.updated_at,
                requested_by=provenance.get("author") if isinstance(provenance.get("author"), str) else None,
                detail=f"Revisão {view.revision}. {excerpt}", block_id=view.block_id,
                action=PendingAction(kind="prompt", subject_type="prompt", subject_id=prompt["id"],
                                     revision=view.revision))  # fmt: skip


def decisoes(box: _Box, conn: sqlite3.Connection) -> None:
    _roteiro(box, conn)
    _sinopse(box, conn)
    _cenas(box, conn)
    _prompts(box, conn)
    _fichas_dramaticas(box, conn)
    _vozes(box, conn)

