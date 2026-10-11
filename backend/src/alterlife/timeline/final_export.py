"""MP4 final em 720p (Fase 2, Contrato 5): tarefa ``render_final`` em cinco passos, cada um com a saída gravada.

- ``prepare``: confere a elegibilidade (marcação nova, atual, no mesmo modo) e **congela** os insumos — documento do
  snapshot, linha do tempo, arquivos com hash, modo de áudio, perfil e tamanho.
- ``render``: FFmpeg com os insumos congelados, num parcial ``montagem/finais/.<tarefa>.parcial.mp4``. Antes, o
  snapshot de agora tem de ser o congelado (senão ``stale_snapshot``, sem arquivo); depois, os arquivos têm de ser os
  mesmos (senão ``input_changed``, sem arquivo). Volume padronizado (F2-23, ``normalize_audio``, padrão ligado; ver
  ``exports/ffmpeg.py``): as medidas antes e depois vão para ``loudness`` no manifesto e na API.
- ``verify``: conferência por ffprobe (tamanho, 30 fps, H.264 High, AAC 48 kHz, durações, ``moov`` antes de ``mdat``)
  e hash do parcial.
- ``publish``: renomeia o parcial conferido para o nome final.
- ``register``: grava a saída ``final_mp4`` com o ``job_id`` — idempotente: se a linha já existe, devolve a mesma.

Final de um trecho (F2-20, ``segment_final_id`` nos parâmetros): os mesmos passos, com a marcação e o snapshot do
trecho (``segment_final``); o ``prepare`` congela também o trecho (tempos, deslocamento do original e silêncio no fim)
e o ``register`` grava ``segment_final_mp4``.

Nenhum passo é repetido sozinho depois de uma interrupção (``manual_resume``): a tarefa pede Retomar, e cada passo
confere o que já estava pronto pelo hash. O ``register`` nunca remonta; o download só serve saídas registradas.
Se a montagem mudar DURANTE o render, o arquivo é registrado com o snapshot congelado e vai para o histórico como
“mudou durante a montagem” (nunca é o atual).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.assembly import (
    AUTHORED_AUDIO_LABEL,
    PREVIEW_AUDIO_LABELS,
    USABLE_STATUSES,
    FinalExportRequest,
    PreviewStarted,
    TimelineView,
)
from ..domain.errors import InvalidOperation, ToolFailed
from ..domain.jobs import JobView
from ..exports.audio_cleanup import CLEANUP_FILTER, cleanup_key, speech_cleanup_plan
from ..exports.ffmpeg import final_size, loudness_key, render_montage, upscaled_results, verify_final
from ..jobs import service as jobs
from ..jobs.worker import Step, StepContext
from ..media.probe import find_ffmpeg, find_ffprobe
from ..projects.service import get_workspace
from ..storage.database import Database
from ..storage.media import MediaStore
from .outputs import clip_files, export_eligibility, save_output, source_file
from .service import build_timeline, original_media

log = logging.getLogger(__name__)
JOB_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

KIND_RENDER_FINAL = "render_final"
PROFILE = "final"
REDONE_NOTE = "montagem refeita do começo (a anterior foi interrompida ou não conferiu)"
LOUDNESS_NOTE = "volume fora do alvo depois da normalização (−14 ± 1 LUFS, pico ≤ −1,0 dBTP): confira as medidas"
RESUME_MESSAGE = (
    "Falta a saída de um passo anterior desta tarefa: clique em Retomar para refazê-lo (nada foi remontado)."
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _matches(path: Path, sha: str | None) -> bool:
    return bool(sha) and path.is_file() and _sha256(path) == sha


def _folder(store: MediaStore, project_id: str) -> Path:
    return store.project_dir(project_id) / "montagem" / "finais"


def _partial(store: MediaStore, project_id: str, job_id: str) -> Path:
    return _folder(store, project_id) / f".{job_id}.parcial.mp4"


def _final_path(store: MediaStore, project_id: str, frozen: dict[str, Any]) -> Path:
    segment = frozen.get("segment")
    if segment:
        first, last = segment["block_positions"][0], segment["block_positions"][-1]
        name = f"mp4-final-trecho-{first:02d}-{last:02d}-720p-{frozen['snapshot_sha256'][:12]}-{frozen['render_key']}.mp4"
        return _folder(store, project_id) / name
    return _folder(store, project_id) / f"mp4-final-720p-{frozen['snapshot_sha256'][:12]}-{frozen['render_key']}.mp4"


def montage_mode(timeline: TimelineView, audio_mode: str) -> str:
    """Modo de áudio passado ao FFmpeg. Na obra autoral não há áudio original: o modo ``original`` com a fonte ausente
    monta uma base de silêncio e soma o áudio de cada clipe só onde a política libera (``preservar``); bloco ``mudo``
    fica em silêncio. (O modo ``adaptation`` do FFmpeg somaria o áudio de todos os clipes, ignorando a política.)"""
    return "original" if timeline.origin_kind == "autoral" else audio_mode


def _drop(path: Path) -> None:
    for candidate in (path, path.with_name(path.name + ".progresso")):
        candidate.unlink(missing_ok=True)


# ------------------------------------------------------------------ pedido


def start_final_export(
    db: Database, store: MediaStore, project_id: str, actor: str, actor_kind: str, request: FinalExportRequest
) -> PreviewStarted:
    """Põe o MP4 final na fila. O mesmo pedido (snapshot + perfil + modo + volume) reaproveita a tarefa; um pedido
    diferente entra na fila e confere o snapshot quando rodar."""
    if not actor.strip():
        raise InvalidOperation("Exportar precisa identificar quem pediu.")
    eligibility = export_eligibility(db, store, project_id, request.audio_mode)
    if not eligibility.ok:
        raise InvalidOperation(eligibility.message, code=eligibility.code, blockers=eligibility.blockers)
    with db.read() as conn:
        row = conn.execute(
            "SELECT snapshot_sha256, manifest_json FROM assembly_outputs WHERE id = ?",
            (eligibility.final_id,),
        ).fetchone()
    if row["snapshot_sha256"] != request.expected_snapshot_sha256:
        raise InvalidOperation(
            "A montagem mudou desde que você a viu: confira e marque como final de novo antes de exportar.",
            code="stale_snapshot",
        )
    mode = json.loads(row["manifest_json"]).get("audio_mode") or "original"
    snapshot = row["snapshot_sha256"]
    job, created = jobs.enqueue_job(
        db,
        kind=KIND_RENDER_FINAL,
        project_id=project_id,
        input_revision=None,
        idempotency_key=(
            f"final:{project_id}:{snapshot}:{PROFILE}:{mode}:{loudness_key(request.normalize_audio)}"
            f":{cleanup_key(request.clean_veo_audio)}"
        ),
        params={
            "project_id": project_id, "snapshot_sha256": snapshot, "audio_mode": mode, "profile": PROFILE,
            "final_id": eligibility.final_id, "actor": actor, "actor_kind": "agent" if actor_kind == "agent" else "human",
            "normalize_audio": request.normalize_audio,
            "clean_veo_audio": request.clean_veo_audio,
        },
    )  # fmt: skip
    return PreviewStarted(job_id=job.id, reused=not created)


# ------------------------------------------------------------------ limpeza


def clean_orphan_partials(db: Database, store: MediaStore) -> list[Path]:
    """Apaga os ``.parcial.mp4`` (e o arquivo de progresso) que não pertencem a nenhuma tarefa não terminada. O parcial
    de uma tarefa interrompida fica até ela ser retomada ou cancelada; arquivo publicado nunca é tocado. Arquivo preso
    (Windows: FFmpeg órfão) fica no log e é tentado de novo no ciclo seguinte."""
    with db.read() as conn:
        alive = {
            r["id"]
            for r in conn.execute("SELECT id FROM jobs WHERE status IN ('queued', 'running', 'interrupted')")
        }
        projects = [r["id"] for r in conn.execute("SELECT id FROM projects")]
    removed: list[Path] = []
    folders = [
        f(project_id) for project_id in projects
        for f in (lambda pid: _folder(store, pid), lambda pid: store.project_dir(pid) / "montagem" / "previas")
    ]  # fmt: skip
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in folder.glob(".*.parcial.mp4*"):
            owner = path.name[1:].split(".parcial.mp4", 1)[0]
            # Só parciais com o nome da tarefa (Fase 2). A prévia dos projetos com vídeo usa outro nome e se limpa
            # sozinha (como sempre); nunca é tocada aqui.
            if owner in alive or not JOB_ID.fullmatch(owner):
                continue
            try:
                path.unlink()
            except OSError:
                log.warning("parcial preso; será tentado de novo no próximo ciclo: %s", path)
                continue
            removed.append(path)
    return removed


# ------------------------------------------------------------------ passos


def _check_snapshot(db: Database, store: MediaStore, project_id: str, frozen: dict[str, Any]) -> str | None:
    from .snapshot import snapshot_of  # noqa: PLC0415

    segment = frozen.get("segment")
    if segment:
        from .segment_final import current_plan  # noqa: PLC0415

        try:
            return current_plan(
                db, store, project_id, segment["block_ids"], frozen["audio_mode"], segment["tail_silence_from_us"]
            )[2]
        except InvalidOperation:
            return None  # o trecho não existe mais como estava
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        current, _ = snapshot_of(conn, ws, timeline, frozen["audio_mode"])
    return current


def _files_changed(frozen: dict[str, Any]) -> list[str]:
    changed = [
        rid for rid, info in frozen["files"].items() if not _matches(Path(info["path"]), info["sha256"])
    ]
    source = frozen.get("source")
    if source is not None:
        path = Path(source["path"])
        stat = path.stat() if path.is_file() else None
        if stat is None or (stat.st_size, stat.st_mtime_ns) != (source["size"], source["mtime_ns"]):
            changed.append("original")
    return changed


def approved_files(files: dict[str, Path], doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """F2-I1: antes de congelar, cada arquivo tem de ser EXATAMENTE o do resultado aprovado que o snapshot cita (mesmo
    hash). Um arquivo trocado no disco depois da aprovação — mesmo antes do pedido — recusa a montagem: nada é
    renderizado nem registrado, e o hash, a aprovação e a medição do resultado não mudam."""
    approved = {
        b["result"]["id"]: (b["position"], b["result"]["sha256"]) for b in doc["blocks"] if b.get("result")
    }
    frozen: dict[str, dict[str, Any]] = {}
    wrong: list[tuple[int, str]] = []
    for rid, path in files.items():
        position, expected = approved.get(rid, (None, None))
        actual = _sha256(path)
        if expected is None or actual != expected:
            wrong.append((position or 0, rid))
            continue
        frozen[rid] = {"path": str(path), "sha256": actual, "size": path.stat().st_size}
    if wrong:
        blocks = ", ".join(f"Bloco {p:02d}" for p, _ in sorted(wrong))
        raise InvalidOperation(
            f"{blocks}: o arquivo no disco não é o que foi aprovado (o conteúdo mudou depois da aprovação). Nada foi "
            "montado nem registrado. Devolva o arquivo aprovado ao lugar e clique em Retomar, ou importe o arquivo "
            "novo pelo retorno externo e aprove-o antes de pedir de novo.",
            code="input_changed",
            results=[rid for _, rid in sorted(wrong)],
        )
    return frozen


def approved_source(db: Database, media_id: str, path: Path) -> dict[str, Any]:
    """F2-I1: a fonte original do MP4 final (projeto com vídeo) é a mídia autorizada do projeto: o arquivo usado tem de
    ter o hash registrado na importação. Sem hash registrado ou com hash diferente, recusa sem montar."""
    with db.read() as conn:
        row = conn.execute("SELECT sha256 FROM source_media WHERE id = ?", (media_id,)).fetchone()
    expected = row["sha256"] if row is not None else None
    actual = _sha256(path)
    if not expected or actual != expected:
        raise InvalidOperation(
            "O vídeo original no disco não é o arquivo autorizado na importação do projeto (hash diferente ou não "
            "registrado). Nada foi montado nem registrado. Devolva o original importado ao lugar e clique em Retomar.",
            code="input_changed",
            media_id=media_id,
        )
    stat = path.stat()
    return {
        "path": str(path),
        "media_id": media_id,
        "sha256": actual,
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
    }


def final_steps(db: Database, store: MediaStore, settings: Settings, job: JobView) -> list[Step]:
    project_id = job.params["project_id"]
    snapshot = job.params["snapshot_sha256"]
    audio_mode = job.params.get("audio_mode") or "original"
    normalize_audio = job.params.get("normalize_audio", True)
    clean_veo_audio = job.params.get("clean_veo_audio", True)
    segment_final_id = job.params.get("segment_final_id")  # F2-20: MP4 do final de um trecho

    def prepare(ctx: StepContext) -> dict[str, Any]:
        from .snapshot import provisional_blocks, snapshot_of  # noqa: PLC0415

        ctx.result["project_id"] = project_id
        clean_orphan_partials(db, store)
        segment: dict[str, Any] | None = None
        if segment_final_id:
            from .segment_final import (  # noqa: PLC0415
                current_plan,
                mark_params,
                segment_doc,
                segment_export_eligibility,
                segment_mark,
            )

            eligibility = segment_export_eligibility(db, store, project_id, segment_final_id)
            if not eligibility.ok:
                raise InvalidOperation(eligibility.message, code=eligibility.code)
            mark = segment_mark(db, project_id, segment_final_id)
            assert mark is not None
            manifest = json.loads(mark["manifest_json"])
            block_ids, _, tail = mark_params(manifest)
            timeline, plan, current, doc = current_plan(db, store, project_id, block_ids, audio_mode, tail)
            ws = get_workspace(db, store, project_id)
            view = plan.view
            segment = segment_doc(plan, (manifest.get("segment") or {}).get("note"))
        else:
            eligibility = export_eligibility(db, store, project_id, audio_mode)
            if not eligibility.ok:
                raise InvalidOperation(eligibility.message, code=eligibility.code)
            ws = get_workspace(db, store, project_id)
            with db.read() as conn:
                timeline = build_timeline(conn, ws, store)
                current, doc = snapshot_of(conn, ws, timeline, audio_mode)
            view = timeline
        if current != snapshot:
            raise InvalidOperation(
                "A montagem mudou depois do pedido: nada foi montado. Confira e marque como final de novo.",
                code="stale_snapshot",
            )
        files = clip_files(db, store, view)
        frozen_files = approved_files(files, doc)  # F2-I1: antes de congelar, o arquivo aprovado (mesmo hash)
        with db.read() as conn:
            cleanup = (
                speech_cleanup_plan(conn, view, montage_mode(view, audio_mode),
                                    speech_offset_us=segment["start_us"] if segment else 0)
                if clean_veo_audio else {}
            )
            marks = ",".join("?" for _ in files) or "''"
            dims = {
                r["id"]: (r["width"], r["height"])
                for r in conn.execute(
                    f"SELECT id, width, height FROM generation_results WHERE id IN ({marks})",  # noqa: S608
                    list(files),
                )
            }
        source: dict[str, Any] | None = None
        has_audio = False
        if timeline.origin_kind == "autoral":
            size = final_size(None, None)
        else:
            original = original_media(ws)
            size = final_size(original.width, original.height)
            has_audio = original.audio_codec is not None
            if audio_mode == "original":
                source = approved_source(
                    db, str(timeline.audio_source["media_id"]), source_file(db, store, timeline)
                )
        slim = {"outputs": [], "final": None}
        frozen_timeline = timeline.model_copy(update=slim)
        return {
            "snapshot_sha256": current,
            "snapshot": doc,
            "timeline": frozen_timeline.model_dump(mode="json"),
            "view": view.model_copy(update=slim).model_dump(mode="json") if segment else None,
            "segment": segment,
            "source_offset_us": segment["audio_start_us"] if segment else 0,
            "silence_after_us": (
                segment["tail_silence_from_us"] - segment["audio_start_us"]
                if segment and segment["tail_silence_from_us"] is not None
                else None
            ),
            "files": frozen_files,
            "source": source,
            "source_has_audio": has_audio,
            "audio_mode": audio_mode,
            "profile": PROFILE,
            "size": list(size),
            "speech_cleanup": cleanup,
            "clean_veo_audio": clean_veo_audio,
            "render_key": f"{loudness_key(normalize_audio)}-{cleanup_key(clean_veo_audio)}",
            "upscaled": upscaled_results(dims, size),
            "provisional_blocks": provisional_blocks(doc),
            "decisions": sorted(d for b in doc["blocks"] for d in b["decisions"]),
            "final_id": job.params.get("final_id"),
        }  # fmt: skip

    def _frozen(ctx: StepContext) -> dict[str, Any]:
        frozen = ctx.outputs.get("prepare")
        if not frozen or "snapshot_sha256" not in frozen:
            raise InvalidOperation(RESUME_MESSAGE, code="resume_required")
        return frozen

    def _file_for(frozen: dict[str, Any], sha: str | None) -> Path | None:
        for path in (_partial(store, project_id, job.id), _final_path(store, project_id, frozen)):
            if _matches(path, sha):
                return path
        return None

    def render(ctx: StepContext) -> dict[str, Any]:
        frozen = _frozen(ctx)
        ctx.result["project_id"] = project_id
        partial = _partial(store, project_id, job.id)
        redone = partial.exists() or job.attempt > 1
        _drop(partial)
        if redone:
            ctx.progress(0.0, "Montagem refeita do começo (a anterior foi interrompida).", force=True)
        if _check_snapshot(db, store, project_id, frozen) != frozen["snapshot_sha256"]:
            raise InvalidOperation(
                "A montagem mudou desde o pedido: nada foi montado. Confira e marque como final de novo.",
                code="stale_snapshot",
            )
        changed = _files_changed(frozen)
        if changed:
            raise InvalidOperation(
                "Um arquivo usado mudou no disco antes da montagem: nada foi registrado. Confira e peça de novo.",
                code="input_changed", changed=changed,
            )  # fmt: skip
        ffmpeg = find_ffmpeg(settings)
        if ffmpeg is None:
            raise InvalidOperation(
                "O FFmpeg não foi encontrado: sem ele não há MP4 final.", code="ffmpeg_missing"
            )
        timeline = TimelineView.model_validate(frozen.get("view") or frozen["timeline"])
        files = {rid: Path(info["path"]) for rid, info in frozen["files"].items()}
        source = Path(frozen["source"]["path"]) if frozen.get("source") else None

        def report(fraction: float) -> None:
            ctx.progress(fraction, f"Montando o MP4 final (720p)… {round(fraction * 100)}%")

        try:
            loudness = render_montage(
                ffmpeg, timeline, source, frozen["source_has_audio"], files, tuple(frozen["size"]), partial,
                cancel=ctx.cancelled, audio_mode=montage_mode(timeline, frozen["audio_mode"]), profile="final",
                on_progress=report, source_offset_us=frozen.get("source_offset_us") or 0,
                silence_after_us=frozen.get("silence_after_us"), normalize_audio=normalize_audio,
                speech_cleanup=frozen["speech_cleanup"],
                pre_roll_us=(frozen.get("segment") or {}).get("pre_roll_us", 0),
            )  # fmt: skip
            changed = _files_changed(frozen)
            if changed:
                raise InvalidOperation(
                    "Um arquivo usado mudou no disco durante a montagem: o MP4 foi descartado e nada foi registrado.",
                    code="input_changed", changed=changed,
                )  # fmt: skip
        except Exception:
            _drop(partial)  # cancelado, falhou ou insumo trocado: não fica arquivo
            raise
        return {
            "partial": partial.name,
            "sha256": _sha256(partial),
            "size": partial.stat().st_size,
            "redone": redone,
            "loudness": loudness,
        }

    def verify(ctx: StepContext) -> dict[str, Any]:
        frozen = _frozen(ctx)
        rendered = ctx.outputs.get("render") or {}
        path = _file_for(frozen, rendered.get("sha256"))
        if path is None:
            raise InvalidOperation(
                "O MP4 montado não está mais lá (ou mudou): clique em Retomar para montar de novo.",
                code="resume_required",
            )
        ffprobe = find_ffprobe(settings)
        if ffprobe is None:
            raise InvalidOperation(
                "O ffprobe não foi encontrado: sem conferência não há registro.", code="ffprobe_missing"
            )
        check = verify_final(ffprobe, path, frozen["snapshot"]["duration_us"], tuple(frozen["size"]))
        if not check.get("ok"):
            if path.name.endswith(".parcial.mp4"):
                _drop(path)
            raise ToolFailed(
                "O MP4 final não passou na conferência: " + "; ".join(check.get("problems") or []) + ".",
                code="final_check_failed",
            )
        return {"check": check, "sha256": rendered["sha256"]}

    def publish(ctx: StepContext) -> dict[str, Any]:
        frozen = _frozen(ctx)
        sha = (ctx.outputs.get("verify") or {}).get("sha256")
        target = _final_path(store, project_id, frozen)
        partial = _partial(store, project_id, job.id)
        if not _matches(target, sha):
            if not _matches(partial, sha):
                raise InvalidOperation(
                    "O MP4 conferido não está mais lá: clique em Retomar para montar de novo.",
                    code="resume_required",
                )
            partial.replace(target)
        return {"file": target.name, "sha256": sha}

    def register(ctx: StepContext) -> dict[str, Any]:
        from .snapshot import SNAPSHOT_VERSION  # noqa: PLC0415

        frozen = ctx.outputs.get("prepare")
        published = ctx.outputs.get("publish")
        verified = ctx.outputs.get("verify")
        if not frozen or not published or not verified:
            raise InvalidOperation(RESUME_MESSAGE, code="resume_required")
        with db.read() as conn:
            existing = conn.execute(
                "SELECT id FROM assembly_outputs WHERE job_id = ? AND snapshot_sha256 IS NOT NULL", (job.id,)
            ).fetchone()
        if existing is not None:  # idempotente: a linha já foi gravada numa tentativa anterior
            return {
                "output_id": existing["id"],
                "_result": {"project_id": project_id, "output_id": existing["id"]},
            }
        target = _final_path(store, project_id, frozen)
        if not _matches(target, published["sha256"]):
            raise InvalidOperation(
                "O MP4 publicado não está mais lá (ou mudou): clique em Retomar para montar de novo.",
                code="resume_required",
            )
        changed = _check_snapshot(db, store, project_id, frozen) != frozen["snapshot_sha256"]
        timeline = TimelineView.model_validate(frozen["timeline"])
        rendered = ctx.outputs.get("render") or {}
        check = verified["check"]
        authored = timeline.origin_kind == "autoral"
        manifest = {
            "file_name": target.name,
            "size": {"width": frozen["size"][0], "height": frozen["size"][1]},
            "measured": {"video_us": check.get("video_us"), "audio_us": check.get("audio_us")},
            "expected_duration_us": frozen["snapshot"]["duration_us"],
            "complete": True,
            "profile": PROFILE,
            "audio_mode": frozen["audio_mode"],
            "audio_label": AUTHORED_AUDIO_LABEL if authored else PREVIEW_AUDIO_LABELS[frozen["audio_mode"]],
            "origin_kind": timeline.origin_kind,
            "actor_kind": job.params.get("actor_kind") or "human",
            "snapshot_version": SNAPSHOT_VERSION,
            "snapshot": frozen["snapshot"],
            "provisional_blocks": frozen["provisional_blocks"],
            "upscaled": frozen["upscaled"],
            "inputs": {rid: info["sha256"] for rid, info in frozen["files"].items()},
            "source": (
                {"media_id": frozen["source"]["media_id"], "sha256": frozen["source"]["sha256"]}
                if frozen.get("source")
                else None
            ),
            "decisions": frozen["decisions"],
            "final_id": frozen.get("final_id"),
            "checks": check,
            "loudness": rendered.get("loudness"),
            "audio_cleanup": {
                "requested": frozen["clean_veo_audio"], "filter": CLEANUP_FILTER,
                "speech_intervals_us": frozen["speech_cleanup"],
                "scope": "falas pelo roteiro; modelo e origem do áudio confirmados no recibo",
            },
            "changed_during_render": changed,
            "warnings": [REDONE_NOTE] if rendered.get("redone") else [],
        }
        if (rendered.get("loudness") or {}).get("applied") and not rendered["loudness"].get("on_target"):
            manifest["warnings"].append(LOUDNESS_NOTE)
        segment = frozen.get("segment")
        if segment:
            manifest["segment"] = segment
        view = save_output(
            db, store, project_id=project_id, kind="segment_final_mp4" if segment else "final_mp4",
            timeline=timeline, file_path=target, manifest=manifest, actor=job.params.get("actor") or "estúdio",
            job_id=job.id, complete=True, snapshot_sha256=frozen["snapshot_sha256"],
        )  # fmt: skip
        return {"output_id": view.id, "_result": {"project_id": project_id, "output_id": view.id}}

    def reusable_file(ctx: StepContext, output: dict[str, Any]) -> bool:
        frozen = ctx.outputs.get("prepare")
        return bool(frozen) and _file_for(frozen, output.get("sha256")) is not None

    def reusable_published(ctx: StepContext, output: dict[str, Any]) -> bool:
        frozen = ctx.outputs.get("prepare")
        return bool(frozen) and _matches(_final_path(store, project_id, frozen), output.get("sha256"))

    return [
        Step("prepare", "Conferir a marcação de final e congelar os insumos", prepare, manual_resume=True, weight=0.3),
        Step("render", "Montar o MP4 final (720p, FFmpeg)", render, manual_resume=True, weight=8,
             reusable=reusable_file),
        Step("verify", "Conferir o MP4 (ffprobe e hash)", verify, manual_resume=True, weight=0.5,
             reusable=reusable_file),
        Step("publish", "Publicar o arquivo conferido", publish, manual_resume=True, weight=0.1,
             reusable=reusable_published),
        Step("register", "Registrar o MP4 final (nada é aprovado)", register, manual_resume=True, weight=0.1),
    ]  # fmt: skip


# ------------------------------------------------------------------ prévia da obra autoral (mesmo padrão)


def start_authored_preview(
    db: Database,
    store: MediaStore,
    project_id: str,
    actor: str,
    timeline: TimelineView,
    block_ids: list[str] | None,
    normalize_audio: bool = True,
) -> PreviewStarted:
    """Prévia da obra autoral: a chave é o snapshot de agora (+ trecho); o ``prepare`` confere de novo e congela."""
    from .outputs import preview_segment  # noqa: PLC0415

    _, segment, _ = preview_segment(timeline, block_ids, "original")  # valida o trecho já aqui
    where = f"{segment['start_us']}-{segment['end_us']}" if segment else "tudo"
    snapshot = timeline.snapshots["adaptation"]
    job, created = jobs.enqueue_job(
        db,
        kind="render_preview",
        project_id=project_id,
        input_revision=None,
        idempotency_key=f"previa-autoral:{project_id}:{snapshot}:{where}:{loudness_key(normalize_audio)}",
        params={
            "project_id": project_id, "timeline_sha256": timeline.timeline_sha256, "snapshot_sha256": snapshot,
            "audio_mode": "adaptation", "actor": actor, "block_ids": segment["block_ids"] if segment else None,
            "normalize_audio": normalize_audio,
        },
    )  # fmt: skip
    return PreviewStarted(job_id=job.id, reused=not created)


def authored_preview_steps(db: Database, store: MediaStore, settings: Settings, job: JobView) -> list[Step]:
    """``prepare`` (congela; pedido velho = ``stale_snapshot``, sem arquivo) → ``render`` (parcial, conferência dos
    arquivos, nome final) → ``register`` (idempotente pelo ``job_id``; mudança durante a montagem vai ao histórico).
    Passos locais: depois de uma interrupção voltam sozinhos para a fila (como a prévia de sempre); o ``render`` apaga
    o parcial que sobrou e monta de novo."""
    from ..exports.ffmpeg import preview_size, stream_durations  # noqa: PLC0415
    from .outputs import preview_segment  # noqa: PLC0415

    project_id = job.params["project_id"]
    snapshot = job.params["snapshot_sha256"]
    block_ids = job.params.get("block_ids") or None
    normalize_audio = job.params.get("normalize_audio", True)
    folder = store.project_dir(project_id) / "montagem" / "previas"
    partial = folder / f".{job.id}.parcial.mp4"

    def prepare(ctx: StepContext) -> dict[str, Any]:
        from .snapshot import provisional_blocks, snapshot_of  # noqa: PLC0415

        ctx.result["project_id"] = project_id
        ws = get_workspace(db, store, project_id)
        with db.read() as conn:
            timeline = build_timeline(conn, ws, store)
            current, doc = snapshot_of(conn, ws, timeline, "adaptation")
        if current != snapshot:
            raise InvalidOperation(
                "A montagem mudou depois do pedido: nada foi montado. Peça a prévia de novo.",
                code="stale_snapshot",
            )
        view, segment, _ = preview_segment(timeline, block_ids, "original")
        silent = [
            c.block_position for c in view.clips
            if not (c.status in USABLE_STATUSES and c.has_generated_audio and c.audio_policy == "preserve")
        ]  # fmt: skip
        frozen_files = approved_files(clip_files(db, store, view), doc)  # F2-I1
        slim = {"outputs": [], "final": None}
        return {
            "snapshot_sha256": current,
            "snapshot": doc,
            "timeline": timeline.model_copy(update=slim).model_dump(mode="json"),
            "view": view.model_copy(update=slim).model_dump(mode="json"),
            "segment": segment,
            "silent": silent,
            "files": frozen_files,
            "source": None,
            "size": list(preview_size(None, None)),
            "provisional_blocks": provisional_blocks(doc),
        }  # fmt: skip

    def render(ctx: StepContext) -> dict[str, Any]:
        frozen = ctx.outputs.get("prepare")
        if not frozen:
            raise InvalidOperation(RESUME_MESSAGE, code="resume_required")
        ctx.result["project_id"] = project_id
        _drop(partial)
        changed = _files_changed(frozen)
        if changed:
            raise InvalidOperation(
                "Um arquivo usado mudou no disco antes da montagem: nada foi registrado. Peça a prévia de novo.",
                code="input_changed", changed=changed,
            )  # fmt: skip
        ffmpeg = find_ffmpeg(settings)
        if ffmpeg is None:
            raise InvalidOperation(
                "O FFmpeg não foi encontrado: sem ele não há prévia.", code="ffmpeg_missing"
            )
        view = TimelineView.model_validate(frozen["view"])
        files = {rid: Path(info["path"]) for rid, info in frozen["files"].items()}
        segment = frozen["segment"]
        where = (
            f"-blocos-{segment['block_positions'][0]:02d}-{segment['block_positions'][-1]:02d}"
            if segment
            else ""
        )
        name = f"previa{'' if view.complete else '-incompleta'}-autoral{where}-{snapshot[:8]}.mp4"
        target = folder / name
        ctx.progress(0.1, "Montando a prévia com o FFmpeg…", force=True)
        try:
            loudness = render_montage(
                ffmpeg, view, None, False, files, tuple(frozen["size"]), partial, cancel=ctx.cancelled,
                audio_mode=montage_mode(view, "adaptation"), profile="preview", normalize_audio=normalize_audio,
            )  # fmt: skip
            changed = _files_changed(frozen)
            if changed:
                raise InvalidOperation(
                    "Um arquivo usado mudou no disco durante a montagem: a prévia foi descartada.",
                    code="input_changed", changed=changed,
                )  # fmt: skip
            partial.replace(target)
        except Exception:
            _drop(partial)  # cancelada, falhou ou insumo trocado: não fica arquivo
            raise
        ffprobe = find_ffprobe(settings)
        measured = stream_durations(ffprobe, target) if ffprobe else {"video_us": None, "audio_us": None}
        return {
            "file": name, "sha256": _sha256(target), "measured": measured, "complete": view.complete,
            "loudness": loudness,
        }  # fmt: skip

    def register(ctx: StepContext) -> dict[str, Any]:
        from .snapshot import SNAPSHOT_VERSION  # noqa: PLC0415

        frozen = ctx.outputs.get("prepare")
        rendered = ctx.outputs.get("render")
        if not frozen or not rendered:
            raise InvalidOperation(RESUME_MESSAGE, code="resume_required")
        with db.read() as conn:
            existing = conn.execute(
                "SELECT id FROM assembly_outputs WHERE job_id = ? AND snapshot_sha256 IS NOT NULL", (job.id,)
            ).fetchone()
        if existing is not None:
            return {
                "output_id": existing["id"],
                "_result": {"project_id": project_id, "output_id": existing["id"]},
            }
        target = folder / rendered["file"]
        if not _matches(target, rendered["sha256"]):
            raise InvalidOperation(
                "A prévia montada não está mais lá (ou mudou): peça a prévia de novo.", code="resume_required"
            )
        changed = _check_snapshot(db, store, project_id, {"audio_mode": "adaptation"}) != snapshot
        timeline = TimelineView.model_validate(frozen["timeline"])
        view = TimelineView.model_validate(frozen["view"])
        manifest = {
            "file_name": rendered["file"],
            "size": {"width": frozen["size"][0], "height": frozen["size"][1]},
            "measured": rendered["measured"],
            "loudness": rendered.get("loudness"),
            "expected_duration_us": view.duration_us,
            "complete": view.complete,
            "audio_mode": "adaptation",
            "audio_label": AUTHORED_AUDIO_LABEL,
            "origin_kind": "autoral",
            "original_audio_used": False,
            "segment": frozen["segment"],
            "silent_blocks": frozen["silent"],
            "issues": [i.message for i in view.issues if i.severity in ("conflict", "warning")],
            "speech_notes": (frozen["segment"] or {}).get("speech_notes", []),
            "snapshot_version": SNAPSHOT_VERSION,
            "snapshot": frozen["snapshot"],
            "provisional_blocks": frozen["provisional_blocks"],
            "inputs": {rid: info["sha256"] for rid, info in frozen["files"].items()},
            "changed_during_render": changed,
            "clips": [
                {"block_id": c.block_id, "result_id": c.result_id, "status": c.status, "audio_policy": c.audio_policy,
                 "generated_audio_used": c.has_generated_audio and c.status in USABLE_STATUSES
                 and c.audio_policy == "preserve"}
                for c in view.clips
            ],
        }  # fmt: skip
        saved = save_output(
            db, store, project_id=project_id, kind="preview", timeline=timeline, file_path=target, manifest=manifest,
            actor=job.params.get("actor") or "estúdio", job_id=job.id, complete=view.complete,
            snapshot_sha256=snapshot,
        )  # fmt: skip
        return {"output_id": saved.id, "_result": {"project_id": project_id, "output_id": saved.id}}

    return [
        Step("prepare", "Conferir a montagem e congelar os insumos", prepare, weight=0.3),
        Step("render", "Montar a prévia (FFmpeg, áudio dos próprios clipes)", render, weight=5),
        Step("register", "Registrar a prévia (nada é aprovado)", register, weight=0.2),
    ]
