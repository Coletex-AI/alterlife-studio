"""scripts/ligar-tudo.ps1: detecta porta ocupada (por outro programa ou por um estúdio de outra pasta de dados) e não
duplica o que já está no ar ou ligando.

Só portas temporárias e estúdios falsos (/api/health e /api/diagnostics); nenhum caso abre o start.ps1 ou um servidor.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from test_servicos import _free_port, fake_studio

pytestmark = pytest.mark.skipif(os.name != "nt", reason="PowerShell do Windows")

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ligar-tudo.ps1"


def _ps(command: str, env: dict[str, str] | None = None, timeout: int = 90) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        capture_output=True, timeout=timeout, env=env, check=False,
    )  # fmt: skip


def _function(call: str) -> str:
    result = _ps(f". '{SCRIPT}'; {call}")
    assert result.returncode == 0, result.stderr.decode("mbcs", "replace")
    return result.stdout.decode("mbcs", "replace").strip()


@pytest.fixture
def studio():
    """Estúdio falso de uma pasta de dados: responde /api/health e /api/diagnostics como o AlterLife Studio."""
    servers = []

    def start(data_dir: Path) -> int:
        servers.append(fake_studio(data_dir))
        return servers[-1].server_address[1]

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def other_program():
    """Outro programa escutando numa porta (não responde HTTP)."""
    sockets = []

    def start() -> int:
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        sockets.append(listener)
        return listener.getsockname()[1]

    yield start
    for listener in sockets:
        listener.close()


def test_estado_da_porta(studio, other_program, tmp_path):
    port = studio(tmp_path / "dados")
    assert _function(f"Get-EstadoPorta {port}") == "no_ar"
    assert _function(f"Get-EstadoPorta {port} '{tmp_path / 'dados'}\\'") == "no_ar"
    assert _function(f"Get-EstadoPorta {port} '{tmp_path / 'outra-copia'}'") == "outro_estudio"
    assert _function(f"Get-EstadoPorta {other_program()}") == "ocupada"
    assert _function(f"Get-EstadoPorta {_free_port()}") == "parado"


@pytest.fixture
def starting(tmp_path):
    """Um start.ps1 falso desta cópia (tmp_path) ligando a porta pedida, como o que o ligar-tudo abre: trabalha num
    processo filho (o real roda py, pip, npm e o python do servidor)."""
    (tmp_path / "scripts").mkdir()
    fake = tmp_path / "scripts" / "start.ps1"
    fake.write_text(
        "param([switch]$SemNavegador, [int]$Porta) & ping.exe -n 60 127.0.0.1 | Out-Null", encoding="utf-8"
    )
    processes = []

    def start(port: int) -> int:
        command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(fake)]
        processes.append(subprocess.Popen([*command, "-SemNavegador", "-Porta", str(port)]))
        time.sleep(1.5)  # o filho (ping) nasce depois do powershell
        return processes[-1].pid

    yield start
    for process in processes:  # o ping fica órfão por até 60 s: inofensivo
        process.kill()
        process.wait()


def test_start_desta_copia_ocioso_nao_conta_como_ligando(tmp_path):
    """A janela -NoExit de um start.ps1 que já terminou (servidor parado) não segura o ligar-tudo."""
    (tmp_path / "scripts").mkdir()
    idle = tmp_path / "scripts" / "start.ps1"
    idle.write_text("param([switch]$SemNavegador, [int]$Porta)", encoding="utf-8")
    command = ["powershell.exe", "-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(idle)]
    process = subprocess.Popen([*command, "-SemNavegador", "-Porta", "18798"], stdin=subprocess.PIPE)
    try:
        time.sleep(2)
        assert _function(f"(Get-PartidaEmAndamento '{tmp_path}' 18798) -join ','") == ""
    finally:
        process.kill()
        process.wait()


def test_start_desta_copia_ainda_ligando_a_mesma_porta_e_reconhecido(tmp_path, starting):
    pid = starting(18797)
    assert _function(f"(Get-PartidaEmAndamento '{tmp_path}' 18797) -join ','") == str(pid)
    assert _function(f"(Get-PartidaEmAndamento '{tmp_path}' 1879) -join ','") == ""  # outra porta
    assert _function(f"(Get-PartidaEmAndamento '{tmp_path / 'outra'}' 18797) -join ','") == ""  # outra cópia


def test_servidor_que_ja_escuta_mas_ainda_sobe_nao_e_tratado_como_outro_programa(tmp_path, starting):
    """Achado do ensaio: o uvicorn escuta antes de responder. Com o start.ps1 desta cópia ligando a porta, a espera
    continua até o estúdio responder; sem ninguém ligando, a mesma porta é de outro programa."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    servers = []

    def answer() -> None:
        listener.close()
        servers.append(fake_studio(tmp_path / "dados", port))

    try:
        assert _function(f"Wait-NoAr '{tmp_path}' {port} 30") == "ocupada"  # ninguém ligando: não espera
        starting(port)
        threading.Timer(4, answer).start()
        assert _function(f"Wait-NoAr '{tmp_path}' {port} 30 '{tmp_path / 'dados'}'") == "no_ar"
    finally:
        listener.close()
        for server in servers:
            server.shutdown()
            server.server_close()


@pytest.fixture
def data(tmp_path):
    root = tmp_path / "dados"
    (root / "logs").mkdir(parents=True)
    config = tmp_path / "vazio.toml"
    config.write_text("", encoding="utf-8")
    env = {**os.environ, "ALTERLIFE_DATA_DIR": str(root), "ALTERLIFE_CONFIG": str(config)}
    return root, env


@pytest.fixture
def attendant(tmp_path, data):
    """Atendente falso vivo: processo com atendente.py na linha de comando e o PID no arquivo, como o real."""
    root, _ = data
    script = tmp_path / "atendente.py"
    script.write_text("import time\ntime.sleep(120)\n", encoding="utf-8")
    process = subprocess.Popen([sys.executable, str(script)])
    (root / "logs" / "atendente.pid").write_text(str(process.pid), encoding="ascii")
    yield process.pid
    process.kill()
    process.wait()


def _run(env: dict[str, str], studio_port: int, agent_port: int) -> tuple[int, str]:
    result = _ps(
        f"& '{SCRIPT}' -PortaEstudio {studio_port} -PortaAgente {agent_port} -EsperaSegundos 5 "
        f"-Python '{sys.executable}'; exit $LASTEXITCODE",
        env=env,
    )
    return result.returncode, result.stdout.decode("utf-8", "replace") + result.stderr.decode(
        "mbcs", "replace"
    )


def test_tudo_no_ar_nada_e_religado_nem_duplicado(studio, data, attendant):
    root, env = data
    s, a = studio(root), studio(root)
    code, out = _run(env, s, a)
    assert code == 0, out
    assert f"Estúdio {s}: já estava no ar." in out
    assert f"Agente {a}: já estava no ar." in out
    assert f"Atendente: já estava ligado (PID {attendant})." in out
    assert "aberto" not in out and "ligado (PID" not in out.replace(f"ligado (PID {attendant})", "")
    summary = f"Estúdio {s}: no ar · Agente {a}: no ar · Atendente: no ar"
    assert out.strip().splitlines()[-1] == summary
    assert summary in (root / "logs" / "ligar-tudo.log").read_text(encoding="utf-8-sig")


def test_porta_do_estudio_ocupada_por_outro_programa_nao_liga_nada(other_program, studio, data):
    root, env = data
    s, a = other_program(), studio(root)
    code, out = _run(env, s, a)
    assert code == 1, out
    assert "start.ps1 aberto" not in out
    assert out.strip().splitlines()[-1] == (
        f"Estúdio {s}: ocupada por outro programa · Agente {a}: parado · Atendente: parado"
    )


@pytest.mark.parametrize(
    ("occupant", "text"),
    [
        ("programa", "ocupada por outro programa"),
        ("estudio", "ocupada por outro estúdio (outra pasta de dados)"),
    ],
)
def test_porta_do_agente_ocupada_nao_liga_agente_nem_atendente(
    other_program, studio, data, tmp_path, occupant, text
):
    """Caso de 11/10: o ensaio de outra frente na porta do agente não pode receber o atendente desta cópia."""
    root, env = data
    s = studio(root)
    a = other_program() if occupant == "programa" else studio(tmp_path / "outra-copia")
    code, out = _run(env, s, a)
    assert code == 1, out
    assert "Atendente: não liguei, a instância do agente não está no ar." in out
    assert not (root / "logs" / "atendente.pid").exists()
    assert out.strip().splitlines()[-1] == f"Estúdio {s}: no ar · Agente {a}: {text} · Atendente: parado"
