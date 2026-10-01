"""Script de apoio executado pelo Python da ferramenta do usuário (vTower ou TVideo), nunca pelo do estúdio.

Uso: <python da ferramenta> -B -X utf8 tool_runner.py pedido.json resposta.json

- Não importa nada do estúdio e usa só a biblioteca padrão (compatível com Python 3.8+).
- Não grava nada na pasta da ferramenta (sem bytecode); só lê o pedido e grava a resposta.
- ``probe``: importa o módulo, descreve a função (assinatura), versões e modelos encontrados.
- ``call``: confere a assinatura, chama a função só com parâmetros reconhecidos e grava o resultado normalizado.
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import json
import os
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
MODEL_SUFFIXES = (".pt", ".bin", ".ggml", ".gguf", ".onnx")
SKIP_DIRS = {".venv", "venv", "env", ".git", "__pycache__", "node_modules", "site-packages"}

ROLES = {
    "url": ("url", "link", "endereco", "video_url", "uri"),
    "dest": (
        "destino",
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
}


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


def gpu_info(load_torch):
    if not load_torch:
        return None
    try:
        import torch  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return {"torch": False}
    try:
        available = bool(torch.cuda.is_available())
        name = torch.cuda.get_device_name(0) if available else None
        return {"torch": True, "cuda": available, "device": name}
    except Exception as exc:  # noqa: BLE001
        return {"torch": True, "cuda": False, "error": str(exc)}


def model_files(dirs):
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
                if name.lower().endswith(MODEL_SUFFIXES):
                    path = os.path.join(root, name)
                    if path in seen:
                        continue
                    seen.add(path)
                    try:
                        size = os.path.getsize(path)
                    except OSError:
                        continue
                    found.append(
                        {"name": os.path.splitext(name)[0], "file": name, "folder": root, "size_bytes": size}
                    )
            # Modelos do faster-whisper (Hugging Face): pasta models--Systran--faster-whisper-<nome>
            for name in list(subdirs):
                if name.startswith("models--") and "whisper" in name.lower():
                    total = 0
                    for r, _, fs in os.walk(os.path.join(root, name)):
                        for f in fs:
                            with contextlib.suppress(OSError):
                                total += os.path.getsize(os.path.join(r, f))
                    found.append(
                        {"name": name.split("--")[-1], "file": name, "folder": root, "size_bytes": total}
                    )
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
    return {
        "signature": str(signature),
        "parameters": [p.name for p in params],
        "required": required,
        "accepts_kwargs": any(p.kind == p.VAR_KEYWORD for p in signature.parameters.values()),
    }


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
        if request["action"] == "probe":
            response["models"] = model_files(request.get("model_dirs") or [])
            response["gpu"] = gpu_info(request.get("load_torch", False))
            response["ok"] = True
        else:
            roles = {}
            for name in info["parameters"]:
                role = role_of(name)
                if role and role not in roles:
                    roles[role] = name
            values = request.get("values", {})
            needed = request.get("needed", [])
            missing_roles = [r for r in needed if r not in roles]
            unknown_required = [n for n in info["required"] if role_of(n) is None]
            if missing_roles or unknown_required:
                response["error"] = {
                    "code": "signature_not_recognized",
                    "message": "parâmetros encontrados: " + ", ".join(info["parameters"]),
                    "missing_roles": missing_roles,
                    "unknown_required": unknown_required,
                }
            else:
                kwargs = {
                    roles[role]: value
                    for role, value in values.items()
                    if role in roles and value is not None
                }
                if request.get("chdir"):
                    os.makedirs(request["chdir"], exist_ok=True)
                    os.chdir(request["chdir"])
                call_started = time.time()
                result = func(**kwargs)
                response["call_seconds"] = time.time() - call_started
                response["used_parameters"] = sorted(kwargs)
                response["result"] = plain(result)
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
