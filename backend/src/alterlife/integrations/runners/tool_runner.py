"""Script de apoio executado pelo Python da ferramenta do usuário (vTower ou TVideo), nunca pelo do estúdio.

Uso: <python da ferramenta> -B -X utf8 tool_runner.py pedido.json resposta.json

- Não importa nada do estúdio e usa só a biblioteca padrão (compatível com Python 3.8+).
- Não grava nada na pasta da ferramenta (sem bytecode); só lê o pedido e grava a resposta.
- ``probe``: importa o módulo, descreve a função (assinatura), versões e modelos encontrados.
- ``call``: confere a assinatura, chama a função só com parâmetros reconhecidos e grava o resultado normalizado.
  Caminhos viram ``pathlib.Path`` quando a anotação do parâmetro pede ``Path`` (ex.: o ``destino: Path`` do vTower);
  sem anotação, seguem como texto. ``destino`` é o ARQUIVO final; ``pasta``/``output_dir`` são pastas.
- ``capture_info`` (vTower com ``ydl_factory``): o mesmo download, pelo yt-dlp da ferramenta e com as opções dela, mas
  por ``extract_info(url, download=True)``; os dados públicos do vídeo (título, autor/canal, data, link) voltam em
  ``info``. Uma passada só pela rede.
"""

from __future__ import annotations

import contextlib
import importlib
import importlib.util
import inspect
import json
import os
import pathlib
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True

KNOWN_PACKAGES = (
    "yt-dlp",
    "yt_dlp",
    "openai-whisper",
    "faster-whisper",
    "whisperx",
    "stable-ts",
    "torch",
    "ctranslate2",
    "av",
    "opencv-python",
    "numpy",
)
# Nomes dos modelos Whisper (arquivos <nome>.pt do openai-whisper; pastas *whisper-<nome> do faster-whisper).
WHISPER_NAMES = {
    "tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en", "large", "large-v1",
    "large-v2", "large-v3", "large-v3-turbo", "turbo", "distil-large-v2", "distil-large-v3", "distil-medium.en",
    "distil-small.en",
}  # fmt: skip
SKIP_DIRS = {".venv", "venv", "env", ".git", "__pycache__", "node_modules", "site-packages"}
# Onde o TVideo guarda o nome do modelo que ele mesmo usa (só lido, nunca alterado).
CONFIG_MODEL_ATTRS = ("whisper_model", "modelo_whisper", "model_size")

ROLES = {
    "url": ("url", "link", "endereco", "video_url", "uri"),
    # Contrato real do vTower: ``destino: Path`` é o arquivo final (o produzido é renomeado para ele).
    "dest_file": ("destino", "arquivo_destino", "destino_arquivo", "output_path", "output_file", "outfile"),
    "dest_dir": (
        "pasta",
        "pasta_destino",
        "output_dir",
        "out_dir",
        "saida",
        "diretorio",
        "dir",
        "output",
        "pasta_saida",
    ),
    "cookies": ("cookiefile", "cookie_file", "cookies_file", "cookies", "arquivo_cookies"),
    "audio": (
        "audio_path",
        "audio",
        "caminho",
        "arquivo",
        "path",
        "file",
        "input",
        "entrada",
        "media",
        "video",
        "filepath",
        "audio_file",
        "file_path",
    ),
    "model": ("model", "modelo", "model_name", "model_size", "modelo_whisper"),
    "language": ("language", "idioma", "lang"),
    "word_timestamps": ("word_timestamps", "palavras", "words"),
    # vTower: fábrica do yt-dlp (só usada com ``capture_info``, para trazer título, autor e data do vídeo).
    "ydl_factory": ("ydl_factory",),
}
PATH_ROLES = ("audio", "dest_file", "dest_dir", "cookies")
# Dados públicos do vídeo guardados na origem do movimento (nada de formatos, cabeçalhos ou cookies).
INFO_KEYS = (
    "id", "title", "uploader", "uploader_id", "uploader_url", "channel", "channel_url", "creator", "upload_date",
    "timestamp", "webpage_url", "extractor_key", "duration", "width", "height",
)  # fmt: skip


def capturing_factory(store):
    """``ydl_factory`` para o ``baixar`` da ferramenta: o yt-dlp DELA, com as opções que ela montou, guardando o info."""
    import yt_dlp

    @contextlib.contextmanager
    def factory(opts):
        with yt_dlp.YoutubeDL(opts) as ydl:

            class Capture:
                def download(self, urls):
                    for url in urls:
                        info = ydl.extract_info(url, download=True) or {}
                        store.update(
                            {k: info[k] for k in INFO_KEYS if isinstance(info.get(k), (str, int, float))}
                        )
                    return 0

            yield Capture()

    return factory


def versions():
    try:
        from importlib import metadata
    except ImportError:  # pragma: no cover - Python < 3.8
        return {}
    found = {}
    for name in KNOWN_PACKAGES:
        try:
            found[name] = metadata.version(name)
        except Exception:  # noqa: BLE001, S112 - pacote ausente: só não aparece
            continue
    if "yt_dlp" in found and "yt-dlp" not in found:
        found["yt-dlp"] = found.pop("yt_dlp")
    found.pop("yt_dlp", None)
    return found


def installed(module_name):
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError):
        return False


def device_detection(load):
    """O que as bibliotecas de inferência instaladas VEEM (não o dispositivo que a ferramenta usa de fato).
    CTranslate2 (faster-whisper) e torch (openai-whisper) só são consultados se estiverem instalados."""
    if not load:
        return None
    found = {}
    if installed("ctranslate2"):
        try:
            import ctranslate2  # noqa: PLC0415

            found["ctranslate2"] = {"cuda_devices": int(ctranslate2.get_cuda_device_count())}
        except Exception as exc:  # noqa: BLE001
            found["ctranslate2"] = {"error": str(exc)[:300]}
    if installed("whisper") and installed("torch"):
        try:
            import torch  # noqa: PLC0415

            available = bool(torch.cuda.is_available())
            found["torch"] = {
                "cuda": available,
                "device": torch.cuda.get_device_name(0) if available else None,
            }
        except Exception as exc:  # noqa: BLE001
            found["torch"] = {"error": str(exc)[:300]}
    return found


def config_model(module):
    """Modelo que a ferramenta escolhe sozinha (ex.: ``config.whisper_model`` do TVideo), se ela o expõe."""
    for holder in (getattr(module, "config", None), getattr(module, "settings", None)):
        if holder is None:
            continue
        for attr in CONFIG_MODEL_ATTRS:
            try:
                value = getattr(holder, attr, None)
            except Exception:  # noqa: BLE001, S112 - atributo calculado que falhou: ignora
                continue
            if isinstance(value, str) and value.strip():
                return {"value": value.strip(), "source": f"{getattr(holder, '__name__', 'config')}.{attr}"}
    return None


def whisper_name(stem):
    lowered = stem.lower()
    if lowered.startswith("ggml-"):
        lowered = lowered[5:]
    return lowered if lowered in WHISPER_NAMES else None


def whisper_dir_name(name):
    """Pasta de modelo Whisper: ``models--Systran--faster-whisper-base`` (Hugging Face) ou ``faster-whisper-base``."""
    lowered = name.lower()
    if lowered.startswith("models--"):
        lowered = lowered.split("--")[-1]
    if "whisper" not in lowered:
        return None
    return lowered.split("whisper-", 1)[-1] if "whisper-" in lowered else lowered


def folder_size(path):
    total = 0
    for r, _, fs in os.walk(path):
        for f in fs:
            with contextlib.suppress(OSError):
                total += os.path.getsize(os.path.join(r, f))
    return total


def model_files(dirs):
    """Só modelos de TRANSCRIÇÃO Whisper: ``<nome>.pt`` (openai-whisper), ``ggml-<nome>.bin`` (whisper.cpp) e
    pastas ``*whisper-<nome>`` (faster-whisper/CTranslate2, inclusive no cache do Hugging Face). Outros .bin/.onnx
    (ex.: ChromaDB, modelos de embeddings) não entram."""
    found = []
    seen = set()
    for base in dirs:
        if not base or not os.path.isdir(base):
            continue
        base_depth = base.rstrip(os.sep).count(os.sep)
        for root, subdirs, files in os.walk(base):
            subdirs[:] = [d for d in subdirs if d not in SKIP_DIRS and not d.startswith(".") or d in ("hub",)]
            if root.count(os.sep) - base_depth >= 4:
                subdirs[:] = []
            for name in files:
                stem, suffix = os.path.splitext(name)
                kind = None
                if suffix.lower() == ".pt" and whisper_name(stem) and not stem.lower().startswith("ggml-"):
                    kind = "openai-whisper"
                elif suffix.lower() == ".bin" and stem.lower().startswith("ggml-") and whisper_name(stem):
                    kind = "whisper.cpp"
                path = os.path.join(root, name)
                if kind is None or path in seen:
                    continue
                seen.add(path)
                try:
                    size = os.path.getsize(path)
                except OSError:
                    continue
                found.append({"name": whisper_name(stem), "file": name, "folder": root, "size_bytes": size,
                              "kind": kind})  # fmt: skip
            for name in list(subdirs):
                model = whisper_dir_name(name)
                path = os.path.join(root, name)
                if model is None or path in seen:
                    continue
                hub = name.startswith("models--")
                if not hub and not os.path.isfile(os.path.join(path, "model.bin")):
                    continue
                seen.add(path)
                subdirs.remove(name)  # o conteúdo da pasta do modelo não é listado de novo
                found.append({"name": model, "file": name, "folder": root, "size_bytes": folder_size(path),
                              "kind": "Hugging Face" if hub else "CTranslate2"})  # fmt: skip
    return found


def peak_memory_bytes():
    try:
        if os.name == "nt":
            import ctypes  # noqa: PLC0415
            from ctypes import wintypes  # noqa: PLC0415

            class Counters(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            counters = Counters()
            counters.cb = ctypes.sizeof(Counters)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize)
            return None
        import resource  # noqa: PLC0415

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except Exception:  # noqa: BLE001
        return None


def describe(func):
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return {"signature": None, "parameters": [], "required": []}
    params = [p for p in signature.parameters.values() if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)]
    required = [p.name for p in params if p.default is p.empty]
    roles = {}
    for p in params:
        role = role_of(p.name)
        if role and role not in roles:
            roles[role] = p.name
    return {
        "signature": str(signature),
        "parameters": [p.name for p in params],
        "required": required,
        "accepts_kwargs": any(p.kind == p.VAR_KEYWORD for p in signature.parameters.values()),
        "roles": roles,
        "annotations": {p.name: annotation_text(p) for p in params},
    }


def annotation_text(param):
    if param.annotation is param.empty:
        return None
    annotation = param.annotation
    return (
        annotation
        if isinstance(annotation, str)
        else getattr(annotation, "__name__", None) or str(annotation)
    )


def wants_path(annotation):
    """``Path``, ``pathlib.Path``, ``Path | None``, ``Union[str, Path]``…: a função aceita (ou exige) Path."""
    return bool(annotation) and "Path" in annotation


def missing(needed, roles):
    """Papéis exigidos que a assinatura não tem; uma lista dentro de ``needed`` vale como "um destes"."""
    absent = []
    for item in needed:
        options = item if isinstance(item, list) else [item]
        if not any(role in roles for role in options):
            absent.append("|".join(options))
    return absent


def role_of(name):
    lowered = name.lower()
    for role, names in ROLES.items():
        if lowered in names:
            return role
    return None


def plain(value, depth=0):
    """Converte o retorno da ferramenta em JSON (objetos viram dicionários pelos atributos)."""
    if depth > 6:
        return repr(value)[:200]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    if isinstance(value, dict):
        return {str(k): plain(v, depth + 1) for k, v in list(value.items())[:5000]}
    if isinstance(value, (list, tuple, set)) or inspect.isgenerator(value) or hasattr(value, "__next__"):
        return [plain(v, depth + 1) for v in list(value)[:20000]]
    if hasattr(value, "__fspath__"):
        return os.fspath(value)
    if hasattr(value, "_asdict"):
        return plain(value._asdict(), depth + 1)
    fields = getattr(value, "__dataclass_fields__", None)
    if isinstance(fields, dict) and fields:
        # Dataclass (ex.: o ResultadoDownload do vTower): todos os campos, pelo nome.
        return {name: plain(getattr(value, name, None), depth + 1) for name in fields}
    attrs = {}
    for name in (
        "start",
        "end",
        "text",
        "words",
        "word",
        "probability",
        "avg_logprob",
        "no_speech_prob",
        "compression_ratio",
        "language",
        "language_probability",
        "duration",
        "speaker",
        "segments",
    ):
        if hasattr(value, name):
            attrs[name] = plain(getattr(value, name), depth + 1)
    return attrs or repr(value)[:200]


def main():
    request_path, response_path = sys.argv[1], sys.argv[2]
    with open(request_path, encoding="utf-8") as handle:
        request = json.load(handle)
    response = {
        "ok": False,
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "platform": platform.platform(),
    }
    started = time.time()
    try:
        tool_dir = request["tool_dir"]
        if tool_dir not in sys.path:
            sys.path.insert(0, tool_dir)
        response["versions"] = versions()
        module = importlib.import_module(request["module"])
        func = getattr(module, request["function"], None)
        if func is None or not callable(func):
            raise LookupError(f"função {request['function']} não encontrada em {request['module']}")
        info = describe(func)
        response["function"] = info
        response["config_model"] = config_model(module)
        if request["action"] == "probe":
            response["models"] = model_files(request.get("model_dirs") or [])
            response["devices"] = device_detection(request.get("detect_devices", False))
            response["ok"] = True
        else:
            roles = info["roles"]
            values = request.get("values", {})
            missing_roles = missing(request.get("needed", []), roles)
            unknown_required = [n for n in info["required"] if role_of(n) is None]
            if missing_roles or unknown_required:
                response["error"] = {
                    "code": "signature_not_recognized",
                    "message": "parâmetros encontrados: " + ", ".join(info["parameters"]),
                    "missing_roles": missing_roles,
                    "unknown_required": unknown_required,
                }
            else:
                kwargs = {}
                for role, value in values.items():
                    if role not in roles or value is None:
                        continue
                    name = roles[role]
                    if role in PATH_ROLES and wants_path(info["annotations"].get(name)):
                        value = pathlib.Path(value)
                    kwargs[name] = value
                captured = {}
                if request.get("capture_info") and "ydl_factory" in roles:
                    kwargs[roles["ydl_factory"]] = capturing_factory(captured)
                response["argument_types"] = {name: type(value).__name__ for name, value in kwargs.items()}
                if request.get("chdir"):
                    os.makedirs(request["chdir"], exist_ok=True)
                    os.chdir(request["chdir"])
                call_started = time.time()
                result = func(**kwargs)
                response["call_seconds"] = time.time() - call_started
                response["used_parameters"] = sorted(kwargs)
                response["result"] = plain(result)
                if captured:
                    response["info"] = captured
                response["ok"] = True
    except BaseException as exc:  # noqa: BLE001 - tudo volta como erro descrito
        response["error"] = {
            "code": "exception",
            "type": exc.__class__.__name__,
            "message": str(exc)[:4000],
            "traceback": traceback.format_exc()[-6000:],
        }
    response["elapsed_seconds"] = time.time() - started
    response["peak_memory_bytes"] = peak_memory_bytes()
    with open(response_path, "w", encoding="utf-8") as handle:
        json.dump(response, handle, ensure_ascii=False)


if __name__ == "__main__":
    main()
