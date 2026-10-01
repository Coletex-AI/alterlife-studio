"""Leitura mínima de MP4/ISO BMFF em Python puro (sem ffprobe).

Extrai o necessário para a revisão: duração, dimensões, fps e codecs no formato RFC 6381
(ex.: ``hvc1.1.6.L186.90``, ``mp4a.40.5``) para o navegador responder ``canPlayType``.
Não decodifica mídia. Arquivos que não seguem a estrutura esperada retornam ``Mp4Error``.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

MAX_MOOV_BYTES = 64 * 1024 * 1024
_CONTAINER_BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"dinf"}


class Mp4Error(ValueError):
    """Estrutura MP4 ausente ou inválida."""


@dataclass
class TrackInfo:
    kind: str  # "video", "audio" ou outro handler
    fourcc: str | None = None
    codec: str | None = None  # nome curto: hevc, h264, aac, opus...
    codec_string: str | None = None  # RFC 6381
    duration_us: int | None = None
    width: int | None = None
    height: int | None = None
    fps: Fraction | None = None
    sample_rate: int | None = None
    channels: int | None = None


@dataclass
class Mp4Info:
    duration_us: int | None
    major_brand: str | None
    tracks: list[TrackInfo] = field(default_factory=list)

    @property
    def video(self) -> TrackInfo | None:
        return next((t for t in self.tracks if t.kind == "video"), None)

    @property
    def audio(self) -> TrackInfo | None:
        return next((t for t in self.tracks if t.kind == "audio"), None)

    @property
    def codecs(self) -> str | None:
        parts = [t.codec_string for t in (self.video, self.audio) if t is not None and t.codec_string]
        return ", ".join(parts) or None


_CODEC_NAMES = {
    "hvc1": "hevc",
    "hev1": "hevc",
    "avc1": "h264",
    "avc3": "h264",
    "av01": "av1",
    "vp09": "vp9",
    "mp4a": "aac",
    "Opus": "opus",
}


def _iter_boxes(data: bytes, start: int = 0, end: int | None = None):
    end = len(data) if end is None else end
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack_from(">I4s", data, pos)
        header = 8
        if size == 1:
            if pos + 16 > end:
                raise Mp4Error("caixa MP4 truncada")
            size = struct.unpack_from(">Q", data, pos + 8)[0]
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            raise Mp4Error(f"caixa {kind!r} com tamanho inválido")
        yield kind, pos + header, pos + size
        pos += size


def _find(data: bytes, start: int, end: int, kind: bytes) -> tuple[int, int] | None:
    for box_kind, body_start, body_end in _iter_boxes(data, start, end):
        if box_kind == kind:
            return body_start, body_end
    return None


def _find_path(data: bytes, start: int, end: int, *path: bytes) -> tuple[int, int] | None:
    span: tuple[int, int] | None = (start, end)
    for kind in path:
        if span is None:
            return None
        span = _find(data, span[0], span[1], kind)
    return span


def _read_moov(handle: BinaryIO, file_size: int) -> tuple[bytes, str | None]:
    pos = 0
    major_brand = None
    moov = None
    while pos + 8 <= file_size:
        handle.seek(pos)
        header = handle.read(16)
        if len(header) < 8:
            break
        size, kind = struct.unpack_from(">I4s", header, 0)
        header_size = 8
        if size == 1:
            size = struct.unpack_from(">Q", header, 8)[0]
            header_size = 16
        elif size == 0:
            size = file_size - pos
        if size < header_size:
            raise Mp4Error("caixa de topo com tamanho inválido")
        if kind == b"ftyp":
            handle.seek(pos + header_size)
            major_brand = handle.read(4).decode("ascii", "replace")
        elif kind == b"moov":
            if size > MAX_MOOV_BYTES:
                raise Mp4Error("caixa moov grande demais para leitura segura")
            handle.seek(pos + header_size)
            moov = handle.read(size - header_size)
        pos += size
    if moov is None:
        raise Mp4Error("arquivo sem caixa moov (não é MP4 ou está incompleto)")
    return moov, major_brand


def _full_box_version(data: bytes, start: int) -> int:
    return data[start]


def _duration(data: bytes, start: int) -> tuple[int, int]:
    """(timescale, duração) de mvhd/mdhd, versões 0 e 1."""
    version = _full_box_version(data, start)
    if version == 1:
        timescale, duration = struct.unpack_from(">IQ", data, start + 4 + 16)
    else:
        timescale, duration = struct.unpack_from(">II", data, start + 4 + 8)
    return timescale, duration


def _to_us(duration: int, timescale: int) -> int | None:
    if not timescale or duration in (0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
        return None
    return round(Fraction(duration * 1_000_000, timescale))


def _reverse_bits32(value: int) -> int:
    result = 0
    for _ in range(32):
        result = (result << 1) | (value & 1)
        value >>= 1
    return result


def _hevc_codec_string(fourcc: str, cfg: bytes) -> str:
    """ISO/IEC 14496-15, anexo E: hvc1.<espaço+perfil>.<compat>.<tier+nível>.<restrições>."""
    if len(cfg) < 13:
        return fourcc
    byte1 = cfg[1]
    profile_space = byte1 >> 6
    tier = "H" if (byte1 >> 5) & 1 else "L"
    profile_idc = byte1 & 0x1F
    compat = struct.unpack_from(">I", cfg, 2)[0]
    constraints = cfg[6:12]
    level_idc = cfg[12]
    space = ("", "A", "B", "C")[profile_space]
    parts = [fourcc, f"{space}{profile_idc}", f"{_reverse_bits32(compat):X}", f"{tier}{level_idc}"]
    trimmed = constraints.rstrip(b"\x00")
    parts.extend(f"{b:X}" for b in trimmed)
    return ".".join(parts)


def _read_descriptor(data: bytes, pos: int) -> tuple[int, int, int]:
    """(tag, início do conteúdo, tamanho) de um descritor MPEG-4 com tamanho expansível."""
    tag = data[pos]
    pos += 1
    size = 0
    for _ in range(4):
        byte = data[pos]
        pos += 1
        size = (size << 7) | (byte & 0x7F)
        if not byte & 0x80:
            break
    return tag, pos, size


def _aac_codec_string(esds: bytes) -> str:
    """mp4a.<objectTypeIndication>.<audioObjectType>, lendo ES/DecoderConfig/AudioSpecificConfig."""
    try:
        tag, pos, _ = _read_descriptor(esds, 4)  # pula versão/flags
        if tag != 0x03:
            return "mp4a"
        flags = esds[pos + 2]
        pos += 3
        if flags & 0x80:
            pos += 2
        if flags & 0x40:
            pos += 1 + esds[pos]
        if flags & 0x20:
            pos += 2
        tag, pos, _ = _read_descriptor(esds, pos)
        if tag != 0x04:
            return "mp4a"
        object_type = esds[pos]
        if object_type != 0x40:
            return f"mp4a.{object_type:X}"
        tag, pos, _ = _read_descriptor(esds, pos + 13)
        if tag != 0x05:
            return "mp4a.40"
        aot = esds[pos] >> 3
        if aot == 31:
            aot = 32 + (((esds[pos] & 0x07) << 3) | (esds[pos + 1] >> 5))
        return f"mp4a.40.{aot}"
    except IndexError:
        return "mp4a"


def _parse_stsd(data: bytes, start: int, end: int, track: TrackInfo) -> None:
    entry_count = struct.unpack_from(">I", data, start + 4)[0]
    if entry_count < 1:
        return
    size, kind = struct.unpack_from(">I4s", data, start + 8)
    entry_start = start + 16
    entry_end = start + 8 + size
    if entry_end > end:
        raise Mp4Error("stsd truncado")
    fourcc = kind.decode("latin-1")
    track.fourcc = fourcc
    track.codec = _CODEC_NAMES.get(fourcc, fourcc)
    if track.kind == "video":
        track.width, track.height = struct.unpack_from(">HH", data, entry_start + 24)
        children = entry_start + 78
        if fourcc in ("hvc1", "hev1"):
            cfg = _find(data, children, entry_end, b"hvcC")
            track.codec_string = _hevc_codec_string(fourcc, data[cfg[0] : cfg[1]]) if cfg else fourcc
        elif fourcc in ("avc1", "avc3"):
            cfg = _find(data, children, entry_end, b"avcC")
            if cfg and cfg[1] - cfg[0] >= 4:
                profile, compat, level = data[cfg[0] + 1], data[cfg[0] + 2], data[cfg[0] + 3]
                track.codec_string = f"{fourcc}.{profile:02X}{compat:02X}{level:02X}"
            else:
                track.codec_string = fourcc
        else:
            track.codec_string = fourcc
    elif track.kind == "audio":
        sound_version = struct.unpack_from(">H", data, entry_start + 8)[0]
        track.channels = struct.unpack_from(">H", data, entry_start + 16)[0]
        track.sample_rate = struct.unpack_from(">I", data, entry_start + 24)[0] >> 16
        # Descrições de som QuickTime v1/v2 têm campos extras antes das caixas filhas.
        children = entry_start + 28 + {1: 16, 2: 36}.get(sound_version, 0)
        if fourcc == "mp4a":
            esds = _find(data, children, entry_end, b"esds")
            track.codec_string = _aac_codec_string(data[esds[0] : esds[1]]) if esds else "mp4a"
        elif fourcc == "Opus":
            track.codec_string = "opus"
        else:
            track.codec_string = fourcc


def _video_fps(data: bytes, stbl: tuple[int, int], timescale: int) -> Fraction | None:
    stts = _find(data, stbl[0], stbl[1], b"stts")
    if stts is None or not timescale:
        return None
    count = struct.unpack_from(">I", data, stts[0] + 4)[0]
    samples = 0
    ticks = 0
    for index in range(count):
        sample_count, delta = struct.unpack_from(">II", data, stts[0] + 8 + index * 8)
        samples += sample_count
        ticks += sample_count * delta
    if not samples or not ticks:
        return None
    return Fraction(samples * timescale, ticks)


def probe_mp4(path: Path) -> Mp4Info:
    """Lê a estrutura de um MP4. Levanta Mp4Error se não for possível."""
    file_size = path.stat().st_size
    with path.open("rb") as handle:
        moov, major_brand = _read_moov(handle, file_size)
    try:
        mvhd = _find(moov, 0, len(moov), b"mvhd")
        movie_us = None
        if mvhd:
            movie_timescale, movie_duration = _duration(moov, mvhd[0])
            movie_us = _to_us(movie_duration, movie_timescale)
        info = Mp4Info(duration_us=movie_us, major_brand=major_brand)
        for kind, start, end in _iter_boxes(moov):
            if kind != b"trak":
                continue
            hdlr = _find_path(moov, start, end, b"mdia", b"hdlr")
            handler = moov[hdlr[0] + 8 : hdlr[0] + 12] if hdlr else b""
            track = TrackInfo(
                kind={b"vide": "video", b"soun": "audio"}.get(handler, handler.decode("latin-1"))
            )
            mdhd = _find_path(moov, start, end, b"mdia", b"mdhd")
            timescale = 0
            if mdhd:
                timescale, duration = _duration(moov, mdhd[0])
                track.duration_us = _to_us(duration, timescale)
            stbl = _find_path(moov, start, end, b"mdia", b"minf", b"stbl")
            if stbl:
                stsd = _find(moov, stbl[0], stbl[1], b"stsd")
                if stsd:
                    _parse_stsd(moov, stsd[0], stsd[1], track)
                if track.kind == "video":
                    track.fps = _video_fps(moov, stbl, timescale)
            info.tracks.append(track)
    except (struct.error, IndexError, TypeError) as exc:
        raise Mp4Error(f"estrutura MP4 inválida: {exc}") from exc
    return info


def format_fps(fps: Fraction | None) -> str | None:
    if fps is None:
        return None
    if fps.denominator == 1:
        return str(fps.numerator)
    return f"{float(fps):.3f}".rstrip("0").rstrip(".")
