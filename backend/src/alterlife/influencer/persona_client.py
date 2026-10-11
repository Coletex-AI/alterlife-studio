"""Transporte do pacote: CLI e MCP usam a mesma rota da Biblioteca, sem abrir banco."""

from urllib.parse import quote, urlencode, urlsplit

from ..domain.persona import PersonaImportResult
from ..request_agent import AGENT_HEADER
from ..routine.client import ApiError, HttpClient


def local_client(url: str) -> HttpClient:
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"} or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("Informe o endereço local do Estúdio: http://127.0.0.1:porta.")
    return HttpClient(url)


def _checked(response, path):
    if not 200 <= response.status_code < 300:
        try:
            detail = response.json().get("detail", {})
        except ValueError:
            detail = {}
        raise ApiError(response.status_code, detail.get("code", "http"),
                       detail.get("message", "Não foi possível abrir o pacote no Estúdio."), path)
    return response


def import_via_http(client, project_id: str, package: bytes, agent: str | None = None) -> PersonaImportResult:
    path = f"/api/projects/{quote(project_id, safe='')}/library/persona-imports"
    headers = {"Content-Type": "application/zip", **({AGENT_HEADER: agent} if agent else {})}
    response = _checked(client.request("POST", path, content=package, headers=headers), path)
    return PersonaImportResult.model_validate(response.json())


def export_via_http(client, entity_id: str, object_ids: list[str]) -> bytes:
    path = f"/api/library/entities/{quote(entity_id, safe='')}/persona"
    if object_ids:
        path += "?" + urlencode([("object_id", key) for key in object_ids])
    return _checked(client.request("GET", path), path).content
