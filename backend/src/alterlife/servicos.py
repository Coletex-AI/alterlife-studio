"""Serviços do estúdio (Ajustes › Serviços): estúdio, instância do agente, atendente e extensão.

O estado é só leitura (porta, arquivo de PID do atendente, último sinal da extensão). "Religar" roda o
scripts/ligar-tudo.ps1 desta cópia, que liga só o que está parado; a rota só aceita pessoa em 127.0.0.1.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import Request
from pydantic import BaseModel

from .config import REPO_ROOT, Settings
from .domain.errors import DomainError
from .production import bridge
from .request_agent import current_agent
from .storage.database import Database, utc_now

SCRIPT = REPO_ROOT / "scripts" / "ligar-tudo.ps1"
LOCAL_CLIENTS = {"127.0.0.1", "::1"}
PROBE_TIMEOUT_S = 1.5


class ServicesForbidden(DomainError):
    code = "services_forbidden"
    http_status = 403


class ServiceState(BaseModel):
    key: Literal["estudio", "agente", "atendente", "extensao"]
    label: str
    state: Literal["no_ar", "parado", "ocupada"]
    detail: str
    last_signal: str | None = None
    restartable: bool  # o Religar (ligar-tudo.ps1) liga este serviço quando está parado


class ServicesView(BaseModel):
    services: list[ServiceState]
    can_restart: bool
    restart_note: str | None = None  # por que o Religar não está disponível aqui
    restart_running: bool = False
    restart_started_at: str | None = None


class RestartStarted(BaseModel):
    started_at: str
    already_running: bool
    log: str


# ------------------------------------------------------------------ verificações


def _same_dir(a: str, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def studio_on_port(port: int, data_dir: Path) -> Literal["no_ar", "parado", "ocupada", "outro_estudio"]:
    """no_ar: o estúdio desta pasta de dados responde; outro_estudio: um estúdio de outra pasta (outra cópia, um
    ensaio); ocupada: outro programa escuta; parado: ninguém escuta. Mesmo critério do ligar-tudo.ps1."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # sem o proxy do sistema
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=PROBE_TIMEOUT_S) as response:
            if json.load(response).get("app") == "AlterLife Studio":
                with opener.open(f"http://127.0.0.1:{port}/api/diagnostics", timeout=PROBE_TIMEOUT_S) as diag:
                    return (
                        "no_ar"
                        if _same_dir(json.load(diag).get("data_dir", ""), data_dir)
                        else "outro_estudio"
                    )
    except (OSError, ValueError):
        pass
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT_S):
            return "ocupada"
    except OSError:
        return "parado"


def _alive_windows(pid: int, not_after: float) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
            return False
        times = [wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
            return False
        created = ((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime) / 1e7 - 11_644_473_600
        return created <= not_after + 2
    finally:
        kernel.CloseHandle(handle)


def process_alive(pid: int, not_after: float) -> bool:
    """O processo existe e nasceu até `not_after` (o atendente grava o PID depois de nascer: um PID reaproveitado
    por outro programa nasceu depois do arquivo). Nunca usa os.kill no Windows: lá ele encerra o processo."""
    if os.name == "nt":
        return _alive_windows(pid, not_after)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def attendant_state(data_dir: Path) -> ServiceState:
    logs = data_dir / "logs"
    pid_file, log_file = logs / "atendente.pid", logs / "atendente.log"
    last = _iso(log_file.stat().st_mtime) if log_file.is_file() else None
    running, pid = False, None
    if pid_file.is_file():
        try:
            pid = int(pid_file.read_text(encoding="ascii").strip())
            running = process_alive(pid, pid_file.stat().st_mtime)
        except (OSError, ValueError):
            running = False
    detail = (
        f"Atende os pedidos ao agente (PID {pid}). Registro em logs/atendente.log."
        if running
        else "Parado: os pedidos ao agente esperam até ele voltar."
    )
    return ServiceState(
        key="atendente", label="Atendente de pedidos", state="no_ar" if running else "parado",
        detail=detail, last_signal=last, restartable=True,
    )  # fmt: skip


def extension_state(db: Database) -> ServiceState:
    status = bridge.status(db)
    seen = [link.last_seen_at for link in status.links if link.last_seen_at]
    last = max(seen) if seen else None
    if status.available:
        detail = "Vinculada e dando sinal" + (
            " com o Flow aberto." if status.flow_open else " (Flow fechado)."
        )
    elif status.requests:
        detail = "Pedido de vínculo esperando autorização no quadro do Flow."
    elif not status.links:
        detail = "Nenhuma extensão vinculada. Abra o navegador com a extensão e peça o vínculo."
    else:
        detail = (
            "Sem sinal. Abra o navegador com a extensão; se ela pedir vínculo, autorize no quadro do Flow."
        )
    return ServiceState(
        key="extensao", label="Extensão do navegador", state="no_ar" if status.available else "parado",
        detail=detail, last_signal=last, restartable=False,
    )  # fmt: skip


def instance_state(key: Literal["estudio", "agente"], port: int, settings: Settings) -> ServiceState:
    own = port == settings.port
    state = "no_ar" if own else studio_on_port(port, settings.data_dir)
    label = f"Estúdio ({port})" if key == "estudio" else f"Instância do agente ({port})"
    detail = {
        "no_ar": "Respondendo." + (" É esta janela." if own else ""),
        "parado": "Parado: ninguém responde nesta porta.",
        "ocupada": "Outro programa ocupa esta porta; o Religar não o fecha.",
        "outro_estudio": "Um estúdio de outra pasta de dados (outra cópia ou um ensaio) ocupa esta porta; o Religar não o fecha.",
    }[state]
    return ServiceState(
        key=key, label=label, state="ocupada" if state == "outro_estudio" else state, detail=detail,
        restartable=True,
    )  # fmt: skip


# ------------------------------------------------------------------ rotas


def _restart_refusal(settings: Settings, request: Request) -> tuple[str, str] | None:
    """(código, mensagem) quando o Religar não vale para este pedido."""
    host = request.client.host if request.client else ""
    if host not in LOCAL_CLIENTS:
        return "services_local_only", "Religar só funciona neste computador (127.0.0.1)."
    if settings.reviewer_kind != "human" or current_agent():
        return (
            "services_human_only",
            "Religar é da pessoa: abra pela instância do estúdio, não pela do agente.",
        )
    if os.name != "nt":
        return "services_windows_only", "Religar usa o ligar-tudo.ps1 e só existe no Windows."
    if not SCRIPT.is_file():
        return "services_script_missing", f"Não encontrei {SCRIPT}."
    return None


def launch(settings: Settings, log: Path) -> subprocess.Popen:
    args = [
        "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
        "-PortaEstudio", str(settings.studio_port), "-PortaAgente", str(settings.agent_port),
    ]  # fmt: skip
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    with log.open("ab") as out:
        return subprocess.Popen(  # noqa: S603 - script fixo desta cópia, sem texto vindo do navegador
            args,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            cwd=REPO_ROOT,
            creationflags=flags,
        )


def register_service_routes(app, settings: Settings, db: Database) -> None:
    lock = threading.Lock()
    last: dict = {"process": None, "started_at": None}

    def running() -> bool:
        process = last["process"]
        return process is not None and process.poll() is None

    @app.get("/api/servicos", tags=["ambiente"], response_model=ServicesView, operation_id="services")
    def services(request: Request) -> ServicesView:
        refusal = _restart_refusal(settings, request)
        return ServicesView(
            services=[
                instance_state("estudio", settings.studio_port, settings),
                instance_state("agente", settings.agent_port, settings),
                attendant_state(settings.data_dir),
                extension_state(db),
            ],
            can_restart=refusal is None, restart_note=refusal[1] if refusal else None,
            restart_running=running(), restart_started_at=last["started_at"],
        )  # fmt: skip

    @app.post(
        "/api/servicos/religar", tags=["ambiente"], response_model=RestartStarted, status_code=202,
        operation_id="restart_services",
        summary="Roda o ligar-tudo.ps1 desta cópia: liga só o que está parado (pessoa, só em 127.0.0.1)",
    )  # fmt: skip
    def restart(request: Request) -> RestartStarted:
        refusal = _restart_refusal(settings, request)
        if refusal:
            raise ServicesForbidden(refusal[1], code=refusal[0])
        log = settings.data_dir / "logs" / "religar.log"  # saída do ligar-tudo.ps1 pedido por esta tela
        with lock:
            already = running()
            if not already:
                last["process"] = launch(settings, log)
                last["started_at"] = utc_now()
        return RestartStarted(started_at=last["started_at"], already_running=already, log=str(log))
