"""Gravação e leitura das análises.

- Projeto novo (modo ``initial``): blocos, falas e frames entram no projeto como **precisa revisar**, numa só
  transação, junto com as camadas da análise. Nada é aprovado.
- Projeto com conteúdo (modo ``proposal``): só as camadas da análise são gravadas; blocos, falas, frames,
  revisões e aprovações do projeto não mudam. Frames podem ser adotados depois, um a um.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from ..domain.analysis import (
    AnalysisBoundaryView,
    AnalysisFrameView,
    AnalysisPointView,
    AnalysisRunSummary,
    AnalysisRunView,
    AnalysisSegmentView,
)
from ..domain.errors import InvalidOperation, NotFound
from ..domain.models import BoundaryKind, ReviewState
from ..storage.database import Database, dumps, utc_now
from ..storage.media import MediaStore, safe_join


def _s(us: int) -> str:
    return f"{us / 1_000_000:.2f}".replace(".", ",")


def describe_boundary(boundary: dict[str, Any]) -> str:
    parts = []
    for e in boundary.get("evidence", []):
        kind = e.get("kind")
        if kind == "visual_change":
            if e.get("transition") == "gradual":
                a, b = e["window_us"]
                parts.append(f"transição gradual de {_s(a)} a {_s(b)} s")
            else:
                parts.append(f"corte visual em {_s(e['time_us'])} s")
        elif kind == "moved_out_of_speech":
            parts.append(f"levado {_s(abs(e['shift_us']))} s para fora da fala ({e['to']})")
        elif kind == "crosses_speech":
            a, b = e["speech_us"]
            parts.append(f"a fala de {_s(a)} a {_s(b)} s atravessa este limite")
        elif kind == "speech_gap":
            a, b = e["gap_us"]
            parts.append(f"intervalo entre falas ({_s(a)}–{_s(b)} s)")
        elif kind == "pause":
            a, b = e["pause_us"]
            parts.append(f"pausa no áudio ({_s(a)}–{_s(b)} s)")
        elif kind == "regular_split":
            parts.append("divisão regular, sem pista")
    return "; ".join(parts) or boundary.get("method", "")


def _title(start: int, end: int, segments: list[dict[str, Any]]) -> str:
    for seg in segments:
        if seg["start_us"] < end and seg["end_us"] > start:
            words = seg["text"].split()
            snippet = " ".join(words[:6]) + ("…" if len(words) > 6 else "")
            return f"“{snippet}”"[:120]
    return "Trecho sem fala"


def speech_method_text(method: dict[str, Any]) -> str:
    model = method.get("model")
    model_text = f"Whisper {model}" if model else "modelo padrão da ferramenta"
    return f"{method.get('tool', 'TVideo')} · {model_text} · {method.get('function', '')} (análise local)".strip()


def save_analysis(
    db: Database,
    store: MediaStore,
    *,
    project_id: str,
    media_id: str,
    job_id: str,
    mode: str,
    params: dict[str, Any],
    media: dict[str, Any],
    speech: dict[str, Any],
    audio: dict[str, Any],
    visual: dict[str, Any],
    plan: dict[str, Any],
    frames: list[dict[str, Any]],
    points: list[dict[str, Any]],
    limitations: list[str],
    timings: dict[str, Any],
    actor: str,
) -> dict[str, Any]:
    run_id = str(uuid.uuid4())
    now = utc_now()
    segments = speech.get("segments", []) if speech.get("available") else []
    with db.transaction() as conn:
        has_content = bool(
            conn.execute(
                "SELECT 1 FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 UNION ALL "
                "SELECT 1 FROM transcript_segments WHERE project_id = ? AND deleted = 0 LIMIT 1",
                (project_id, project_id),
            ).fetchone()
        )
        if mode == "initial" and has_content:
            mode = "proposal"
            limitations = [
                *limitations,
                "O projeto já tinha conteúdo quando a análise terminou: ela ficou como proposta.",
            ]
        conn.execute(
            "INSERT INTO analysis_runs (id, project_id, job_id, source_media_id, mode, params_json, media_json, "
            "speech_json, audio_json, visual_json, blocks_json, limitations_json, comparison_json, timings_json, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
            (
                run_id,
                project_id,
                job_id,
                media_id,
                mode,
                dumps(params),
                dumps(media),
                dumps({k: v for k, v in speech.items() if k != "segments"}),
                dumps(audio),
                dumps(visual),
                dumps(plan),
                dumps(limitations),
                dumps(timings),
                now,
            ),
        )
        asset_by_block: dict[int, str] = {}
        for frame in frames:
            frame_id = str(uuid.uuid4())
            asset_id = None
            if mode == "initial":
                asset_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO assets (id, project_id, import_id, kind, variant, storage, relative_path, sha256, "
                    "size_bytes, source_media_id, source_time_us, width, height, mime_type, availability, "
                    "provenance_json, revision, created_at) VALUES (?, ?, NULL, 'observed_frame', NULL, 'project', ?, ?, "
                    "?, ?, ?, ?, ?, 'image/jpeg', 'available', ?, 1, ?)",
                    (
                        asset_id,
                        project_id,
                        frame["relative_path"],
                        frame["sha256"],
                        frame["size_bytes"],
                        media_id,
                        frame["time_us"],
                        frame.get("width"),
                        frame.get("height"),
                        dumps(
                            {
                                "kind": "observed_frame",
                                "observed_in_final_video": True,
                                "original_anchor_image": False,
                                "analysis_run_id": run_id,
                                "reasons": frame["reasons"],
                                "measures": frame["measures"],
                            }
                        ),
                        now,
                    ),
                )
                if frame.get("block_position") is not None:
                    asset_by_block[frame["block_position"]] = asset_id
            conn.execute(
                "INSERT INTO analysis_frames (id, run_id, time_us, reasons_json, measures_json, group_index, "
                "block_position, relative_path, sha256, size_bytes, width, height, asset_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    frame_id,
                    run_id,
                    frame["time_us"],
                    dumps(frame["reasons"]),
                    dumps(frame["measures"]),
                    frame["group"],
                    frame.get("block_position"),
                    frame["relative_path"],
                    frame["sha256"],
                    frame["size_bytes"],
                    frame.get("width"),
                    frame.get("height"),
                    asset_id,
                ),
            )
        for position, boundary in enumerate(plan["boundaries"], start=1):
            conn.execute(
                "INSERT INTO analysis_boundaries (run_id, position, time_us, method, crosses_speech, evidence_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    position,
                    boundary["time_us"],
                    boundary["method"],
                    int(boundary["crosses_speech"]),
                    dumps(boundary["evidence"]),
                ),  # fmt: skip
            )
        for position, point in enumerate(points, start=1):
            conn.execute(
                "INSERT INTO analysis_points (run_id, position, kind, level, start_us, end_us, message, details_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    position,
                    point["kind"],
                    point["level"],
                    point["start_us"],
                    point["end_us"],
                    point["message"],
                    dumps(point.get("details", {})),
                ),  # fmt: skip
            )
        method_text = speech_method_text(speech.get("method", {})) if segments else ""
        for position, seg in enumerate(segments, start=1):
            segment_id = None
            if mode == "initial":
                segment_id = str(uuid.uuid4())
                snapshot = {"start_us": seg["start_us"], "end_us": seg["end_us"], "text": seg["text"],
                            "speaker_label": None, "deleted": False}  # fmt: skip
                conn.execute(
                    "INSERT INTO transcript_segments (id, project_id, source_media_id, source_index, start_us, end_us, "
                    "text, speaker_label, source_method, base_state, revision, deleted, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, 1, 0, ?, ?)",
                    (
                        segment_id,
                        project_id,
                        media_id,
                        position - 1,
                        seg["start_us"],
                        seg["end_us"],
                        seg["text"],
                        method_text,
                        ReviewState.NEEDS_REVIEW.value,
                        now,
                        now,
                    ),  # fmt: skip
                )
                conn.execute(
                    "INSERT INTO transcript_segment_revisions (segment_id, revision, change_kind, changed_fields_json, "
                    "snapshot_json, actor, note, created_at) VALUES (?, 1, 'imported', ?, ?, ?, ?, ?)",
                    (
                        segment_id,
                        dumps(sorted(snapshot)),
                        dumps(snapshot),
                        actor,
                        "transcrito pela análise local",
                        now,
                    ),
                )
            conn.execute(
                "INSERT INTO analysis_segments (run_id, position, start_us, end_us, text, words_json, quality_json, "
                "segment_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    position,
                    seg["start_us"],
                    seg["end_us"],
                    seg["text"],
                    dumps(seg["words"]) if seg.get("words") else None,
                    dumps(seg.get("quality") or {}),
                    segment_id,
                ),  # fmt: skip
            )
        blocks_written = 0
        if mode == "initial":
            bounds = plan["boundaries"]
            for position, (start, end) in enumerate(plan["blocks"], start=1):
                block_id = str(uuid.uuid4())
                parts = []
                if position > 1:
                    parts.append(f"início — {describe_boundary(bounds[position - 2])}")
                if position <= len(bounds):
                    parts.append(f"fim — {describe_boundary(bounds[position - 1])}")
                notes = (
                    "Limites sugeridos pela análise automática, sem revisão humana"
                    + (f": {'; '.join(parts)}" if parts else "")
                    + ". Confira assistindo; o frame de referência é só uma observação do vídeo."
                )
                frame_ids = [asset_by_block[position]] if position in asset_by_block else []
                title = _title(start, end, segments)
                snapshot = {
                    "title": title,
                    "source_start_us": start,
                    "source_end_us": end,
                    "observed_visual": "",
                    "narrative_inference": "",
                    "uncertainty_notes": notes,
                    "boundary_kind": BoundaryKind.APPROXIMATE_EDITORIAL_GROUP.value,
                    "frame_asset_ids": frame_ids,
                    "deleted": False,
                }
                conn.execute(
                    "INSERT INTO storyboard_blocks (id, project_id, source_media_id, original_label, title, "
                    "source_start_us, source_end_us, observed_visual, narrative_inference, uncertainty_notes, "
                    "boundary_kind, frame_asset_ids_json, base_state, revision, deleted, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, ?, ?, 1, 0, ?, ?)",
                    (
                        block_id,
                        project_id,
                        media_id,
                        f"análise {position:02d}",
                        title,
                        start,
                        end,
                        notes,
                        BoundaryKind.APPROXIMATE_EDITORIAL_GROUP.value,
                        dumps(frame_ids),
                        ReviewState.NEEDS_REVIEW.value,
                        now,
                        now,
                    ),  # fmt: skip
                )
                conn.execute(
                    "INSERT INTO storyboard_block_revisions (block_id, revision, change_kind, changed_fields_json, "
                    "snapshot_json, actor, note, created_at) VALUES (?, 1, 'imported', ?, ?, ?, ?, ?)",
                    (
                        block_id,
                        dumps(sorted(snapshot)),
                        dumps(snapshot),
                        actor,
                        "sugerido pela análise local",
                        now,
                    ),
                )
                blocks_written += 1
            language = speech.get("language")
            row = conn.execute("SELECT language FROM projects WHERE id = ?", (project_id,)).fetchone()
            new_language = (
                language
                if (row["language"] == "und" and language and len(language) <= 12)
                else row["language"]
            )
            conn.execute(
                "UPDATE projects SET storyboard_revision = ?, transcript_revision = ?, language = ?, updated_at = ? "
                "WHERE id = ?",
                (1 if blocks_written else 0, 1 if segments else 0, new_language, now, project_id),
            )
            summary = (
                f"Análise concluída: {blocks_written} blocos sugeridos, {len(segments)} falas"
                + (f" ({speech_method_text(speech.get('method', {}))})" if segments else " (sem transcrição)")
                + f", {len(frames)} frames observados, {len(points)} pontos de atenção. Nada foi aprovado."
            )
            event = "analysis_saved"
        else:
            summary = (
                f"Nova análise para comparar: {len(plan['blocks'])} blocos sugeridos, {len(frames)} frames, "
                f"{len(points)} pontos de atenção. O storyboard, a transcrição e as aprovações não mudaram."
            )
            event = "analysis_proposal"
        conn.execute(
            "INSERT INTO history (project_id, event_kind, subject_type, subject_id, subject_revision, summary, "
            "details_json, actor, created_at) VALUES (?, ?, 'analysis', ?, NULL, ?, ?, ?, ?)",
            (project_id, event, run_id, summary, dumps({"job_id": job_id, "mode": mode}), actor, now),
        )
    return {
        "run_id": run_id,
        "mode": mode,
        "blocks": len(plan["blocks"]),
        "segments": len(segments),
        "frames": len(frames),
    }


def set_comparison(db: Database, run_id: str, comparison: dict[str, Any]) -> None:
    with db.transaction() as conn:
        conn.execute("UPDATE analysis_runs SET comparison_json = ? WHERE id = ?", (dumps(comparison), run_id))


# ------------------------------------------------------------------ leitura


def _summary(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    counts = {
        name: conn.execute(f"SELECT COUNT(*) FROM {table} WHERE run_id = ?", (row["id"],)).fetchone()[0]  # noqa: S608
        for name, table in (
            ("segments", "analysis_segments"),
            ("frames", "analysis_frames"),
            ("boundaries", "analysis_boundaries"),
            ("points", "analysis_points"),
        )
    }
    counts["blocks"] = len(json.loads(row["blocks_json"]).get("blocks", []))
    counts["attention"] = conn.execute(
        "SELECT COUNT(*) FROM analysis_points WHERE run_id = ? AND level = 'attention'", (row["id"],)
    ).fetchone()[0]
    speech = json.loads(row["speech_json"])
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "job_id": row["job_id"],
        "source_media_id": row["source_media_id"],
        "mode": row["mode"],
        "params": json.loads(row["params_json"]),
        "created_at": row["created_at"],
        "counts": counts,
        "speech_available": bool(speech.get("available")),
        "speech_method": speech.get("method", {}),
        "has_comparison": row["comparison_json"] is not None,
    }


def list_runs(db: Database, project_id: str) -> list[AnalysisRunSummary]:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM analysis_runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
        return [AnalysisRunSummary(**_summary(conn, row)) for row in rows]


def get_run(db: Database, run_id: str) -> AnalysisRunView:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise NotFound("Análise não encontrada.", run_id=run_id)
        base = _summary(conn, row)
        segments = [
            AnalysisSegmentView(
                position=r["position"],
                start_us=r["start_us"],
                end_us=r["end_us"],
                text=r["text"],
                words=json.loads(r["words_json"]) if r["words_json"] else None,
                quality=json.loads(r["quality_json"]),
                segment_id=r["segment_id"],
            )
            for r in conn.execute(
                "SELECT * FROM analysis_segments WHERE run_id = ? ORDER BY position", (run_id,)
            )
        ]
        frames = [
            AnalysisFrameView(
                id=r["id"],
                time_us=r["time_us"],
                reasons=json.loads(r["reasons_json"]),
                measures=json.loads(r["measures_json"]),
                group=r["group_index"],
                block_position=r["block_position"],
                width=r["width"],
                height=r["height"],
                asset_id=r["asset_id"],
            )
            for r in conn.execute(
                "SELECT * FROM analysis_frames WHERE run_id = ? ORDER BY time_us", (run_id,)
            )
        ]
        boundaries = [
            AnalysisBoundaryView(
                position=r["position"],
                time_us=r["time_us"],
                method=r["method"],
                crosses_speech=bool(r["crosses_speech"]),
                evidence=json.loads(r["evidence_json"]),
            )
            for r in conn.execute(
                "SELECT * FROM analysis_boundaries WHERE run_id = ? ORDER BY position", (run_id,)
            )
        ]
        points = [
            AnalysisPointView(
                position=r["position"],
                kind=r["kind"],
                level=r["level"],
                start_us=r["start_us"],
                end_us=r["end_us"],
                message=r["message"],
                details=json.loads(r["details_json"]),
            )
            for r in conn.execute(
                "SELECT * FROM analysis_points WHERE run_id = ? ORDER BY position", (run_id,)
            )
        ]
        plan = json.loads(row["blocks_json"])
        return AnalysisRunView(
            **base,
            media=json.loads(row["media_json"]),
            speech=json.loads(row["speech_json"]),
            audio=json.loads(row["audio_json"]),
            visual=json.loads(row["visual_json"]),
            blocks=plan.get("blocks", []),
            limitations=json.loads(row["limitations_json"]),
            timings=json.loads(row["timings_json"]),
            comparison=json.loads(row["comparison_json"]) if row["comparison_json"] else None,
            segments=segments,
            frames=frames,
            boundaries=boundaries,
            points=points,
        )


def frame_file(db: Database, store: MediaStore, frame_id: str) -> Path:
    with db.read() as conn:
        row = conn.execute(
            "SELECT f.relative_path, r.project_id FROM analysis_frames f JOIN analysis_runs r ON r.id = f.run_id "
            "WHERE f.id = ?",
            (frame_id,),
        ).fetchone()
    if row is None:
        raise NotFound("Frame da análise não encontrado.", frame_id=frame_id)
    path = safe_join(store.project_dir(row["project_id"]), row["relative_path"])
    if not path.is_file():
        raise NotFound("Arquivo do frame ausente.", code="file_missing")
    return path


def adopt_frames(db: Database, run_id: str, frame_ids: list[str], actor: str) -> int:
    """Acrescenta frames de uma análise (proposta) aos frames observados do projeto. Não mexe em blocos."""
    now = utc_now()
    added = 0
    with db.transaction() as conn:
        run = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
        if run is None:
            raise NotFound("Análise não encontrada.", run_id=run_id)
        for frame_id in frame_ids:
            frame = conn.execute(
                "SELECT * FROM analysis_frames WHERE id = ? AND run_id = ?", (frame_id, run_id)
            ).fetchone()
            if frame is None:
                raise InvalidOperation("Frame não pertence a esta análise.", code="frame_not_in_run")
            if frame["asset_id"]:
                continue
            asset_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO assets (id, project_id, import_id, kind, variant, storage, relative_path, sha256, "
                "size_bytes, source_media_id, source_time_us, width, height, mime_type, availability, "
                "provenance_json, revision, created_at) VALUES (?, ?, NULL, 'observed_frame', NULL, 'project', ?, ?, ?, "
                "?, ?, ?, ?, 'image/jpeg', 'available', ?, 1, ?)",
                (
                    asset_id,
                    run["project_id"],
                    frame["relative_path"],
                    frame["sha256"],
                    frame["size_bytes"],
                    run["source_media_id"],
                    frame["time_us"],
                    frame["width"],
                    frame["height"],
                    dumps(
                        {
                            "kind": "observed_frame",
                            "observed_in_final_video": True,
                            "original_anchor_image": False,
                            "analysis_run_id": run_id,
                            "adopted": True,
                            "reasons": json.loads(frame["reasons_json"]),
                            "measures": json.loads(frame["measures_json"]),
                        }
                    ),
                    now,
                ),
            )
            conn.execute("UPDATE analysis_frames SET asset_id = ? WHERE id = ?", (asset_id, frame_id))
            added += 1
        if added:
            conn.execute(
                "INSERT INTO history (project_id, event_kind, subject_type, subject_id, subject_revision, summary, "
                "details_json, actor, created_at) VALUES (?, 'analysis_frames_adopted', 'analysis', ?, NULL, ?, ?, ?, ?)",
                (
                    run["project_id"],
                    run_id,
                    f"{added} frame(s) da análise acrescentado(s) aos frames observados.",
                    dumps({"frame_ids": frame_ids}),
                    actor,
                    now,
                ),  # fmt: skip
            )
    return added
