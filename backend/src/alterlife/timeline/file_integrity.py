"""Integridade dos arquivos das saídas com snapshot (montagem fina, R-MF-10 e MF-P3-C).

Tamanho e data iguais não provam bytes iguais: um arquivo pode ser trocado por outro do mesmo tamanho com a data
anterior restaurada. Por isso não há cache por metadados aqui:
- ``file_state`` relê os bytes inteiros e compara o SHA-256 com o registrado (usado só nas saídas compatíveis com o
  snapshot de agora, ao decidir se são atuais);
- ``verified_copy`` copia o arquivo para um temporário privado calculando o SHA-256 durante a cópia; só se bater a
  cópia é entregue. Assim, o que sai na resposta (inteira, ``Range``, ``HEAD`` ou condicional) são exatamente os bytes
  conferidos, mesmo que o original mude depois.
Ausente, alterado ou com erro de leitura nunca libera a saída.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import time
from pathlib import Path

from ..domain.assembly import FileState
from ..domain.errors import DomainError, NotFound

CHUNK = 1024 * 1024
STALE_COPY_S = 3600


class FileChanged(DomainError):
    code = "file_changed"
    http_status = 409


class FileUnreadable(DomainError):
    code = "file_unreadable"
    http_status = 409


def file_state(path: Path, size: int | None, sha256: str | None) -> FileState:
    try:
        if not path.is_file():
            return "ausente"
        if size is not None and path.stat().st_size != size:
            return "alterado"
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(CHUNK), b""):
                digest.update(chunk)
    except OSError:
        return "ilegivel"
    return "ok" if sha256 and digest.hexdigest() == sha256 else "alterado"


def verified_copy(path: Path, size: int | None, sha256: str | None, folder: Path) -> Path:
    """Cópia privada com os bytes conferidos (quem chama apaga depois de entregar)."""
    if not path.is_file():
        raise NotFound("Arquivo da saída ausente.", code="file_missing")
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="entrega-", suffix=path.suffix, dir=folder)
    target = Path(name)
    digest = hashlib.sha256()
    written = 0
    try:
        with os.fdopen(fd, "wb") as out, path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(CHUNK), b""):
                digest.update(chunk)
                out.write(chunk)
                written += len(chunk)
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise FileUnreadable("Não deu para ler o arquivo da saída: nada foi entregue.") from exc
    if not sha256 or digest.hexdigest() != sha256 or (size is not None and written != size):
        target.unlink(missing_ok=True)
        raise FileChanged(
            "O arquivo desta saída não é mais o que foi registrado (os bytes mudaram): nada foi entregue."
        )
    return target


def clean_stale_copies(folder: Path, max_age_s: float = STALE_COPY_S) -> int:
    """Apaga cópias de entrega esquecidas (por exemplo, depois de uma queda do servidor)."""
    if not folder.is_dir():
        return 0
    removed = 0
    limit = time.time() - max_age_s
    for item in folder.glob("entrega-*"):
        try:
            if item.stat().st_mtime < limit:
                item.unlink()
                removed += 1
        except OSError:
            continue
    return removed
