"""Importação de pacote no formato do piloto.

Formato (caminhos relativos à pasta do pacote):
- ``storyboard.json`` (obrigatório): mídia declarada, método, cenas com intervalos e incertezas;
- ``transcricao_whisper.json``: segmentos únicos de fala (fonte única, sem duplicação);
- ``frames.json``: frames observados com tempo e caminho;
- ``media.json`` (conferência) e o vídeo (``referencia.mp4`` por padrão).

Fluxo: validar tudo antes de gravar (``prepare_pilot_import``), depois copiar arquivos (modo
cópia) e gravar em uma única transação. Qualquer caminho que escape da raiz recusa o pacote
inteiro. Mídia ou frame ausente vira diagnóstico, não sucesso fictício.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from math import gcd
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..domain.errors import ImportRejected, InvalidOperation, NotFound
from ..domain.models import MIN_BLOCK_US, BoundaryKind, Diagnostic, ReviewState
from ..domain.timecode import format_seconds, seconds_to_us
from ..media.mp4 import Mp4Error, format_fps, probe_mp4
from ..storage.database import Database, dumps, utc_now
from ..storage.media import (
    MediaStore,
    UnsafePath,
    copy_with_hash,
    mime_type_for,
    normalize_relative_path,
    safe_join,
    sha256_file,
)

PACKAGE_KIND = "pilot_v1"
STORYBOARD = "storyboard.json"
TRANSCRIPT = "transcricao_whisper.json"
FRAMES = "frames.json"
MEDIA_JSON = "media.json"
DEFAULT_MEDIA = "referencia.mp4"
PROVENANCE_FILES = ("relatorio_piloto.md", "verificacao.json")
DEFAULT_MAX_FILE_BYTES = 100 * 1024 * 1024

# ------------------------------------------------------------------ esquema do pacote


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="allow")


class PilotMedia(_Lenient):
    duration_seconds: Decimal = Field(gt=0)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    fps: Decimal | None = None
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")
    audio_streams: int | None = None
    path: str | None = None


class PilotSegment(_Lenient):
    text: str
    start: Decimal
    end: Decimal
    speaker: str | None = None


class PilotFrameRef(_Lenient):
    time: Decimal
    path: str


class PilotScene(_Lenient):
    id: int | str
    start: Decimal
    end: Decimal
    boundary_status: str | None = None
    title: str = ""
    frame_candidate: PilotFrameRef | None = None
    visual_observed: str = ""
    narrative_inference: str = ""
    transcript_segments: list[PilotSegment] = Field(default_factory=list)
    uncertainties: str = ""
    approved: bool | None = None


class PilotStoryboard(_Lenient):
    source_url: str | None = None
    media: PilotMedia
    method: str | None = None
    original_anchor_images_recovered: bool | None = None
    scene_count_is_original_shot_count: bool | None = None
    scenes: list[PilotScene] = Field(min_length=1)


class PilotTranscript(_Lenient):
    segments: list[PilotSegment]
    language: str | None = None
    source: str | None = None


# ------------------------------------------------------------------ estruturas preparadas


@dataclass
class PreparedFile:
    role: str  # media | frame | package_json | provenance
    relative: PurePosixPath
    source: Path
    exists: bool
    size: int | None = None
    sha256: str | None = None


@dataclass
class PreparedFrame:
    file: PreparedFile
    time_us: int
    origin: str  # frames.json | frame_candidate


@dataclass
class PreparedSegment:
    source_index: int
    start_us: int
    end_us: int
    text: str
    speaker: str | None


@dataclass
class PreparedScene:
    label: str
    title: str
    start_us: int
    end_us: int
    observed_visual: str
    narrative_inference: str
    uncertainty_notes: str
    boundary_status: str | None
    frame_relative: PurePosixPath | None


@dataclass
class PreparedImport:
    root: Path
    storyboard: PilotStoryboard
    fingerprint: str
    duration_us: int
    language: str
    aspect_ratio: str
    source_method: str
    media: PreparedFile
    media_probe: dict[str, Any]
    frames: list[PreparedFrame]
    segments: list[PreparedSegment]
    scenes: list[PreparedScene]
    extra_files: list[PreparedFile]
    diagnostics: list[Diagnostic] = field(default_factory=list)

    def all_files(self) -> list[PreparedFile]:
        return [self.media, *(f.file for f in self.frames), *self.extra_files]


@dataclass
class ImportResult:
    project_id: str
    created: bool
    import_id: str | None
    diagnostics: list[Diagnostic]


@dataclass
class PackageCandidate:
    package_id: str
    root: Path
    display_path: str
    name: str
    readable: bool
    suggested_name: str = ""
    problem: str | None = None
    source_url: str | None = None
    fingerprint: str | None = None
    duration_us: int | None = None
    scene_count: int | None = None
    segment_count: int | None = None
    frame_count: int | None = None


# ------------------------------------------------------------------ utilitários


def _fmt_mb(size: int) -> str:
    return f"{size / (1024 * 1024):.1f}".replace(".", ",") + " MB"


def _read_json(path: Path, max_bytes: int, label: str) -> tuple[Any, bytes]:
    size = path.stat().st_size
    if size > max_bytes:
        raise ImportRejected(
            f"{label} tem {_fmt_mb(size)}; o limite por arquivo é {_fmt_mb(max_bytes)} "
            "(importacao.tamanho_maximo_mb em alterlife.toml)."
        )
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal), raw
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportRejected(f"{label} não é um JSON válido: {exc}") from exc


def _validation_message(label: str, exc: ValidationError) -> str:
    parts = []
    for error in exc.errors()[:5]:
        where = ".".join(str(p) for p in error["loc"])
        parts.append(f"{where}: {error['msg']}")
    return f"{label} não segue o formato esperado ({'; '.join(parts)})."


def _aspect_ratio(width: int | None, height: int | None) -> str | None:
    if not width or not height:
        return None
    divisor = gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def _fingerprint(storyboard: PilotStoryboard, raw: bytes) -> str:
    if storyboard.media.sha256:
        basis = f"{PACKAGE_KIND}|{storyboard.source_url or ''}|{storyboard.media.sha256.lower()}"
    else:
        basis = f"{PACKAGE_KIND}|storyboard|{hashlib.sha256(raw).hexdigest()}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def suggested_name(root: Path, source_url: str | None) -> str:
    """Nome inicial do projeto: o identificador no fim da URL de origem ou o nome da pasta."""
    if source_url:
        tail = source_url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
        if tail and len(tail) <= 40:
            return f"Piloto {tail}"
    return f"Piloto {root.name}"


def package_id_for(root: Path) -> str:
    return hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------------ descoberta


def _describe(root: Path, max_bytes: int) -> PackageCandidate:
    candidate = PackageCandidate(
        package_id=package_id_for(root),
        root=root,
        display_path=str(root),
        name=root.name,
        readable=True,
        suggested_name=suggested_name(root, None),
    )
    try:
        data, raw = _read_json(root / STORYBOARD, max_bytes, STORYBOARD)
        storyboard = PilotStoryboard.model_validate(data)
    except ImportRejected as exc:
        candidate.readable, candidate.problem = False, exc.message
        return candidate
    except ValidationError as exc:
        candidate.readable, candidate.problem = False, _validation_message(STORYBOARD, exc)
        return candidate
    candidate.source_url = storyboard.source_url
    candidate.suggested_name = suggested_name(root, storyboard.source_url)
    candidate.fingerprint = _fingerprint(storyboard, raw)
    candidate.duration_us = seconds_to_us(storyboard.media.duration_seconds)[0]
    candidate.scene_count = len(storyboard.scenes)
    try:
        transcript, _ = _read_json(root / TRANSCRIPT, max_bytes, TRANSCRIPT)
        candidate.segment_count = len(transcript.get("segments", []))
    except (OSError, ImportRejected, AttributeError):
        candidate.segment_count = None
    try:
        frames, _ = _read_json(root / FRAMES, max_bytes, FRAMES)
        candidate.frame_count = len(frames) if isinstance(frames, list) else None
    except (OSError, ImportRejected):
        candidate.frame_count = None
    return candidate


def discover_packages(
    roots: tuple[Path, ...] | list[Path], max_bytes: int = DEFAULT_MAX_FILE_BYTES
) -> list[PackageCandidate]:
    """Pacotes nas raízes configuradas: a própria raiz e suas subpastas diretas com storyboard.json."""
    found: list[PackageCandidate] = []
    seen: set[Path] = set()
    for configured in roots:
        try:
            base = configured.resolve()
        except OSError:
            continue
        if not base.is_dir():
            continue
        options = [base]
        with contextlib.suppress(OSError):
            options += sorted(child for child in base.iterdir() if child.is_dir())
        for option in options:
            try:
                real = option.resolve()
            except OSError:
                continue
            if real in seen or not real.is_relative_to(base) or not (real / STORYBOARD).is_file():
                continue
            seen.add(real)
            found.append(_describe(real, max_bytes))
    return found


def resolve_package(roots: tuple[Path, ...] | list[Path], package_id: str) -> Path:
    """Traduz o ID escolhido no navegador para uma pasta dentro das raízes autorizadas."""
    for candidate in discover_packages(roots):
        if candidate.package_id == package_id:
            return candidate.root
    raise NotFound("Pacote não encontrado nas pastas de importação configuradas.", package_id=package_id)


# ------------------------------------------------------------------ validação


def _prepare_file(
    root: Path, raw_path: object, role: str, max_bytes: int, problems: list[str], where: str
) -> PreparedFile | None:
    try:
        relative = normalize_relative_path(raw_path)
        source = safe_join(root, relative)
    except UnsafePath as exc:
        problems.append(f"Caminho recusado em {where}: “{raw_path}” ({exc}).")
        return None
    prepared = PreparedFile(role=role, relative=relative, source=source, exists=source.is_file())
    if prepared.exists:
        size = source.stat().st_size
        if size > max_bytes:
            problems.append(
                f"{relative} tem {_fmt_mb(size)}; o limite por arquivo é {_fmt_mb(max_bytes)} "
                "(importacao.tamanho_maximo_mb em alterlife.toml)."
            )
            return prepared
        prepared.sha256, prepared.size = sha256_file(source)
    return prepared


def _to_us(value: Decimal, what: str, diagnostics: list[Diagnostic]) -> int:
    us, exact = seconds_to_us(value)
    if not exact:
        diagnostics.append(
            Diagnostic(
                level="warning", code="time_rounded", message=f"{what}: {value} s arredondado para 1 µs."
            )
        )
    return us


def prepare_pilot_import(package_root: Path, max_file_bytes: int = DEFAULT_MAX_FILE_BYTES) -> PreparedImport:
    """Valida o pacote inteiro sem gravar nada. Levanta ImportRejected com todos os problemas."""
    try:
        root = package_root.resolve()
    except OSError as exc:
        raise ImportRejected(f"Pasta do pacote inacessível: {exc}") from exc
    if not root.is_dir():
        raise ImportRejected("Pasta do pacote não encontrada.")
    if not (root / STORYBOARD).is_file():
        raise ImportRejected(f"Esta pasta não é um pacote do piloto: falta {STORYBOARD}.")

    diagnostics: list[Diagnostic] = []
    problems: list[str] = []

    data, raw = _read_json(root / STORYBOARD, max_file_bytes, STORYBOARD)
    try:
        storyboard = PilotStoryboard.model_validate(data)
    except ValidationError as exc:
        raise ImportRejected(_validation_message(STORYBOARD, exc)) from exc

    duration_us = _to_us(storyboard.media.duration_seconds, "Duração da mídia", diagnostics)
    duration_text = format_seconds(duration_us)

    # media.json é conferência: divergência vira aviso.
    if (root / MEDIA_JSON).is_file():
        media_json, _ = _read_json(root / MEDIA_JSON, max_file_bytes, MEDIA_JSON)
        if isinstance(media_json, dict):
            declared = storyboard.media.model_dump()
            for key in ("duration_seconds", "sha256", "width", "height"):
                if key in media_json and media_json[key] != declared.get(key):
                    diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="media_json_mismatch",
                            message=f"media.json diverge do storyboard em {key}: {media_json[key]} ≠ {declared.get(key)}.",
                        )
                    )

    # ---------------- mídia
    media_path = storyboard.media.path or DEFAULT_MEDIA
    media = _prepare_file(root, media_path, "media", max_file_bytes, problems, "media.path")
    media_probe: dict[str, Any] = {}
    if media is not None:
        if not media.exists:
            diagnostics.append(
                Diagnostic(
                    level="error",
                    code="media_missing",
                    path=str(media.relative),
                    message=(
                        f"Mídia ausente: {media.relative} não está no pacote. O projeto é criado sem vídeo; "
                        "blocos, falas e frames continuam revisáveis."
                    ),
                )
            )
        elif media.sha256 is not None:
            declared_sha = (storyboard.media.sha256 or "").lower()
            if declared_sha and declared_sha != media.sha256:
                diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="media_hash_mismatch",
                        path=str(media.relative),
                        message=(
                            f"O SHA-256 de {media.relative} difere do declarado no pacote. O storyboard pode não "
                            "corresponder a este arquivo."
                        ),
                    )
                )
            elif declared_sha:
                diagnostics.append(
                    Diagnostic(
                        level="info",
                        code="media_hash_ok",
                        message="SHA-256 do vídeo confere com o declarado.",
                    )
                )
            try:
                info = probe_mp4(media.source)
            except (Mp4Error, OSError) as exc:
                diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="media_probe_failed",
                        path=str(media.relative),
                        message=f"Não foi possível ler a estrutura do vídeo ({exc}); codecs desconhecidos.",
                    )
                )
            else:
                video, audio = info.video, info.audio
                media_probe = {
                    "measured_duration_us": info.duration_us,
                    "container": "mp4",
                    "video_codec": video.codec if video else None,
                    "audio_codec": audio.codec if audio else None,
                    "codecs": info.codecs,
                    "width": video.width if video else None,
                    "height": video.height if video else None,
                    "fps": format_fps(video.fps) if video else None,
                    "audio_sample_rate": audio.sample_rate if audio else None,
                    "audio_channels": audio.channels if audio else None,
                }
                if info.duration_us is not None and abs(info.duration_us - duration_us) > 100_000:
                    diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="media_duration_mismatch",
                            message=(
                                f"Duração medida no arquivo ({format_seconds(info.duration_us)} s) difere da "
                                f"declarada ({duration_text} s)."
                            ),
                        )
                    )

    # ---------------- falas (fonte única)
    language = "und"
    source_method = "desconhecido"
    raw_segments: list[PilotSegment]
    if (root / TRANSCRIPT).is_file():
        transcript_data, _ = _read_json(root / TRANSCRIPT, max_file_bytes, TRANSCRIPT)
        try:
            transcript = PilotTranscript.model_validate(transcript_data)
        except ValidationError as exc:
            raise ImportRejected(_validation_message(TRANSCRIPT, exc)) from exc
        raw_segments = transcript.segments
        language = (transcript.language or "und").strip() or "und"
        source_method = (transcript.source or "desconhecido").strip() or "desconhecido"
    else:
        unique: dict[tuple[Decimal, Decimal, str], PilotSegment] = {}
        for scene in storyboard.scenes:
            for segment in scene.transcript_segments:
                unique.setdefault((segment.start, segment.end, segment.text), segment)
        raw_segments = sorted(unique.values(), key=lambda s: (s.start, s.end))
        source_method = "storyboard"
        diagnostics.append(
            Diagnostic(
                level="warning" if raw_segments else "info",
                code="transcript_from_storyboard" if raw_segments else "transcript_pending",
                message=(
                    f"{TRANSCRIPT} ausente: falas reconstruídas sem duplicação a partir do storyboard."
                    if raw_segments
                    else "Transcrição pendente: o pacote não traz falas."
                ),
            )
        )

    segments: list[PreparedSegment] = []
    for index, segment in enumerate(raw_segments, start=1):
        start_us = _to_us(segment.start, f"Fala {index} (início)", diagnostics)
        end_us = _to_us(segment.end, f"Fala {index} (fim)", diagnostics)
        if not 0 <= start_us < end_us <= duration_us:
            problems.append(
                f"Fala {index} ({segment.start}–{segment.end} s) fora da duração de {duration_text} s ou com fim antes do início."
            )
            continue
        text = segment.text.strip()
        if not text:
            problems.append(f"Fala {index} ({segment.start}–{segment.end} s) sem texto.")
            continue
        speaker = (
            segment.speaker.strip() if isinstance(segment.speaker, str) and segment.speaker.strip() else None
        )
        segments.append(PreparedSegment(index, start_us, end_us, text, speaker))
    segment_keys = {(s.start_us, s.end_us, s.text): s for s in segments}

    # ---------------- frames observados
    frames: list[PreparedFrame] = []
    frame_by_path: dict[str, PreparedFrame] = {}

    def add_frame(time: Decimal, path: object, origin: str, where: str) -> PreparedFrame | None:
        time_us = _to_us(time, f"Frame {path}", diagnostics)
        if not 0 <= time_us <= duration_us:
            problems.append(f"Frame “{path}” em {time} s fora da duração de {duration_text} s.")
            return None
        prepared = _prepare_file(root, path, "frame", max_file_bytes, problems, where)
        if prepared is None:
            return None
        key = str(prepared.relative)
        if key in frame_by_path:
            return frame_by_path[key]
        if not prepared.exists:
            diagnostics.append(
                Diagnostic(
                    level="warning",
                    code="frame_missing",
                    path=key,
                    message=f"Frame ausente no pacote: {key}. Ele aparece como arquivo ausente.",
                )
            )
        frame = PreparedFrame(prepared, time_us, origin)
        frames.append(frame)
        frame_by_path[key] = frame
        return frame

    if (root / FRAMES).is_file():
        frames_data, _ = _read_json(root / FRAMES, max_file_bytes, FRAMES)
        if not isinstance(frames_data, list):
            raise ImportRejected(f"{FRAMES} deve ser uma lista de frames.")
        for position, item in enumerate(frames_data, start=1):
            try:
                ref = PilotFrameRef.model_validate(item)
            except ValidationError as exc:
                raise ImportRejected(_validation_message(f"{FRAMES} (item {position})", exc)) from exc
            add_frame(ref.time, ref.path, "frames.json", FRAMES)
    else:
        diagnostics.append(
            Diagnostic(
                level="warning",
                code="frames_from_storyboard",
                message=f"{FRAMES} ausente: só os frames candidatos dos blocos foram importados.",
            )
        )

    # ---------------- blocos editoriais
    scenes: list[PreparedScene] = []
    ordered = sorted(storyboard.scenes, key=lambda s: (s.start, s.end))
    for scene in ordered:
        label = str(scene.id)
        start_us = _to_us(scene.start, f"Bloco {label} (início)", diagnostics)
        end_us = _to_us(scene.end, f"Bloco {label} (fim)", diagnostics)
        if not 0 <= start_us < end_us <= duration_us:
            problems.append(
                f"Bloco {label} ({scene.start}–{scene.end} s) fora da duração de {duration_text} s ou com fim antes do início."
            )
            continue
        if end_us - start_us < MIN_BLOCK_US:
            problems.append(f"Bloco {label} tem menos de 0,1 s.")
            continue
        frame_relative = None
        if scene.frame_candidate is not None:
            frame = add_frame(
                scene.frame_candidate.time, scene.frame_candidate.path, "frame_candidate", f"bloco {label}"
            )
            if frame is not None:
                frame_relative = frame.file.relative
                if frame.origin == "frame_candidate" and (root / FRAMES).is_file():
                    diagnostics.append(
                        Diagnostic(
                            level="info",
                            code="candidate_not_in_frames_json",
                            path=str(frame_relative),
                            message=f"O frame candidato do bloco {label} não estava em {FRAMES}; foi incluído.",
                        )
                    )
                if not start_us <= frame.time_us < end_us:
                    diagnostics.append(
                        Diagnostic(
                            level="warning",
                            code="frame_outside_block",
                            message=f"O frame candidato do bloco {label} fica fora do intervalo do bloco.",
                        )
                    )
        if scene.approved:
            diagnostics.append(
                Diagnostic(
                    level="warning",
                    code="approval_not_imported",
                    message=(
                        f"O pacote marca o bloco {label} como aprovado. Aprovações só valem quando feitas no "
                        "estúdio; o bloco entra como 'precisa revisar'."
                    ),
                )
            )
        if scene.boundary_status not in (None, BoundaryKind.APPROXIMATE_EDITORIAL_GROUP.value):
            diagnostics.append(
                Diagnostic(
                    level="info",
                    code="boundary_status_kept_approximate",
                    message=(
                        f"Bloco {label}: limite '{scene.boundary_status}' importado como agrupamento editorial "
                        "aproximado até revisão humana."
                    ),
                )
            )
        listed: set[tuple[int, int, str]] = set()
        for segment in scene.transcript_segments:
            key = (seconds_to_us(segment.start)[0], seconds_to_us(segment.end)[0], segment.text.strip())
            listed.add(key)
            if segment_keys and key not in segment_keys:
                diagnostics.append(
                    Diagnostic(
                        level="warning",
                        code="segment_not_in_transcript",
                        message=f"Bloco {label} cita uma fala que não está na transcrição: “{segment.text}”.",
                    )
                )
        overlap = {
            (s.start_us, s.end_us, s.text) for s in segments if s.start_us < end_us and s.end_us > start_us
        }
        if scene.transcript_segments and listed != overlap:
            diagnostics.append(
                Diagnostic(
                    level="info",
                    code="segment_links_derived",
                    message=f"Bloco {label}: falas ligadas pela sobreposição de tempo (difere da lista do pacote).",
                )
            )
        scenes.append(
            PreparedScene(
                label=label,
                title=scene.title.strip() or f"Bloco {label}",
                start_us=start_us,
                end_us=end_us,
                observed_visual=scene.visual_observed.strip(),
                narrative_inference=scene.narrative_inference.strip(),
                uncertainty_notes=scene.uncertainties.strip(),
                boundary_status=scene.boundary_status,
                frame_relative=frame_relative,
            )
        )
    for previous, current in zip(scenes, scenes[1:], strict=False):
        if previous.end_us > current.start_us:
            problems.append(f"Blocos {previous.label} e {current.label} se sobrepõem.")
        elif previous.end_us < current.start_us:
            problems.append(
                f"Lacuna entre os blocos {previous.label} e {current.label}: o storyboard precisa ser contínuo."
            )
    if scenes and (scenes[0].start_us != 0 or scenes[-1].end_us != duration_us):
        diagnostics.append(
            Diagnostic(
                level="warning",
                code="storyboard_partial_coverage",
                message=(
                    "Os blocos não cobrem a mídia inteira (início em 0 e fim na duração). A aprovação do "
                    "storyboard inteiro fica bloqueada até o primeiro bloco começar em 0 e o último terminar "
                    "na duração."
                ),
            )
        )

    extra_files = []
    for name in (STORYBOARD, TRANSCRIPT, FRAMES, MEDIA_JSON, *PROVENANCE_FILES):
        if (root / name).is_file():
            prepared = _prepare_file(
                root,
                name,
                "package_json" if name.endswith(".json") else "provenance",
                max_file_bytes,
                problems,
                name,
            )
            if prepared is not None:
                extra_files.append(prepared)

    if problems:
        shown = " ".join(problems[:6])
        more = f" (+{len(problems) - 6} problemas)" if len(problems) > 6 else ""
        raise ImportRejected(f"Pacote recusado; nada foi gravado. {shown}{more}", problems=problems)

    width = storyboard.media.width or media_probe.get("width")
    height = storyboard.media.height or media_probe.get("height")
    aspect = _aspect_ratio(width, height)
    if aspect is None:
        aspect = "9:16"
        diagnostics.append(
            Diagnostic(level="warning", code="aspect_unknown", message="Proporção desconhecida; usando 9:16.")
        )

    return PreparedImport(
        root=root,
        storyboard=storyboard,
        fingerprint=_fingerprint(storyboard, raw),
        duration_us=duration_us,
        language=language,
        aspect_ratio=aspect,
        source_method=source_method,
        media=media,  # type: ignore[arg-type]  # problemas de caminho já recusaram o pacote
        media_probe=media_probe,
        frames=sorted(frames, key=lambda f: (f.time_us, str(f.file.relative))),
        segments=segments,
        scenes=scenes,
        extra_files=extra_files,
        diagnostics=diagnostics,
    )


# ------------------------------------------------------------------ notas de proveniência


def provenance_notes(prepared: PreparedImport) -> list[str]:
    sb = prepared.storyboard
    notes = [
        f"{len(prepared.scenes)} blocos editoriais aproximados: não são contagem comprovada de planos, "
        "cenas de geração ou imagens-âncora.",
        f"{len(prepared.segments)} falas automáticas ({prepared.source_method}), ainda sem revisão auditiva "
        "nem diarização; quem fala é apenas inferível.",
        f"{len(prepared.frames)} frames observados no vídeo final: não são imagens-âncora originais de geração.",
    ]
    if sb.original_anchor_images_recovered is False:
        notes.append("O pacote declara que nenhuma imagem-âncora original foi recuperada.")
    if sb.scene_count_is_original_shot_count is False:
        notes.append("O pacote declara que a quantidade de blocos não é a quantidade de planos originais.")
    return notes


# ------------------------------------------------------------------ gravação


def _project_has_content(conn, project_id: str) -> bool:
    for table in ("source_media", "storyboard_blocks", "transcript_segments"):
        if conn.execute(f"SELECT 1 FROM {table} WHERE project_id = ? LIMIT 1", (project_id,)).fetchone():  # noqa: S608
            return True
    return False


def import_pilot(
    db: Database,
    store: MediaStore,
    package_root: Path,
    *,
    mode: str = "copy",
    name: str | None = None,
    allow_duplicate: bool = False,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    actor: str = "revisor local",
    target_project_id: str | None = None,
) -> ImportResult:
    """Importa um pacote do piloto. Retorna o projeto e o diagnóstico.

    - ``mode="copy"`` copia mídia, frames e JSON para o diretório de dados (padrão);
      ``mode="link"`` só lê os arquivos do pacote (somente leitura; se o pacote mudar de lugar,
      a mídia aparece como ausente).
    - O mesmo pacote não gera outro projeto sem ``allow_duplicate=True``.
    """
    if mode not in ("copy", "link"):
        raise InvalidOperation("Modo de importação deve ser 'copy' ou 'link'.")
    prepared = prepare_pilot_import(package_root, max_file_bytes)
    diagnostics = list(prepared.diagnostics)

    with db.read() as conn:
        existing = conn.execute(
            "SELECT i.project_id, p.name FROM imports i JOIN projects p ON p.id = i.project_id "
            "WHERE i.fingerprint = ? ORDER BY i.created_at LIMIT 1",
            (prepared.fingerprint,),
        ).fetchone()
        if target_project_id is not None:
            target = conn.execute("SELECT * FROM projects WHERE id = ?", (target_project_id,)).fetchone()
            if target is None:
                raise NotFound("Projeto de destino não encontrado.")
            if _project_has_content(conn, target_project_id):
                raise ImportRejected(
                    "O projeto de destino já tem mídia ou storyboard; importe em um projeto novo ou vazio."
                )
    if existing is not None and not allow_duplicate:
        return ImportResult(
            project_id=existing["project_id"],
            created=False,
            import_id=None,
            diagnostics=[
                Diagnostic(
                    level="info",
                    code="already_imported",
                    message=(
                        f"Este pacote já foi importado como “{existing['name']}”. Nada foi duplicado. Abra o "
                        "projeto existente ou escolha explicitamente importar como novo projeto."
                    ),
                )
            ],
        )

    project_id = target_project_id or str(uuid.uuid4())
    import_id = str(uuid.uuid4())
    media_id = str(uuid.uuid4())
    now = utc_now()
    storage = "project" if mode == "copy" else "linked"
    project_dir = store.project_dir(project_id)
    created_dir = False

    if target_project_id is not None:
        with db.read() as conn:
            target = conn.execute(
                "SELECT language, aspect_ratio FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        if target["language"] != prepared.language:
            diagnostics.append(
                Diagnostic(
                    level="info",
                    code="project_language_differs",
                    message=f"Idioma do projeto ({target['language']}) difere do idioma das falas ({prepared.language}).",
                )
            )
        if target["aspect_ratio"] != prepared.aspect_ratio:
            diagnostics.append(
                Diagnostic(
                    level="warning",
                    code="project_aspect_differs",
                    message=f"Proporção do projeto ({target['aspect_ratio']}) difere da mídia ({prepared.aspect_ratio}).",
                )
            )

    try:
        if mode == "copy":
            created_dir = not project_dir.exists()
            source_dir = project_dir / "source"
            for item in prepared.all_files():
                if not item.exists:
                    continue
                digest, _ = copy_with_hash(item.source, safe_join(source_dir, item.relative))
                if digest != item.sha256:
                    raise ImportRejected(f"{item.relative} mudou durante a importação; tente de novo.")

        frame_ids: dict[str, str] = {}
        with db.transaction() as conn:
            if not allow_duplicate:
                again = conn.execute(
                    "SELECT 1 FROM imports WHERE fingerprint = ?", (prepared.fingerprint,)
                ).fetchone()
                if again is not None:
                    raise ImportRejected(
                        "O mesmo pacote acabou de ser importado; recarregue a lista de projetos."
                    )
            sb = prepared.storyboard
            storyboard_rev = 1 if prepared.scenes else 0
            transcript_rev = 1 if prepared.segments else 0
            if target_project_id is None:
                default_name = suggested_name(prepared.root, sb.source_url)
                conn.execute(
                    "INSERT INTO projects (id, name, language, aspect_ratio, revision, storyboard_revision, "
                    "transcript_revision, created_at, updated_at) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)",
                    (
                        project_id,
                        (name or "").strip() or default_name,
                        prepared.language,
                        prepared.aspect_ratio,
                        storyboard_rev,
                        transcript_rev,
                        now,
                        now,
                    ),
                )
            else:
                conn.execute(
                    "UPDATE projects SET storyboard_revision = ?, transcript_revision = ?, updated_at = ? WHERE id = ?",
                    (storyboard_rev, transcript_rev, now, project_id),
                )
            flags = {
                "original_anchor_images_recovered": sb.original_anchor_images_recovered,
                "scene_count_is_original_shot_count": sb.scene_count_is_original_shot_count,
                "transcript_review": "automatic_unreviewed",
                "boundaries": "approximate_editorial_group",
            }
            files = [
                {
                    "path": str(f.relative),
                    "role": f.role,
                    "exists": f.exists,
                    "bytes": f.size,
                    "sha256": f.sha256,
                }
                for f in prepared.all_files()
            ]
            conn.execute(
                "INSERT INTO imports (id, project_id, package_kind, fingerprint, package_root, mode, source_url, "
                "method, flags_json, notes_json, files_json, diagnostics_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    import_id,
                    project_id,
                    PACKAGE_KIND,
                    prepared.fingerprint,
                    str(prepared.root),
                    mode,
                    sb.source_url,
                    sb.method,
                    dumps(flags),
                    dumps(provenance_notes(prepared)),
                    dumps(files),
                    dumps([d.model_dump() for d in diagnostics]),
                    now,
                ),
            )
            media = prepared.media
            probe = prepared.media_probe
            conn.execute(
                "INSERT INTO source_media (id, project_id, import_id, role, derived_from_id, source_url, storage, "
                "relative_path, sha256, declared_sha256, size_bytes, duration_us, measured_duration_us, width, height, "
                "fps, container, mime_type, video_codec, audio_codec, codecs, availability, provenance_json, created_at) "
                "VALUES (?, ?, ?, 'original', NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    media_id,
                    project_id,
                    import_id,
                    sb.source_url,
                    storage,
                    f"{'source/' if mode == 'copy' else ''}{media.relative}",
                    media.sha256,
                    (sb.media.sha256 or None) and sb.media.sha256.lower(),
                    media.size,
                    prepared.duration_us,
                    probe.get("measured_duration_us"),
                    sb.media.width or probe.get("width"),
                    sb.media.height or probe.get("height"),
                    probe.get("fps")
                    or (format_seconds(seconds_to_us(sb.media.fps)[0]) if sb.media.fps else None),
                    probe.get("container"),
                    mime_type_for(media.relative),
                    probe.get("video_codec"),
                    probe.get("audio_codec"),
                    probe.get("codecs"),
                    "available" if media.exists else "missing",
                    dumps(
                        {
                            "kind": "reference_original",
                            "package_kind": PACKAGE_KIND,
                            "import_mode": mode,
                            "original_preserved": True,
                            "audio_sample_rate": probe.get("audio_sample_rate"),
                            "audio_channels": probe.get("audio_channels"),
                        }
                    ),
                    now,
                ),
            )
            for frame in prepared.frames:
                asset_id = str(uuid.uuid4())
                frame_ids[str(frame.file.relative)] = asset_id
                conn.execute(
                    "INSERT INTO assets (id, project_id, import_id, kind, variant, storage, relative_path, sha256, "
                    "size_bytes, source_media_id, source_time_us, width, height, mime_type, availability, "
                    "provenance_json, revision, created_at) "
                    "VALUES (?, ?, ?, 'observed_frame', NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
                    (
                        asset_id,
                        project_id,
                        import_id,
                        storage,
                        f"{'source/' if mode == 'copy' else ''}{frame.file.relative}",
                        frame.file.sha256,
                        frame.file.size,
                        media_id,
                        frame.time_us,
                        sb.media.width,
                        sb.media.height,
                        mime_type_for(frame.file.relative),
                        "available" if frame.file.exists else "missing",
                        dumps(
                            {
                                "kind": "observed_frame",
                                "observed_in_final_video": True,
                                "original_anchor_image": False,
                                "listed_in": frame.origin,
                            }
                        ),
                        now,
                    ),
                )
            for segment in prepared.segments:
                segment_id = str(uuid.uuid4())
                snapshot = {
                    "start_us": segment.start_us,
                    "end_us": segment.end_us,
                    "text": segment.text,
                    "speaker_label": segment.speaker,
                    "deleted": False,
                }
                conn.execute(
                    "INSERT INTO transcript_segments (id, project_id, source_media_id, source_index, start_us, end_us, "
                    "text, speaker_label, source_method, base_state, revision, deleted, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
                    (
                        segment_id,
                        project_id,
                        media_id,
                        segment.source_index,
                        segment.start_us,
                        segment.end_us,
                        segment.text,
                        segment.speaker,
                        prepared.source_method,
                        ReviewState.NEEDS_REVIEW.value,
                        now,
                        now,
                    ),
                )
                conn.execute(
                    "INSERT INTO transcript_segment_revisions (segment_id, revision, change_kind, changed_fields_json, "
                    "snapshot_json, actor, note, created_at) VALUES (?, 1, 'imported', ?, ?, ?, ?, ?)",
                    (segment_id, dumps(sorted(snapshot)), dumps(snapshot), actor, "importado do pacote", now),
                )
            for scene in prepared.scenes:
                block_id = str(uuid.uuid4())
                frame_asset_ids = [frame_ids[str(scene.frame_relative)]] if scene.frame_relative else []
                snapshot = {
                    "title": scene.title,
                    "source_start_us": scene.start_us,
                    "source_end_us": scene.end_us,
                    "observed_visual": scene.observed_visual,
                    "narrative_inference": scene.narrative_inference,
                    "uncertainty_notes": scene.uncertainty_notes,
                    "boundary_kind": BoundaryKind.APPROXIMATE_EDITORIAL_GROUP.value,
                    "frame_asset_ids": frame_asset_ids,
                    "deleted": False,
                }
                conn.execute(
                    "INSERT INTO storyboard_blocks (id, project_id, source_media_id, original_label, title, "
                    "source_start_us, source_end_us, observed_visual, narrative_inference, uncertainty_notes, "
                    "boundary_kind, frame_asset_ids_json, base_state, revision, deleted, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
                    (
                        block_id,
                        project_id,
                        media_id,
                        scene.label,
                        scene.title,
                        scene.start_us,
                        scene.end_us,
                        scene.observed_visual,
                        scene.narrative_inference,
                        scene.uncertainty_notes,
                        BoundaryKind.APPROXIMATE_EDITORIAL_GROUP.value,
                        dumps(frame_asset_ids),
                        ReviewState.NEEDS_REVIEW.value,
                        now,
                        now,
                    ),
                )
                conn.execute(
                    "INSERT INTO storyboard_block_revisions (block_id, revision, change_kind, changed_fields_json, "
                    "snapshot_json, actor, note, created_at) VALUES (?, 1, 'imported', ?, ?, ?, ?, ?)",
                    (block_id, dumps(sorted(snapshot)), dumps(snapshot), actor, "importado do pacote", now),
                )
            mode_text = "cópia" if mode == "copy" else "vínculo somente leitura"
            conn.execute(
                "INSERT INTO history (project_id, event_kind, subject_type, subject_id, subject_revision, summary, "
                "details_json, actor, created_at) VALUES (?, 'pilot_imported', 'project', ?, NULL, ?, ?, ?, ?)",
                (
                    project_id,
                    project_id,
                    f"Pacote importado ({mode_text}): {len(prepared.scenes)} blocos, {len(prepared.segments)} falas, "
                    f"{len(prepared.frames)} frames.",
                    dumps({"import_id": import_id, "package_root": str(prepared.root), "mode": mode}),
                    actor,
                    now,
                ),
            )
    except BaseException:
        if mode == "copy" and created_dir and project_dir.exists():
            shutil.rmtree(project_dir, ignore_errors=True)
        raise

    return ImportResult(project_id=project_id, created=True, import_id=import_id, diagnostics=diagnostics)
