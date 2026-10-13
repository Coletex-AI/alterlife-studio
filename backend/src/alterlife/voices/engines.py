"""Motores da biblioteca de vozes.

- chatterbox-local e edge: serviço local (scripts/vozes/servico_voz.py) no venv isolado de
  ``<dados>/motores/voz``; o estúdio liga e desliga o processo, sem janela, e fala com ele em 127.0.0.1.
- elevenlabs: API da conta de Coletex. A chave vem de ``ELEVENLABS_API_KEY`` ou de
  ``<dados>/segredos/elevenlabs.key``; só existe em memória, no cabeçalho ``xi-api-key``. Nunca vai para banco, log,
  resposta ou mensagem de erro.

``HTTP`` é o único ponto de rede: os testes trocam por um cliente simulado.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..config import REPO_ROOT, Settings
from ..domain.errors import InvalidOperation, ToolFailed, ToolUnavailable

SERVICE_SCRIPT = REPO_ROOT / "scripts" / "vozes" / "servico_voz.py"
ELEVEN_BASE = "https://api.elevenlabs.io"
ELEVEN_MODEL = "eleven_multilingual_v2"
GENERATION_TIMEOUT_S = 600  # primeira geração do Chatterbox baixa ~3,2 GB de pesos
PROBE_TIMEOUT_S = 1.5


@dataclass
class HttpResult:
    status: int
    headers: dict[str, str]
    body: bytes


def _urllib(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> HttpResult:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if url.startswith(
        "http://127.0.0.1"
    ) else urllib.request.build_opener()
    request = urllib.request.Request(url, data=body, headers=headers, method=method)  # noqa: S310 - URL fixa
    try:
        with opener.open(request, timeout=timeout) as response:
            return HttpResult(response.status, {k.lower(): v for k, v in response.headers.items()}, response.read())
    except urllib.error.HTTPError as exc:
        return HttpResult(exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read())


HTTP: Callable[[str, str, dict[str, str], bytes | None, float], HttpResult] = _urllib


# ------------------------------------------------------------------ serviço local


def engine_python(settings: Settings) -> Path:
    venv = settings.voice_engine_dir / "venv"
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


_processes: dict[str, subprocess.Popen] = {}
_start_lock = threading.Lock()


def _base(settings: Settings) -> str:
    return f"http://127.0.0.1:{settings.voice_engine_port}"


def local_status(settings: Settings) -> dict:
    """installed: há venv; running: /saude responde como serviço de voz; device/gpu quando no ar."""
    installed = engine_python(settings).is_file()
    try:
        result = HTTP("GET", _base(settings) + "/saude", {}, None, PROBE_TIMEOUT_S)
        info = json.loads(result.body) if result.status == 200 else {}
    except (OSError, ValueError):
        info = {}
    running = info.get("servico") == "alterlife-voz"
    return {
        "installed": installed,
        "running": running,
        "port": settings.voice_engine_port,
        "device": info.get("dispositivo") if running else None,
        "gpu": info.get("gpu") if running else None,
        "loaded": bool(info.get("carregado")) if running else False,
        "edge": bool(info.get("edge")) if running else False,
    }


def start_local(settings: Settings, wait_s: float = 60.0) -> dict:
    status = local_status(settings)
    if status["running"]:
        return status
    python = engine_python(settings)
    if not python.is_file():
        raise ToolUnavailable(
            "Motor local de voz não instalado. Rode o instalar-tudo.bat (na pasta do estúdio) ou "
            f"scripts\\vozes\\instalar-motor-voz.ps1 -PastaDados {settings.data_dir}.",
            code="voice_engine_not_installed",
        )
    with _start_lock:
        engine_dir = settings.voice_engine_dir
        env = {**os.environ, "HF_HOME": str(engine_dir / "hf"), "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
               "PYTHONIOENCODING": "utf-8"}
        env.pop("ELEVENLABS_API_KEY", None)  # o serviço local não precisa da chave
        log = (engine_dir / "servico.log").open("ab")
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        _processes[str(settings.data_dir)] = subprocess.Popen(  # noqa: S603 - executável e script fixos
            [str(python), str(SERVICE_SCRIPT), "--porta", str(settings.voice_engine_port)],
            cwd=engine_dir, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags,
        )
        log.close()
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        status = local_status(settings)
        if status["running"]:
            return status
        process = _processes.get(str(settings.data_dir))
        if process is not None and process.poll() is not None:
            break
        time.sleep(0.5)
    raise ToolFailed(
        f"O serviço local de voz não respondeu. Veja {settings.voice_engine_dir / 'servico.log'}.",
        code="voice_engine_failed",
    )


def stop_local(settings: Settings) -> dict:
    with contextlib.suppress(OSError):
        HTTP("POST", _base(settings) + "/desligar", {"Content-Type": "application/json"}, b"{}", PROBE_TIMEOUT_S)
    process = _processes.pop(str(settings.data_dir), None)
    if process is not None:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
    return local_status(settings)


def local_generate(settings: Settings, route: str, payload: dict) -> tuple[bytes, str, dict]:
    """route: /chatterbox ou /edge. Devolve (bytes, mime, info do serviço)."""
    if not local_status(settings)["running"]:
        # Teste E2E de 12/10: "Testar" falhava com o motor desligado e a tela não ligava. Pedir uma voz liga o motor
        # (sem motor instalado, a mensagem diz como instalar); quem desliga é a pessoa, em Vozes › Motores.
        start_local(settings)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        result = HTTP("POST", _base(settings) + route, {"Content-Type": "application/json"}, data,
                      GENERATION_TIMEOUT_S)
    except OSError as exc:
        raise ToolFailed(f"O serviço local de voz não respondeu: {exc}", code="voice_engine_failed") from exc
    if result.status != 200:
        try:
            reason = json.loads(result.body).get("erro") or ""
        except ValueError:
            reason = ""
        raise ToolFailed(f"O motor recusou a geração: {reason or result.status}", code="voice_generation_failed")
    try:
        info = json.loads(result.headers.get("x-voz-info") or "{}")
    except ValueError:
        info = {}
    return result.body, result.headers.get("content-type", "application/octet-stream"), info


# ------------------------------------------------------------------ ElevenLabs


def elevenlabs_key(settings: Settings) -> str | None:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    path = settings.data_dir / "segredos" / "elevenlabs.key"
    try:
        key = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return key or None


def key_source(settings: Settings) -> str | None:
    """De onde a chave vem (nunca o valor)."""
    if os.environ.get("ELEVENLABS_API_KEY", "").strip():
        return "variável ELEVENLABS_API_KEY"
    return "arquivo segredos/elevenlabs.key" if elevenlabs_key(settings) else None


def _eleven(settings: Settings, method: str, path: str, payload: dict | None = None,
            accept: str = "application/json", timeout: float = 60) -> HttpResult:
    key = elevenlabs_key(settings)
    if not key:
        raise InvalidOperation("ElevenLabs não configurado: falta a chave.", code="elevenlabs_not_configured")
    headers = {"xi-api-key": key, "Accept": accept}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    try:
        result = HTTP(method, ELEVEN_BASE + path, headers, body, timeout)
    except OSError as exc:
        raise ToolFailed(f"ElevenLabs não respondeu ({type(exc).__name__}).", code="elevenlabs_failed") from exc
    if result.status >= 400:
        detail = ""
        try:
            raw = json.loads(result.body).get("detail")
            detail = raw.get("message", "") if isinstance(raw, dict) else str(raw or "")
        except (ValueError, AttributeError):
            pass
        raise ToolFailed(f"ElevenLabs recusou ({result.status}): {detail[:200]}".rstrip(": "),
                         code="elevenlabs_failed")
    return result


def eleven_voices(settings: Settings) -> list[dict]:
    data = json.loads(_eleven(settings, "GET", "/v1/voices").body)
    out = []
    for voice in data.get("voices", []):
        labels = voice.get("labels") or {}
        out.append({
            "voice_id": voice["voice_id"], "name": voice.get("name") or voice["voice_id"],
            "category": voice.get("category") or "", "gender": labels.get("gender", ""),
            "age": labels.get("age", ""), "accent": labels.get("accent", ""),
            "description": labels.get("description") or voice.get("description") or "",
            "preview_url": voice.get("preview_url") or None,
        })  # fmt: skip
    return out


def eleven_preview(url: str) -> bytes | None:
    """Prévia pública da voz (não consome caracteres). Falha = sem amostra, não erro."""
    if not url.startswith("https://"):
        return None
    try:
        result = HTTP("GET", url, {}, None, 30)
    except OSError:
        return None
    return result.body if result.status == 200 and result.body else None


def eleven_subscription(settings: Settings) -> dict:
    data = json.loads(_eleven(settings, "GET", "/v1/user/subscription").body)
    return {"character_count": data.get("character_count"), "character_limit": data.get("character_limit"),
            "next_reset_unix": data.get("next_character_count_reset_unix"), "tier": data.get("tier")}


def eleven_generate(settings: Settings, voice_id: str, text: str, params: dict) -> tuple[bytes, str]:
    payload = {"text": text, "model_id": ELEVEN_MODEL,
               "voice_settings": {"stability": params["stability"], "similarity_boost": params["similarity_boost"],
                                  "style": params["style"]}}
    path = f"/v1/text-to-speech/{urllib.parse.quote(voice_id, safe='')}?output_format=mp3_44100_128"
    result = _eleven(settings, "POST", path, payload, accept="audio/mpeg", timeout=120)
    return result.body, "audio/mpeg"
