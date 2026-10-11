"""Banco de movimentos: importar por link (vTower) e cortar em 9:16 centrado (T40, retomada 1).

- Link: o vTower baixa (com os cookies DELE; o estúdio não lê nem copia o arquivo) e o vídeo entra pelo caminho de
  sempre (original como chegou, SHA-256, trecho, miniatura e folha), com o direito **referência de terceiro** (decisão de
  Coletex, 10/10/2026: sem aviso extra) e link, autor/canal, data e título na origem.
- 9:16: vídeo horizontal (ou de outra proporção) não é recusado: “Cortar em 9:16” cria um movimento NOVO, vertical,
  pelo centro, com o FFmpeg. O original continua no banco, intacto (a troca de pessoa lê o original de cada movimento,
  então o corte precisa ser o original do novo).
"""

from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from ..config import Settings
from ..domain.errors import ImportRejected, InvalidOperation
from ..domain.influencer import MotionLinkImport, MotionPatch, MotionView
from ..imports.url import validate_public_url
from ..integrations import local_tools
from ..storage.database import Database
from ..storage.media import MediaStore
from .motions import MAX_MOTION_BYTES, _ffmpeg, file_of, import_motion, motion_row, motion_view, update_motion

TARGET_RATIO = 9 / 16


def _date(value: object) -> str | None:
    text = str(value or "")
    return f"{text[6:8]}/{text[4:6]}/{text[0:4]}" if len(text) == 8 and text.isdigit() else None


def link_origin(url: str, meta: dict, when: datetime) -> tuple[str, str, str]:
    """(origem, autor/canal, título) a partir do que o vTower trouxe. Campo ausente fica de fora (não é inventado)."""
    author = next(
        (str(meta[k]) for k in ("uploader", "channel", "creator", "uploader_id") if meta.get(k)), ""
    )
    title = str(meta.get("title") or meta.get("titulo") or "").strip()
    parts = [
        f"Link: {meta.get('webpage_url') or url}",
        f"Autor/canal: {author}" if author else "",
        f"Publicado em: {_date(meta.get('upload_date'))}" if _date(meta.get("upload_date")) else "",
        f"Título: {title}" if title else "",
        f"Baixado pelo vTower em {when:%d/%m/%Y %H:%M}",
    ]
    return "; ".join(p for p in parts if p)[:1000], author[:300], title


def import_from_link(
    db: Database, store: MediaStore, settings: Settings, project_id: str, data: MotionLinkImport, actor: str
) -> MotionView:
    url = validate_public_url(data.url)
    with tempfile.TemporaryDirectory(prefix="alterlife-movimento-link-") as work:
        result = local_tools.run_vtower_motion_download(settings, url, Path(work))
        if result.path.stat().st_size > MAX_MOTION_BYTES:
            raise ImportRejected(
                f"O vídeo tem mais de {MAX_MOTION_BYTES // (1024 * 1024)} MB: o banco guarda trechos curtos."
            )
        origin, author, title = link_origin(url, result.metadata, datetime.now())
        name = data.title.strip() or title or f"Vídeo de {urlsplit(url).hostname or 'link'}"
        return import_motion(
            db, store, settings, project_id, result.path, original_name=result.path.name, title=name[:120],
            kind=data.kind, rights="third_party", origin=origin, performer=author, rights_note="", actor=actor,
        )  # fmt: skip


def center_crop(width: int, height: int) -> tuple[int, int, int, int]:
    """(largura, altura, x, y) do maior retângulo 9:16 no centro, em números pares (H.264)."""
    if width / height > TARGET_RATIO:
        w, h = int(height * TARGET_RATIO) // 2 * 2, height // 2 * 2
    else:
        w, h = width // 2 * 2, int(width / TARGET_RATIO) // 2 * 2
    return w, h, (width - w) // 2, (height - h) // 2


def vertical_copy(
    db: Database, store: MediaStore, settings: Settings, motion_id: str, actor: str
) -> MotionView:
    """Novo movimento com o corte 9:16 centrado do original; o de origem fica como está (mesmo arquivo e revisão)."""
    with db.read() as conn:
        row = motion_row(conn, motion_id)
        source = motion_view(row)
    if source.compat.aspect_ok:
        raise InvalidOperation("Este vídeo já é vertical 9:16.", code="motion_already_vertical")
    if not source.width or not source.height:
        raise InvalidOperation(
            "O formato do vídeo não foi medido: não dá para cortar.", code="motion_no_size"
        )
    original, _ = file_of(store, row, "original")
    w, h, x, y = center_crop(source.width, source.height)
    with tempfile.TemporaryDirectory(prefix="alterlife-corte-9x16-") as work:
        cropped = Path(work) / "corte-9x16.mp4"
        audio = ["-map", "0:a:0", "-c:a", "aac", "-b:a", "160k"] if source.has_audio else ["-an"]
        _ffmpeg(settings, [
            "-i", str(original), "-map", "0:v:0", *audio, "-vf", f"crop={w}:{h}:{x}:{y}", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(cropped),
        ])  # fmt: skip
        origin = (
            f"{source.origin}; " if source.origin else ""
        ) + (
            f"Corte 9:16 centrado ({w}×{h} de {source.width}×{source.height}) do movimento “{source.title}” "
            f"(sha256 {source.original_sha256[:12]}…), que continua no banco"
        )  # fmt: skip
        made = import_motion(
            db, store, settings, source.project_id, cropped, original_name="corte-9x16.mp4",
            title=f"{source.title} (9:16)"[:120], kind=source.kind, rights=source.rights, origin=origin[:1000],
            performer=source.performer, rights_note=source.rights_note, actor=actor,
        )  # fmt: skip
    if (made.trim_start_us, made.trim_end_us) != (source.trim_start_us, source.trim_end_us):
        # Mesmo trecho escolhido no original; a conferência visual fica para a pessoa (o corte pode tirar o corpo).
        made = update_motion(
            db, store, settings, made.id,
            MotionPatch(expected_revision=made.revision, trim_start_us=source.trim_start_us,
                        trim_end_us=source.trim_end_us, keep_audio=source.keep_audio and source.has_audio),
            actor,
        )  # fmt: skip
    return made
