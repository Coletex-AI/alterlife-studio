"""Imagens carregadas para a biblioteca: reconhecidas pelo conteúdo, nunca pela extensão ou pelo navegador.

Só PNG, JPEG e WebP. O tipo vem dos bytes iniciais e as dimensões do cabeçalho; se as dimensões não puderem
ser lidas, a imagem é recusada (assim um arquivo qualquer com o começo certo não entra). SVG e HTML nunca
são aceitos: poderiam carregar script.
"""

from __future__ import annotations

import re
import struct
import unicodedata
from dataclasses import dataclass

from ..domain.errors import InvalidOperation

MAX_REFERENCE_IMAGE_BYTES = 25 * 1024 * 1024
MAX_DIMENSION = 20_000

_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
_STANDALONE_MARKERS = {0x01, *range(0xD0, 0xD8)}


@dataclass(frozen=True)
class ImageInfo:
    mime_type: str
    extension: str
    width: int
    height: int


def _unsupported(message: str = "") -> InvalidOperation:
    detail = f" {message}" if message else ""
    return InvalidOperation(f"Imagem não aceita: envie PNG, JPEG ou WebP.{detail}", code="unsupported_image")


def _png(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def _jpeg(data: bytes) -> tuple[int, int] | None:
    i = 2
    size = len(data)
    while i + 4 <= size:
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:  # bytes de preenchimento
            i += 1
            continue
        if marker in _STANDALONE_MARKERS:
            i += 2
            continue
        if marker in (0xD9, 0xDA):  # fim da imagem ou início dos dados, sem quadro antes
            return None
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if length < 2:
            return None
        if marker in _SOF_MARKERS:
            if i + 9 > size:
                return None
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        i += 2 + length
    return None


def _webp(data: bytes) -> tuple[int, int] | None:
    if len(data) < 30:
        return None
    chunk = data[12:16]
    if chunk == b"VP8 ":
        if data[23:26] != b"\x9d\x01\x2a":
            return None
        width, height = struct.unpack("<HH", data[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if chunk == b"VP8L":
        if data[20] != 0x2F:
            return None
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8X":
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
        return width, height
    return None


def inspect_image(data: bytes) -> ImageInfo:
    """Tipo e dimensões a partir do conteúdo. Recusa (422) o que não for PNG, JPEG ou WebP legível."""
    if not data:
        raise _unsupported("O arquivo está vazio.")
    if len(data) > MAX_REFERENCE_IMAGE_BYTES:
        limit = MAX_REFERENCE_IMAGE_BYTES // (1024 * 1024)
        raise InvalidOperation(
            f"A imagem tem mais de {limit} MB. Reduza o tamanho e envie de novo.", code="image_too_large"
        )
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime, extension, dimensions = "image/png", ".png", _png(data)
    elif data.startswith(b"\xff\xd8\xff"):
        mime, extension, dimensions = "image/jpeg", ".jpg", _jpeg(data)
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime, extension, dimensions = "image/webp", ".webp", _webp(data)
    else:
        raise _unsupported()
    if dimensions is None:
        raise _unsupported("Não foi possível ler as dimensões: o arquivo parece corrompido.")
    width, height = dimensions
    if not (1 <= width <= MAX_DIMENSION and 1 <= height <= MAX_DIMENSION):
        raise _unsupported(f"Dimensões fora do esperado ({width}×{height}).")
    return ImageInfo(mime_type=mime, extension=extension, width=width, height=height)


_UNSAFE_NAME = re.compile(r"[\x00-\x1f\x7f/\\:*?\"<>|]+")


def clean_original_name(raw: str | None) -> str | None:
    """Nome original só para exibição: sem pastas, sem caracteres de controle, até 200 caracteres."""
    if not raw:
        return None
    name = unicodedata.normalize("NFC", raw).replace("\\", "/").rsplit("/", 1)[-1]
    name = _UNSAFE_NAME.sub("_", name).strip(" .")
    return name[:200] or None
