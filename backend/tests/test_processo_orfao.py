"""Fase 2, Tarefa 10 (achado do ensaio): no Windows, a ferramenta que o estúdio roda (ex.: o FFmpeg do MP4 final) não
pode ficar órfã escrevendo depois que o processo do estúdio morre. Cada processo filho entra num Job Object com
“encerrar ao fechar”: quando o estúdio acaba (mesmo por ``taskkill /F``), o Windows encerra o filho.

O teste sobe um “estúdio” mínimo (um Python que chama ``run_process`` com um filho que dorme), encerra só esse
processo com ``taskkill /F`` sem ``/T`` e confere que o filho também acabou."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Job Object só existe no Windows")

SRC = Path(__file__).resolve().parents[1] / "src"
# O python.exe de um venv no Windows é um lançador que abre o interpretador como FILHO; encerrar o lançador não
# encerra o “estúdio”. Usa o interpretador base (o teste só precisa da biblioteca padrão e de alterlife.jobs.process).
PYTHON = getattr(sys, "_base_executable", sys.executable)


def _alive(pid: int) -> bool:
    out = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
        capture_output=True,
        text=True,
        encoding="oem",
        errors="replace",
    ).stdout
    if out is None:
        raise RuntimeError("tasklist não devolveu stdout; não é possível conferir se o processo acabou.")
    return str(pid) in out


def test_filho_do_estudio_morre_quando_o_estudio_e_encerrado(tmp_path: Path) -> None:
    pid_file = tmp_path / "filho.pid"
    child = f"import os, time; open(r'{pid_file}', 'w').write(str(os.getpid())); time.sleep(60)"
    studio = (
        f"import sys; sys.path.insert(0, r'{SRC}'); from alterlife.jobs.process import run_process; "
        f"run_process([sys.executable, '-c', {child!r}], timeout_s=120)"
    )
    parent = subprocess.Popen([PYTHON, "-c", studio])
    try:
        for _ in range(100):
            if pid_file.exists() and pid_file.read_text():
                break
            time.sleep(0.1)
        child_pid = int(pid_file.read_text())
        assert _alive(child_pid)
        subprocess.run(["taskkill", "/F", "/PID", str(parent.pid)], capture_output=True, check=True)
        for _ in range(50):
            if not _alive(child_pid):
                break
            time.sleep(0.1)
        assert not _alive(child_pid), "o filho continuou vivo depois que o estúdio foi encerrado"
    finally:
        if parent.poll() is None:
            parent.kill()
        if pid_file.exists() and pid_file.read_text() and _alive(int(pid_file.read_text())):
            subprocess.run(["taskkill", "/F", "/PID", pid_file.read_text()], capture_output=True)
