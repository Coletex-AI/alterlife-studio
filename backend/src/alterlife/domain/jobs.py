"""Contratos dos jobs duráveis (etapa 3). Não dependem da API nem do banco."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"  # o estúdio fechou no meio; ver needs_confirmation


FINISHED = {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}


class StepStatus(StrEnum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"  # ferramenta ausente ou não configurada: o job segue sem este resultado
    INTERRUPTED = "interrupted"
    CANCELLED = "cancelled"


class JobStepView(BaseModel):
    step: str
    position: int
    label: str
    status: StepStatus
    message: str | None = None
    attempt: int
    network: bool
    output: dict[str, Any]
    started_at: str
    finished_at: str | None = None
    duration_ms: int | None = None


class JobView(BaseModel):
    id: str
    kind: str
    project_id: str | None = None
    idempotency_key: str
    input_revision: int | None = None
    params: dict[str, Any]
    status: JobStatus
    attempt: int
    progress: float
    step: str | None = None
    step_label: str | None = None
    message: str | None = None
    lease_until: str | None = None
    cancel_requested: bool
    needs_confirmation: bool
    outputs: dict[str, Any]
    error_code: str | None = None
    error_detail: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    updated_at: str
    steps: list[JobStepView] = []
