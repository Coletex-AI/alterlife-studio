"""Estado por cena e telemetria por execução, em JSON na pasta ``rotina/`` do projeto (sem tabela nova).

- ``cenas/<block_id>.json``: os ids da cadeia já alcançados (pacote, fila, tentativa, resultado). É o que permite
  retomar sem repetir efeito; cada efeito grava o id logo depois de acontecer.
- ``execucoes/<id>.json``: uma execução da rotina — tarefa, etapas com início, fim, ator, tipo de espera, ids e
  resultado, e o desfecho. Reescrito a cada etapa (gravação atômica: arquivo temporário + ``os.replace``).
- ``pacotes/<código>-<item>.txt``: o texto exato do pacote conferido.
- ``revisao/``: material de revisão do resultado exato (R1d), uma pasta por tarefa."""

from __future__ import annotations

import json
import os
import re
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_ID = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]{0,99}")


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _safe(value: str, what: str) -> str:
    if not _ID.fullmatch(value):
        raise ValueError(f"{what} com caracteres não permitidos em nome de arquivo: {value!r}")
    return value


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


class RoutineFiles:
    def __init__(self, root: Path) -> None:
        self.root = root

    def scene_path(self, block_id: str) -> Path:
        return self.root / "cenas" / f"{_safe(block_id, 'bloco')}.json"

    def load_scene(self, block_id: str) -> dict:
        path = self.scene_path(block_id)
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def save_scene(self, block_id: str, state: dict) -> None:
        write_json_atomic(self.scene_path(block_id), state)

    def execution_path(self, execution_id: str) -> Path:
        return self.root / "execucoes" / f"{_safe(execution_id, 'execução')}.json"

    def package_text_path(self, code: str, item: str) -> Path:
        return self.root / "pacotes" / f"{_safe(code, 'pacote')}-{_safe(item, 'item')}.txt"

    @property
    def review_root(self) -> Path:
        return self.root / "revisao"

    def latest_execution(self, block_id: str) -> dict | None:
        folder = self.root / "execucoes"
        if not folder.is_dir():
            return None
        found = []
        for path in folder.glob("*.json"):
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if (doc.get("task") or {}).get("block_id") == block_id:
                found.append(doc)
        return max(found, key=lambda d: d.get("started_at", ""), default=None)


class Execution:
    """Telemetria de uma execução: cada etapa com início, fim, ator, espera e ids, gravada na hora."""

    def __init__(self, files: RoutineFiles, task: dict, now=utc_now) -> None:
        self.files, self.now = files, now
        self.id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
        self.doc: dict[str, Any] = {
            "id": self.id,
            "task": task,
            "started_at": now(),
            "steps": [],
            "outcome": None,
        }
        self.save()

    def save(self) -> None:
        write_json_atomic(self.files.execution_path(self.id), self.doc)

    @contextmanager
    def step(self, name: str, actor: str = "rotina", wait: str | None = None, **ids: Any):
        entry: dict[str, Any] = {"step": name, "actor": actor, "wait": wait, "started_at": self.now(), "ended_at": None,
                                 "ids": {k: v for k, v in ids.items() if v is not None}, "result": None}  # fmt: skip
        self.doc["steps"].append(entry)
        self.save()
        try:
            yield entry
            entry["result"] = entry["result"] or "ok"
        except BaseException as exc:
            entry["result"] = f"parada: {getattr(exc, 'code', type(exc).__name__)}"
            raise
        finally:
            entry["ended_at"] = self.now()
            self.save()

    def finish(self, outcome: dict) -> None:
        self.doc["outcome"] = outcome
        self.doc["ended_at"] = self.now()
        self.save()
