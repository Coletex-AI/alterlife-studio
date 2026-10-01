"""Subprocessos das ferramentas locais: argumentos separados, sem shell, com tempo limite e cancelamento.

A saída vai para arquivos temporários (sem risco de travar num pipe cheio); só o final dela volta, para o
diagnóstico. Em tempo esgotado ou cancelamento, o processo **e os filhos** são encerrados (grupo de processos no
Linux/macOS; ``taskkill /T`` no Windows).

Contrato de texto: o final da saída é decodificado como **UTF-8** (bytes inválidos viram U+FFFD). Quem chama faz o
filho escrever em UTF-8: as ferramentas rodam com ``-X utf8`` e ``PYTHONUTF8``/``PYTHONIOENCODING`` (ver
``integrations.local_tools``). Um Python sem isso, no Windows, escreve na codificação local (ex.: cp1252) e os
acentos chegam trocados. A resposta das ferramentas não depende disso: ela vem por arquivo JSON em UTF-8.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

TAIL_CHARS = 4000


class ProcessStartError(RuntimeError):
    """O executável não pôde ser iniciado (não existe, sem permissão...)."""


class ProcessTimeout(RuntimeError):
    pass


class ProcessCancelled(RuntimeError):
    pass


@dataclass
class ProcessResult:
    returncode: int
    stdout_tail: str
    stderr_tail: str
    duration_s: float


def _tail(handle) -> str:
    handle.flush()
    handle.seek(0, os.SEEK_END)
    size = handle.tell()
    handle.seek(max(0, size - TAIL_CHARS * 4))
    return handle.read().decode("utf-8", errors="replace")[-TAIL_CHARS:]


def kill_tree(process: subprocess.Popen) -> None:
    """Encerra o processo e os filhos dele."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(  # noqa: S603 - argumentos fixos, PID do próprio estúdio
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],  # noqa: S607
            capture_output=True,
            timeout=15,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(3)
            return
        except subprocess.TimeoutExpired:
            pass
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(5)


def popen_options() -> dict:
    """Processo em grupo próprio, para poder encerrar a árvore inteira."""
    if os.name == "nt":
        return {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        }
    return {"start_new_session": True}


def run_process(
    args: list[str],
    *,
    timeout_s: float,
    cwd: Path | str | None = None,
    env: Mapping[str, str] | None = None,
    cancel: Callable[[], bool] | None = None,
    poll_s: float = 0.1,
) -> ProcessResult:
    """Roda ``args`` e espera. Levanta ProcessTimeout, ProcessCancelled ou ProcessStartError."""
    started = time.monotonic()
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            process = subprocess.Popen(  # noqa: S603 - lista de argumentos montada pelo estúdio, sem shell
                args,
                cwd=cwd,
                env=dict(env) if env is not None else None,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                **popen_options(),
            )
        except OSError as exc:
            raise ProcessStartError(f"Não foi possível iniciar {Path(args[0]).name}: {exc}") from exc
        deadline = started + timeout_s
        try:
            while True:
                try:
                    returncode = process.wait(poll_s)
                    break
                except subprocess.TimeoutExpired:
                    pass
                if cancel is not None and cancel():
                    kill_tree(process)
                    raise ProcessCancelled("Cancelado pelo usuário; o processo foi encerrado.")
                if time.monotonic() > deadline:
                    kill_tree(process)
                    raise ProcessTimeout(
                        f"Excedeu o tempo limite de {timeout_s:g} s; o processo foi encerrado."
                    )
        except BaseException:
            kill_tree(process)
            raise
        return ProcessResult(
            returncode=returncode,
            stdout_tail=_tail(out),
            stderr_tail=_tail(err),
            duration_s=time.monotonic() - started,
        )
