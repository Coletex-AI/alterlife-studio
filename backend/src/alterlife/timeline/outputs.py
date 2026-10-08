"""Saídas da montagem (etapa 6): prévia MP4 (tarefa em segundo plano), pacote CapCut e a marcação de final.

Cada saída guarda o hash da linha do tempo usada; a interface mostra se ainda é a atual. Saída feita com algo
faltando se chama “prévia incompleta”. Marcar como final exige linha do tempo completa e todas as falas aprovadas.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.assembly import (
    PREVIEW_AUDIO_LABELS,
    USABLE_STATUSES,
    AssemblyOutputView,
    Eligibility,
    FinalizeRequest,
    PackageCheck,
    PreviewRequest,
    PreviewStarted,
    TimelineView,
    final_blockers_for,
    unheard_in_mode,
)
from ..domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict
from ..domain.timecode import format_seconds_ptbr
from ..exports import capcut
from ..exports.ffmpeg import loudness_key
from ..exports.storyboard import slugify, srt_text
from ..jobs import service as jobs
from ..jobs.process import run_process
from ..media.compat import media_file
from ..media.probe import find_ffmpeg
from ..production.flow import recheck_media, result_file
from ..projects.service import get_workspace
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from . import edits
from .service import build_timeline, get_timeline, original_media, output_view

KIND_RENDER_PREVIEW = "render_preview"
MAX_PACKAGE_BYTES = 2 * 1024 * 1024 * 1024


def clip_files(db: Database, store: MediaStore, timeline: TimelineView) -> dict[str, Path]:
    """Arquivo de cada resultado usado. A linha do tempo já tira do caminho o que está ausente; se um arquivo some
    depois disso, a montagem para em vez de sair com preto no lugar e o rótulo errado."""
    found: dict[str, Path] = {}
    for clip in timeline.clips:
        if clip.result_id and clip.status in USABLE_STATUSES:
            try:
                found[clip.result_id] = result_file(db, store, clip.result_id)[0]
            except DomainError as exc:
                raise InvalidOperation(
                    f"Bloco {clip.block_position:02d}: o arquivo aprovado sumiu durante a montagem. "
                    "Recarregue a página e confira a linha do tempo.",
                    code="file_missing",
                ) from exc
    return found


def recheck_approved(db: Database, store: MediaStore, settings: Settings, project_id: str) -> None:
    """Vídeo aprovado que não pôde ser conferido na importação é conferido de novo antes de montar."""
    with db.read() as conn:
        ids = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM generation_results WHERE project_id = ? AND status = 'approved' "
                "AND media_kind = 'video' AND media_check = 'unchecked'",
                (project_id,),
            )
        ]
    for result_id in ids:
        recheck_media(db, store, settings, result_id)


def source_file(db: Database, store: MediaStore, timeline: TimelineView) -> Path:
    try:
        return media_file(db, store, str(timeline.audio_source["media_id"]))[0]
    except DomainError as exc:
        raise InvalidOperation(
            "O vídeo original (fonte do áudio) não está acessível.", code="media_missing"
        ) from exc


def save_output(
    db: Database,
    store: MediaStore,
    *,
    project_id: str,
    kind: str,
    timeline: TimelineView,
    file_path: Path | None,
    manifest: dict[str, Any],
    actor: str,
    job_id: str | None = None,
    complete: bool | None = None,
    snapshot_sha256: str | None = None,
) -> AssemblyOutputView:
    output_id = str(uuid.uuid4())
    now = utc_now()
    manifest = {**manifest, "speech_sha256": timeline.speech_sha256}
    relative = sha = size = None
    if file_path is not None:
        project_dir = store.project_dir(project_id)
        relative = file_path.relative_to(project_dir).as_posix()
        data_hash = hashlib.sha256()
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                data_hash.update(chunk)
        sha = data_hash.hexdigest()
        size = file_path.stat().st_size
    if complete is None:
        complete = timeline.complete if kind in ("preview", "capcut") else True
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, "
            "relative_path, sha256, size_bytes, job_id, actor, created_at, snapshot_sha256) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (output_id, project_id, kind, int(complete), timeline.timeline_sha256, dumps(manifest), relative, sha,
             size, job_id, actor, now, snapshot_sha256),
        )  # fmt: skip
        row = conn.execute("SELECT * FROM assembly_outputs WHERE id = ?", (output_id,)).fetchone()
        # F2-20: a saída de um trecho acabou de sair do snapshot do trecho de agora (não do projeto inteiro).
        segment = manifest.get("segment") or {}
        snapshots_now = (
            {manifest.get("audio_mode") or "original": snapshot_sha256}
            if kind in ("segment_final", "segment_final_mp4") and snapshot_sha256
            else timeline.snapshots
        )
        view = output_view(row, timeline.timeline_sha256, timeline.speech_sha256, snapshots_now)
        positions = segment.get("block_positions") or []
        where = f"{positions[0]:02d}–{positions[-1]:02d}" if positions else ""
        summary = {
            "preview": f"Prévia MP4 montada ({view.label}). Nada foi gerado: só o que já estava aprovado.",
            "capcut": f"Pacote para o CapCut montado ({view.label}); não é um projeto do CapCut.",
            "final": "Montagem marcada como final: todos os blocos com cena aprovada e todas as falas revisadas.",
            "final_mp4": f"MP4 final registrado ({view.label}), conferido por ffprobe. Nada foi gerado por modelo.",
            "segment_final": f"Trecho {where} marcado como final: blocos do trecho sem conflito e falas do trecho "
            "aprovadas"
            + (
                f"; áudio original em silêncio a partir de {format_seconds_ptbr(segment['tail_silence_from_us'])} s "
                f"({len(segment.get('silenced_speech') or [])} fala(s) fora do trecho) — motivo: {segment.get('note')}"
                if segment.get("tail_silence_from_us") is not None
                else ""
            )
            + ".",
            "segment_final_mp4": f"MP4 final do trecho {where} registrado ({view.label}), conferido por ffprobe. "
            "Nada foi gerado por modelo.",
        }[kind]
        record_history(
            conn, project_id, f"assembly_{kind}", summary, actor,
            subject_type="assembly_output", subject_id=output_id,
            details={"timeline_sha256": timeline.timeline_sha256, "complete": complete, "sha256": sha,
                     **({"segment": segment, "actor_kind": manifest.get("actor_kind"), "snapshot_sha256": snapshot_sha256}
                        if segment and kind in ("segment_final", "segment_final_mp4") else {})},
            now=now,
        )  # fmt: skip
    return view


# ------------------------------------------------------------------ prévia


def edge_speech_notes(timeline: TimelineView, start_us: int, end_us: int, audio_mode: str) -> list[str]:
    """Falas que começam antes do trecho ou terminam depois dele: a prévia isolada explica o que acontece com elas."""
    notes = []
    for item in timeline.speech_items:
        if not (item.start_us < end_us and item.end_us > start_us):
            continue
        quote = f"“{item.text}”"
        where = f"{format_seconds_ptbr(item.start_us)}–{format_seconds_ptbr(item.end_us)} s"
        if item.start_us < start_us:
            gap = format_seconds_ptbr(start_us - item.start_us)
            notes.append(
                f"A fala {quote} ({where}) começa {gap} s antes deste trecho: "
                + ("com o áudio original, a prévia isolada a mostra cortada no começo (o texto e o tempo originais "
                   "não mudam)." if audio_mode == "original" else
                   "no modo adaptação, a voz entra no bloco que gera a fala (o dono, onde fica a maior parte).")
            )  # fmt: skip
        if item.end_us > end_us:
            gap = format_seconds_ptbr(item.end_us - end_us)
            notes.append(
                f"A fala {quote} ({where}) continua {gap} s depois deste trecho: "
                + ("com o áudio original, a prévia isolada a corta no fim (o texto e o tempo originais não mudam)."
                   if audio_mode == "original" else
                   "no modo adaptação, a voz é a do bloco que gera a fala (o dono, onde fica a maior parte).")
            )  # fmt: skip
    return notes


def preview_segment(
    timeline: TimelineView, block_ids: list[str] | None, audio_mode: str = "original"
) -> tuple[TimelineView, dict[str, Any] | None, list[int]]:
    """Linha do tempo da prévia: inteira ou só um trecho de blocos vizinhos (tempos a partir de zero).

    Devolve também os blocos sem áudio da adaptação (modo ``adaptation``): eles ficam em silêncio e a prévia é
    rotulada incompleta. No modo adaptação o aviso de "dupla voz" não se aplica (não há áudio original).
    """
    clips = sorted(timeline.clips, key=lambda c: c.timeline_start_us)
    segment = None
    if block_ids:
        wanted = set(block_ids)
        unknown = wanted - {c.block_id for c in clips}
        if unknown:
            raise InvalidOperation(
                "Bloco inexistente neste projeto.", code="unknown_block", blocks=sorted(unknown)
            )
        picked = [i for i, c in enumerate(clips) if c.block_id in wanted]
        chosen = [clips[i] for i in picked]
        gaps = any(a.timeline_end_us != b.timeline_start_us for a, b in zip(chosen, chosen[1:], strict=False))
        if picked != list(range(picked[0], picked[-1] + 1)) or gaps:
            raise InvalidOperation(
                "O trecho precisa ser de blocos vizinhos, sem buraco entre eles.",
                code="segment_not_contiguous",
            )
        start, end = chosen[0].timeline_start_us, chosen[-1].timeline_end_us
        clips = [
            c.model_copy(update={"timeline_start_us": c.timeline_start_us - start, "timeline_end_us": c.timeline_end_us - start})
            for c in chosen
        ]  # fmt: skip
        segment = {
            "start_us": start, "end_us": end, "block_ids": [c.block_id for c in chosen],
            "block_positions": [c.block_position for c in chosen],
            "speech_notes": edge_speech_notes(timeline, start, end, audio_mode),
        }  # fmt: skip
    ids = {c.block_id for c in clips}
    issues = [
        i for i in timeline.issues
        if (i.block_id in ids or (segment is None and i.block_id is None))
        and not (audio_mode == "adaptation" and i.kind == "double_voice")
        and not unheard_in_mode(i, timeline.clips, audio_mode)
    ]  # fmt: skip
    silent = (
        [c.block_position for c in clips if not (c.status in USABLE_STATUSES and c.has_generated_audio)]
        if audio_mode == "adaptation"
        else []
    )
    complete = (
        bool(clips)
        and all(c.status in USABLE_STATUSES for c in clips)
        and not any(i.severity in ("conflict", "warning") for i in issues)
        and not silent
    )
    duration = (segment["end_us"] - segment["start_us"]) if segment else timeline.duration_us
    view = timeline.model_copy(
        update={"clips": clips, "issues": issues, "duration_us": duration, "complete": complete}
    )
    return view, segment, silent


def start_preview(
    db: Database, store: MediaStore, project_id: str, actor: str, request: PreviewRequest | None = None
) -> PreviewStarted:
    """Põe a prévia na fila. A mesma linha do tempo (e modo e trecho) reaproveita a tarefa que já existe."""
    request = request or PreviewRequest()
    timeline = get_timeline(db, store, project_id)
    if timeline.origin_kind == "autoral":  # Fase 2: áudio dos próprios clipes; não há áudio original
        from .final_export import start_authored_preview  # noqa: PLC0415

        if "audio_mode" in request.model_fields_set and request.audio_mode != "adaptation":
            raise InvalidOperation(
                "Na obra autoral o áudio é o dos próprios clipes (não há áudio original).", code="audio_mode_mismatch"
            )
        return start_authored_preview(
            db, store, project_id, actor, timeline, request.block_ids, normalize_audio=request.normalize_audio
        )
    _, segment, _ = preview_segment(
        timeline, request.block_ids, request.audio_mode
    )  # valida o trecho já aqui
    where = f"{segment['start_us']}-{segment['end_us']}" if segment else "tudo"
    job, created = jobs.enqueue_job(
        db,
        kind=KIND_RENDER_PREVIEW,
        project_id=project_id,
        input_revision=None,
        idempotency_key=(
            f"previa:{project_id}:{timeline.timeline_sha256}:{request.audio_mode}:{where}"
            f":{loudness_key(request.normalize_audio)}"
        ),
        params={
            "project_id": project_id, "timeline_sha256": timeline.timeline_sha256, "actor": actor,
            "audio_mode": request.audio_mode, "block_ids": segment["block_ids"] if segment else None,
            "normalize_audio": request.normalize_audio,
        },
    )  # fmt: skip
    return PreviewStarted(job_id=job.id, reused=not created)


def render_preview_now(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    *,
    cancel=None,
    progress=None,
    audio_mode: str = "original",
    block_ids: list[str] | None = None,
    normalize_audio: bool = True,
) -> tuple[TimelineView, Path, dict[str, Any]]:
    """Monta a prévia com a linha do tempo atual e devolve (linha do tempo inteira, arquivo, manifesto)."""
    from ..exports.ffmpeg import preview_size, render_preview, stream_durations
    from ..media.probe import find_ffprobe

    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        raise InvalidOperation("O FFmpeg não foi encontrado: sem ele não há prévia.", code="ffmpeg_missing")
    recheck_approved(db, store, settings, project_id)
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
    view, segment, silent = preview_segment(timeline, block_ids, audio_mode)
    original = original_media(ws)
    source = source_file(db, store, timeline)
    files = clip_files(db, store, view)
    size = preview_size(original.width, original.height)
    folder = store.project_dir(project_id) / "montagem" / "previas"
    mode = "-adaptacao" if audio_mode == "adaptation" else ""
    where = (
        f"-blocos-{segment['block_positions'][0]:02d}-{segment['block_positions'][-1]:02d}" if segment else ""
    )
    name = f"previa{'' if view.complete else '-incompleta'}{mode}{where}-{timeline.timeline_sha256[:8]}.mp4"
    partial = folder / f".{uuid.uuid4().hex}.parcial.mp4"
    if progress:
        progress(0.1, "Montando a prévia com o FFmpeg…")
    try:
        loudness = render_preview(
            ffmpeg, view, source, original.audio_codec is not None, files, size, partial, cancel=cancel,
            audio_mode=audio_mode, source_offset_us=segment["start_us"] if segment else 0,
            normalize_audio=normalize_audio,
        )  # fmt: skip
        target = folder / name
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    ffprobe = find_ffprobe(settings)
    measured = stream_durations(ffprobe, target) if ffprobe else {"video_us": None, "audio_us": None}
    manifest = {
        "file_name": name,
        "size": {"width": size[0], "height": size[1]},
        "measured": measured,
        "loudness": loudness,
        "expected_duration_us": view.duration_us,
        "complete": view.complete,
        "audio_mode": audio_mode,
        "audio_label": PREVIEW_AUDIO_LABELS[audio_mode],
        "original_audio_used": audio_mode == "original" and original.audio_codec is not None,
        "segment": segment,
        "silent_blocks": silent,
        "issues": [i.message for i in view.issues if i.severity in ("conflict", "warning")]
        + [f"Bloco {p:02d}: sem áudio da adaptação (silêncio na prévia)." for p in silent],
        "speech_notes": (segment or {}).get("speech_notes", []),
        "clips": [
            {
                "block_id": c.block_id,
                "result_id": c.result_id,
                "status": c.status,
                "audio_policy": c.audio_policy,
                "generated_audio_used": c.has_generated_audio
                and c.status in USABLE_STATUSES
                and (audio_mode == "adaptation" or c.audio_policy == "generated"),
            }
            for c in view.clips
        ],
    }
    return timeline, target, manifest


# ------------------------------------------------------------------ pacote CapCut


def _extract_audio(settings: Settings, source: Path, out: Path) -> tuple[Path | None, str]:
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return None, "FFmpeg não encontrado; use o áudio do vídeo original"
    out.parent.mkdir(parents=True, exist_ok=True)
    run = run_process(
        [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(source),
         "-map", "0:a:0", "-vn", "-sn", "-dn", "-c:a", "aac", "-b:a", "192k", str(out)],
        timeout_s=600,
    )  # fmt: skip
    if run.returncode != 0 or not out.is_file():
        return None, "o FFmpeg não extraiu o áudio; use o áudio do vídeo original"
    return out, "áudio do vídeo original, convertido para AAC sem corte"


def build_capcut_package(
    db: Database, store: MediaStore, settings: Settings, project_id: str, actor: str
) -> AssemblyOutputView:
    recheck_approved(db, store, settings, project_id)
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
    authored = timeline.origin_kind == "autoral"
    files = clip_files(db, store, timeline)
    folder = store.project_dir(project_id) / "montagem" / "capcut"
    work = folder / f".{uuid.uuid4().hex}"
    try:
        if authored:  # Fase 2: sem vídeo original; o som está nos próprios clipes
            audio, note, aspect = None, capcut.AUTHORED_AUDIO_NOTE, "9:16"
        else:
            original = original_media(ws)
            source = source_file(db, store, timeline)
            audio, note = (None, "o vídeo original não tem áudio")
            if original.audio_codec is not None:
                audio, note = _extract_audio(settings, source, work / "audio.m4a")
            aspect = (
                f"{original.width}×{original.height}" if original.width and original.height else "do original"
            )
            if original.width and original.height and original.width * 16 == original.height * 9:
                aspect = "9:16"
        data, manifest = capcut.package_bytes(
            project_name=ws.project.name, timeline=timeline, clip_files=files, audio_file=audio,
            audio_note=note, srt=srt_text(edits.montage_workspace(ws, timeline.clips) if authored else ws),
            aspect=aspect, authored=authored,
        )  # fmt: skip
        if len(data) > MAX_PACKAGE_BYTES:
            raise InvalidOperation("O pacote passou de 2 GB.", code="package_too_large")
        state = "" if timeline.complete else "-previa-incompleta"
        name = f"capcut-{slugify(ws.project.name)}{state}-{timeline.timeline_sha256[:8]}.zip"
        target = folder / name
        folder.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    manifest_summary = {
        "file_name": name,
        "complete": timeline.complete,
        "clips": len([c for c in manifest["clips"] if c["file"]]),
        "audio": manifest["audio"]["packaged"],
        "measured": {},
    }
    snapshot = None
    if authored:  # saída da obra autoral: validade pelo snapshot (Contrato 3)
        from .snapshot import SNAPSHOT_VERSION  # noqa: PLC0415

        snapshot = timeline.snapshots.get("adaptation")
        manifest_summary.update(
            audio_mode="adaptation", origin_kind="autoral", audio_note=note, snapshot_version=SNAPSHOT_VERSION
        )
    return save_output(
        db, store, project_id=project_id, kind="capcut", timeline=timeline, file_path=target,
        manifest=manifest_summary, actor=actor, snapshot_sha256=snapshot,
    )  # fmt: skip


def verify_capcut_package(
    db: Database, store: MediaStore, project_id: str, data: bytes | Path
) -> PackageCheck:
    """Confere um pacote trazido de volta contra a linha do tempo atual. Não grava nada."""
    if (len(data) if isinstance(data, bytes) else data.stat().st_size) == 0:
        raise InvalidOperation("Arquivo vazio.", code="empty_file")
    return capcut.check_package(data, get_timeline(db, store, project_id))


# ------------------------------------------------------------------ final e arquivos


def finalize(
    db: Database,
    store: MediaStore,
    project_id: str,
    request: FinalizeRequest,
    actor: str,
    actor_kind: str = "human",
) -> AssemblyOutputView:
    """Marcação nova (Fase 2, MF3), em todo projeto: grava o snapshot de agora e o modo de áudio. Na obra autoral,
    exige confirmar exatamente as emendas novas. Quem marca (pessoa ou agente delegado) fica registrado (D-F2-5)."""
    from .snapshot import SNAPSHOT_VERSION, provisional_blocks, snapshot_of  # noqa: PLC0415

    if not actor.strip():
        raise InvalidOperation("Decisões precisam identificar quem decidiu.")
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        if timeline.timeline_sha256 != request.expected_timeline_sha256:
            raise RevisionConflict(
                "A linha do tempo mudou desde que você a viu. Nada foi marcado; confira de novo.",
                current=timeline.timeline_sha256,
            )
        blockers = final_blockers_for(timeline, request.audio_mode or timeline.default_audio_mode)
        if blockers:
            raise InvalidOperation(
                "Ainda não dá para marcar como final: " + " ".join(blockers),
                code="not_final",
                blockers=blockers,
            )
        junctions = sorted(j.key for j in timeline.new_junctions)
        if sorted(request.acknowledged_junctions) != junctions:
            raise InvalidOperation(
                "Confirme as emendas novas antes de marcar como final: "
                + ("; ".join(j.message for j in timeline.new_junctions) or "a lista confirmada não é a atual."),
                code="junctions_not_confirmed",
                junctions=junctions,
            )
        mode = request.audio_mode or timeline.default_audio_mode
        if timeline.origin_kind == "autoral" and mode != "adaptation":
            raise InvalidOperation(
                "Na obra autoral o áudio é o dos próprios clipes (não há áudio original).", code="audio_mode_mismatch"
            )
        snapshot, doc = snapshot_of(conn, ws, timeline, mode)
    manifest = {
        "file_name": None,
        "clips": [
            {"block_id": c.block_id, "block_revision": c.block_revision, "result_id": c.result_id,
             "timeline_start_us": c.timeline_start_us, "timeline_end_us": c.timeline_end_us,
             "audio_policy": c.audio_policy, "fill_mode": c.fill_mode}
            for c in timeline.clips
        ],
        "speech": timeline.speech,
        "measured": {},
        "audio_mode": mode,
        "origin_kind": timeline.origin_kind,
        "actor_kind": "agent" if actor_kind == "agent" else "human",
        "snapshot_version": SNAPSHOT_VERSION,
        "snapshot": doc,
        "acknowledged_junctions": junctions,
        "provisional_blocks": provisional_blocks(doc),
    }  # fmt: skip
    return save_output(
        db, store, project_id=project_id, kind="final", timeline=timeline, file_path=None,
        manifest=manifest, actor=actor, snapshot_sha256=snapshot,
    )  # fmt: skip


def export_eligibility(db: Database, store: MediaStore, project_id: str, audio_mode: str | None) -> Eligibility:
    """MF3: o MP4 novo só sai de uma marcação NOVA cujo snapshot é o de agora, sem bloqueios e no mesmo modo de
    áudio. Marcação anterior à 0034 nunca libera, mesmo que a regra antiga ainda a mostre como atual.

    R-MF-9 (montagem fina): vale a marcação nova **mais recente cujo snapshot é o de agora no modo pedido** — depois de
    A → B (marcada) → A, a marcação de A volta a liberar. Sem nenhuma assim, a resposta é a de antes, pela mais recente.
    Os bloqueios de agora continuam conferidos; o ``prepare`` confere tudo de novo."""
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        marks = conn.execute(
            "SELECT * FROM assembly_outputs WHERE project_id = ? AND kind = 'final' ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
    mode = audio_mode or timeline.default_audio_mode
    compatible = next(
        (m for m in marks if m["snapshot_sha256"] and m["snapshot_sha256"] == timeline.snapshots.get(mode)
         and (json.loads(m["manifest_json"]).get("audio_mode") or "original") == mode),
        None,
    )  # fmt: skip
    row = compatible if compatible is not None else (marks[0] if marks else None)
    if row is None:
        return Eligibility(ok=False, code="not_final", message="Marque a montagem como final antes de exportar.")
    if row["snapshot_sha256"] is None:
        return Eligibility(
            ok=False, code="final_mark_legacy", final_id=row["id"],
            message="A marcação de final é anterior à conferência completa: marque como final de novo (as aprovações "
            "de agora são conferidas) antes de exportar o MP4.",
        )  # fmt: skip
    marked_mode = json.loads(row["manifest_json"]).get("audio_mode") or "original"
    if marked_mode != mode:
        return Eligibility(
            ok=False, code="audio_mode_mismatch", final_id=row["id"],
            message=f"A marcação de final é no modo de áudio “{marked_mode}”; o pedido é “{mode}”. Marque de novo.",
        )  # fmt: skip
    if timeline.snapshots.get(mode) != row["snapshot_sha256"]:
        return Eligibility(
            ok=False, code="stale_snapshot", final_id=row["id"],
            message="A montagem mudou depois da marcação de final (aprovação, vídeo, ordem, duração, áudio ou "
            "decisão): confira e marque como final de novo.",
        )  # fmt: skip
    if blockers := final_blockers_for(timeline, mode):
        return Eligibility(
            ok=False, code="not_final", final_id=row["id"], blockers=blockers,
            message="Ainda há bloqueios: " + " ".join(blockers),
        )  # fmt: skip
    return Eligibility(ok=True, final_id=row["id"], message="Pode exportar o MP4 final.")


def output_file(db: Database, store: MediaStore, output_id: str) -> tuple[Path, str, str]:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM assembly_outputs WHERE id = ?", (output_id,)).fetchone()
    if row is None:
        raise NotFound("Saída não encontrada.", output_id=output_id)
    if row["relative_path"] is None:
        raise NotFound("Esta saída não tem arquivo.", code="file_missing")
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=row["relative_path"], linked_root=None
    )
    if not path.is_file():
        raise NotFound("Arquivo da saída ausente.", code="file_missing")
    mime = "video/mp4" if row["kind"] in ("preview", "final_mp4", "segment_final_mp4") else "application/zip"
    return path, mime, json.loads(row["manifest_json"]).get("file_name") or path.name


def output_delivery(
    db: Database, store: MediaStore, settings: Settings, output_id: str
) -> tuple[Path, str, str, bool]:
    """(arquivo a servir, mime, nome, é cópia temporária). Saída com snapshot (MF-P3-C): os bytes são conferidos contra
    o SHA-256 registrado numa cópia privada, e é ESSA cópia que é servida (inteira, ``Range``, ``HEAD`` ou condicional);
    bytes trocados ou ilegíveis não saem. Saída sem snapshot (D-F2-4): como antes, direto do arquivo."""
    from .file_integrity import clean_stale_copies, verified_copy  # noqa: PLC0415

    path, mime, name = output_file(db, store, output_id)
    with db.read() as conn:
        row = conn.execute(
            "SELECT snapshot_sha256, sha256, size_bytes FROM assembly_outputs WHERE id = ?", (output_id,)
        ).fetchone()
    if not row["snapshot_sha256"]:
        return path, mime, name, False
    folder = settings.data_dir / "tmp" / "entregas"
    clean_stale_copies(folder)
    return verified_copy(path, row["size_bytes"], row["sha256"], folder), mime, name, True
