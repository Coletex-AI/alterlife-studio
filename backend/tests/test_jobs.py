"""Jobs duráveis: fila, idempotência, passos reaproveitados, cancelamento, interrupção e retomada."""

from __future__ import annotations

import os
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from alterlife.domain.errors import InvalidOperation, NotFound
from alterlife.jobs import service as jobs
from alterlife.jobs.process import ProcessCancelled, ProcessTimeout, run_process
from alterlife.jobs.worker import Step, StepContext, StepUnavailable, Worker
from alterlife.storage.database import Database


def later(seconds: float) -> datetime:
    return datetime.now(UTC) + timedelta(seconds=seconds)


class Recorder:
    """Handler de teste: passos que contam execuções e podem falhar sob comando."""

    def __init__(self, *, network_second: bool = False) -> None:
        self.calls: list[str] = []
        self.fail_on: str | None = None
        self.unavailable_on: str | None = None
        self.block: threading.Event | None = None
        self.network_second = network_second

    def _run(self, name: str):
        def run(ctx: StepContext) -> dict:
            self.calls.append(name)
            if self.block is not None and name == "b":
                ctx.progress(0.5, "esperando")
                while not self.block.wait(0.05):
                    ctx.check_cancel()
            if self.fail_on == name:
                raise RuntimeError(f"falha proposital em {name}")
            if self.unavailable_on == name:
                raise StepUnavailable("Ferramenta X não configurada.", code="not_configured")
            previous = ctx.outputs.get("a", {}).get("value", 0)
            return {"value": previous + 1, "step": name}

        return run

    def __call__(self, job) -> list[Step]:
        return [
            Step("a", "Passo A", self._run("a")),
            Step("b", "Passo B", self._run("b"), network=self.network_second),
            Step("c", "Passo C", self._run("c"), weight=2),
        ]


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


def make_worker(db: Database, recorder: Recorder, **kwargs) -> Worker:
    return Worker(db, {"teste": recorder}, lease_s=kwargs.pop("lease_s", 30), poll_s=0.02, **kwargs)


def enqueue(db: Database, key: str = "k1", **params):
    return jobs.enqueue_job(
        db, kind="teste", project_id=None, input_revision=None, idempotency_key=key, params=params
    )


def test_job_novo_fica_na_fila_e_a_mesma_chave_nao_duplica(db: Database) -> None:
    first, created = enqueue(db)
    again, created_again = enqueue(db)
    assert created and not created_again
    assert again.id == first.id
    assert first.status == "queued" and first.attempt == 1 and first.progress == 0
    assert [j.id for j in jobs.list_jobs(db)] == [first.id]


def test_worker_executa_os_passos_em_ordem_e_guarda_as_saidas(db: Database, recorder: Recorder) -> None:
    job, _ = enqueue(db)
    worker = make_worker(db, recorder)
    assert worker.run_once() == job.id
    done = jobs.get_job(db, job.id)
    assert recorder.calls == ["a", "b", "c"]
    assert done.status == "succeeded" and done.progress == 1
    assert [(s.step, s.status) for s in done.steps] == [("a", "done"), ("b", "done"), ("c", "done")]
    assert done.steps[2].output == {"value": 2, "step": "c"}
    assert done.started_at and done.finished_at
    assert worker.run_once() is None  # fila vazia


def test_mesma_chave_depois_de_concluido_reaproveita_o_resultado(db: Database, recorder: Recorder) -> None:
    job, _ = enqueue(db)
    make_worker(db, recorder).run_once()
    again, created = enqueue(db)
    assert not created and again.id == job.id and again.status == "succeeded"
    assert make_worker(db, recorder).run_once() is None
    assert recorder.calls == ["a", "b", "c"]  # nada rodou de novo


def test_falha_registra_o_erro_e_nova_tentativa_reaproveita_passos_prontos(
    db: Database, recorder: Recorder
) -> None:
    job, _ = enqueue(db)
    recorder.fail_on = "b"
    make_worker(db, recorder).run_once()
    failed = jobs.get_job(db, job.id)
    assert failed.status == "failed"
    assert failed.error_code == "step_failed"
    assert "falha proposital em b" in (failed.error_detail or "")
    assert [(s.step, s.status) for s in failed.steps] == [("a", "done"), ("b", "failed")]

    recorder.fail_on = None
    retried, created = enqueue(db)  # mesma chave: nova tentativa no mesmo job
    assert not created and retried.id == job.id and retried.status == "queued" and retried.attempt == 2
    make_worker(db, recorder).run_once()
    done = jobs.get_job(db, job.id)
    assert done.status == "succeeded" and done.attempt == 2
    assert recorder.calls == ["a", "b", "b", "c"]  # o passo A não rodou de novo


def test_passo_indisponivel_nao_derruba_o_job(db: Database, recorder: Recorder) -> None:
    job, _ = enqueue(db)
    recorder.unavailable_on = "b"
    make_worker(db, recorder).run_once()
    done = jobs.get_job(db, job.id)
    assert done.status == "succeeded"
    step_b = next(s for s in done.steps if s.step == "b")
    assert step_b.status == "unavailable"
    assert step_b.message == "Ferramenta X não configurada."
    assert step_b.output == {
        "available": False,
        "code": "not_configured",
        "reason": "Ferramenta X não configurada.",
    }


def test_cancelar_na_fila_e_durante_a_execucao(db: Database, recorder: Recorder) -> None:
    queued, _ = enqueue(db, key="fila")
    cancelled = jobs.cancel_job(db, queued.id)
    assert cancelled.status == "cancelled"

    running, _ = enqueue(db, key="rodando")
    recorder.block = threading.Event()
    worker = make_worker(db, recorder)
    thread = threading.Thread(target=worker.run_once)
    thread.start()
    deadline = time.monotonic() + 5
    while jobs.get_job(db, running.id).step != "b" and time.monotonic() < deadline:
        time.sleep(0.02)
    assert jobs.get_job(db, running.id).status == "running"
    jobs.cancel_job(db, running.id)
    thread.join(5)
    assert not thread.is_alive()
    final = jobs.get_job(db, running.id)
    assert final.status == "cancelled"
    assert recorder.calls == ["a", "b"]
    with pytest.raises(InvalidOperation):
        jobs.cancel_job(db, running.id)  # já terminou


def test_lease_e_renovado_enquanto_o_passo_roda(db: Database, recorder: Recorder) -> None:
    job, _ = enqueue(db)
    recorder.block = threading.Event()
    worker = make_worker(db, recorder, lease_s=0.6)
    thread = threading.Thread(target=worker.run_once)
    thread.start()
    time.sleep(0.15)
    first = jobs.get_job(db, job.id).lease_until
    time.sleep(0.5)
    second = jobs.get_job(db, job.id).lease_until
    recorder.block.set()
    thread.join(5)
    assert first and second and second > first


def _abandon_during_step(db: Database, job_id: str, step: str) -> None:
    """Simula o estúdio fechado no meio de um passo: job running, passo running, ninguém renova o lease."""
    claimed = jobs.claim_next(db, lease_s=5)
    assert claimed is not None and claimed.id == job_id
    jobs.start_step(db, job_id, step, label=step, input_hash="h", attempt=claimed.attempt)


def test_interrompido_em_passo_local_volta_sozinho_para_a_fila(db: Database, recorder: Recorder) -> None:
    job, _ = enqueue(db)
    _abandon_during_step(db, job.id, "a")
    assert jobs.reconcile(db) == []  # lease ainda vale
    changed = jobs.reconcile(db, now=later(10))
    assert changed == [job.id]
    requeued = jobs.get_job(db, job.id)
    assert requeued.status == "queued" and requeued.attempt == 2
    assert "interrompida" in (requeued.message or "").lower()
    make_worker(db, recorder).run_once()
    assert jobs.get_job(db, job.id).status == "succeeded"


def test_interrompido_em_passo_de_rede_espera_o_usuario(db: Database) -> None:
    recorder = Recorder(network_second=True)
    job, _ = enqueue(db)
    worker = make_worker(db, recorder)
    _abandon_during_step(db, job.id, "b")
    worker.reconcile(now=later(10))
    waiting = jobs.get_job(db, job.id)
    assert waiting.status == "interrupted" and waiting.needs_confirmation
    assert worker.run_once() is None  # não repete a rede sozinho
    resumed = jobs.retry_job(db, job.id)
    assert resumed.status == "queued" and not resumed.needs_confirmation
    worker.run_once()
    assert jobs.get_job(db, job.id).status == "succeeded"


def test_job_sobrevive_ao_reinicio_do_estudio(settings, recorder: Recorder) -> None:
    first = Database(settings.db_path)
    first.migrate(settings.backups_dir)
    job, _ = enqueue(first)
    # "reinício": outro objeto de banco e outro worker sobre o mesmo arquivo
    second = Database(settings.db_path)
    second.migrate(settings.backups_dir)
    assert jobs.get_job(second, job.id).status == "queued"
    make_worker(second, recorder).run_once()
    assert jobs.get_job(second, job.id).status == "succeeded"


def test_worker_em_segundo_plano_processa_e_para(db: Database, recorder: Recorder) -> None:
    worker = make_worker(db, recorder)
    worker.start()
    try:
        job, _ = enqueue(db)
        deadline = time.monotonic() + 5
        while jobs.get_job(db, job.id).status != "succeeded" and time.monotonic() < deadline:
            time.sleep(0.02)
        assert jobs.get_job(db, job.id).status == "succeeded"
    finally:
        worker.stop()
    assert not worker.alive


def test_job_desconhecido_e_tipo_sem_handler(db: Database) -> None:
    with pytest.raises(NotFound):
        jobs.get_job(db, "00000000-0000-0000-0000-000000000000")
    job, _ = jobs.enqueue_job(
        db, kind="outro", project_id=None, input_revision=None, idempotency_key="x", params={}
    )
    Worker(db, {}, poll_s=0.02).run_once()
    failed = jobs.get_job(db, job.id)
    assert failed.status == "failed" and failed.error_code == "unknown_job_kind"


# ------------------------------------------------------------------ subprocessos


def _env_without_encoding() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}


def test_subprocesso_com_argumentos_separados_e_saida(tmp_path) -> None:
    # Contrato do executor: a saída é lida como UTF-8; o filho Python escreve em UTF-8 com -X utf8 (como o
    # script de apoio das ferramentas). Sem isso, no Windows, sairia na codificação local (revisão de 7509e66).
    result = run_process(
        [sys.executable, "-X", "utf8", "-c", "import sys; print('olá', sys.argv[1:])", "a b", "c"],
        timeout_s=20,
        env=_env_without_encoding(),
    )
    assert result.returncode == 0
    assert "olá ['a b', 'c']" in result.stdout_tail


def test_saida_fora_de_utf8_vira_caractere_de_substituicao() -> None:
    # Reprodução do Windows sem -X utf8, em qualquer sistema: o filho escreve "á" em latin-1 (byte 0xE1).
    env = {**_env_without_encoding(), "PYTHONIOENCODING": "latin-1"}
    result = run_process([sys.executable, "-c", "print(chr(0xE1))"], timeout_s=20, env=env)
    assert result.stdout_tail.strip() == "\ufffd"


def test_ferramentas_rodam_com_utf8_explicito() -> None:
    from alterlife.integrations import local_tools  # noqa: PLC0415

    env = local_tools._child_env()
    assert env["PYTHONUTF8"] == "1" and env["PYTHONIOENCODING"] == "utf-8"
    assert "PYTHONPATH" not in env and env["PYTHONDONTWRITEBYTECODE"] == "1"
    command = local_tools.runner_command(Path("python"), Path("pedido.json"), Path("resposta.json"))
    assert command[1:4] == ["-B", "-X", "utf8"]


def test_subprocesso_excede_o_tempo_e_e_encerrado() -> None:
    started = time.monotonic()
    with pytest.raises(ProcessTimeout):
        run_process([sys.executable, "-c", "import time; time.sleep(30)"], timeout_s=0.5)
    assert time.monotonic() - started < 10


def test_subprocesso_cancelado_e_encerrado() -> None:
    flag = threading.Event()
    threading.Timer(0.3, flag.set).start()
    started = time.monotonic()
    with pytest.raises(ProcessCancelled):
        run_process([sys.executable, "-c", "import time; time.sleep(30)"], timeout_s=30, cancel=flag.is_set)
    assert time.monotonic() - started < 10
