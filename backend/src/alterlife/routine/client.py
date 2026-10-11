"""Acesso às rotas existentes do estúdio, por HTTP (CLI) ou por um cliente em processo (testes, ensaio).

``StudioApi`` aceita qualquer objeto com ``request(method, url, json=..., headers=...)`` que devolva ``status_code``,
``content`` e ``json()`` — o ``TestClient`` do FastAPI serve como está; ``HttpClient`` faz o mesmo com a biblioteca
padrão (sem dependência nova). Resposta fora de 2xx vira ``ApiError`` com o código e a mensagem do estúdio."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from ..request_agent import AGENT_HEADER

CHUNK = 1024 * 1024


class _Response(Protocol):
    status_code: int
    content: bytes

    def json(self) -> Any: ...


class _Client(Protocol):
    def request(self, method: str, url: str, **kwargs: Any) -> _Response: ...


@dataclass
class HttpResponse:
    status_code: int
    content: bytes

    def json(self) -> Any:
        return json.loads(self.content.decode("utf-8")) if self.content else None


class HttpClient:
    """Cliente HTTP mínimo (urllib) para a instância local do estúdio."""

    def __init__(self, base_url: str, timeout: float = 120.0) -> None:
        if not base_url.startswith(("http://127.0.0.1", "http://localhost")):
            raise ValueError("A rotina só fala com o estúdio local (http://127.0.0.1:porta).")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _open(self, method: str, url: str, json_body: Any = None, headers: dict[str, str] | None = None,
              content: bytes | None = None):
        data = content if content is not None else (None if json_body is None else json.dumps(json_body).encode("utf-8"))
        req = urllib.request.Request(self.base_url + url, data=data, method=method)  # noqa: S310 - base validada
        if json_body is not None:
            req.add_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        return urllib.request.urlopen(req, timeout=self.timeout)  # noqa: S310 - só 127.0.0.1/localhost

    def request(self, method: str, url: str, json: Any = None, headers: dict[str, str] | None = None,  # noqa: A002
                content: bytes | None = None, **_: Any) -> HttpResponse:  # fmt: skip
        try:
            with self._open(method, url, json, headers, content) as resp:
                return HttpResponse(resp.status, resp.read())
        except urllib.error.HTTPError as exc:
            return HttpResponse(exc.code, exc.read())

    def stream_to(self, url: str, dest: Path, max_bytes: int) -> int:
        """Baixa em partes para ``dest`` parando ao passar de ``max_bytes`` (devolve o total; -1 = excedido)."""
        total = 0
        try:
            with self._open("GET", url) as resp, dest.open("wb") as out:
                while chunk := resp.read(CHUNK):
                    total += len(chunk)
                    if total > max_bytes:
                        return -1
                    out.write(chunk)
        except urllib.error.HTTPError as exc:
            raise ApiError(exc.code, "http", f"GET {url}: {exc.code}", url) from None
        return total


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, path: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message, self.path = status, code, message, path


class StudioApi:
    """As rotas que a rotina usa. ``agent`` vai em cada pedido no cabeçalho ``X-Alterlife-Agente`` (F2-24): o
    histórico registra qual agente agiu, e sem ele o pedido é de agente não identificado."""

    def __init__(self, client: _Client, agent: str | None = None) -> None:
        self.client = client
        self.headers = {AGENT_HEADER: agent} if agent else {}

    def _call(self, method: str, path: str, body: Any = None, ok: tuple[int, ...] = (200,)) -> Any:
        extra = {"headers": self.headers} if self.headers else {}
        resp = (
            self.client.request(method, path, json=body, **extra)
            if body is not None
            else self.client.request(method, path, **extra)
        )
        if resp.status_code not in ok:
            try:
                detail = resp.json().get("detail")
            except Exception:  # noqa: BLE001 - resposta sem JSON
                detail = None
            code = detail.get("code", "http") if isinstance(detail, dict) else "http"
            message = (
                detail.get("message", str(detail))
                if isinstance(detail, dict)
                else str(detail or resp.status_code)
            )
            raise ApiError(resp.status_code, code, message, path)
        return resp

    def get(self, path: str) -> Any:
        return self._call("GET", path).json()

    def post(self, path: str, body: Any, ok: tuple[int, ...] = (200,)) -> Any:
        return self._call("POST", path, body, ok).json()

    def new_episode(self, series: str, episode: int, source_project_id: str, script: dict) -> dict:
        return self.post("/api/episodes/new", {
            "series": series, "episode": episode, "source_project_id": source_project_id, "script": script,
        })

    # leitura
    def pipeline(self, project_id: str) -> dict:
        return self.get(f"/api/projects/{project_id}/pipeline")

    def exports(self, project_id: str) -> list[dict]:
        return self.get(f"/api/projects/{project_id}/flow/exports")

    def check_export(self, export_id: str, item_code: str, video_mode: str | None) -> dict:
        """Conferência do pacote pelo produto (F2-21; F2-25 também o de quadro, sem modo de vídeo): só leitura."""
        params = {"item_code": item_code, **({"video_mode": video_mode} if video_mode else {})}
        return self.get(f"/api/flow-exports/{export_id}/check?{urllib.parse.urlencode(params)}")

    def prompts_board(self, project_id: str) -> dict:
        return self.get(f"/api/projects/{project_id}/prompts")

    def prompt(self, prompt_id: str) -> dict:
        return self.get(f"/api/prompts/{prompt_id}")

    def reviewer(self) -> dict:
        """Quem decide nesta instância: nome e tipo (``human`` ou ``agent``)."""
        return self.get("/api/reviewer")

    def runs(self, project_id: str) -> list[dict]:
        """Filas de pacote do projeto, da mais nova para a mais antiga (as 20 últimas)."""
        return self.get(f"/api/projects/{project_id}/filas-pacote")

    def queue(self, run_id: str) -> dict:
        return self.get(f"/api/filas-pacote/{run_id}")

    def flow_turn(self) -> dict:
        """Vez global do Flow (F2-29): a fila ativa agora e as que aguardam, de todos os projetos."""
        return self.get("/api/flow-vez")

    def results(self, project_id: str) -> list[dict]:
        return self.get(f"/api/projects/{project_id}/flow/results")

    def result_identity(self, result_id: str) -> dict:
        """Folha de identidade do quadro (F2-24): aprovado agora, referências e a conferência registrada."""
        return self.get(f"/api/flow-results/{result_id}/identity")

    def download_result(self, result_id: str, dest: Path, max_bytes: int) -> int:
        """Bytes do resultado em ``dest`` (em partes, quando o cliente sabe); -1 = passou do limite."""
        url = f"/api/flow-results/{result_id}/content"
        stream = getattr(self.client, "stream_to", None)
        if stream is not None:
            return stream(url, dest, max_bytes)
        data = self._call("GET", url).content
        if len(data) > max_bytes:
            return -1
        dest.write_bytes(data)
        return len(data)

    # efeitos (todos já existentes; a rotina consulta antes de chamar)
    def run_pipeline(self, project_id: str, body: dict) -> dict:
        return self.post(f"/api/projects/{project_id}/pipeline/run", body)

    def apply_default_video_references(self, prompt_id: str, body: dict) -> dict:
        return self.post(f"/api/prompts/{prompt_id}/video-references/default", body)

    def delegations(self) -> dict:
        return self.get("/api/autonomia")

    def decide_delegated(self, body: dict) -> dict:
        return self.post("/api/autonomia/decidir", body)

    def create_export(self, project_id: str, body: dict) -> dict:
        return self.post(f"/api/projects/{project_id}/flow/exports", body, ok=(201,))

    def create_queue(self, project_id: str, body: dict) -> dict:
        return self.post(f"/api/projects/{project_id}/fila-pacote", body, ok=(201,))

    def queue_action(self, run_id: str, body: dict) -> dict:
        return self.post(f"/api/filas-pacote/{run_id}/acao", body)

    def item_action(self, run_id: str, item_id: str, body: dict) -> dict:
        return self.post(f"/api/filas-pacote/{run_id}/itens/{item_id}/acao", body)
