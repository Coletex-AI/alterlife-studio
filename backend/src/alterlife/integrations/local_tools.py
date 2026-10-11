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
# vTower: ``destino`` é o arquivo final (o produzido é renomeado para ele); a extensão real sai do ffprobe depois.
DOWNLOAD_FILE_NAME = "video.mp4"
# Arquivo de cookies VAZIO criado pelo estúdio: passado como ``cookiefile`` para o vTower não cair no arquivo padrão
# (``~/vTower/.vtower/cookies.txt``). O estúdio nunca lê, copia nem altera o arquivo padrão.
EMPTY_COOKIES = (
    "# Netscape HTTP Cookie File\n"
    "# AlterLife Studio: arquivo vazio de propósito. Nenhum cookie guardado é enviado ao baixar.\n"
)
NO_COOKIES_TEXT = "nenhum: o estúdio passou um arquivo de cookies vazio (cookiefile); o arquivo padrão do vTower não é usado"
VTOWER_COOKIES_TEXT = (
    "os do próprio vTower (o estúdio não passou cookiefile, não leu nem copiou o arquivo dele)"
)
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
    kind: str | None = None  # openai-whisper | whisper.cpp | Hugging Face | CTranslate2
    folder: str
    size_bytes: int


class ProfileModel(BaseModel):
    """Um perfil de transcrição e se ele pode rodar com o TVideo instalado."""

    profile: str  # basic | precise
    model: str | None  # None = não configurado / não informado pela ferramenta
    present: bool | None  # None = não dá para conferir (modelo escolhido pela ferramenta e não informado)
    usable: bool = True
    reason: str | None = None
    source: str = "estúdio"  # estúdio (parâmetro da função) | TVideo (configuração da própria ferramenta)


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
    # O que a função aceita (vTower: destino e cookies; TVideo: modelo, idioma, tempos por palavra).
    capabilities: dict[str, Any] = {}
    config_model: str | None = None  # modelo que o TVideo escolhe sozinho, se ele o expõe
    config_model_source: str | None = None
    gpu: str | None = None  # detecção pelas bibliotecas instaladas; não é o dispositivo usado de fato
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


def default_model_caches() -> list[Path]:
    """Caches de modelos do usuário: openai-whisper e Hugging Face (inclusive os indicados por variáveis)."""
    home = Path.home()
    dirs = [home / ".cache" / "whisper", home / ".cache" / "huggingface" / "hub"]
    for variable, sub in (("XDG_CACHE_HOME", "whisper"), ("HF_HOME", "hub"), ("HF_HUB_CACHE", None),
                          ("HUGGINGFACE_HUB_CACHE", None)):  # fmt: skip
        value = os.environ.get(variable)
        if value:
            dirs.append(Path(value) / sub if sub else Path(value))
    return dirs


def _model_dirs(folder: Path, extra: Path | None = None, caches: tuple[Path, ...] | None = None) -> list[str]:
    """Onde os modelos do Whisper costumam ficar: a pasta do TVideo, os caches do usuário (``caches``; None = os
    padrões, () = nenhum, como nos testes) e a pasta extra do ``alterlife.toml``."""
    dirs = [folder, *(default_model_caches() if caches is None else caches)]
    if extra is not None:
        dirs.append(extra)
    unique = dict.fromkeys(str(d) for d in dirs if d.is_dir())
    return list(unique)


# Nomes dos modelos Whisper e os arquivos do openai-whisper que não têm o nome do modelo.
WHISPER_NAMES = {
    "tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en", "large", "large-v1",
    "large-v2", "large-v3", "large-v3-turbo", "turbo", "distil-large-v2", "distil-large-v3", "distil-medium.en",
    "distil-small.en",
}  # fmt: skip
_WHISPER_FILE_NAMES = {"large": "large-v3", "turbo": "large-v3-turbo"}
MODEL_SEARCH_DEPTH = 4


def _whisper_dir_model(name: str) -> str | None:
    lowered = name.lower()
    if lowered.startswith("models--"):
        lowered = lowered.split("--")[-1]
    if "whisper" not in lowered:
        return None
    return lowered.split("whisper-", 1)[-1] if "whisper-" in lowered else lowered


def find_model(model: str, dirs: list[str]) -> str | None:
    """Onde está ``model`` neste computador, com as mesmas regras da lista do diagnóstico: ``<nome>.pt``
    (openai-whisper), ``ggml-<nome>.bin`` (whisper.cpp), pasta ``models--…--faster-whisper-<nome>`` do Hugging Face
    (ou ``models--org--nome`` para o id ``org/nome``), pasta CTranslate2 ``*whisper-<nome>`` com ``model.bin``, ou um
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
                stem, suffix = os.path.splitext(name.lower())
                if (suffix == ".pt" and stem in names) or (suffix == ".bin" and stem.removeprefix("ggml-") in names
                                                           and stem.startswith("ggml-")):  # fmt: skip
                    return os.path.join(root, name)
            for name in subdirs:
                path = os.path.join(root, name)
                if name.lower() == repo_dir:
                    return path
                found = _whisper_dir_model(name)
                if found in names and (
                    name.startswith("models--") or os.path.isfile(os.path.join(path, "model.bin"))
                ):
                    return path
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


def runner_command(python: Path, request_path: Path, response_path: Path) -> list[str]:
    """``-B``: sem bytecode na pasta da ferramenta; ``-X utf8``: saída e arquivos em UTF-8 também no Windows."""
    return [str(python), "-B", "-X", "utf8", str(RUNNER), str(request_path), str(response_path)]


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
                runner_command(location.python, request_path, response_path),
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


def _device_text(devices: dict[str, Any] | None) -> str | None:
    """O que as bibliotecas de inferência instaladas no TVideo VEEM. O dispositivo usado de fato é decidido pelo
    TVideo na hora (ex.: pelo CTranslate2) e o estúdio não o mede: o texto nunca afirma "roda na GPU/CPU"."""
    if not devices:
        return None
    parts = []
    ct2 = devices.get("ctranslate2")
    if ct2 is not None:
        count = ct2.get("cuda_devices")
        parts.append(
            f"CTranslate2 vê {count} GPU(s) CUDA"
            if isinstance(count, int)
            else "CTranslate2: detecção falhou"
        )
    torch = devices.get("torch")
    if torch is not None:
        if "error" in torch:
            parts.append("torch: detecção falhou")
        else:
            parts.append(
                f"torch vê CUDA ({torch.get('device')})" if torch.get("cuda") else "torch não vê CUDA"
            )
    if not parts:
        return None
    return (
        " · ".join(parts)
        + " (detecção; o dispositivo usado é escolhido pelo TVideo e não é medido pelo estúdio)"
    )


def _tvideo_profiles(
    settings: Settings, caps: dict[str, Any], config: str | None, dirs: list[str]
) -> list[ProfileModel]:
    """Perfis conforme o que a função do TVideo aceita. Se ela não recebe o modelo, o estúdio não escolhe modelo:
    o perfil básico é "o modelo da configuração do TVideo" e o perfil preciso fica indisponível."""
    if caps.get("model"):
        profiles = []
        for profile, model in (("basic", settings.tvideo_model), ("precise", settings.tvideo_model_precise)):
            if model is None:
                profiles.append(ProfileModel(profile=profile, model=None, present=False, usable=False, reason=(
                    "Não configurado: defina tvideo_modelo_preciso no alterlife.toml com um modelo que já esteja no "
                    "computador."
                )))  # fmt: skip
                continue
            present = find_model(model, dirs) is not None
            profiles.append(ProfileModel(profile=profile, model=model, present=present, usable=present, reason=None
                                         if present else _missing_text(model, dirs)))  # fmt: skip
        return profiles
    present = find_model(config, dirs) is not None if config else None
    basic = ProfileModel(
        profile="basic",
        model=config,
        present=present,
        usable=present is not False,
        reason=_missing_text(config, dirs) if present is False and config else None,
        source="TVideo",
    )
    precise = ProfileModel(
        profile="precise",
        model=None,
        present=None,
        usable=False,
        source="TVideo",
        reason=(
            "O TVideo instalado não recebe o modelo: ele usa o da própria configuração"
            f"{f' ({config})' if config else ''}. O estúdio não consegue aplicar outro modelo, então o perfil "
            "preciso fica indisponível com este TVideo."
        ),
    )
    return [basic, precise]


def _missing_text(model: str, dirs: list[str]) -> str:
    size = WHISPER_SIZES_MB.get(model)
    size_text = f" (≈{size} MB)" if size else ""
    where = "; ".join(dirs) or "nenhuma pasta de modelos existe"
    return (
        f"O modelo “{model}”{size_text} não está neste computador, e o estúdio não baixa modelos sozinho. "
        f"Procurei em: {where}. Use um modelo já presente (veja Ambiente › Ferramentas locais), obtenha este "
        "pelo próprio TVideo ou, se ele estiver em outra pasta, informe tvideo_pasta_modelos no alterlife.toml."
    )


def _capabilities(name: str, function_info: dict[str, Any]) -> dict[str, Any]:
    roles = function_info.get("roles") or {}
    annotations = function_info.get("annotations") or {}
    if name == "vtower":
        dest = roles.get("dest_file") or roles.get("dest_dir")
        return {
            "destination": "arquivo" if "dest_file" in roles else "pasta" if "dest_dir" in roles else None,
            "destination_parameter": dest,
            "destination_type": annotations.get(dest) if dest else None,
            "cookies_parameter": roles.get("cookies"),
            "cookies_controllable": "cookies" in roles,
        }
    return {
        "model": "model" in roles,
        "language": "language" in roles,
        "word_timestamps": "word_timestamps" in roles,
    }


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
                "model_dirs": _model_dirs(
                    location.folder, settings.tvideo_models_dir, settings.model_cache_dirs
                )
                if name == "tvideo"
                else [],
                "detect_devices": name == "tvideo",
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
    report.gpu = _device_text(response.get("devices"))
    report.capabilities = _capabilities(name, function_info)
    config = response.get("config_model") or {}
    report.config_model, report.config_model_source = config.get("value"), config.get("source")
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
        dirs = _model_dirs(location.folder, settings.tvideo_models_dir, settings.model_cache_dirs)
        report.profiles = _tvideo_profiles(settings, report.capabilities, report.config_model, dirs)
    return report


_probe_cache: dict[tuple, tuple[float, ToolReport]] = {}


def probe_tool_cached(settings: Settings, name: str, *, run: bool = True, max_age_s: float = 0) -> ToolReport:
    """Diagnóstico de uma ferramenta, reaproveitado por ``max_age_s`` segundos (0 = sempre de novo)."""
    key = (name, settings.vtower_dir, settings.vtower_python, settings.tvideo_dir, settings.tvideo_python,
           settings.tool_search_dirs, settings.tvideo_model, settings.tvideo_model_precise,
           settings.tvideo_models_dir, settings.model_cache_dirs, run)  # fmt: skip
    cached = _probe_cache.get(key)
    if cached and max_age_s > 0 and time.time() - cached[0] < max_age_s:
        return cached[1]
    report = probe_tool(settings, name, run=run)
    _probe_cache[key] = (time.time(), report)
    return report


def probe_local_tools(settings: Settings, *, run: bool = True, max_age_s: float = 0) -> LocalToolsReport:
    """Diagnóstico do vTower e do TVideo (estado, origem, Python, função, assinatura, capacidades, versões, modelos)."""
    return LocalToolsReport(
        tools=[
            probe_tool_cached(settings, name, run=run, max_age_s=max_age_s) for name in ("vtower", "tvideo")
        ],
        checked_at=time.time(),
    )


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
        if "cookies" in (error.get("missing_roles") or []) and not error.get("unknown_required"):
            raise ToolUnavailable(
                f"{TOOL_LABELS[name]}: {module}.{function}({params}) não aceita um arquivo de cookies (cookiefile), "
                "então o estúdio não consegue garantir um download público sem cookies e ela não foi chamada.",
                code="cookies_not_controllable",
                tool=name,
                parameters=params,
            )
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
    """Baixa um link público pelo vTower para ``destination``, SEM cookies (projeto novo a partir de link)."""
    with tempfile.TemporaryDirectory(prefix="alterlife-sem-cookies-") as private:
        # Contrato real: ``destino: Path`` = arquivo final; ``cookiefile`` explícito (vazio) desliga o arquivo padrão.
        no_cookies = Path(private) / "sem-cookies.txt"
        no_cookies.write_text(EMPTY_COOKIES, encoding="utf-8")
        return _vtower_call(settings, url, destination, cookies=no_cookies, cancel=cancel)


def run_vtower_motion_download(
    settings: Settings, url: str, destination: Path, *, cancel: Callable[[], bool] | None = None
) -> DownloadResult:
    """Vídeo de movimento de terceiro (decisão de Coletex, 10/10/2026): o vTower baixa como baixa sozinho, com o
    arquivo de cookies DELE (o estúdio não passa ``cookiefile``, não lê nem copia o arquivo). Traz título, autor/canal e
    data pelo ``ydl_factory`` do vTower, na mesma passada pela rede."""
    return _vtower_call(settings, url, destination, cookies=None, cancel=cancel)


def _vtower_call(
    settings: Settings,
    url: str,
    destination: Path,
    *,
    cookies: Path | None,
    cancel: Callable[[], bool] | None,
) -> DownloadResult:
    """Login, bloqueio e rede viram mensagens claras. ``cookies`` None = os do próprio vTower (não lidos aqui)."""
    location, module, function = _require(settings, "vtower")
    destination.mkdir(parents=True, exist_ok=True)
    before = {p.name for p in destination.iterdir()}
    started = time.time()
    values: dict[str, Any] = {
        "url": url,
        "dest_file": str(destination / DOWNLOAD_FILE_NAME),
        "dest_dir": str(destination),
    }
    needed: list[Any] = ["url", ["dest_file", "dest_dir"]]
    if cookies is not None:
        values["cookies"], needed = str(cookies), [*needed, "cookies"]
    response = _run_runner(
        location,
        {"action": "call", "module": module, "function": function, "needed": needed, "values": values,
         "chdir": str(destination), "capture_info": cookies is None},
        timeout_s=settings.download_timeout_s,
        cancel=cancel,
    )  # fmt: skip
    _signature_problem("vtower", response, module, function)
    if not response.get("ok"):
        error = response.get("error") or {}
        text = f"{error.get('message', '')}\n{response.get('_stderr_tail', '')}"
        detail = (error.get("message") or "").strip()[:600]
        if _BLOCKED.search(text):
            raise ToolFailed(
                (
                    "A plataforma pede login, cookies ou recusou o acesso a este link. O estúdio não contorna isso nem "
                    "usa cookies: baixe o vídeo por conta própria e importe o arquivo."
                    if cookies is not None
                    else "A plataforma pediu login ou recusou o acesso mesmo com os cookies do vTower: atualize os "
                    "cookies no vTower ou baixe o vídeo e suba o arquivo."
                )
                + f" Detalhe: {detail}",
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
        metadata={**_metadata(result), **(response.get("info") or {})},
        tool={
            "tool": "vTower",
            "module": module,
            "function": function,
            "python": response.get("python"),
            "versions": response.get("versions") or {},
            "used_parameters": response.get("used_parameters") or [],
            "argument_types": response.get("argument_types") or {},
            "cookies": NO_COOKIES_TEXT if cookies is not None else VTOWER_COOKIES_TEXT,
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


# O diagnóstico (capacidades, modelo da configuração do TVideo) vale por alguns minutos antes de cada transcrição.
CAPABILITIES_MAX_AGE_S = 600
NO_WORDS_TEXT = "a função do TVideo instalado não aceita tempos por palavra (word_timestamps): fica só o tempo de cada fala"


def run_tvideo_transcribe(
    settings: Settings,
    audio: Path,
    *,
    duration_us: int,
    profile: str = "basic",
    model: str | None = None,
    language: str | None = None,
    word_timestamps: bool = True,
    cancel: Callable[[], bool] | None = None,
) -> TranscriptionResult:
    """Transcreve ``audio`` com o ``transcribe_audio`` do TVideo, conforme o que a função dele aceita.

    - Se ela recebe o modelo, o estúdio passa o do perfil (``model`` substitui, nos testes) e confere antes que ele
      está no computador (o openai-whisper baixaria sozinho um modelo ausente).
    - Se ela não recebe (o TVideo real: ``transcribe_audio(audio_path, language=None)``), o modelo é o da
      configuração do TVideo; o perfil preciso fica indisponível e o registro diz que o modelo não foi escolhido
      pelo estúdio.
    - Tempos por palavra só são pedidos se a função aceitar; senão, o motivo fica registrado.
    """
    location, module, function = _require(settings, "tvideo")
    report = probe_tool_cached(settings, "tvideo", max_age_s=CAPABILITIES_MAX_AGE_S)
    if report.state != "available":
        raise ToolUnavailable(
            f"TVideo indisponível: {report.problem or 'diagnóstico sem resposta'}",
            code="not_usable",
            tool="tvideo",
        )
    caps = report.capabilities
    chosen_profile = next((p for p in report.profiles if p.profile == profile), None)
    assert location.folder is not None
    dirs = _model_dirs(location.folder, settings.tvideo_models_dir, settings.model_cache_dirs)
    if caps.get("model"):
        chosen = model or (chosen_profile.model if chosen_profile else None)
        if chosen is None:
            raise ToolUnavailable(
                (chosen_profile.reason if chosen_profile else None) or "Perfil sem modelo configurado.",
                code="precise_not_configured",
                tool="tvideo",
            )
        if find_model(chosen, dirs) is None:
            raise ToolUnavailable(
                _missing_text(chosen, dirs), code="model_missing", tool="tvideo", model=chosen
            )
    else:
        if model is not None or (chosen_profile is not None and not chosen_profile.usable):
            raise ToolUnavailable(
                (chosen_profile.reason if chosen_profile and not chosen_profile.usable else None)
                or "O TVideo instalado não recebe o modelo; o estúdio não consegue aplicar outro.",
                code="model_not_selectable",
                tool="tvideo",
            )
        chosen = None
    wants_words = bool(word_timestamps and caps.get("word_timestamps"))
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
                "word_timestamps": True if wants_words else None,
            },
        },
        timeout_s=settings.transcription_timeout_s,
        cancel=cancel,
        extra_env={"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
    )
    _signature_problem("tvideo", response, module, function)
    config = (response.get("config_model") or {}).get("value") or report.config_model
    if not response.get("ok"):
        error = response.get("error") or {}
        text = f"{error.get('type', '')} {error.get('message', '')}\n{response.get('_stderr_tail', '')}"
        if _MODEL_MISSING.search(text):
            missing = chosen or config or "do TVideo"
            raise ToolUnavailable(
                f"O modelo “{missing}” não está neste computador (o TVideo, em modo offline, não o encontrou), e o "
                "estúdio não baixa modelos sozinho. Use um modelo já presente (veja Ambiente › Ferramentas locais) "
                "ou obtenha este pelo próprio TVideo.",
                code="model_missing",
                tool="tvideo",
                model=missing,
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
    model_passed = chosen is not None and any(p in used for p in ("model", "modelo", "model_name", "model_size",
                                                                     "modelo_whisper"))  # fmt: skip
    return TranscriptionResult(
        segments=segments,
        language=detected or language,
        words_available=words,
        notes=notes,
        method={
            "tool": "TVideo",
            "function": f"{module}.{function}",
            "profile": profile,
            # O modelo efetivo: o passado pelo estúdio, ou o que o TVideo informa na configuração dele.
            "model": chosen if model_passed else config,
            "model_source": "estúdio (parâmetro da função)"
            if model_passed
            else ("configuração do TVideo" if config else "escolhido pelo TVideo (não informado)"),
            "model_requested": chosen,
            "model_selectable": bool(caps.get("model")),
            "language_requested": language,
            "word_timestamps_requested": wants_words,
            "word_timestamps_unavailable": None if caps.get("word_timestamps") else NO_WORDS_TEXT,
            "used_parameters": used,
            "argument_types": response.get("argument_types") or {},
            "python": response.get("python"),
            "versions": response.get("versions") or {},
            "device": None,
            "device_note": "não medido pelo estúdio; " + (report.gpu or "sem detecção"),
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
