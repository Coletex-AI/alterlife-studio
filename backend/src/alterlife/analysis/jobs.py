"""Tipos de job da etapa 3 e seus passos: baixar link (vTower), registrar o vídeo e analisar.

- ``import_url``: baixar (rede) → registrar o projeto → passos da análise.
- ``analyze``: passos da análise sobre a mídia original de um projeto (rascunho num projeto novo; proposta
  comparável num projeto que já tem trabalho humano).
"""

from __future__ import annotations

import hashlib
import shutil
import uuid
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.analysis import AnalysisParams
from ..domain.jobs import JobView, StepStatus
from ..imports import media_file
from ..integrations import local_tools
from ..jobs import service as jobs
from ..jobs.worker import Step, StepContext
from ..storage.database import Database, dumps
from ..storage.media import MediaStore

KIND_IMPORT_URL = "import_url"
KIND_ANALYZE = "analyze"


def _key(*parts: Any) -> str:
    return hashlib.sha256(dumps(list(parts)).encode("utf-8")).hexdigest()


def enqueue_url_import(
    db: Database,
    *,
    url: str,
    name: str | None,
    language: str | None,
    analysis: AnalysisParams,
    allow_duplicate: bool,
) -> tuple[JobView, bool]:
    key = _key(
        "url",
        url,
        analysis.summary(),
        name or "",
        language or "",
        str(uuid.uuid4()) if allow_duplicate else "",
    )
    return jobs.enqueue_job(
        db,
        kind=KIND_IMPORT_URL,
        project_id=None,
        input_revision=None,
        idempotency_key=key,
        params={
            "url": url,
            "name": name,
            "language": language,
            "allow_duplicate": allow_duplicate,
            "analysis": analysis.summary(),
        },
    )


def enqueue_analysis(
    db: Database,
    *,
    project_id: str,
    media_id: str,
    media_sha256: str | None,
    mode: str,
    analysis: AnalysisParams,
    input_revision: int | None,
    force: bool = False,
) -> tuple[JobView, bool]:
    key = _key(
        "analyze",
        project_id,
        media_id,
        media_sha256,
        mode,
        analysis.summary(),
        str(uuid.uuid4()) if force else "",
    )
    return jobs.enqueue_job(
        db,
        kind=KIND_ANALYZE,
        project_id=project_id,
        input_revision=input_revision,
        idempotency_key=key,
        params={"project_id": project_id, "media_id": media_id, "mode": mode, "analysis": analysis.summary()},
    )


class Handlers:
    """Monta os passos de cada tipo de job com acesso ao banco, aos arquivos e à configuração."""

    def __init__(self, db: Database, store: MediaStore, settings: Settings, actor: str) -> None:
        self.db = db
        self.store = store
        self.settings = settings
        self.actor = actor

    def as_dict(self) -> dict[str, Any]:
        return {KIND_IMPORT_URL: self.import_url, KIND_ANALYZE: self.analyze}

    # ------------------------------------------------------------ import_url

    def _download_dir(self, job: JobView) -> Path:
        return self.settings.data_dir / "tmp" / f"download-{job.id}"

    def import_url(self, job: JobView) -> list[Step]:
        params = job.params

        def download(ctx: StepContext) -> dict[str, Any]:
            target = self._download_dir(job)
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            ctx.progress(0.05, "Baixando pelo vTower…", force=True)
            result = local_tools.run_vtower_download(
                self.settings, params["url"], target, cancel=ctx.cancelled
            )
            return {
                "path": str(result.path),
                "file_name": result.path.name,
                "metadata": result.metadata,
                "tool": result.tool,
                "elapsed_s": round(result.elapsed_s, 3),
            }

        def download_reusable(ctx: StepContext, output: dict[str, Any]) -> bool:
            if Path(output.get("path", "")).is_file():
                return True
            registered = jobs.get_step(self.db, job.id, "register")
            return registered is not None and registered.status == StepStatus.DONE

        def register(ctx: StepContext) -> dict[str, Any]:
            got = ctx.outputs["download"]
            metadata = got.get("metadata") or {}
            title = params.get("name") or metadata.get("title") or metadata.get("titulo")
            result = media_file.register_media_project(
                self.db,
                self.store,
                self.settings,
                file=Path(got["path"]),
                original_name=got["file_name"],
                project_name=title,
                language=params.get("language"),
                origin=media_file.KIND_URL,
                actor=self.actor,
                source_url=params["url"],
                provenance={
                    "download": {
                        "tool": got.get("tool"),
                        "metadata": metadata,
                        "elapsed_s": got.get("elapsed_s"),
                    }
                },
                allow_duplicate=bool(params.get("allow_duplicate")),
            )
            shutil.rmtree(self._download_dir(job), ignore_errors=True)
            ctx.result["project_id"] = result.project_id
            return {
                "project_id": result.project_id,
                "media_id": result.media_id,
                "created": result.created,
                "diagnostics": [d.model_dump() for d in result.diagnostics],
            }

        steps = [
            Step(
                "download",
                "Baixar o vídeo pelo vTower",
                download,
                network=True,
                weight=3,
                input_key=lambda ctx: {"url": params["url"]},
                reusable=download_reusable,
            ),  # fmt: skip
            Step("register", "Registrar o vídeo no projeto", register, weight=0.5),
        ]
        return steps + self._analysis_steps(job, from_register=True)

    # ------------------------------------------------------------ analyze

    def analyze(self, job: JobView) -> list[Step]:
        return self._analysis_steps(job, from_register=False)

    def _analysis_steps(self, job: JobView, *, from_register: bool) -> list[Step]:
        from .pipeline import analysis_steps  # noqa: PLC0415 - evita import circular

        return analysis_steps(self, job, from_register=from_register)
