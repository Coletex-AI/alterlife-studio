"""Worker único: executa os jobs da fila, um de cada vez, passo a passo.

Cada tipo de job tem um *handler* que devolve a lista de passos. Antes de rodar um passo, o worker calcula o hash
da entrada dele (parâmetros do job + saídas dos passos anteriores, salvo indicação do passo); se o mesmo passo já
foi concluído com a mesma entrada numa tentativa anterior, a saída guardada é reaproveitada.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..domain.errors import DomainError
from ..domain.jobs import JobView, StepStatus
from ..storage.database import Database, dumps
from . import service
from .process import ProcessCancelled

log = logging.getLogger(__name__)


class StepUnavailable(Exception):  # noqa: N818 - é um resultado legítimo, não uma falha
    """O passo não pôde rodar porque a ferramenta está ausente/não configurada. O job segue sem ele."""

    def __init__(
        self, reason: str, *, code: str = "unavailable", details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.code = code
        self.details = details or {}


class JobCancelled(Exception):  # noqa: N818
    pass


@dataclass
class Step:
    name: str
    label: str
    run: Callable[[StepContext], dict[str, Any]]
    network: bool = False
    # Passo local que também não é repetido sozinho depois de uma interrupção (ex.: MP4 final): a tarefa fica
    # ``interrupted`` e pede Retomar. Se todos os passos da tarefa forem assim, vale também entre um passo e outro.
    manual_resume: bool = False
    weight: float = 1.0
    # O que define a entrada do passo (para reaproveitar). Padrão: parâmetros + saídas dos passos anteriores.
    input_key: Callable[[StepContext], Any] | None = None
    # Confere se a saída guardada ainda vale (ex.: o arquivo baixado ainda existe) antes de reaproveitar.
    reusable: Callable[[StepContext, dict[str, Any]], bool] | None = None


@dataclass
class StepContext:
    db: Database
    job: JobView
    outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Resultado final do job (ex.: project_id, analysis_id); os passos acrescentam.
    result: dict[str, Any] = field(default_factory=dict)
    _base: float = 0.0
    _span: float = 1.0
    _last_progress: float = 0.0
    _last_cancel_check: float = 0.0
    _cancelled: bool = False

    @property
    def params(self) -> dict[str, Any]:
        return self.job.params

    def progress(self, fraction: float, message: str | None = None, force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_progress < 0.25:
            return
        self._last_progress = now
        value = self._base + self._span * min(1.0, max(0.0, fraction))
        service.set_progress(self.db, self.job.id, value, message)

    def cancelled(self) -> bool:
        if self._cancelled:
            return True
        now = time.monotonic()
        if now - self._last_cancel_check >= 0.2:
            self._last_cancel_check = now
            self._cancelled = service.is_cancel_requested(self.db, self.job.id)
        return self._cancelled

    def check_cancel(self) -> None:
        if self.cancelled():
            raise JobCancelled()


def _hash(value: Any) -> str:
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()


class Worker:
    def __init__(
        self,
        db: Database,
        handlers: dict[str, Callable[[JobView], list[Step]]],
        *,
        lease_s: float = 60,
        poll_s: float = 1.0,
        on_finish: Callable[[JobView], None] | None = None,
        housekeeping: Callable[[], None] | None = None,
    ) -> None:
        self.db = db
        self.handlers = handlers
        self.lease_s = lease_s
        self.poll_s = poll_s
        self.on_finish = on_finish
        # Limpeza (ex.: parciais órfãos): na primeira volta, quando o reconcile muda algo e depois de cada tarefa.
        self.housekeeping = housekeeping
        self._housekept = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._attached: set[tuple[str, str]] = set()

    # ------------------------------------------------------------ ciclo

    def _network_of(self, job: JobView, step: str) -> bool:
        handler = self.handlers.get(job.kind)
        if handler is None:
            return False
        try:
            return any(s.name == step and (s.network or s.manual_resume) for s in handler(job))
        except Exception:  # noqa: BLE001 - na dúvida, trata como rede (não repete sozinho)
            return True

    def _manual_of(self, job: JobView) -> bool:
        handler = self.handlers.get(job.kind)
        if handler is None:
            return False
        try:
            steps = handler(job)
        except Exception:  # noqa: BLE001 - na dúvida, não repete sozinho
            return True
        return bool(steps) and all(s.manual_resume for s in steps)

    def reconcile(self, now: datetime | None = None) -> list[str]:
        changed = service.reconcile(self.db, now=now, network_of=self._network_of, manual_of=self._manual_of)
        if changed or not self._housekept:
            self._housekeep()
        return changed

    def _housekeep(self) -> None:
        self._housekept = True
        if self.housekeeping is None:
            return
        try:
            self.housekeeping()
        except Exception:  # noqa: BLE001 - a limpeza nunca derruba o worker
            log.exception("limpeza do worker falhou")

    def run_once(self) -> str | None:
        """Reconcilia, pega o próximo job da fila e o executa até o fim. Devolve o ID ou None (fila vazia)."""
        self.reconcile()
        job = service.claim_next(self.db, self.lease_s)
        if job is None:
            return None
        stop_heartbeat = threading.Event()
        heartbeat = threading.Thread(target=self._heartbeat, args=(job.id, stop_heartbeat), daemon=True)
        heartbeat.start()
        try:
            self._execute(job)
        finally:
            stop_heartbeat.set()
            heartbeat.join(5)
        self._housekeep()
        if self.on_finish is not None:
            try:
                self.on_finish(service.get_job(self.db, job.id))
            except Exception:  # noqa: BLE001 - aviso posterior não pode derrubar o worker
                log.exception("on_finish falhou para o job %s", job.id)
        return job.id

    def _heartbeat(self, job_id: str, stop: threading.Event) -> None:
        interval = max(0.05, self.lease_s / 3)
        while not stop.wait(interval):
            try:
                service.renew_lease(self.db, job_id, self.lease_s)
            except Exception:  # noqa: BLE001
                log.exception("não foi possível renovar o lease do job %s", job_id)

    def _attach_project(self, job: JobView, ctx: StepContext) -> None:
        """Grava o vínculo tarefa → projeto assim que um passo o produz (ou é reaproveitado). A visão da tarefa pode
        já mostrar o projeto pelo resultado guardado; a coluna é conferida no banco (UPDATE só se estiver vazia)."""
        project_id = ctx.result.get("project_id")
        if isinstance(project_id, str) and (job.id, project_id) not in self._attached:
            service.attach_project(self.db, job.id, project_id)
            self._attached.add((job.id, project_id))

    def _execute(self, job: JobView) -> None:
        handler = self.handlers.get(job.kind)
        if handler is None:
            service.fail_job(self.db, job.id, "unknown_job_kind", f"Tipo de tarefa desconhecido: {job.kind}.")
            return
        try:
            steps = handler(job)
        except Exception as exc:  # noqa: BLE001
            log.exception("handler do job %s falhou ao montar os passos", job.id)
            service.fail_job(
                self.db, job.id, "job_setup_failed", f"Não foi possível preparar a tarefa: {exc}"
            )
            return
        total = sum(step.weight for step in steps) or 1.0
        ctx = StepContext(db=self.db, job=job)
        done = 0.0
        for position, step in enumerate(steps):
            if service.is_cancel_requested(self.db, job.id):
                service.mark_cancelled(self.db, job.id)
                return
            key = (
                step.input_key(ctx)
                if step.input_key is not None
                else {"params": job.params, "previous": {name: ctx.outputs[name] for name in ctx.outputs}}
            )
            input_hash = _hash({"step": step.name, "input": key})
            previous = service.get_step(self.db, job.id, step.name)
            if (
                previous is not None
                and previous.status in (StepStatus.DONE, StepStatus.UNAVAILABLE)
                and service.step_input_hash(self.db, job.id, step.name) == input_hash
                and (step.reusable is None or step.reusable(ctx, previous.output))
            ):
                ctx.outputs[step.name] = previous.output
                ctx.result.update(previous.output.get("_result", {}))
                self._attach_project(job, ctx)
                done += step.weight
                service.set_progress(self.db, job.id, done / total)
                continue
            ctx._base, ctx._span = done / total, step.weight / total
            service.start_step(
                self.db,
                job.id,
                step.name,
                label=step.label,
                input_hash=input_hash,
                attempt=job.attempt,
                position=position,
                network=step.network,
            )
            service.set_progress(self.db, job.id, done / total)
            started = time.monotonic()
            before = dict(ctx.result)
            try:
                output = step.run(ctx) or {}
            except StepUnavailable as exc:
                output = {"available": False, "code": exc.code, "reason": exc.reason, **exc.details}
                service.finish_step(
                    self.db,
                    job.id,
                    step.name,
                    status=StepStatus.UNAVAILABLE,
                    output=output,
                    message=exc.reason,
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                ctx.outputs[step.name] = output
            except (JobCancelled, ProcessCancelled):
                service.finish_step(
                    self.db,
                    job.id,
                    step.name,
                    status=StepStatus.CANCELLED,
                    message="Cancelado pelo usuário.",
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                service.mark_cancelled(self.db, job.id)
                return
            except Exception as exc:  # noqa: BLE001 - qualquer falha vira erro registrado, nunca sucesso
                code = exc.code if isinstance(exc, DomainError) else "step_failed"
                detail = exc.message if isinstance(exc, DomainError) else str(exc) or exc.__class__.__name__
                if not isinstance(exc, DomainError):
                    log.exception("passo %s do job %s falhou", step.name, job.id)
                service.finish_step(
                    self.db,
                    job.id,
                    step.name,
                    status=StepStatus.FAILED,
                    message=detail,
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                service.fail_job(self.db, job.id, code, f"{step.label}: {detail}", outputs=ctx.result or None)
                return
            else:
                added = {k: v for k, v in ctx.result.items() if before.get(k) != v}
                stored = {**output, "_result": added} if added else output
                service.finish_step(
                    self.db,
                    job.id,
                    step.name,
                    status=StepStatus.DONE,
                    output=stored,
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                ctx.outputs[step.name] = stored
                self._attach_project(job, ctx)
            done += step.weight
            service.set_progress(self.db, job.id, done / total)
        service.complete_job(self.db, job.id, ctx.result, message="Concluída.")

    # ------------------------------------------------------------ linha de execução

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="alterlife-worker", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                processed = self.run_once()
            except Exception:  # noqa: BLE001 - o worker não pode morrer por um erro inesperado
                log.exception("erro no ciclo do worker")
                processed = None
            if processed is None:
                self._stop.wait(self.poll_s)

    def stop(self, timeout: float = 10) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()
