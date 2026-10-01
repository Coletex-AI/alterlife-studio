"""Ferramentas locais do usuário — vTower (baixar link) e TVideo (transcrever) — por subprocesso.

As ferramentas ficam como estão: o estúdio só executa o Python do ambiente virtual delas com o script de apoio
``runners/tool_runner.py``, trocando um pedido e uma resposta em JSON (sem shell, sem bytecode, com tempo limite).
A assinatura da função é inspecionada antes da chamada; parâmetro desconhecido obrigatório → indisponível, com os
parâmetros encontrados. Ausência ou falha nunca vira sucesso: viram ``ToolUnavailable``/``ToolFailed`` com o motivo
e a próxima ação.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from ..config import Settings
from ..domain.errors import ToolFailed, ToolUnavailable
from ..domain.timecode import seconds_to_us
from ..jobs.process import ProcessCancelled, ProcessStartError, ProcessTimeout, run_process

RUNNER = Path(__file__).with_name("runners") / "tool_runner.py"
VIDEO_SUFFIXES = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".ts", ".3gp"}
VENV_CANDIDATES = (".venv", "venv", "env", ".env")
SKIP_DIRS = {".venv", "venv", "env", ".env", ".git", "__pycache__", "node_modules", "site-packages", "Lib"}
# Tamanhos aproximados dos modelos do openai-whisper (para dizer o que seria preciso obter).
WHISPER_SIZES_MB = {"tiny": 75, "base": 142, "small": 466, "medium": 1500, "large": 2900, "large-v2": 2900,
                    "large-v3": 2900, "turbo": 1600}  # fmt: skip
TOOL_LABELS = {"vtower": "vTower (baixar link)", "tvideo": "TVideo (transcrever)"}
FOLDER_NAMES = {"vtower": ("vtower", "vTower", "VTower"), "tvideo": ("Tvideo", "TVideo", "tvideo")}

_BLOCKED = re.compile(
    r"log ?in|sign in|cookies|private|privado|age[- ]restricted|requires authentication|members only|"
    r"HTTP Error 40[13]|HTTP Error 429|unavailable in your country|geo",
    re.IGNORECASE,
)
_NETWORK = re.compile(
    r"getaddrinfo|Name or service not known|Temporary failure in name resolution|timed out|Connection (reset|refused)|"
    r"Network is unreachable|No route to host|SSL|certificate",
    re.IGNORECASE,
)
_UNSUPPORTED = re.compile(r"Unsupported URL|no suitable extractor|is not a valid URL", re.IGNORECASE)
_MODEL_MISSING = re.compile(
    r"LocalEntryNotFoundError|not found locally|cannot find the requested files in the local cache|offline mode|"
    r"Model .* not found|No such file or directory.*\.(pt|bin)|HF_HUB_OFFLINE",
    re.IGNORECASE,
)


class ModelFile(BaseModel):
    name: str
    file: str
    folder: str
    size_bytes: int


class ProfileModel(BaseModel):
    """Modelo de um perfil de transcrição: ``model`` None = perfil não configurado."""

    profile: str  # basic | precise
    model: str | None
    present: bool


class ToolReport(BaseModel):
    name: str
    label: str
    state: str  # available | unavailable | not_configured
    origin: str | None = None  # configurado | detectado
    folder: str | None = None
    python: str | None = None
    python_version: str | None = None
    module: str | None = None
    function: str | None = None
    signature: str | None = None
    parameters: list[str] = []
    versions: dict[str, str] = {}
    models: list[ModelFile] = []
    profiles: list[ProfileModel] = []
    gpu: str | None = None
    problem: str | None = None
    next_action: str | None = None
    elapsed_ms: int | None = None


class LocalToolsReport(BaseModel):
    tools: list[ToolReport]
    checked_at: float

    def tool(self, name: str) -> ToolReport:
        return next(t for t in self.tools if t.name == name)


@dataclass
class ToolLocation:
    name: str
    folder: Path | None
    origin: str | None
    python: Path | None
    problem: str | None = None
    next_action: str | None = None


@dataclass
class DownloadResult:
    path: Path
    metadata: dict[str, Any]
    tool: dict[str, Any]
    elapsed_s: float


@dataclass
class TranscribedSegment:
    start_us: int
    end_us: int
    text: str
    words: list[dict[str, Any]] | None = None
    quality: dict[str, float] = field(default_factory=dict)


@dataclass
class TranscriptionResult:
    segments: list[TranscribedSegment]
    language: str | None
    words_available: bool
    notes: list[str]
    method: dict[str, Any]
    elapsed_s: float
    peak_memory_bytes: int | None
    raw_summary: dict[str, Any]


# ------------------------------------------------------------------ localização


def find_tool_python(folder: Path) -> Path | None:
    """Python do ambiente virtual dentro da pasta da ferramenta (.venv, venv, env)."""
    for name in VENV_CANDIDATES:
        for relative in ("Scripts/python.exe", "bin/python", "bin/python3"):
            candidate = folder / name / relative
            if candidate.is_file():
                return candidate
    return None


def _tried_venvs(folder: Path) -> str:
    windows = os.name == "nt"
    return ", ".join(
        str(folder / n / ("Scripts\\python.exe" if windows else "bin/python")) for n in VENV_CANDIDATES[:3]
    )


def locate(settings: Settings, name: str) -> ToolLocation:
    configured = settings.vtower_dir if name == "vtower" else settings.tvideo_dir
    python = settings.vtower_python if name == "vtower" else settings.tvideo_python
    key = name
    origin = "configurado" if configured else None
    folder = configured
    if folder is None:
        for base in settings.tool_search_dirs:
            for candidate in FOLDER_NAMES[name]:
                if (base / candidate).is_dir():
                    folder, origin = base / candidate, "detectado"
                    break
            if folder is not None:
                break
    if folder is None:
        return ToolLocation(
            name,
            None,
            None,
            None,
            problem="Não configurado e não encontrado na Área de Trabalho.",
            next_action=(
                f"Informe a pasta em alterlife.toml, seção [ferramentas]: {key} = 'C:\\caminho\\da\\pasta' "
                "(veja alterlife.example.toml) e reinicie o estúdio."
            ),
        )
    if not folder.is_dir():
        return ToolLocation(
            name,
            folder,
            origin,
            None,
            problem=f"A pasta configurada não existe: {folder}",
            next_action=f"Corrija {key} em alterlife.toml, seção [ferramentas].",
        )
    if python is not None:
        if not python.is_file():
            return ToolLocation(
                name,
                folder,
                origin,
                python,
                problem=f"O Python configurado não existe: {python}",
                next_action=f"Corrija {key}_python em alterlife.toml.",
            )
        return ToolLocation(name, folder, origin, python)
    found = find_tool_python(folder)
    if found is None:
        return ToolLocation(
            name,
            folder,
            origin,
            None,
            problem=f"Nenhum ambiente virtual encontrado na pasta (procurei {_tried_venvs(folder)}).",
            next_action=(
                f"Informe o Python do ambiente da ferramenta em alterlife.toml: {key}_python = "
                "'C:\\caminho\\Scripts\\python.exe'. O estúdio não cria nem copia ambientes."
            ),
        )
    return ToolLocation(name, folder, origin, found)


def find_function_module(folder: Path, function: str, max_depth: int = 3) -> str | None:
    """Procura ``def <function>(`` nos .py da pasta (sem entrar em ambientes virtuais) e devolve o módulo."""
    pattern = re.compile(rf"^def {re.escape(function)}\s*\(", re.MULTILINE)
    candidates: list[tuple[int, str]] = []
    base_depth = len(folder.parts)
    for root, dirs, files in os.walk(folder):
        root_path = Path(root)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        if len(root_path.parts) - base_depth >= max_depth:
            dirs[:] = []
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            path = root_path / name
            try:
                if path.stat().st_size > 2_000_000:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if pattern.search(text):
                relative = path.relative_to(folder).with_suffix("")
                parts = list(relative.parts)
                if parts[-1] == "__init__":
                    parts = parts[:-1]
                if parts and all(p.isidentifier() for p in parts):
                    candidates.append((len(parts), ".".join(parts)))
    return min(candidates)[1] if candidates else None


def _module_for(name: str, folder: Path) -> tuple[str | None, str]:
    if name == "vtower":
        return "vtower.downloader", "baixar"
    return find_function_module(folder, "transcribe_audio"), "transcribe_audio"


def _model_dirs(folder: Path, extra: Path | None = None) -> list[str]:
    """Onde os modelos do Whisper costumam ficar: a pasta do TVideo, os caches do openai-whisper e do Hugging Face
    (inclusive os indicados por variáveis de ambiente) e a pasta extra do ``alterlife.toml``."""
    home = Path.home()
    dirs = [folder, home / ".cache" / "whisper", home / ".cache" / "huggingface" / "hub"]
    for variable, sub in (("XDG_CACHE_HOME", "whisper"), ("HF_HOME", "hub"), ("HF_HUB_CACHE", None),
                          ("HUGGINGFACE_HUB_CACHE", None)):  # fmt: skip
        value = os.environ.get(variable)
        if value:
            dirs.append(Path(value) / sub if sub else Path(value))
    if extra is not None:
        dirs.append(extra)
    unique = dict.fromkeys(str(d) for d in dirs if d.is_dir())
    return list(unique)


# Arquivos do openai-whisper que não têm o nome do modelo.
_WHISPER_FILE_NAMES = {"large": "large-v3", "turbo": "large-v3-turbo"}
MODEL_SEARCH_DEPTH = 4


def find_model(model: str, dirs: list[str]) -> str | None:
    """Onde está ``model`` neste computador: arquivo ``<nome>.pt`` do openai-whisper, pasta
    ``models--…--faster-whisper-<nome>`` (ou ``models--org--nome`` para o id ``org/nome``) do Hugging Face ou um
    caminho dado diretamente. ``None`` se não achar."""
    direct = Path(model)
    if len(direct.parts) > 1 and direct.exists():
        return str(direct)
    key = model.strip().lower()
    names = {key, _WHISPER_FILE_NAMES.get(key, key)}
    repo_dir = "models--" + key.replace("/", "--") if "/" in key else None  # id do Hugging Face (org/nome)
    for base in dirs:
        base_depth = len(Path(base).parts)
        for root, subdirs, files in os.walk(base):
            depth = len(Path(root).parts) - base_depth
            subdirs[:] = (
                [d for d in subdirs if d not in SKIP_DIRS and not d.startswith(".")]
                if depth < MODEL_SEARCH_DEPTH
                else []
            )
            for name in files:
                stem, suffix = os.path.splitext(name)
                if suffix.lower() in (".pt", ".bin") and stem.lower() in names:
                    return os.path.join(root, name)
            for name in subdirs:
                lowered = name.lower()
                if lowered == repo_dir or (
                    lowered.startswith("models--") and any(lowered.endswith(f"whisper-{n}") for n in names)
                ):
                    return os.path.join(root, name)
    return None


# ------------------------------------------------------------------ execução do script de apoio


def _child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "PYTHONSTARTUP")
    }
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    env.update(extra or {})
    return env


def _run_runner(
    location: ToolLocation,
    request: dict[str, Any],
    *,
    timeout_s: float,
    cancel: Callable[[], bool] | None = None,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    assert location.python is not None and location.folder is not None
    with tempfile.TemporaryDirectory(prefix="alterlife-ferramenta-") as work:
        request_path = Path(work) / "pedido.json"
        response_path = Path(work) / "resposta.json"
        request_path.write_text(json.dumps({**request, "tool_dir": str(location.folder)}), encoding="utf-8")
        try:
            run = run_process(
                [
                    str(location.python),
                    "-B",
                    "-X",
                    "utf8",
                    str(RUNNER),
                    str(request_path),
                    str(response_path),
                ],
                timeout_s=timeout_s,
                cwd=work,
                env=_child_env(extra_env),
                cancel=cancel,
            )
        except ProcessTimeout as exc:
            raise ToolFailed(
                f"{TOOL_LABELS[location.name]}: {exc}", code="tool_timeout", tool=location.name
            ) from exc
        except ProcessStartError as exc:
            raise ToolUnavailable(str(exc), code="python_not_runnable", tool=location.name) from exc
        except ProcessCancelled:
            raise
        if not response_path.is_file():
            tail = (run.stderr_tail or run.stdout_tail).strip()[-1500:]
            raise ToolFailed(
                f"{TOOL_LABELS[location.name]} terminou (código {run.returncode}) sem responder. {tail}",
                code="tool_crashed",
                tool=location.name,
            )
        response = json.loads(response_path.read_text(encoding="utf-8"))
        response["_stdout_tail"] = run.stdout_tail[-1500:]
        response["_stderr_tail"] = run.stderr_tail[-1500:]
        return response


def _gpu_text(gpu: dict[str, Any] | None) -> str | None:
    if not gpu:
        return None
    if not gpu.get("torch"):
        return None  # sem torch, o estúdio não sabe dizer se há GPU
    if gpu.get("cuda"):
        return f"GPU com CUDA: {gpu.get('device') or 'disponível'}"
    return "Sem GPU com CUDA: o Whisper roda na CPU (mais lento)."


def probe_tool(settings: Settings, name: str, *, run: bool = True) -> ToolReport:
    location = locate(settings, name)
    report = ToolReport(
        name=name,
        label=TOOL_LABELS[name],
        state="not_configured" if location.folder is None else "unavailable",
        origin=location.origin,
        folder=str(location.folder) if location.folder else None,
        python=str(location.python) if location.python else None,
        problem=location.problem,
        next_action=location.next_action,
    )
    if location.problem or not run:
        if not location.problem and not run:
            report.state = "unavailable"
            report.problem = "Diagnóstico não executado."
        return report
    assert location.folder is not None
    module, function = _module_for(name, location.folder)
    if module is None:
        report.problem = f"Não encontrei a função {function} nos arquivos .py da pasta {location.folder}."
        report.next_action = "Confira se esta é a pasta do TVideo."
        return report
    report.module, report.function = module, function
    started = time.monotonic()
    try:
        response = _run_runner(
            location,
            {
                "action": "probe",
                "module": module,
                "function": function,
                "model_dirs": _model_dirs(location.folder, settings.tvideo_models_dir)
                if name == "tvideo"
                else [],
                "load_torch": name == "tvideo",
            },
            timeout_s=settings.tool_probe_timeout_s,
        )
    except (ToolFailed, ToolUnavailable) as exc:
        report.problem = exc.message
        report.next_action = "Confira se o ambiente da ferramenta abre normalmente no computador."
        return report
    report.elapsed_ms = int((time.monotonic() - started) * 1000)
    report.python_version = response.get("python")
    report.versions = {k: str(v) for k, v in (response.get("versions") or {}).items()}
    function_info = response.get("function") or {}
    report.signature = function_info.get("signature")
    report.parameters = function_info.get("parameters") or []
    report.models = [ModelFile(**m) for m in response.get("models") or []]
    report.gpu = _gpu_text(response.get("gpu"))
    if not response.get("ok"):
        error = response.get("error") or {}
        report.problem = f"Não consegui usar {module}.{function}: {error.get('type', '')} {error.get('message', '')}".strip()
        report.next_action = (
            "O estúdio não altera a ferramenta: confira o ambiente dela (dependências instaladas)."
        )
        return report
    report.state = "available"
    report.problem = None
    report.next_action = None
    if name == "vtower" and "yt-dlp" not in report.versions:
        report.versions["yt-dlp"] = "não encontrado neste ambiente"
    if name == "tvideo":
        dirs = _model_dirs(location.folder, settings.tvideo_models_dir)
        report.profiles = [
            ProfileModel(
                profile=profile, model=model, present=bool(model) and find_model(model, dirs) is not None
            )
            for profile, model in (
                ("basic", settings.tvideo_model),
                ("precise", settings.tvideo_model_precise),
            )
        ]
    return report


_probe_cache: dict[tuple, tuple[float, LocalToolsReport]] = {}


def probe_local_tools(settings: Settings, *, run: bool = True, max_age_s: float = 0) -> LocalToolsReport:
    """Diagnóstico do vTower e do TVideo (estado, origem, Python, função, assinatura, versões, modelos)."""
    key = (settings.vtower_dir, settings.vtower_python, settings.tvideo_dir, settings.tvideo_python,
           settings.tool_search_dirs, settings.tvideo_model, settings.tvideo_model_precise,
           settings.tvideo_models_dir, run)  # fmt: skip
    cached = _probe_cache.get(key)
    if cached and max_age_s > 0 and time.time() - cached[0] < max_age_s:
        return cached[1]
    report = LocalToolsReport(tools=[probe_tool(settings, "vtower", run=run), probe_tool(settings, "tvideo", run=run)],
                              checked_at=time.time())  # fmt: skip
    _probe_cache[key] = (report.checked_at, report)
    return report


def _require(settings: Settings, name: str) -> tuple[ToolLocation, str, str]:
    location = locate(settings, name)
    if location.folder is None:
        raise ToolUnavailable(
            f"{TOOL_LABELS[name]} não está configurado. {location.next_action}",
            code="not_configured",
            tool=name,
        )
    if location.problem:
        raise ToolUnavailable(
            f"{TOOL_LABELS[name]}: {location.problem} {location.next_action or ''}".strip(),
            code="not_usable",
            tool=name,
        )
    module, function = _module_for(name, location.folder)  # type: ignore[arg-type]
    if module is None:
        raise ToolUnavailable(
            f"{TOOL_LABELS[name]}: a função {function} não foi encontrada em {location.folder}.",
            code="function_not_found",
            tool=name,
        )
    return location, module, function


def _signature_problem(name: str, response: dict[str, Any], module: str, function: str) -> None:
    error = response.get("error") or {}
    if error.get("code") == "signature_not_recognized":
        params = ", ".join((response.get("function") or {}).get("parameters") or [])
        raise ToolUnavailable(
            f"{TOOL_LABELS[name]}: a assinatura de {module}.{function}({params}) não foi reconhecida, então ela não "
            "foi chamada. Informe ao desenvolvimento os parâmetros acima.",
            code="signature_not_recognized",
            tool=name,
            parameters=params,
        )


# ------------------------------------------------------------------ vTower


def _pick_path(value: Any) -> str | None:
    if isinstance(value, str) and Path(value).suffix.lower() in VIDEO_SUFFIXES:
        return value
    if isinstance(value, dict):
        for key in (
            "arquivo",
            "caminho",
            "path",
            "filepath",
            "file",
            "filename",
            "video",
            "saida",
            "output",
            "_filename",
        ):
            found = _pick_path(value.get(key))
            if found:
                return found
        for item in value.values():
            found = _pick_path(item)
            if found:
                return found
    if isinstance(value, list):
        for item in value:
            found = _pick_path(item)
            if found:
                return found
    return None


def _metadata(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    keep = ("titulo", "title", "id", "webpage_url", "uploader", "duration", "extractor", "upload_date", "url")
    return {k: value[k] for k in keep if k in value and isinstance(value[k], (str, int, float))}


def run_vtower_download(
    settings: Settings, url: str, destination: Path, *, cancel: Callable[[], bool] | None = None
) -> DownloadResult:
    """Baixa um link público pelo vTower para ``destination``. Login, bloqueio e rede viram mensagens claras."""
    location, module, function = _require(settings, "vtower")
    destination.mkdir(parents=True, exist_ok=True)
    before = {p.name for p in destination.iterdir()}
    started = time.time()
    response = _run_runner(
        location,
        {
            "action": "call",
            "module": module,
            "function": function,
            "needed": ["url"],
            "values": {"url": url, "dest": str(destination)},
            "chdir": str(destination),
        },
        timeout_s=settings.download_timeout_s,
        cancel=cancel,
    )
    _signature_problem("vtower", response, module, function)
    if not response.get("ok"):
        error = response.get("error") or {}
        text = f"{error.get('message', '')}\n{response.get('_stderr_tail', '')}"
        detail = (error.get("message") or "").strip()[:600]
        if _BLOCKED.search(text):
            raise ToolFailed(
                "A plataforma pede login, cookies ou recusou o acesso a este link. O estúdio não contorna isso nem "
                f"usa cookies: baixe o vídeo por conta própria e importe o arquivo. Detalhe: {detail}",
                code="download_blocked",
                tool="vtower",
            )
        if _UNSUPPORTED.search(text):
            raise ToolFailed(
                f"O vTower não reconhece este link. Detalhe: {detail}",
                code="download_unsupported",
                tool="vtower",
            )
        if _NETWORK.search(text):
            raise ToolFailed(
                f"Falha de rede ao baixar (sem internet ou site fora do ar). Detalhe: {detail}",
                code="download_network",
                tool="vtower",
            )
        raise ToolFailed(
            f"O vTower falhou: {error.get('type', '')} {detail}".strip(),
            code="download_failed",
            tool="vtower",
        )
    result = response.get("result")
    chosen = _pick_path(result)
    path = Path(chosen) if chosen else None
    if path is not None and not path.is_absolute():
        path = destination / path
    if path is None or not path.is_file():
        new = sorted(
            (p for p in destination.iterdir() if p.name not in before and p.suffix.lower() in VIDEO_SUFFIXES),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        path = new[0] if new else None
    if path is None or not path.is_file():
        raise ToolFailed(
            "O vTower terminou sem deixar um arquivo de vídeo na pasta de destino.",
            code="download_no_file",
            tool="vtower",
        )
    return DownloadResult(
        path=path,
        metadata=_metadata(result),
        tool={
            "tool": "vTower",
            "module": module,
            "function": function,
            "python": response.get("python"),
            "versions": response.get("versions") or {},
            "used_parameters": response.get("used_parameters") or [],
        },
        elapsed_s=time.time() - started,
    )


# ------------------------------------------------------------------ TVideo


def _seconds(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    if isinstance(value, float):
        # repr() devolve o decimal mais curto que o JSON trazia (1.2 → "1.2"), sem erro binário.
        value = repr(value)
    try:
        us, _ = seconds_to_us(value)
    except (ValueError, ArithmeticError):
        return None
    return us


def normalize_transcription(
    raw: Any, duration_us: int
) -> tuple[list[TranscribedSegment], str | None, bool, list[str]]:
    """Confere e normaliza a saída: tempos dentro da duração, ordem crescente, sem texto vazio."""
    notes: list[str] = []
    language = None
    items: Any = raw
    if isinstance(raw, list) and len(raw) == 2 and isinstance(raw[1], dict) and "language" in raw[1]:
        items, language = raw[0], raw[1].get("language")  # (segmentos, info) do faster-whisper
    if isinstance(raw, dict):
        language = raw.get("language")
        items = raw.get("segments", [])
    if not isinstance(items, list):
        raise ToolFailed(
            "O TVideo devolveu um formato sem lista de falas.", code="transcription_format", tool="tvideo"
        )
    segments: list[TranscribedSegment] = []
    dropped_empty = dropped_after = clipped = 0
    words_seen = False
    words_dropped = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        start, end = _seconds(item.get("start")), _seconds(item.get("end"))
        if not text:
            dropped_empty += 1
            continue
        if start is None or end is None or end <= start:
            dropped_empty += 1
            continue
        if start >= duration_us:
            dropped_after += 1
            continue
        if end > duration_us:
            end = duration_us
            clipped += 1
        words = None
        raw_words = item.get("words")
        if isinstance(raw_words, list) and raw_words:
            words_seen = True
            words = []
            last = start
            for w in raw_words:
                if not isinstance(w, dict):
                    continue
                ws, we = _seconds(w.get("start")), _seconds(w.get("end"))
                token = str(w.get("word") or w.get("text") or "").strip()
                if (
                    ws is None
                    or we is None
                    or we < ws
                    or ws < start - 10_000
                    or we > end + 10_000
                    or ws < last - 10_000
                ):
                    words = None
                    words_dropped += 1
                    break
                entry: dict[str, Any] = {"word": token, "start_us": max(ws, start), "end_us": min(we, end)}
                if isinstance(w.get("probability"), (int, float)):
                    entry["probability"] = round(float(w["probability"]), 4)
                words.append(entry)
                last = ws
        quality = {k: float(item[k]) for k in ("avg_logprob", "no_speech_prob", "compression_ratio")
                   if isinstance(item.get(k), (int, float))}  # fmt: skip
        segments.append(
            TranscribedSegment(start_us=start, end_us=end, text=text, words=words, quality=quality)
        )
    ordered = sorted(segments, key=lambda s: (s.start_us, s.end_us))
    if [id(s) for s in ordered] != [id(s) for s in segments]:
        notes.append("Falas vieram fora de ordem e foram ordenadas pelo início.")
    if dropped_empty:
        notes.append(f"{dropped_empty} fala(s) com texto vazio ou tempos inválidos foram descartadas.")
    if dropped_after:
        notes.append(f"{dropped_after} fala(s) começando depois do fim do vídeo foram descartadas.")
    if clipped:
        notes.append(f"{clipped} fala(s) passavam do fim e foram cortadas no fim do vídeo.")
    if words_dropped:
        notes.append(
            f"{words_dropped} fala(s) com tempos de palavras inconsistentes ficaram só com o tempo da fala."
        )
    return ordered, (str(language) if language else None), words_seen and any(s.words for s in ordered), notes


def run_tvideo_transcribe(
    settings: Settings,
    audio: Path,
    *,
    duration_us: int,
    model: str | None = None,
    language: str | None = None,
    word_timestamps: bool = True,
    cancel: Callable[[], bool] | None = None,
) -> TranscriptionResult:
    """Transcreve ``audio`` com o ``transcribe_audio`` do TVideo, só com modelos já presentes (modo offline)."""
    location, module, function = _require(settings, "tvideo")
    chosen = model or settings.tvideo_model
    # O openai-whisper baixa sozinho um modelo ausente (de um endereço próprio; o modo offline do Hugging Face não o
    # impede). Por isso o estúdio confere antes de chamar e não chama o TVideo sem o modelo no computador.
    assert location.folder is not None
    dirs = _model_dirs(location.folder, settings.tvideo_models_dir)
    if find_model(chosen, dirs) is None:
        size = WHISPER_SIZES_MB.get(chosen)
        size_text = f" (≈{size} MB)" if size else ""
        where = "; ".join(dirs) or "nenhuma pasta de modelos existe"
        raise ToolUnavailable(
            f"O modelo “{chosen}”{size_text} não está neste computador, e o estúdio não baixa modelos sozinho. "
            f"Procurei em: {where}. Use um modelo já presente (veja Ambiente › Ferramentas locais), obtenha este "
            "pelo próprio TVideo ou, se ele estiver em outra pasta, informe tvideo_pasta_modelos no alterlife.toml.",
            code="model_missing",
            tool="tvideo",
            model=chosen,
        )
    started = time.time()
    response = _run_runner(
        location,
        {
            "action": "call",
            "module": module,
            "function": function,
            "needed": ["audio"],
            "values": {
                "audio": str(audio),
                "model": chosen,
                "language": language,
                "word_timestamps": True if word_timestamps else None,
            },
        },
        timeout_s=settings.transcription_timeout_s,
        cancel=cancel,
        extra_env={"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
    )
    _signature_problem("tvideo", response, module, function)
    if not response.get("ok"):
        error = response.get("error") or {}
        text = f"{error.get('type', '')} {error.get('message', '')}\n{response.get('_stderr_tail', '')}"
        if _MODEL_MISSING.search(text):
            size = WHISPER_SIZES_MB.get(chosen)
            size_text = f" (≈{size} MB)" if size else ""
            raise ToolUnavailable(
                f"O modelo “{chosen}”{size_text} não está neste computador, e o estúdio não baixa modelos sozinho. "
                "Use um modelo já presente (veja Ambiente › Ferramentas locais) ou obtenha este pelo próprio TVideo.",
                code="model_missing",
                tool="tvideo",
                model=chosen,
            )
        detail = (error.get("message") or "").strip()[:800]
        raise ToolFailed(
            f"O TVideo falhou: {error.get('type', '')} {detail}".strip(),
            code="transcription_failed",
            tool="tvideo",
        )
    raw = response.get("result")
    segments, detected, words, notes = normalize_transcription(raw, duration_us)
    used = response.get("used_parameters") or []
    return TranscriptionResult(
        segments=segments,
        language=detected or language,
        words_available=words,
        notes=notes,
        method={
            "tool": "TVideo",
            "function": f"{module}.{function}",
            "model": chosen
            if any(p in used for p in ("model", "modelo", "model_name", "model_size", "modelo_whisper"))
            else None,
            "model_requested": chosen,
            "language_requested": language,
            "word_timestamps_requested": word_timestamps,
            "used_parameters": used,
            "python": response.get("python"),
            "versions": response.get("versions") or {},
            "source": raw.get("source") if isinstance(raw, dict) else None,
            "offline": True,
        },
        elapsed_s=time.time() - started,
        peak_memory_bytes=response.get("peak_memory_bytes"),
        raw_summary={
            "segments": len(raw.get("segments", []))
            if isinstance(raw, dict)
            else (len(raw) if isinstance(raw, list) else 0),
            "keys": sorted(raw.keys()) if isinstance(raw, dict) else [],
        },
    )


def runner_python_ok() -> bool:  # pragma: no cover - utilitário de diagnóstico
    return sys.version_info >= (3, 8)
