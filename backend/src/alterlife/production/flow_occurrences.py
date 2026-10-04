"""Ocorrências do Flow por cena (L4): uma consulta só, de leitura, sobre as filas de quadro e de vídeo do projeto.

Ver ``domain/flow_occurrences.py``. Não grava nada e não toca nas regras de envio (R1/R2/R1-F/R1-G).
"""

from __future__ import annotations

import sqlite3

from ..domain.asset_queue import ASSET_ATTEMPT_LABELS
from ..domain.flow_occurrences import (
    OCCURRENCE_LABELS,
    OPERATION_LABELS,
    FlowOccurrence,
    FlowOccurrencesView,
)
from ..storage.database import Database
from .asset_queue import ENTER_UNCERTAIN


def _operation(source: str, frame: str | None) -> str:
    if source == "scene_video":
        return "video"
    return {"inicio": "quadro_a", "fim": "quadro_b"}.get(frame or "", "imagem")


def _occurrence(row: sqlite3.Row) -> str | None:
    state = row["state"]
    # Enter incerto: a tentativa continua “enviando” (procura sem reenviar). Depois do aceite (sent/generating/done) o
    # estágio fica gravado, mas deixa de ser incerto; se a procura acabar sem resultado, o estado vira “uncertain”.
    if row["stage"] == ENTER_UNCERTAIN and state == "sending":
        return "enter_incerto"
    return {
        "failed": "falhou",
        "uncertain": "incerto",
        "not_accepted": "nao_aceito",
        "not_located": "nao_localizada",
    }.get(state) or ("erro" if state == "error" and row["may_have_spent"] else None)


def flow_occurrences(db: Database, project_id: str) -> FlowOccurrencesView:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT a.id, a.number, a.state, a.stage, a.may_have_spent, a.message, a.created_at, a.updated_at, "
            "r.id AS run_id, r.source, e.id AS export_id, e.code, e.frame, i.item_code, fi.block_id, fi.prompt_revision "
            "FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id "
            "JOIN asset_runs r ON r.id = i.run_id JOIN flow_exports e ON e.id = r.export_id "
            "JOIN flow_export_items fi ON fi.export_id = e.id AND fi.item_code = i.item_code "
            "WHERE r.project_id = ? AND r.source IN ('scene_image', 'scene_video') "
            "ORDER BY a.created_at, a.rowid",
            (project_id,),
        ).fetchall()
    items: list[FlowOccurrence] = []
    for row in rows:
        operation = _operation(row["source"], row["frame"])
        kind = _occurrence(row)
        label = (
            OCCURRENCE_LABELS["enter_incerto"]
            if kind == "enter_incerto"
            else ASSET_ATTEMPT_LABELS.get(row["state"], row["state"])
        )
        items.append(
            FlowOccurrence(
                block_id=row["block_id"], operation=operation, operation_label=OPERATION_LABELS[operation],
                run_id=row["run_id"], run_source=row["source"], export_id=row["export_id"], export_code=row["code"],
                item_code=row["item_code"], prompt_revision=row["prompt_revision"], attempt_id=row["id"],
                attempt_number=row["number"], state=row["state"], state_label=label, stage=row["stage"],
                may_have_spent=bool(row["may_have_spent"]), message=row["message"], occurrence=kind,
                occurrence_label=OCCURRENCE_LABELS[kind] if kind else None, created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        )  # fmt: skip
    last: dict[tuple[str, str], FlowOccurrence] = {}
    for item in items:  # em ordem de criação: a última de cada (cena, operação) fica
        last[(item.block_id, item.operation)] = item
    history = [i for i in reversed(items) if i.occurrence]
    return FlowOccurrencesView(project_id=project_id, last=list(last.values()), history=history)
