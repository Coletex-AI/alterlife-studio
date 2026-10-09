"""F2-34 — emendas de continuação na linha do tempo (os dois ramos: projeto com vídeo e obra autoral).

A cena B que continua do vídeo de A, logo depois de A na montagem, recebe ``continues_from`` (corte seco ou fusão de
2–4 quadros). Sem clarão: se A é mais curto que a cena e ninguém decidiu como preencher, o fim que falta congela o
último quadro de A (nada de preto entre os dois); uma decisão explícita de preenchimento continua valendo."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..domain.assembly import USABLE_STATUSES, TimelineClip, TimelineIssue
from ..domain.timecode import format_seconds_ptbr


def apply_joins(
    conn: sqlite3.Connection, project_id: str, clips: list[TimelineClip], issues: list[TimelineIssue]
) -> list[list[Any]]:
    """Marca as emendas e devolve as partes que entram no hash da linha do tempo (vazio sem continuação: o hash dos
    projetos sem continuação não muda)."""
    from ..production.continuation import clip_joins  # noqa: PLC0415 - continuation importa a linha do tempo

    joins = clip_joins(conn, project_id)
    if not joins:
        return []
    ordered = sorted(clips, key=lambda c: c.timeline_start_us)
    parts: list[list[Any]] = []
    for a, b in zip(ordered, ordered[1:], strict=False):
        join = joins.get(b.block_id)
        if join is None or join.from_block_id != a.block_id:
            continue
        b.continues_from = join
        parts.append(["continua", b.block_id, a.block_id, join.mode, join.frames, join.exact])
        if a.fill_us and a.fill_mode is None and a.status in USABLE_STATUSES and a.media_kind == "video":
            a.fill_mode = "freeze"
            issues[:] = [i for i in issues if not (i.kind == "short" and i.block_id == a.block_id)]
            issues.append(TimelineIssue(
                kind="filled", severity="info", block_id=a.block_id, block_position=a.block_position,
                message=f"Cena {a.block_position:02d}: faltam {format_seconds_ptbr(a.fill_us)} s de vídeo; o último "
                f"quadro fica congelado porque a cena {b.block_position:02d} continua dela (sem clarão entre as duas). "
                "Para outro preenchimento, decida na cena.",
            ))  # fmt: skip
            parts.append(["congela-por-continuacao", a.block_id])
    return parts
