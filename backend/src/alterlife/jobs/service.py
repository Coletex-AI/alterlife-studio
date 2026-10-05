"""Jobs duráveis em SQLite: fila, idempotência, passos, lease, cancelamento e reconciliação.

Um job por (tipo, chave de idempotência). Repetir a chave devolve o job: pronto (resultado reaproveitado), em
andamento (o mesmo) ou terminado sem sucesso (nova tentativa no mesmo job, com os passos prontos reaproveitados).
Na partida e a cada ciclo do worker, um job ``running`` cujo lease venceu é reconciliado: passo local volta
sozinho para a fila; passo de rede espera o usuário pedir para retomar.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from ..domain.errors import InvalidOperation, NotFound
from ..domain.jobs import FINISHED, JobStatus, JobStepView, JobView, StepStatus
from ..storage.database import Database, dumps


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _now(now: datetime | None = None) -> datetime:
    return now or datetime.now(UTC)


def _step_view(row: sqlite3.Row) -> JobStepView:
    return JobStepView(
        step=row["step"],
        position=row["position"],
        label=row["label"],
        status=StepStatus(row["status"]),
        message=row["message"],
        attempt=row["attempt"],
        network=bool(row["network"]),
        output=json.loads(row["output_json"]),
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        duration_ms=row["duration_ms"],
    )


def _view(conn: sqlite3.Connection, row: sqlite3.Row, with_steps: bool = True) -> JobView:
    steps = []
    if with_steps:
        steps = [
            _step_view(step)
            for step in conn.execute(
                "SELECT * FROM job_steps WHERE job_id = ? ORDER BY position", (row["id"],)
            )
        ]
    outputs = json.loads(row["outputs_json"])
    return JobView(
        id=row["id"],
        kind=row["kind"],
        # Tarefa de link: nasce sem projeto e o cria no passo "register". Tarefas antigas (até 885f8c4) não gravavam
        # o vínculo; ele vem do resultado guardado (leitura apenas).
        project_id=row["project_id"] or outputs.get("project_id") or _registered_project(conn, row["id"]),
        idempotency_key=row["idempotency_key"],
        input_revision=row["input_revision"],
        params=json.loads(row["params_json"]),
        status=JobStatus(row["status"]),
        attempt=row["attempt"],
        progress=row["progress"],
        step=row["step"],
        step_label=row["step_label"],
        message=row["message"],
        lease_until=row["lease_until"],
        cancel_requested=bool(row["cancel_requested"]),
        needs_confirmation=bool(row["needs_confirmation"]),
        outputs=outputs,
        error_code=row["error_code"],
        error_detail=row["error_detail"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        updated_at=row["updated_at"],
        steps=steps,
    )


def _row(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        raise NotFound("Tarefa não encontrada.", job_id=job_id)
    return row


def _requeue(conn: sqlite3.Connection, row: sqlite3.Row, now: str, message: str | None) -> None:
    conn.execute(
        "UPDATE jobs SET status = 'queued', attempt = attempt + 1, cancel_requested = 0, needs_confirmation = 0, "
        "error_code = NULL, error_detail = NULL, finished_at = NULL, lease_until = NULL, message = ?, "
        "updated_at = ? WHERE id = ?",
        (message, now, row["id"]),
    )


# ------------------------------------------------------------------ consultas e comandos (API)


def enqueue_job(
    db: Database,
    *,
    kind: str,
    project_id: str | None,
    input_revision: int | None,
    idempotency_key: str,
    params: dict[str, Any],
) -> tuple[JobView, bool]:
    """Põe um job na fila. Retorna (job, criado_agora). A mesma chave nunca cria um segundo job."""
    with db.transaction() as conn:
        return enqueue_job_in(
            conn, kind=kind, project_id=project_id, input_revision=input_revision,
            idempotency_key=idempotency_key, params=params,
        )  # fmt: skip


def enqueue_job_in(
    conn: sqlite3.Connection,
    *,
    kind: str,
    project_id: str | None,
    input_revision: int | None,
    idempotency_key: str,
    params: dict[str, Any],
) -> tuple[JobView, bool]:
    """Como ``enqueue_job``, dentro de uma transação já aberta: o job só fica visível ao worker quando ela
    terminar, junto com o que mais ela gravar (ex.: a nota de voz que o job vai ler)."""
    now = _iso(_now())
    row = conn.execute(
        "SELECT * FROM jobs WHERE kind = ? AND idempotency_key = ?", (kind, idempotency_key)
    ).fetchone()
    if row is not None:
        if row["status"] in (JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.INTERRUPTED):
            _requeue(conn, row, now, "Nova tentativa pedida; passos já concluídos serão reaproveitados.")
        return _view(conn, _row(conn, row["id"])), False
    job_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO jobs (id, kind, project_id, idempotency_key, input_revision, params_json, status, attempt, "
        "progress, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'queued', 1, 0, ?, ?)",
        (job_id, kind, project_id, idempotency_key, input_revision, dumps(params), now, now),
    )
    return _view(conn, _row(conn, job_id)), True


def _registered_project(conn: sqlite3.Connection, job_id: str) -> str | None:
    found = conn.execute(
        "SELECT json_extract(output_json, '$.project_id') AS project_id FROM job_steps "
        "WHERE job_id = ? AND step = 'register' AND status = 'done'",
        (job_id,),
    ).fetchone()
    return found["project_id"] if found else None


def attach_project(db: Database, job_id: str, project_id: str) -> None:
    """Liga a tarefa ao projeto que ela registrou (tarefa de link), se ainda não estiver ligada."""
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET project_id = ? WHERE id = ? AND project_id IS NULL", (project_id, job_id)
        )


def get_job(db: Database, job_id: str) -> JobView:
    with db.read() as conn:
        return _view(conn, _row(conn, job_id))


def list_jobs(
    db: Database, *, project_id: str | None = None, kinds: tuple[str, ...] | None = None, limit: int = 50
) -> list[JobView]:
    clauses, args = [], []
    if project_id is not None:
        # Também as tarefas de link sem o vínculo gravado (até 885f8c4), pelo resultado do passo "register".
        clauses.append(
            "(project_id = ? OR (project_id IS NULL AND (json_extract(outputs_json, '$.project_id') = ? OR id IN "
            "(SELECT job_id FROM job_steps WHERE step = 'register' AND status = 'done' "
            "AND json_extract(output_json, '$.project_id') = ?))))"
        )
        args.extend([project_id, project_id, project_id])
    if kinds:
        clauses.append(f"kind IN ({', '.join('?' for _ in kinds)})")
        args.extend(kinds)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db.read() as conn:
        rows = conn.execute(
            f"SELECT * FROM jobs {where} ORDER BY created_at DESC, rowid DESC LIMIT ?",  # noqa: S608 - cláusulas fixas
            (*args, limit),
        ).fetchall()
        return [_view(conn, row) for row in rows]


def cancel_job(db: Database, job_id: str) -> JobView:
    """Na fila ou interrompido: cancela já. Rodando: pede o cancelamento (o worker para no próximo ponto)."""
    now = _iso(_now())
    with db.transaction() as conn:
        row = _row(conn, job_id)
        status = JobStatus(row["status"])
        if status in FINISHED:
            raise InvalidOperation("Esta tarefa já terminou; não há o que cancelar.", code="job_finished")
        if status == JobStatus.RUNNING:
            conn.execute(
                "UPDATE jobs SET cancel_requested = 1, message = ?, updated_at = ? WHERE id = ?",
                ("Cancelamento pedido; parando no próximo ponto seguro.", now, job_id),
            )
        else:
            conn.execute(
                "UPDATE jobs SET status = 'cancelled', needs_confirmation = 0, finished_at = ?, message = ?, "
                "updated_at = ? WHERE id = ?",
                (
                    now,
                    "Cancelada antes de começar." if status == JobStatus.QUEUED else "Cancelada.",
                    now,
                    job_id,
                ),
            )
        return _view(conn, _row(conn, job_id))


def retry_job(db: Database, job_id: str) -> JobView:
    """Retoma um job interrompido, que falhou ou foi cancelado; os passos prontos são reaproveitados."""
    now = _iso(_now())
    with db.transaction() as conn:
        row = _row(conn, job_id)
        status = JobStatus(row["status"])
        if status == JobStatus.SUCCEEDED:
            raise InvalidOperation("Esta tarefa já foi concluída.", code="job_succeeded")
        if status in (JobStatus.QUEUED, JobStatus.RUNNING):
            return _view(conn, row)
        _requeue(conn, row, now, "Retomada pelo usuário; passos já concluídos serão reaproveitados.")
        return _view(conn, _row(conn, job_id))


# ------------------------------------------------------------------ usados pelo worker


def claim_next(db: Database, lease_s: float, now: datetime | None = None) -> JobView | None:
    """Pega o job mais antigo da fila e o marca como em execução, com lease."""
    moment = _now(now)
    stamp = _iso(moment)
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM jobs WHERE status = 'queued' ORDER BY created_at, rowid LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "UPDATE jobs SET status = 'running', lease_until = ?, heartbeat_at = ?, "
            "started_at = COALESCE(started_at, ?), updated_at = ? WHERE id = ?",
            (_iso(moment + timedelta(seconds=lease_s)), stamp, stamp, stamp, row["id"]),
        )
        return _view(conn, _row(conn, row["id"]))


def renew_lease(db: Database, job_id: str, lease_s: float) -> None:
    moment = _now()
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET lease_until = ?, heartbeat_at = ? WHERE id = ? AND status = 'running'",
            (_iso(moment + timedelta(seconds=lease_s)), _iso(moment), job_id),
        )


def is_cancel_requested(db: Database, job_id: str) -> bool:
    with db.read() as conn:
        row = conn.execute("SELECT cancel_requested FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return bool(row and row["cancel_requested"])


def get_step(db: Database, job_id: str, step: str) -> JobStepView | None:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM job_steps WHERE job_id = ? AND step = ?", (job_id, step)).fetchone()
        return _step_view(row) if row else None


def step_input_hash(db: Database, job_id: str, step: str) -> str | None:
    with db.read() as conn:
        row = conn.execute(
            "SELECT input_hash FROM job_steps WHERE job_id = ? AND step = ?", (job_id, step)
        ).fetchone()
        return row["input_hash"] if row else None


def start_step(
    db: Database,
    job_id: str,
    step: str,
    *,
    label: str,
    input_hash: str,
    attempt: int,
    position: int = 0,
    network: bool = False,
) -> None:
    now = _iso(_now())
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO job_steps (job_id, step, position, label, status, input_hash, output_json, message, attempt, "
            "network, started_at, finished_at, duration_ms) VALUES (?, ?, ?, ?, 'running', ?, '{}', NULL, ?, ?, ?, "
            "NULL, NULL) ON CONFLICT (job_id, step) DO UPDATE SET position = excluded.position, "
            "label = excluded.label, status = 'running', input_hash = excluded.input_hash, output_json = '{}', "
            "message = NULL, attempt = excluded.attempt, network = excluded.network, started_at = excluded.started_at, "
            "finished_at = NULL, duration_ms = NULL",
            (job_id, step, position, label, input_hash, attempt, int(network), now),
        )
        conn.execute(
            "UPDATE jobs SET step = ?, step_label = ?, message = NULL, updated_at = ? WHERE id = ?",
            (step, label, now, job_id),
        )


def finish_step(
    db: Database,
    job_id: str,
    step: str,
    *,
    status: StepStatus,
    output: dict[str, Any] | None = None,
    message: str | None = None,
    duration_ms: int | None = None,
) -> None:
    now = _iso(_now())
    with db.transaction() as conn:
        conn.execute(
            "UPDATE job_steps SET status = ?, output_json = ?, message = ?, finished_at = ?, duration_ms = ? "
            "WHERE job_id = ? AND step = ?",
            (status.value, dumps(output or {}), message, now, duration_ms, job_id, step),
        )


def set_progress(db: Database, job_id: str, progress: float, message: str | None = None) -> None:
    value = min(1.0, max(0.0, progress))
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET progress = ?, message = COALESCE(?, message), updated_at = ? WHERE id = ?",
            (value, message, _iso(_now()), job_id),
        )


def complete_job(db: Database, job_id: str, outputs: dict[str, Any], message: str | None = None) -> None:
    now = _iso(_now())
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET status = 'succeeded', progress = 1, outputs_json = ?, message = ?, lease_until = NULL, "
            "finished_at = ?, updated_at = ? WHERE id = ?",
            (dumps(outputs), message, now, now, job_id),
        )


def fail_job(
    db: Database, job_id: str, code: str, detail: str, outputs: dict[str, Any] | None = None
) -> None:
    now = _iso(_now())
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET status = 'failed', error_code = ?, error_detail = ?, message = ?, lease_until = NULL, "
            "outputs_json = COALESCE(?, outputs_json), finished_at = ?, updated_at = ? WHERE id = ?",
            (code, detail, detail, dumps(outputs) if outputs is not None else None, now, now, job_id),
        )


def mark_cancelled(db: Database, job_id: str) -> None:
    now = _iso(_now())
    with db.transaction() as conn:
        conn.execute(
            "UPDATE jobs SET status = 'cancelled', cancel_requested = 0, lease_until = NULL, message = ?, "
            "finished_at = ?, updated_at = ? WHERE id = ?",
            ("Cancelada pelo usuário. O que já estava pronto foi guardado.", now, now, job_id),
        )


def reconcile(
    db: Database,
    now: datetime | None = None,
    network_of: Callable[[JobView, str], bool] | None = None,
    manual_of: Callable[[JobView], bool] | None = None,
) -> list[str]:
    """Jobs ``running`` com lease vencido: o estúdio fechou no meio. Passo local volta para a fila; passo de rede
    fica ``interrupted`` esperando o usuário. ``manual_of``: tarefa que nunca é repetida sozinha (todos os passos,
    e também entre um passo e outro — ex.: o MP4 final). Devolve os IDs alterados."""
    moment = _iso(_now(now))
    changed: list[str] = []
    with db.transaction() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE status = 'running' AND (lease_until IS NULL OR lease_until < ?)",
            (moment,),
        ).fetchall()
        for row in rows:
            job = _view(conn, row)
            running = [s for s in job.steps if s.status == StepStatus.RUNNING]
            for step in running:
                conn.execute(
                    "UPDATE job_steps SET status = 'interrupted', message = ?, finished_at = ? "
                    "WHERE job_id = ? AND step = ?",
                    ("Interrompido: o estúdio foi fechado durante este passo.", moment, job.id, step.step),
                )
            manual = manual_of(job) if manual_of is not None else False
            network = manual or any(
                (network_of(job, step.step) if network_of is not None else step.network) for step in running
            )
            where = f" durante “{running[0].label}”" if running else ""
            if manual:
                conn.execute(
                    "UPDATE jobs SET status = 'interrupted', needs_confirmation = 1, lease_until = NULL, message = ?, "
                    "updated_at = ? WHERE id = ?",
                    (
                        f"Interrompida{where} quando o estúdio foi fechado. Esta tarefa não é repetida sozinha: "
                        "clique em Retomar quando quiser; o que já estava pronto e conferido será reaproveitado.",
                        moment,
                        job.id,
                    ),
                )
            elif network:
                conn.execute(
                    "UPDATE jobs SET status = 'interrupted', needs_confirmation = 1, lease_until = NULL, message = ?, "
                    "updated_at = ? WHERE id = ?",
                    (
                        f"Interrompida{where}, um passo que usa a internet. Ele não é repetido sozinho: clique em "
                        "Retomar quando quiser; o que já estava pronto será reaproveitado.",
                        moment,
                        job.id,
                    ),
                )
            else:
                _requeue(
                    conn,
                    row,
                    moment,
                    f"Interrompida{where} quando o estúdio foi fechado; voltou para a fila (passos locais, "
                    "reaproveitando o que já estava pronto).",
                )
            changed.append(job.id)
    return changed
