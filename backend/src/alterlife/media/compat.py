"""Cópia de compatibilidade para reprodução no navegador.

Só é criada por pedido explícito, depois que o navegador não reproduziu o original. O original
nunca é alterado; a cópia vai para ``data/.../projects/<id>/derived`` e é registrada como mídia
derivada, com proveniência (origem, hash, ferramenta, versão, argumentos e motivo).
"""

from __future__ import annotations

import os
import threading
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from ..domain.errors import InvalidOperation, NotFound, ToolFailed, ToolUnavailable
from ..domain.models import MediaInfo
from ..projects.service import get_workspace, record_history, resolve_file
from ..storage.database import Database, dumps, utc_now
from ..storage.media import MediaStore, UnsafePath, sha256_file
from .ffmpeg import ToolTimeout, probe_ffmpeg, run_ffmpeg
from .mp4 import Mp4Error, format_fps, probe_mp4


@dataclass(frozen=True)
class CompatFormat:
    id: str
    label: str
    extension: str
    muxer: str
    mime_type: str
    codecs: str
    video_codec: str
    audio_codec: str
    encoders: tuple[str, ...]
    codec_args: tuple[str, ...]


FORMATS: dict[str, CompatFormat] = {
    "h264_aac_mp4": CompatFormat(
        id="h264_aac_mp4",
        label="H.264/AAC (MP4)",
        extension=".mp4",
        muxer="mp4",
        mime_type="video/mp4",
        codecs="avc1.640028, mp4a.40.2",
        video_codec="h264",
        audio_codec="aac",
        encoders=("libx264", "aac"),
        codec_args=(
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high",
            "-pix_fmt", "yuv420p", "-g", "30",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
        ),
    ),
    "vp9_opus_webm": CompatFormat(
        id="vp9_opus_webm",
        label="VP9/Opus (WebM)",
        extension=".webm",
        muxer="webm",
        mime_type="video/webm",
        codecs="vp9, opus",
        video_codec="vp9",
        audio_codec="opus",
        encoders=("libvpx-vp9", "libopus"),
        codec_args=(
            "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-deadline", "realtime", "-cpu-used", "8",
            "-row-mt", "1", "-pix_fmt", "yuv420p", "-g", "30",
            "-c:a", "libopus", "-b:a", "128k", "-ar", "48000",
        ),
    ),
}  # fmt: skip

_registry_lock = threading.Lock()
_media_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)


def _lock_for(media_id: str) -> threading.Lock:
    with _registry_lock:
        return _media_locks[media_id]


def _media_info(db: Database, store: MediaStore, project_id: str, media_id: str) -> MediaInfo:
    return next(m for m in get_workspace(db, store, project_id).media if m.id == media_id)


def create_compat_copy(
    db: Database,
    store: MediaStore,
    *,
    media_id: str,
    format_id: str,
    ffmpeg_path: str | None,
    timeout_s: int,
    reason: dict[str, Any] | None,
    actor: str,
) -> tuple[MediaInfo, bool]:
    """Gera (ou devolve a existente) cópia no formato pedido. Retorna (mídia, criada_agora)."""
    fmt = FORMATS.get(format_id)
    if fmt is None:
        raise InvalidOperation(
            f"Formato de compatibilidade desconhecido: {format_id}.", code="unknown_format"
        )
    with _lock_for(media_id):
        with db.read() as conn:
            row = conn.execute("SELECT * FROM source_media WHERE id = ?", (media_id,)).fetchone()
            if row is None:
                raise NotFound("Mídia não encontrada.", media_id=media_id)
            if row["role"] != "original":
                raise InvalidOperation(
                    "A cópia de compatibilidade parte sempre do original.", code="not_original"
                )
            project_id = row["project_id"]
            existing = conn.execute(
                "SELECT id FROM source_media WHERE derived_from_id = ? AND role = 'compat_copy' AND container = ? "
                "ORDER BY created_at DESC LIMIT 1",
                (media_id, fmt.muxer),
            ).fetchone()
            roots = {
                r["id"]: r["package_root"]
                for r in conn.execute(
                    "SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,)
                )
            }
        if existing is not None:
            info = _media_info(db, store, project_id, existing["id"])
            if info.availability == "available":
                return info, False
        try:
            source = resolve_file(store, row, roots)
        except UnsafePath as exc:
            raise InvalidOperation(f"Caminho do original recusado: {exc}", code="media_missing") from exc
        if not source.is_file():
            raise InvalidOperation(
                "O arquivo original está ausente; não há o que converter.", code="media_missing"
            )

        tool = probe_ffmpeg(ffmpeg_path)
        if not tool.available or tool.path is None:
            raise ToolUnavailable(tool.problem or "FFmpeg indisponível.")
        lacking = [name for name in fmt.encoders if not tool.encoders.get(name)]
        if lacking:
            raise ToolUnavailable(
                f"Este FFmpeg não tem os codificadores necessários para {fmt.label}: {', '.join(lacking)}.",
                code="tool_missing_encoder",
            )

        derived_dir = store.project_dir(project_id) / "derived"
        derived_dir.mkdir(parents=True, exist_ok=True)
        final_name = f"{PurePosixPath(row['relative_path']).stem}.compat-{fmt.id}{fmt.extension}"
        final_path = derived_dir / final_name
        partial = derived_dir / f".{final_name}.{uuid.uuid4().hex}.parcial"
        args = [
            "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
            "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
            *fmt.codec_args,
            "-f", fmt.muxer, str(partial),
        ]  # fmt: skip
        try:
            result = run_ffmpeg(tool.path, args, timeout_s)
        except ToolTimeout as exc:
            partial.unlink(missing_ok=True)
            raise ToolFailed(str(exc), code="tool_timeout") from exc
        if result.returncode != 0 or not partial.is_file():
            partial.unlink(missing_ok=True)
            raise ToolFailed(f"FFmpeg falhou (código {result.returncode}). {result.stderr_tail}".strip())
        os.replace(partial, final_path)
        digest, size = sha256_file(final_path)

        measured = width = height = fps = None
        codecs = fmt.codecs
        if fmt.muxer == "mp4":
            try:
                info = probe_mp4(final_path)
            except Mp4Error:
                info = None
            if info is not None:
                measured = info.duration_us
                codecs = info.codecs or codecs
                if info.video:
                    width, height, fps = info.video.width, info.video.height, format_fps(info.video.fps)
        public_args = [
            "<original>" if a == str(source) else "<saida>" if a == str(partial) else a for a in args
        ]
        copy_id = str(uuid.uuid4())
        now = utc_now()
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO source_media (id, project_id, import_id, role, derived_from_id, source_url, storage, "
                "relative_path, sha256, declared_sha256, size_bytes, duration_us, measured_duration_us, width, height, "
                "fps, container, mime_type, video_codec, audio_codec, codecs, availability, provenance_json, created_at) "
                "VALUES (?, ?, NULL, 'compat_copy', ?, ?, 'project', ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "'available', ?, ?)",
                (
                    copy_id,
                    project_id,
                    media_id,
                    row["source_url"],
                    f"derived/{final_name}",
                    digest,
                    size,
                    row["duration_us"],
                    measured,
                    width or row["width"],
                    height or row["height"],
                    fps or row["fps"],
                    fmt.muxer,
                    fmt.mime_type,
                    fmt.video_codec,
                    fmt.audio_codec,
                    codecs,
                    dumps(
                        {
                            "kind": "compatibility_copy",
                            "derived_from": media_id,
                            "original_sha256": row["sha256"],
                            "original_preserved": True,
                            "format": fmt.id,
                            "tool": "ffmpeg",
                            "tool_version": tool.version,
                            "tool_origin": tool.origin,
                            "arguments": public_args,
                            "reason": reason or {},
                            "requested_by": actor,
                        }
                    ),
                    now,
                ),
            )
            record_history(
                conn,
                project_id,
                "compat_copy_created",
                f"Cópia de compatibilidade {fmt.label} criada a partir do original (preservado).",
                actor,
                subject_type="source_media",
                subject_id=copy_id,
                details={"format": fmt.id, "sha256": digest, "bytes": size},
                now=now,
            )
        return _media_info(db, store, project_id, copy_id), True


def media_file(db: Database, store: MediaStore, media_id: str) -> tuple[Path, str]:
    """Arquivo de uma mídia pelo ID, conferido contra a raiz autorizada."""
    with db.read() as conn:
        row = conn.execute("SELECT * FROM source_media WHERE id = ?", (media_id,)).fetchone()
        if row is None:
            raise NotFound("Mídia não encontrada.", media_id=media_id)
        roots = {
            r["id"]: r["package_root"]
            for r in conn.execute(
                "SELECT id, package_root FROM imports WHERE project_id = ?", (row["project_id"],)
            )
        }
    return _existing(store, row, roots), row["mime_type"]


def frame_file(db: Database, store: MediaStore, asset_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if row is None:
            raise NotFound("Imagem não encontrada.", asset_id=asset_id)
        roots = {
            r["id"]: r["package_root"]
            for r in conn.execute(
                "SELECT id, package_root FROM imports WHERE project_id = ?", (row["project_id"],)
            )
        }
    return _existing(store, row, roots), row["mime_type"]


def _existing(store: MediaStore, row, roots: dict[str, str]) -> Path:
    try:
        path = resolve_file(store, row, roots)
    except UnsafePath as exc:
        raise NotFound(f"Arquivo indisponível: {exc}", code="file_missing") from exc
    if row["availability"] != "available" or not path.is_file():
        raise NotFound("Arquivo ausente: ele não está mais no local registrado.", code="file_missing")
    return path
