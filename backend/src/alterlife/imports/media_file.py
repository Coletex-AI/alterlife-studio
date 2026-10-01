"""Vídeo novo (arquivo enviado pelo navegador ou baixado pelo vTower) vira um projeto com o original preservado.

O arquivo chega numa pasta temporária do estúdio e é **movido** para ``projects/<id>/source/`` com nome seguro.
Hash, duração, imagem e trilhas de áudio são registrados. O mesmo vídeo (mesmo SHA-256) não vira um segundo
projeto sem pedido explícito. Nada é analisado aqui: a análise é um job à parte.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import uuid
from dataclasses import dataclass, field
from math import gcd
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.errors import ImportRejected
from ..domain.models import Diagnostic
from ..media.probe import MediaProbe, probe_media
from ..storage.database import Database, dumps, utc_now
from ..storage.media import MIME_TYPES, MediaStore, sha256_file

KIND_LOCAL = "local_file"
KIND_URL = "public_url"
NUMBERS = {2: "duas", 3: "três", 4: "quatro"}
_WINDOWS_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
EXTRA_MIME = {".mkv": "video/x-matroska", ".avi": "video/x-msvideo", ".flv": "video/x-flv", ".ts": "video/mp2t",
              ".3gp": "video/3gpp"}  # fmt: skip


@dataclass
class MediaImportResult:
    project_id: str
    media_id: str | None
    import_id: str | None
    created: bool
    diagnostics: list[Diagnostic] = field(default_factory=list)
    probe: MediaProbe | None = None


def safe_file_name(name: str, default_ext: str = ".mp4") -> str:
    """Só a parte final do nome, em ASCII seguro (cada trecho inválido vira "_"), extensão em minúsculas."""
    base = Path(str(name).replace("\\", "/")).name
    stem, ext = Path(base).stem, Path(base).suffix.lower()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")[:80] or "video"
    if cleaned.lower() in _WINDOWS_RESERVED:
        cleaned = f"video_{cleaned}"
    if not re.fullmatch(r"\.[a-z0-9]{1,5}", ext or ""):
        ext = default_ext
    return f"{cleaned}{ext}"


def mime_for(path: Path) -> str:
    ext = path.suffix.lower()
    return MIME_TYPES.get(ext) or EXTRA_MIME.get(ext) or "application/octet-stream"


def aspect_ratio(width: int | None, height: int | None) -> str:
    if not width or not height:
        return "16:9"
    divisor = gcd(width, height)
    w, h = width // divisor, height // divisor
    if w > 9999 or h > 9999:
        return f"{round(width / height * 100)}:100"
    return f"{w}:{h}"


# Contêiner do ffprobe (``format_name``) → extensões que correspondem ao conteúdo (a primeira é a preferida).
_CONTAINER_EXTENSIONS = (
    ("mov,mp4", (".mp4", ".mov", ".m4v", ".3gp")),
    ("matroska", (".mkv", ".webm")),
    ("avi", (".avi",)),
    ("flv", (".flv",)),
    ("mpegts", (".ts",)),
)
_CONTAINER_NAMES = {
    ".mp4": "MP4",
    ".mkv": "Matroska",
    ".webm": "WebM",
    ".avi": "AVI",
    ".flv": "FLV",
    ".ts": "MPEG-TS",
}


def content_extension(probe: MediaProbe, current: str) -> str:
    """Extensão que corresponde ao conteúdo. O vTower renomeia o que baixou para o nome pedido pelo estúdio
    (``video.mp4``), mesmo quando o yt-dlp entregou WebM/Matroska; a extensão certa vem do ffprobe."""
    current = current.lower()
    for prefix, extensions in _CONTAINER_EXTENSIONS:
        if probe.container.startswith(prefix):
            if current in extensions:
                return current
            if prefix == "matroska":
                webm = (probe.video_codec or "").lower() in ("vp8", "vp9", "av1")
                return ".webm" if webm else ".mkv"
            return extensions[0]
    return current


def fingerprint(sha256: str) -> str:
    return hashlib.sha256(f"video|{sha256}".encode()).hexdigest()


def _diagnostics(probe: MediaProbe, original_name: str) -> list[Diagnostic]:
    found: list[Diagnostic] = [
        Diagnostic(
            level="info",
            code="media_identified",
            message=(
                f"{original_name}: {f'{probe.duration_us / 1_000_000:.1f}'.replace('.', ',')} s, "
                f"{probe.width}×{probe.height}, {probe.fps or '?'} fps, vídeo {probe.video_codec or '?'}."
            ),
        )
    ]
    tracks = probe.audio_tracks
    if not tracks:
        found.append(
            Diagnostic(
                level="warning",
                code="no_audio",
                message="O vídeo não tem trilha de áudio: não haverá transcrição nem pausas na análise.",
            )
        )
    elif len(tracks) > 1:
        names = ", ".join(t.language or "sem idioma" for t in tracks)
        count = NUMBERS.get(len(tracks), str(len(tracks)))
        found.append(
            Diagnostic(
                level="info",
                code="multiple_audio_tracks",
                message=(
                    f"O vídeo tem {count} trilhas de áudio ({names}). A análise usa a trilha escolhida (padrão: a "
                    "primeira); o estúdio não presume que alguma seja dublagem."
                ),
            )
        )
    if probe.rotation:
        found.append(
            Diagnostic(
                level="info",
                code="rotated",
                message=f"O vídeo está marcado com rotação de {probe.rotation}°.",
            )
        )
    return found


def register_media_project(
    db: Database,
    store: MediaStore,
    settings: Settings,
    *,
    file: Path,
    original_name: str,
    project_name: str | None,
    language: str | None,
    origin: str,
    actor: str,
    source_url: str | None = None,
    provenance: dict[str, Any] | None = None,
    allow_duplicate: bool = False,
    probe: MediaProbe | None = None,
    sha256: str | None = None,
) -> MediaImportResult:
    """Cria o projeto com o vídeo. ``file`` é movido (ou apagado, se o vídeo já estava num projeto)."""
    try:
        info = probe or probe_media(file, settings)
        digest = sha256 or sha256_file(file)[0]
        stamp = fingerprint(digest)
        with db.read() as conn:
            existing = conn.execute(
                "SELECT i.project_id, p.name FROM imports i JOIN projects p ON p.id = i.project_id "
                "WHERE i.fingerprint = ? ORDER BY i.created_at LIMIT 1",
                (stamp,),
            ).fetchone()
        if existing is not None and not allow_duplicate:
            file.unlink(missing_ok=True)
            return MediaImportResult(
                project_id=existing["project_id"],
                media_id=None,
                import_id=None,
                created=False,
                diagnostics=[
                    Diagnostic(
                        level="info",
                        code="already_imported",
                        message=(
                            f"Este vídeo já está no projeto “{existing['name']}”. Nada foi duplicado: abra o projeto "
                            "existente ou peça explicitamente um projeto novo."
                        ),
                    )
                ],
                probe=info,
            )
    except BaseException:
        file.unlink(missing_ok=True)
        raise

    project_id, import_id, media_id = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    file_name = safe_file_name(original_name)
    diagnostics = _diagnostics(info, original_name)
    named, real = Path(file_name).suffix, content_extension(info, Path(file_name).suffix)
    if real != named:
        file_name = f"{Path(file_name).stem}{real}"
        diagnostics.append(
            Diagnostic(
                level="info",
                code="extension_from_content",
                message=(
                    f"O arquivo chegou como {named}, mas o conteúdo é {_CONTAINER_NAMES.get(real, real)}: guardado "
                    f"como {real} (o conteúdo não foi alterado)."
                ),
            )
        )
    project_dir = store.project_dir(project_id)
    target = project_dir / "source" / file_name
    name = (project_name or "").strip() or Path(original_name).stem.strip() or "Vídeo novo"
    now = utc_now()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(file), target)
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO projects (id, name, language, aspect_ratio, revision, storyboard_revision, "
                "transcript_revision, created_at, updated_at) VALUES (?, ?, ?, ?, 1, 0, 0, ?, ?)",
                (project_id, name[:200], language or "und", aspect_ratio(info.width, info.height), now, now),
            )
            conn.execute(
                "INSERT INTO imports (id, project_id, package_kind, fingerprint, package_root, mode, source_url, "
                "method, flags_json, notes_json, files_json, diagnostics_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'copy', ?, ?, ?, ?, ?, ?, ?)",
                (
                    import_id,
                    project_id,
                    origin,
                    stamp,
                    "",
                    source_url,
                    "vTower (link público)" if origin == KIND_URL else "arquivo enviado pelo navegador",
                    dumps({"analysis": "pending", "original_preserved": True}),
                    dumps(
                        [
                            "O vídeo original foi guardado sem alteração; a análise trabalha sobre ele.",
                            "Nada foi aprovado: tudo o que a análise sugerir entra como rascunho para revisão.",
                        ]
                    ),
                    dumps(
                        [
                            {
                                "path": f"source/{file_name}",
                                "role": "original",
                                "bytes": info.size_bytes,
                                "sha256": digest,
                                "original_name": original_name,
                            }
                        ]
                    ),  # fmt: skip
                    dumps([d.model_dump() for d in diagnostics]),
                    now,
                ),
            )
            conn.execute(
                "INSERT INTO source_media (id, project_id, import_id, role, derived_from_id, source_url, storage, "
                "relative_path, sha256, declared_sha256, size_bytes, duration_us, measured_duration_us, width, height, "
                "fps, container, mime_type, video_codec, audio_codec, codecs, availability, provenance_json, created_at) "
                "VALUES (?, ?, ?, 'original', NULL, ?, 'project', ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, "
                "'available', ?, ?)",
                (
                    media_id,
                    project_id,
                    import_id,
                    source_url,
                    f"source/{file_name}",
                    digest,
                    info.size_bytes,
                    info.duration_us,
                    info.duration_us,
                    info.width,
                    info.height,
                    info.fps,
                    info.container,
                    mime_for(target),
                    info.video_codec,
                    info.audio_codec,
                    dumps(
                        {
                            "kind": origin,
                            "original_name": original_name,
                            "original_preserved": True,
                            "probe": info.summary(),
                            **(provenance or {}),
                        }
                    ),
                    now,
                ),
            )
            how = "baixado pelo vTower" if origin == KIND_URL else "enviado do computador"
            conn.execute(
                "INSERT INTO history (project_id, event_kind, subject_type, subject_id, subject_revision, summary, "
                "details_json, actor, created_at) VALUES (?, 'media_imported', 'project', ?, NULL, ?, ?, ?, ?)",
                (
                    project_id,
                    project_id,
                    f"Vídeo {how}: {original_name}.",
                    dumps(
                        {
                            "import_id": import_id,
                            "media_id": media_id,
                            "sha256": digest,
                            "source_url": source_url,
                        }
                    ),
                    actor,
                    now,
                ),
            )
    except BaseException:
        shutil.rmtree(project_dir, ignore_errors=True)
        file.unlink(missing_ok=True)
        raise
    return MediaImportResult(
        project_id=project_id,
        media_id=media_id,
        import_id=import_id,
        created=True,
        diagnostics=diagnostics,
        probe=info,
    )


def check_media(path: Path, settings: Settings) -> MediaProbe:
    """Atalho usado pela API: lê o arquivo e recusa o que não for vídeo."""
    try:
        return probe_media(path, settings)
    except ImportRejected:
        path.unlink(missing_ok=True)
        raise
