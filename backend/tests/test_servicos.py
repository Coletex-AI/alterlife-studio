"""Ajustes › Serviços: estado de cada serviço e o Religar (só pessoa, só 127.0.0.1). Nada é ligado de verdade."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from alterlife import servicos
from alterlife.api.app import create_app
from alterlife.domain.flow_queue import Heartbeat
from alterlife.production import bridge

BASE = "http://127.0.0.1:8742"
LOCAL = ("127.0.0.1", 50123)
EXT = "chrome-extension://" + "b" * 32


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Health(BaseHTTPRequestHandler):
    """Estúdio falso: /api/health e o data_dir de /api/diagnostics (o do servidor: `server.data_dir`)."""

    def do_GET(self) -> None:  # noqa: N802
        data = {"app": "AlterLife Studio", "version": "teste", "data_dir": str(self.server.data_dir)}  # type: ignore[attr-defined]
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        pass


def fake_studio(data_dir, port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), _Health)
    server.data_dir = data_dir  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def agent_port(request, settings, tmp_path):
    """A porta do agente: 'no_ar' (estúdio falso dos mesmos dados), 'outro_estudio' (estúdio de outra pasta),
    'ocupada' (escuta, mas não é o estúdio) ou 'parado'."""
    kind = request.param
    if kind in ("no_ar", "outro_estudio"):
        server = fake_studio(settings.data_dir if kind == "no_ar" else tmp_path / "outra-copia")
        yield kind, server.server_address[1]
        server.shutdown()
        server.server_close()
    elif kind == "ocupada":
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            yield kind, listener.getsockname()[1]
    else:
        yield kind, _free_port()


def _view(settings, **headers):
    client = TestClient(create_app(settings), base_url=BASE, client=LOCAL)
    return {s["key"]: s for s in client.get("/api/servicos", headers=headers).json()["services"]}


@pytest.mark.parametrize("agent_port", ["no_ar", "outro_estudio", "ocupada", "parado"], indirect=True)
def test_porta_do_agente_diferencia_estudio_outra_copia_outro_programa_e_livre(settings, agent_port):
    kind, port = agent_port
    services = _view(replace(settings, port=8742, studio_port=8742, agent_port=port))
    assert services["estudio"]["state"] == "no_ar"  # esta própria instância, sem pedir a si mesma
    assert services["agente"]["state"] == ("ocupada" if kind == "outro_estudio" else kind)
    assert ("outra pasta de dados" in services["agente"]["detail"]) == (kind == "outro_estudio")
    assert services["agente"]["label"] == f"Instância do agente ({port})"


def test_vista_da_instancia_do_agente_pergunta_pela_porta_do_estudio(settings):
    port = _free_port()
    services = _view(replace(settings, port=8799, studio_port=port, agent_port=8799, reviewer_kind="agent"))
    assert services["estudio"]["state"] == "parado"
    assert services["agente"]["state"] == "no_ar"


def _pid_file(settings, pid: int, mtime: float | None = None) -> None:
    logs = settings.data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "atendente.pid").write_text(str(pid), encoding="ascii")
    if mtime is not None:
        os.utime(logs / "atendente.pid", (mtime, mtime))


def test_atendente_vivo_morto_e_pid_reaproveitado(settings):
    assert _view(settings)["atendente"]["state"] == "parado"  # nunca ligado: sem arquivo

    _pid_file(settings, os.getpid())
    assert _view(settings)["atendente"]["state"] == "no_ar"

    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    _pid_file(settings, dead.pid)
    assert _view(settings)["atendente"]["state"] == "parado"

    # PID de um processo que nasceu depois do arquivo: é outro programa com o número reaproveitado.
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        _pid_file(settings, other.pid, mtime=time.time() - 3600)
        assert _view(settings)["atendente"]["state"] == "parado"
    finally:
        other.kill()
        other.wait()


def test_extensao_mostra_ultimo_sinal(settings, db):
    services = _view(settings)
    assert services["extensao"]["state"] == "parado"
    assert services["extensao"]["last_signal"] is None
    assert not services["extensao"]["restartable"]

    result = bridge.pair(db, code=bridge.create_pairing_code(db).code, origin=EXT, label="teste")
    bridge.heartbeat(db, result.link_id, Heartbeat(flow_open=False, extension_version="9.9"))
    services = _view(settings)
    assert services["extensao"]["state"] == "no_ar"
    assert services["extensao"]["last_signal"] is not None


class _Running:
    def poll(self) -> None:
        return None


@pytest.fixture
def launches(monkeypatch):
    calls: list = []
    monkeypatch.setattr(servicos, "launch", lambda settings, log: calls.append((settings, log)) or _Running())
    return calls


@pytest.mark.parametrize(
    ("kind", "client", "headers", "code"),
    [
        ("human", ("192.168.0.20", 50000), {}, "services_local_only"),
        ("agent", LOCAL, {}, "services_human_only"),
        ("human", LOCAL, {"X-Alterlife-Agente": "Claude"}, "services_human_only"),
    ],
)
def test_religar_recusa_fora_de_127_ou_sem_pessoa(settings, launches, kind, client, headers, code):
    http = TestClient(create_app(replace(settings, reviewer_kind=kind)), base_url=BASE, client=client)
    response = http.post("/api/servicos/religar", headers=headers)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == code
    assert http.get("/api/servicos", headers=headers).json()["can_restart"] is False
    assert launches == []


@pytest.mark.skipif(os.name != "nt", reason="o Religar usa o ligar-tudo.ps1 (Windows)")
def test_religar_roda_o_ligar_tudo_uma_vez_enquanto_ele_trabalha(settings, launches):
    local = replace(settings, studio_port=8742, agent_port=8799)
    http = TestClient(create_app(local), base_url=BASE, client=LOCAL)
    assert http.get("/api/servicos").json()["can_restart"] is True

    first = http.post("/api/servicos/religar")
    assert first.status_code == 202
    assert first.json()["already_running"] is False
    second = http.post("/api/servicos/religar")
    assert second.json()["already_running"] is True
    assert len(launches) == 1
    assert http.get("/api/servicos").json()["restart_running"] is True
