"""Revisão de conteúdo de um bloco (A2 do parecer 51f12ac).

Na obra autoral, uma cena que só muda de posição recebe a revisão ``retimed`` (início e fim deslocados pelo mesmo
delta, duração e conteúdo iguais). A revisão de conteúdo é a última revisão do bloco que não é ``retimed``: quem
depende do conteúdo (roteiro de produção) grava e compara esta; quem depende do tempo (linha do tempo, CapCut,
exportação final) continua com a revisão real. Nos projetos com vídeo não existe ``retimed``: as duas coincidem."""

from __future__ import annotations

import sqlite3
from collections import defaultdict

RETIMED = "retimed"


def _walk_back(revision: int, retimed: set[int]) -> int:
    while revision in retimed and revision > 1:
        revision -= 1
    return revision


def content_revision(conn: sqlite3.Connection, block_id: str, revision: int | None = None) -> int:
    if revision is None:
        row = conn.execute("SELECT revision FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()
        if row is None:
            return 0
        revision = row["revision"]
    retimed = {
        r["revision"]
        for r in conn.execute(
            "SELECT revision FROM storyboard_block_revisions WHERE block_id = ? AND change_kind = ?",
            (block_id, RETIMED),
        )
    }
    return _walk_back(revision, retimed)


def content_revisions(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    """Bloco → revisão de conteúdo, para todos os blocos do projeto (uma consulta para os ``retimed``)."""
    retimed: dict[str, set[int]] = defaultdict(set)
    for r in conn.execute(
        "SELECT r.block_id, r.revision FROM storyboard_block_revisions r JOIN storyboard_blocks b ON b.id = r.block_id "
        "WHERE b.project_id = ? AND r.change_kind = ?",
        (project_id, RETIMED),
    ):
        retimed[r["block_id"]].add(r["revision"])
    return {
        r["id"]: _walk_back(r["revision"], retimed.get(r["id"], set()))
        for r in conn.execute(
            "SELECT id, revision FROM storyboard_blocks WHERE project_id = ?", (project_id,)
        )
    }
