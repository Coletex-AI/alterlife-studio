"""Tarefas da montagem: ``render_preview`` (prévia MP4 da linha do tempo atual) e ``render_final`` (MP4 final em
720p, cinco passos — ver ``final_export``).

Sem FFmpeg a tarefa falha com o motivo; nada é registrado como prévia. A tarefa não aprova nem marca nada como final.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.jobs import JobView
from ..jobs.worker import Step, StepContext
from ..storage.database import Database
from ..storage.media import MediaStore
from . import final_export
from .outputs import KIND_RENDER_PREVIEW, render_preview_now, save_output


class AssemblyHandlers:
    def __init__(self, db: Database, store: MediaStore, settings: Settings) -> None:
        self.db = db
        self.store = store
        self.settings = settings

    def as_dict(self) -> dict[str, Any]:
        return {KIND_RENDER_PREVIEW: self.render_preview, final_export.KIND_RENDER_FINAL: self.render_final}

    def render_final(self, job: JobView) -> list[Step]:
        return final_export.final_steps(self.db, self.store, self.settings, job)

    def housekeeping(self) -> None:
        final_export.clean_orphan_partials(self.db, self.store)

    def render_preview(self, job: JobView) -> list[Step]:
        # Obra autoral (Fase 2): prepare congelado e register idempotente.
        if job.params.get("snapshot_sha256"):
            return final_export.authored_preview_steps(self.db, self.store, self.settings, job)
        project_id = job.params["project_id"]
        audio_mode = job.params.get("audio_mode") or "original"
        block_ids = job.params.get("block_ids") or None
        normalize_audio = job.params.get("normalize_audio", True)
        state: dict[str, Any] = {}

        def render(ctx: StepContext) -> dict[str, Any]:
            ctx.result["project_id"] = project_id
            timeline, path, manifest = render_preview_now(
                self.db, self.store, self.settings, project_id, cancel=ctx.cancelled,
                progress=lambda f, m: ctx.progress(f, m, force=True), audio_mode=audio_mode, block_ids=block_ids,
                normalize_audio=normalize_audio,
            )  # fmt: skip
            state.update(timeline=timeline, path=path, manifest=manifest)
            return {
                "file": path.name,
                "timeline_sha256": timeline.timeline_sha256,
                "complete": manifest["complete"],
            }

        def save(ctx: StepContext) -> dict[str, Any]:
            if not state:  # passo "render" reaproveitado de outra tentativa: monta de novo
                render(ctx)
            path: Path = state["path"]
            view = save_output(
                self.db, self.store, project_id=project_id, kind="preview", timeline=state["timeline"],
                file_path=path, manifest=state["manifest"], actor=job.params.get("actor") or "estúdio", job_id=job.id,
                complete=state["manifest"]["complete"],
            )  # fmt: skip
            return {"output_id": view.id, "_result": {"project_id": project_id, "output_id": view.id}}

        return [
            Step(
                "render",
                "Montar a prévia (FFmpeg, "
                + ("só o áudio da adaptação" if audio_mode == "adaptation" else "áudio original inteiro")
                + (", trecho" if block_ids else "")
                + ")",
                render,
                weight=5,
            ),
            Step("save", "Registrar a prévia (nada é aprovado)", save, weight=0.2),
        ]
