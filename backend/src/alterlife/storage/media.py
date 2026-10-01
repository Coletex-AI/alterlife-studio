"""Arquivos do estúdio: validação de caminhos de pacote, cópia com hash e resolução por ID.

Regra central: um caminho que veio de um pacote ou do banco só é aberto depois de provar que
continua dentro da raiz autorizada (sem absolutos, sem `..`, sem unidade Windows, sem fuga por
link simbólico). O navegador nunca fornece caminhos; ele pede arquivos por ID.
"""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from pathlib import Path, PurePosixPath

CHUNK = 1024 * 1024
_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_WINDOWS_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
MIME_TYPES = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class UnsafePath(ValueError):
    """Caminho recusado por poder sair da raiz autorizada."""


def normalize_relative_path(raw: object) -> PurePosixPath:
    """Valida um caminho relativo de pacote. Aceita `/` e `\\` (pacotes gerados no Windows)."""
    if not isinstance(raw, str) or not raw.strip():
        raise UnsafePath("caminho vazio ou não textual")
    if "\x00" in raw:
        raise UnsafePath("caminho com caractere nulo")
    text = raw.strip().replace("\\", "/")
    if text.startswith("/"):
        raise UnsafePath("caminho absoluto não é permitido")
    if _DRIVE_RE.match(text):
        raise UnsafePath("caminho com unidade Windows (ex.: C:) não é permitido")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts:
        raise UnsafePath("caminho vazio")
    for part in parts:
        if part == "..":
            raise UnsafePath("'..' sairia da raiz do pacote")
        if ":" in part:
            raise UnsafePath("':' não é permitido em nomes de arquivo")
        if part.rstrip(" .") != part:
            raise UnsafePath("nome terminado em espaço ou ponto não é portável para o Windows")
        if part.split(".")[0].lower() in _WINDOWS_RESERVED:
            raise UnsafePath(f"'{part}' é um nome reservado no Windows")
    return PurePosixPath(*parts)


def safe_join(root: Path, relative: object) -> Path:
    """Junta raiz e caminho relativo validado; recusa se o destino real sair da raiz."""
    rel = normalize_relative_path(relative if not isinstance(relative, PurePosixPath) else str(relative))
    base = root.resolve()
    candidate = base.joinpath(*rel.parts).resolve()
    if not candidate.is_relative_to(base):
        raise UnsafePath("o destino real fica fora da raiz (link simbólico?)")
    return candidate


def sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def copy_with_hash(source: Path, target: Path) -> tuple[str, int]:
    """Copia lendo uma vez só, calcula SHA-256 e troca atomicamente o arquivo final."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.parcial")
    digest = hashlib.sha256()
    size = 0
    try:
        with source.open("rb") as reader, temporary.open("wb") as writer:
            while chunk := reader.read(CHUNK):
                digest.update(chunk)
                writer.write(chunk)
                size += len(chunk)
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()
    return digest.hexdigest(), size


def mime_type_for(path: str | PurePosixPath) -> str:
    return MIME_TYPES.get(PurePosixPath(str(path)).suffix.lower(), "application/octet-stream")


def check_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError, TypeError) as exc:
        raise UnsafePath("identificador inválido") from exc


class MediaStore:
    """Localiza arquivos do estúdio. `project`: dentro de data/…/projects/<id>; `linked`: no pacote."""

    def __init__(self, projects_dir: Path) -> None:
        self.projects_dir = projects_dir

    def project_dir(self, project_id: str) -> Path:
        return self.projects_dir / check_uuid(project_id)

    def resolve(self, *, project_id: str, storage: str, relative_path: str, linked_root: str | None) -> Path:
        if storage == "project":
            base = self.project_dir(project_id)
        elif storage == "linked":
            if not linked_root:
                raise UnsafePath("arquivo vinculado sem pacote de origem registrado")
            base = Path(linked_root)
        else:
            raise UnsafePath(f"armazenamento desconhecido: {storage}")
        return safe_join(base, relative_path)
