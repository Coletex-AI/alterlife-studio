"""Exportações do estado atual: JSON (IDs e µs), Markdown legível, SRT e pacote de revisão (.zip).

Nada aqui altera o projeto. Falas aparecem uma única vez no SRT e no JSON; blocos citam falas por ID.
Anotações de sons ficam numa lista própria, nunca entre as falas; o SRT só as inclui quando a pessoa pede, e então
só as conferidas, como legendas à parte entre colchetes.
"""

from __future__ import annotations

import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__
from ..analysis.sounds import annotations_in
from ..domain.models import AggregateReview, Availability, BlockView, ReviewInfo, ReviewState, Workspace
from ..domain.sounds import SoundAnnotationView
from ..domain.timecode import format_seconds, format_seconds_ptbr, format_srt_timestamp
from ..projects.service import get_workspace, resolve_file
from ..storage.database import Database, utc_now
from ..storage.media import MediaStore, UnsafePath

SCHEMA = "alterlife.storyboard/1"

STATE_LABELS = {
    ReviewState.NEEDS_REVIEW: "precisa revisar",
    ReviewState.DRAFT: "rascunho (editado, sem decisão)",
    ReviewState.APPROVED: "aprovado",
    ReviewState.REJECTED: "rejeitado",
    ReviewState.STALE: "aprovação desatualizada",
}
BOUNDARY_LABELS = {
    "approximate_editorial_group": "agrupamento editorial aproximado",
    "human_adjusted": "ajustado pelo revisor",
}


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-").lower()
    return slug[:60] or "projeto"


def _review_dict(review: ReviewInfo) -> dict[str, Any]:
    return {
        "state": review.state.value,
        "approved_revision": review.approved_revision,
        "last_decision": review.last_decision.model_dump(mode="json") if review.last_decision else None,
    }


def _aggregate_dict(review: AggregateReview) -> dict[str, Any]:
    return {
        "revision": review.revision,
        "state": review.state.value,
        "total": review.total,
        "counts": {state.value: count for state, count in review.counts.items()},
        "last_decision": review.last_decision.model_dump(mode="json") if review.last_decision else None,
    }


def _sound_dict(item: SoundAnnotationView) -> dict[str, Any]:
    return {
        "id": item.id,
        "start_us": item.start_us,
        "end_us": item.end_us,
        "start_s": format_seconds(item.start_us),
        "end_s": format_seconds(item.end_us),
        "kind": item.kind,
        "kind_label": item.kind_label,
        "note": item.note,
        "origin": item.origin,
        "status": item.status,
        "status_label": item.status_label,
        "analysis_run_id": item.analysis_run_id,
        "method": item.method,
        "uncertainty": item.uncertainty,
        "revision": item.revision,
    }


def storyboard_document(ws: Workspace, sounds: list[SoundAnnotationView] | None = None) -> dict[str, Any]:
    """Documento JSON portátil: IDs estáveis, tempos em µs e também em segundos (texto decimal)."""
    project = ws.project
    return {
        "schema": SCHEMA,
        "exported_at": utc_now(),
        "app_version": __version__,
        "time_unit": "microseconds",
        "project": {
            "id": project.id,
            "name": project.name,
            "language": project.language,
            "aspect_ratio": project.aspect_ratio,
            "revision": project.revision,
            "storyboard_revision": project.storyboard_revision,
            "transcript_revision": project.transcript_revision,
            "duration_us": project.duration_us,
        },
        "provenance": [
            {
                "import_id": item.id,
                "package_kind": item.package_kind,
                "mode": item.mode,
                "source_url": item.source_url,
                "method": item.method,
                "flags": item.flags,
                "notes": item.notes,
            }
            for item in ws.imports
        ],
        "media": [
            {
                "id": m.id,
                "role": m.role,
                "derived_from_id": m.derived_from_id,
                "file_name": m.file_name,
                "sha256": m.sha256,
                "duration_us": m.duration_us,
                "width": m.width,
                "height": m.height,
                "fps": m.fps,
                "codecs": m.codecs,
                "availability": m.availability.value,
                "provenance": m.provenance,
            }
            for m in ws.media
        ],
        "storyboard_review": _aggregate_dict(ws.storyboard_review),
        "transcript_review": _aggregate_dict(ws.transcript_review),
        "blocks": [
            {
                "id": b.id,
                "position": b.position,
                "original_label": b.original_label,
                "revision": b.revision,
                "title": b.title,
                "source_start_us": b.source_start_us,
                "source_end_us": b.source_end_us,
                "source_start_s": format_seconds(b.source_start_us),
                "source_end_s": format_seconds(b.source_end_us),
                "boundary_kind": b.boundary_kind.value,
                "observed_visual": b.observed_visual,
                "narrative_inference": b.narrative_inference,
                "uncertainty_notes": b.uncertainty_notes,
                "frame_asset_ids": b.frame_asset_ids,
                "transcript_segment_ids": b.transcript_segment_ids,
                "review": _review_dict(b.review),
            }
            for b in ws.blocks
        ],
        "segments": [
            {
                "id": s.id,
                "position": s.position,
                "source_index": s.source_index,
                "revision": s.revision,
                "start_us": s.start_us,
                "end_us": s.end_us,
                "start_s": format_seconds(s.start_us),
                "end_s": format_seconds(s.end_us),
                "text": s.text,
                "speaker_label": s.speaker_label,
                "source_method": s.source_method,
                "block_ids": s.block_ids,
                "review": _review_dict(s.review),
            }
            for s in ws.segments
        ],
        "frames": [
            {
                "id": f.id,
                "time_us": f.time_us,
                "file_name": f.file_name,
                "sha256": f.sha256,
                "availability": f.availability.value,
                "provenance": f.provenance,
            }
            for f in ws.frames
        ],
        "sound_annotations_note": (
            "Anotações de sons (riso, música...) são uma camada separada: não são falas e não entram no SRT padrão. "
            "'suggested' é sugestão automática ainda não conferida; 'dismissed' foi descartada pela pessoa."
        ),
        "sound_annotations": [_sound_dict(item) for item in sounds or []],
    }


def srt_text(ws: Workspace, sounds: list[SoundAnnotationView] | None = None) -> str:
    """SRT com cada fala uma única vez, em ordem de início. CRLF e UTF-8, como o SRT do piloto.

    `sounds` só é passado quando a pessoa pede para incluir os sons: entram apenas os conferidos, cada um como
    legenda própria entre colchetes (ex.: "[riso]"); nenhum texto de fala muda.
    """
    cues: list[tuple[int, int, int, str]] = [(s.start_us, s.end_us, 0, s.text) for s in ws.segments]
    for item in sounds or []:
        if item.status == "confirmed":
            cues.append((item.start_us, item.end_us, 1, f"[{item.kind_label}]"))
    cues.sort(key=lambda c: (c[0], c[2], c[1]))
    entries = []
    for number, (start, end, _, text) in enumerate(cues, start=1):
        entries.append(
            f"{number}\r\n{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\r\n{text}\r\n"
        )
    return "\r\n".join(entries)


def _sounds_markdown(sounds: list[SoundAnnotationView]) -> list[str]:
    active = [s for s in sounds if s.status != "dismissed"]
    dismissed = len(sounds) - len(active)
    lines = [
        "## Sons anotados (fora das falas)",
        "",
        "Camada separada da transcrição: estes sons não são falas e não entram no SRT padrão.",
        "",
    ]
    if not active:
        lines.append("Nenhum som anotado.")
    for item in active:
        origin = "marcado à mão" if item.origin == "human" else "sugerido pela análise"
        lines.append(
            f"- {format_seconds_ptbr(item.start_us)}–{format_seconds_ptbr(item.end_us)} s · {item.kind_label} · "
            f"{item.status_label} ({origin})" + (f" · {item.note}" if item.note else "")
        )
        if item.origin == "analysis":
            lines.append(f"  - Origem: {item.method} Incerteza: {item.uncertainty}")
    if dismissed:
        lines += ["", f"{dismissed} sugestão(ões) descartada(s) pela pessoa (continuam no histórico)."]
    return [*lines, ""]


def _decision_text(review: ReviewInfo, current_revision: int) -> str:
    last = review.last_decision
    if review.state == ReviewState.APPROVED and last is not None:
        return f"aprovado na revisão {last.subject_revision} por {last.actor_name} em {last.created_at}"
    if review.state == ReviewState.STALE:
        return f"desatualizada — aprovada na revisão {review.approved_revision}, conteúdo atual na revisão {current_revision}"
    if review.state == ReviewState.REJECTED and last is not None:
        note = f" ({last.note})" if last.note else ""
        return f"rejeitado na revisão {last.subject_revision} por {last.actor_name}{note}"
    return "pendente"


def _block_markdown(block: BlockView, ws: Workspace) -> list[str]:
    frames = {f.id: f for f in ws.frames}
    segments = {s.id: s for s in ws.segments}
    positions = {b.id: b.position for b in ws.blocks}
    lines = [
        f"## {block.position:02d} — {format_seconds_ptbr(block.source_start_us)}–"
        f"{format_seconds_ptbr(block.source_end_us)} s — {block.title}",
        "",
        f"Revisão {block.revision} · estado: {STATE_LABELS[block.review.state]} · limite: "
        f"{BOUNDARY_LABELS.get(block.boundary_kind.value, block.boundary_kind.value)}"
        + (f" · origem: bloco {block.original_label} do pacote" if block.original_label else ""),
        "",
    ]
    if block.frame_asset_ids:
        names = [
            f"{frames[fid].file_name} ({format_seconds_ptbr(frames[fid].time_us)} s)"
            for fid in block.frame_asset_ids
            if fid in frames
        ]
        lines += [f"Frame candidato observado: {', '.join(names)}.", ""]
    else:
        lines += ["Frame candidato observado: nenhum.", ""]
    lines += [
        f"**Visual observado:** {block.observed_visual or '—'}",
        "",
        f"**Leitura narrativa (interpretação):** {block.narrative_inference or '—'}",
        "",
        "**Falas (cada uma existe uma vez na transcrição; aqui são referências):**",
    ]
    if not block.transcript_segment_ids:
        lines.append("- nenhuma fala neste intervalo")
    for sid in block.transcript_segment_ids:
        segment = segments[sid]
        others = [f"{positions[b]:02d}" for b in segment.block_ids if b != block.id]
        extra = f" · também no bloco {', '.join(others)}" if others else ""
        speaker = f"{segment.speaker_label}: " if segment.speaker_label else ""
        lines.append(
            f"- [{format_seconds_ptbr(segment.start_us)}–{format_seconds_ptbr(segment.end_us)}] {speaker}{segment.text}"
            f" — fala {segment.position:02d} ({segment.source_method}, {STATE_LABELS[segment.review.state]}){extra}"
        )
    lines += [
        "",
        f"**Incertezas / revisar:** {block.uncertainty_notes or '—'}",
        "",
        f"Aprovação humana: {_decision_text(block.review, block.revision)}.",
        "",
    ]
    return lines


def markdown_text(ws: Workspace, sounds: list[SoundAnnotationView] | None = None) -> str:
    project = ws.project
    sb, tr = ws.storyboard_review, ws.transcript_review
    lines = [
        f"# Storyboard revisável — {project.name}",
        "",
        f"Exportado do AlterLife Studio {__version__} em {utc_now()} (UTC).",
        f"Storyboard na revisão {sb.revision}: {STATE_LABELS[sb.state]} "
        f"({sb.counts[ReviewState.APPROVED]} de {sb.total} blocos aprovados). "
        f"Transcrição na revisão {tr.revision}: {STATE_LABELS[tr.state]} "
        f"({tr.counts[ReviewState.APPROVED]} de {tr.total} falas aprovadas).",
        "",
    ]
    notes = [note for item in ws.imports for note in item.notes]
    if notes:
        lines += [*(f"> {note}" for note in notes), ""]
    lines.append(
        "Visual observado descreve o que aparece nos frames; leitura narrativa é interpretação. "
        "Nenhuma geração de mídia foi feita."
    )
    lines.append("")
    for block in ws.blocks:
        lines += _block_markdown(block, ws)
    if sounds is not None:
        lines += _sounds_markdown(sounds)
    return "\n".join(lines).rstrip() + "\n"


def export_names(ws: Workspace) -> dict[str, str]:
    stem = f"{slugify(ws.project.name)}-sb{ws.project.storyboard_revision}-tr{ws.project.transcript_revision}"
    return {
        "json": f"{stem}.storyboard.json",
        "md": f"{stem}.storyboard.md",
        "srt": f"{stem}.transcricao.srt",
        "zip": f"{stem}.pacote-revisao.zip",
    }


def _readme(ws: Workspace, included_media: list[str], missing: list[str]) -> str:
    lines = [
        "Pacote de revisão do AlterLife Studio",
        "",
        f"Projeto: {ws.project.name} ({ws.project.id})",
        f"Gerado em {utc_now()} (UTC) pelo AlterLife Studio {__version__}.",
        "",
        "Conteúdo:",
        "- storyboard.json: blocos, falas e frames com IDs e tempos em microssegundos;",
        "- storyboard.md: leitura humana do storyboard com estado de revisão;",
        "- transcricao.srt: cada fala uma única vez (sem os sons anotados, que ficam no JSON e no Markdown);",
        "- frames/: frames observados no vídeo final (não são imagens-âncora originais);",
        "- midia/: vídeo(s) de referência, quando disponíveis.",
        "",
        "Aprovações listadas são decisões humanas registradas no estúdio, ligadas a revisões exatas.",
        "Este pacote não contém geração de mídia nem credenciais.",
    ]
    if included_media:
        lines += ["", "Mídia incluída: " + ", ".join(included_media)]
    if missing:
        lines += ["", "Arquivos ausentes no estúdio (não incluídos): " + ", ".join(missing)]
    return "\n".join(lines) + "\n"


def review_package_bytes(
    db: Database, store: MediaStore, project_id: str, include_media: bool = True
) -> bytes:
    """Zip com JSON, Markdown, SRT, frames e (opcionalmente) a mídia de referência."""
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        sounds = annotations_in(conn, project_id)
        roots = {
            row["id"]: row["package_root"]
            for row in conn.execute(
                "SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,)
            )
        }
        frame_rows = {
            row["id"]: row for row in conn.execute("SELECT * FROM assets WHERE project_id = ?", (project_id,))
        }
        media_rows = {
            row["id"]: row
            for row in conn.execute("SELECT * FROM source_media WHERE project_id = ?", (project_id,))
        }

    def _path(row) -> Path | None:
        try:
            path = resolve_file(store, row, roots)
        except UnsafePath:
            return None
        return path if path.is_file() else None

    buffer = io.BytesIO()
    missing: list[str] = []
    included_media: list[str] = []
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("storyboard.json", _json_dumps(storyboard_document(ws, sounds)))
        archive.writestr("storyboard.md", markdown_text(ws, sounds))
        archive.writestr("transcricao.srt", srt_text(ws))
        for frame in ws.frames:
            path = _path(frame_rows[frame.id]) if frame.availability == Availability.AVAILABLE else None
            if path is None:
                missing.append(frame.file_name)
                continue
            archive.write(path, f"frames/{frame.file_name}", compress_type=zipfile.ZIP_STORED)
        if include_media:
            for media in ws.media:
                path = _path(media_rows[media.id]) if media.availability == Availability.AVAILABLE else None
                if path is None:
                    missing.append(media.file_name)
                    continue
                archive.write(path, f"midia/{media.file_name}", compress_type=zipfile.ZIP_STORED)
                included_media.append(media.file_name)
        archive.writestr("LEIA-ME.txt", _readme(ws, included_media, missing))
    return buffer.getvalue()


def _json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def storyboard_json_text(ws: Workspace, sounds: list[SoundAnnotationView] | None = None) -> str:
    return _json_dumps(storyboard_document(ws, sounds))
