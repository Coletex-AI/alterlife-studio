"""Passos da análise (3A–3C). Preenchido no incremento seguinte; por ora, nenhum passo."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..domain.jobs import JobView
from ..jobs.worker import Step

if TYPE_CHECKING:
    from .jobs import Handlers


def analysis_steps(handlers: Handlers, job: JobView, *, from_register: bool) -> list[Step]:
    return []
