"""Inspeção da tela do Flow (só leitura) recebida da extensão vinculada.

A extensão lê a página do Flow aberta no navegador da pessoa (elementos, captura da aba, método e caminho das chamadas
de rede) e manda o relatório para cá. O estúdio limpa de novo o que chegou — tira query string e fragmento de
endereços, descarta chaves com cara de credencial, corta textos longos — e grava em arquivos na pasta de inspeções
(``Settings.inspection_dir``: ``ALTERLIFE_INSPECTION_DIR``; a pasta ``pesquisa/inspecao-flow/`` ao lado do repositório,
se ela já existir; senão ``inspecao-flow/`` dentro da pasta de dados). Nada aqui fala com o Google, envia ou gera.
"""

from __future__ import annotations

import json
import re
import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ..domain.errors import InvalidOperation, NotFound

MAX_CAPTURE_BYTES = 12 * 1024 * 1024
MAX_DEPTH = 8
MAX_LIST = 600
MAX_STRING = 400
# Texto visível da conversa e textos das mídias: inteiros (até aqui), para comparar com o texto do pacote.
MAX_LONG_STRING = 6000
LONG_KEYS = frozenset({"texto_longo", "alt", "title", "aria_label"})
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")
_SECRET_KEY = re.compile(
    r"token|cookie|authori[sz]ation|secret|senha|password|session|csrf|bearer|credential", re.I
)
_URL = re.compile(r"^(https?|wss?|blob|data):", re.I)


class InspectionSaved(BaseModel):
    id: str
    folder: str = Field(description="Pasta onde o relatório ficou salvo.")
    report_file: str
    removed: int = Field(description="Quantos campos o estúdio descartou ou encurtou na limpeza.")


class InspectionEntry(BaseModel):
    id: str
    received_at: str
    page: str | None = Field(default=None, description="Endereço da página inspecionada, sem query string.")
    extension: str | None = None
    counts: dict[str, int] = Field(default_factory=dict)
    capture: bool
    folder: str


class _Cleaner:
    def __init__(self) -> None:
        self.removed = 0

    def url(self, text: str) -> str:
        if text.lower().startswith("data:"):
            self.removed += 1
            return "data:(omitido)"
        cut = re.split(r"[?#]", text, maxsplit=1)
        if len(cut) > 1:
            self.removed += 1
        return cut[0]

    def value(self, item: Any, depth: int = 0, key: str | None = None) -> Any:
        if depth > MAX_DEPTH:
            self.removed += 1
            return None
        if isinstance(item, dict):
            out: dict[str, Any] = {}
            for key, val in item.items():
                key = str(key)[:80]
                if _SECRET_KEY.search(key):
                    self.removed += 1
                    continue
                out[key] = self.value(val, depth + 1, key)
            return out
        if isinstance(item, list):
            if len(item) > MAX_LIST:
                self.removed += len(item) - MAX_LIST
            return [self.value(v, depth + 1, key) for v in item[:MAX_LIST]]
        if isinstance(item, str):
            text = self.url(item) if _URL.match(item) else item
            limit = MAX_LONG_STRING if key in LONG_KEYS else MAX_STRING
            if len(text) > limit:
                self.removed += 1
                text = text[:limit] + "…"
            return text
        if isinstance(item, bool | int | float) or item is None:
            return item
        self.removed += 1
        return str(item)[:MAX_STRING]


def clean_report(report: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """(relatório limpo, quantos campos foram descartados ou encurtados). Função pura."""
    cleaner = _Cleaner()
    cleaned = cleaner.value(report)
    return cleaned, cleaner.removed


def _folder(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def save_report(directory: Path, link_id: str, report: dict[str, Any]) -> InspectionSaved:
    if not isinstance(report, dict) or not report:
        raise InvalidOperation("Relatório de inspeção vazio.", code="inspection_empty")
    cleaned, removed = clean_report(report)
    now = datetime.now(UTC)
    inspection_id = now.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    payload = {
        "formato": "alterlife.flow_inspection/1",
        "id": inspection_id,
        "recebido_em": now.isoformat(),
        "vinculo": link_id,
        "aviso": "Inspeção só de leitura: nada foi clicado, digitado, anexado ou enviado no Flow.",
        "limpeza_no_estudio": removed,
        "relatorio": cleaned,
    }
    folder = _folder(directory)
    target = folder / f"inspecao-{inspection_id}.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return InspectionSaved(id=inspection_id, folder=str(folder), report_file=target.name, removed=removed)


def save_capture(directory: Path, inspection_id: str, data: bytes) -> str:
    if not _ID_RE.match(inspection_id):
        raise NotFound("Inspeção inexistente.")
    report = directory / f"inspecao-{inspection_id}.json"
    if not report.is_file():
        raise NotFound("Inspeção inexistente.")
    if len(data) > MAX_CAPTURE_BYTES:
        raise InvalidOperation("Captura grande demais.", code="inspection_capture_size")
    if not data.startswith(PNG_MAGIC):
        raise InvalidOperation("A captura precisa ser PNG.", code="inspection_capture_type")
    target = directory / f"inspecao-{inspection_id}.png"
    target.write_bytes(data)
    return target.name


def list_inspections(directory: Path, limit: int = 20) -> list[InspectionEntry]:
    if not directory.is_dir():
        return []
    out: list[InspectionEntry] = []
    for path in sorted(directory.glob("inspecao-*.json"), reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        report = data.get("relatorio") or {}
        elements = report.get("elementos") or {}
        counts = {k: len(v) for k, v in elements.items() if isinstance(v, list)}
        network = report.get("rede") or {}
        for key in ("observadas", "carregadas"):
            if isinstance(network.get(key), list):
                counts[f"rede_{key}"] = len(network[key])
        out.append(
            InspectionEntry(
                id=str(data.get("id")),
                received_at=str(data.get("recebido_em")),
                page=(report.get("pagina") or {}).get("endereco"),
                extension=(report.get("extensao") or {}).get("versao"),
                counts=counts,
                capture=path.with_suffix(".png").is_file(),
                folder=str(directory),
            )
        )
    return out
