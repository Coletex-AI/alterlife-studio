"""Tarefa ``render_edicao``: o MP4 editado em três passos, cada um com a saída gravada.

- ``prepare``: congela a revisão do plano (no tempo da edição), a fonte (MP4 final do projeto, conferido pelo hash
  registrado na saída) e a trilha (pelo hash do envio). Plano com problema ou arquivo trocado: nada é feito.
- ``render``: o editor (``render.py``) numa pasta própria ``edicao/geradas/<tarefa>/``; uma tentativa nova recomeça
  a pasta do zero. Antes, a fonte e a trilha têm de ser as congeladas.
- ``register``: grava a linha em ``edit_renders`` — idempotente pelo ``job_id``. Nada é aprovado nem publicado.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.errors import InvalidOperation
from ..domain.jobs import JobView
from ..jobs.worker import Step, StepContext
from ..media.probe import find_ffmpeg
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, sha256_file
from . import service
from .render import render_edit, to_edit_time

RESUME = "Falta a saída de um passo anterior desta tarefa: peça de novo (nada foi registrado)."


class EditingHandlers:
    def __init__(self, db: Database, store: MediaStore, settings: Settings) -> None:
        self.db = db
        self.store = store
        self.settings = settings

    def as_dict(self) -> dict[str, Any]:
        return {service.KIND_RENDER_EDIT: self.render_edit}

    def render_edit(self, job: JobView) -> list[Step]:
        return edit_steps(self.db, self.store, self.settings, job)


def _same(path: Path, sha: str) -> bool:
    return path.is_file() and sha256_file(path)[0] == sha


def edit_steps(db: Database, store: MediaStore, settings: Settings, job: JobView) -> list[Step]:
    project_id = job.params["project_id"]
    revision = job.params["plan_revision"]
    source_id = job.params["source_output_id"]
    folder = service.render_folder(store, project_id, job.id)
    nome = f"edicao-pro-r{revision}"

    def prepare(ctx: StepContext) -> dict[str, Any]:
        ctx.result["project_id"] = project_id
        _, sources, tracks = service.load_context(db, store, project_id)
        with db.read() as conn:
            row = conn.execute(
                "SELECT * FROM edit_plans WHERE project_id = ? AND revision = ?", (project_id, revision)
            ).fetchone()
            out = conn.execute(
                "SELECT relative_path, sha256 FROM assembly_outputs WHERE id = ? AND project_id = ?",
                (source_id, project_id),
            ).fetchone()
        if row is None or out is None:
            raise InvalidOperation(
                "O plano ou o MP4 final pedido não existe mais: nada foi feito.", code="gone"
            )
        plan = service.plan_revision(row).plan
        if plan.fonte_id != source_id:
            raise InvalidOperation(
                "A fonte do plano mudou depois do pedido: peça de novo.", code="stale_plan"
            )
        problems = service.plan_problems(plan, sources, tracks)
        if problems:
            raise InvalidOperation("O plano não pode ser gerado: " + " ".join(problems), code="plan_problems")
        source = store.project_dir(project_id) / out["relative_path"]
        if not _same(source, out["sha256"]):
            raise InvalidOperation(
                "O MP4 final no disco não é o registrado (hash diferente ou ausente): nada foi editado.",
                code="input_changed",
            )
        track = tracks.get(plan.musica.trilha_id or "")
        track_info = None
        if track is not None:
            path = store.project_dir(project_id) / track["relative_path"]
            if not _same(path, track["sha256"]):
                raise InvalidOperation("A trilha no disco não é a enviada (hash diferente ou ausente).",
                                       code="input_changed")  # fmt: skip
            track_info = {"id": track["id"], "path": str(path), "sha256": track["sha256"]}
        master_us = (sources[source_id].measured or {}).get("video_us")
        return {
            "plan": service.plan_dump(plan),
            "source": {
                "output_id": source_id,
                "path": str(source),
                "sha256": out["sha256"],
                "master_us": master_us,
            },
            "track": track_info,
        }

    def _frozen(ctx: StepContext) -> dict[str, Any]:
        frozen = ctx.outputs.get("prepare")
        if not frozen or "plan" not in frozen:
            raise InvalidOperation(RESUME, code="resume_required")
        return frozen

    def render(ctx: StepContext) -> dict[str, Any]:
        frozen = _frozen(ctx)
        ctx.result["project_id"] = project_id
        ffmpeg = find_ffmpeg(settings)
        if ffmpeg is None:
            raise InvalidOperation(
                "O FFmpeg não foi encontrado: sem ele não há MP4 editado.", code="ffmpeg_missing"
            )
        source = Path(frozen["source"]["path"])
        track = frozen.get("track")
        if not _same(source, frozen["source"]["sha256"]) or (
            track and not _same(Path(track["path"]), track["sha256"])
        ):
            raise InvalidOperation("A fonte ou a trilha mudou no disco depois do pedido: nada foi registrado.",
                                   code="input_changed")  # fmt: skip
        shutil.rmtree(folder, ignore_errors=True)
        try:
            result = render_edit(
                ffmpeg, frozen["plan"], source, Path(track["path"]) if track else None, folder, nome,
                service.sfx_folder(store, project_id), progress=lambda f, m: ctx.progress(f, m, force=True),
                cancel=ctx.cancelled,
            )  # fmt: skip
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        mp4 = folder / result["file"]
        digest, size = sha256_file(mp4)
        return {**result, "sha256": digest, "size": size}

    def reusable(ctx: StepContext, output: dict[str, Any]) -> bool:
        return _same(folder / str(output.get("file")), str(output.get("sha256")))

    def register(ctx: StepContext) -> dict[str, Any]:
        frozen = _frozen(ctx)
        rendered = ctx.outputs.get("render")
        if not rendered:
            raise InvalidOperation(RESUME, code="resume_required")
        with db.read() as conn:
            existing = conn.execute("SELECT id FROM edit_renders WHERE job_id = ?", (job.id,)).fetchone()
        if existing is not None:
            return {
                "render_id": existing["id"],
                "_result": {"project_id": project_id, "render_id": existing["id"]},
            }
        mp4 = folder / rendered["file"]
        if not _same(mp4, rendered["sha256"]):
            raise InvalidOperation(
                "O MP4 editado não está mais lá (ou mudou): peça de novo.", code="resume_required"
            )
        plan = to_edit_time(frozen["plan"])
        dur = float(plan["duracao_s"])
        master_us = frozen["source"].get("master_us")
        corte = float(plan.get("corte_inicio_s", 0))
        lost = [f["texto"][:60] for f in plan.get("falas", []) if f["fim"] > dur + service.TOLERANCE_S]
        details = {
            "medidas": rendered["medidas"],
            "duracao": {
                "editado_s": dur, "master_s": master_us / 1_000_000 if master_us else None, "corte_s": corte,
                "cabe": bool(master_us) and dur <= master_us / 1_000_000 - corte + service.TOLERANCE_S,
                "falas_cortadas": lost,
            },
            "arquivos": {"ass": rendered["ass"], "sheet": rendered["sheet"], "sheet_start": rendered["sheet_start"]},
            "efeitos": rendered.get("sfx"),
        }  # fmt: skip
        render_id = job.id  # uma linha por tarefa: o id da tarefa é o do MP4 editado
        now = utc_now()
        relative = mp4.relative_to(store.project_dir(project_id)).as_posix()
        track = frozen.get("track")
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO edit_renders (id, project_id, job_id, plan_revision, plan_json, source_output_id, "
                "source_sha256, track_id, track_sha256, relative_path, sha256, size_bytes, duration_us, details_json, "
                "status, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'gerado', ?, ?)",
                (render_id, project_id, job.id, revision, dumps(plan), frozen["source"]["output_id"],
                 frozen["source"]["sha256"], track["id"] if track else None, track["sha256"] if track else None,
                 relative, rendered["sha256"], rendered["size"], int(round(dur * 1_000_000)), dumps(details),
                 job.params.get("actor") or "estúdio", now),
            )  # fmt: skip
            m = rendered["medidas"]
            record_history(
                conn, project_id, "edit_render_registered",
                f"MP4 editado (plano rev. {revision}) registrado: {dur:.1f} s, "
                f"{m.get('I_LUFS')} LUFS, pico {m.get('pico_dBTP')} dBTP. Nada foi publicado.",
                job.params.get("actor") or "estúdio", subject_type="edit_render", subject_id=render_id,
                details={"sha256": rendered["sha256"], "actor_kind": job.params.get("actor_kind")}, now=now,
            )  # fmt: skip
        return {"render_id": render_id, "_result": {"project_id": project_id, "render_id": render_id}}

    return [
        Step("prepare", "Conferir o plano, a fonte e a trilha (hash) e congelar", prepare, weight=0.3),
        Step("render", "Editar (FFmpeg: legendas, zoom, clarões, trilha, efeitos, volume)", render, weight=10,
             reusable=reusable),
        Step("register", "Registrar o MP4 editado (nada é publicado)", register, weight=0.1),
    ]  # fmt: skip


__all__ = ["EditingHandlers", "edit_steps"]
