"""Serviço local de voz (roda no venv isolado de scripts/vozes/instalar-motor-voz.ps1, não no backend).

Só escuta 127.0.0.1. O Estúdio liga este processo pela página Vozes e conversa por HTTP:
- GET  /saude      → motor, dispositivo (cuda/cpu), se o modelo já carregou;
- POST /chatterbox → JSON {texto, referencia, idioma, exaggeration, cfg_weight, seed} → WAV (PCM 16-bit, mono);
- POST /edge       → JSON {texto, voz, rate, pitch} → MP3 (edge-tts, vozes naturais da Microsoft, online e sem chave);
- POST /desligar   → encerra.

Chatterbox: GPU quando houver, senão CPU. O modelo carrega na primeira geração (pesos em HF_HOME). Nada toca som.
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import os
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_lock = threading.Lock()
_model = None
_device: str | None = None


def _pick_device() -> str:
    import torch  # noqa: PLC0415

    return "cuda" if torch.cuda.is_available() else "cpu"


def _load():
    global _model, _device
    if _model is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS  # noqa: PLC0415

        _device = _pick_device()
        _model = ChatterboxMultilingualTTS.from_pretrained(device=_device)
    return _model


def _wav_bytes(samples, sample_rate: int) -> bytes:
    import numpy as np  # noqa: PLC0415

    data = np.clip(samples.squeeze().cpu().numpy(), -1.0, 1.0)
    pcm = (data * 32767.0).astype("<i2").tobytes()
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)
    return out.getvalue()


def chatterbox(body: dict) -> tuple[bytes, str, dict]:
    import torch  # noqa: PLC0415

    reference = Path(body["referencia"])
    if not reference.is_file():
        raise ValueError("referência não encontrada")
    with _lock:
        model = _load()
        seed = int(body.get("seed") or 0)
        if seed:
            torch.manual_seed(seed)
        started = time.perf_counter()
        samples = model.generate(
            str(body["texto"]),
            language_id=str(body.get("idioma") or "pt"),
            audio_prompt_path=str(reference),
            exaggeration=float(body.get("exaggeration", 0.5)),
            cfg_weight=float(body.get("cfg_weight", 0.5)),
        )
        elapsed = time.perf_counter() - started
    info = {"dispositivo": _device, "geracao_s": round(elapsed, 3)}
    return _wav_bytes(samples, model.sr), "audio/wav", info


def edge(body: dict) -> tuple[bytes, str, dict]:
    import edge_tts  # noqa: PLC0415
    import edge_tts.communicate as transport  # noqa: PLC0415
    from edge_tts.constants import TRUSTED_CLIENT_TOKEN  # noqa: PLC0415

    # edge-tts 7.2.8 ainda usa o host aposentado (403 desde 10/10/2026).
    # O endpoint atual aceita o protocolo do cliente; sem trocar voz, token ou região.
    # Remover esta adaptação junto da atualização do pin no instalador.
    # Evidência: https://github.com/rany2/edge-tts/issues/490
    transport.WSS_URL = (
        "wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
        f"?Ocp-Apim-Subscription-Key={TRUSTED_CLIENT_TOKEN}"
    )

    async def run() -> bytes:
        communicate = edge_tts.Communicate(
            str(body["texto"]), str(body["voz"]), rate=str(body.get("rate") or "+0%"),
            pitch=str(body.get("pitch") or "+0Hz"),
        )
        chunks = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.extend(chunk["data"])
        return bytes(chunks)

    data = asyncio.run(run())
    if not data:
        raise ValueError("o Edge não devolveu áudio")
    return data, "audio/mpeg", {}


def health() -> dict:
    try:
        import torch  # noqa: PLC0415

        gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
        device = _device or ("cuda" if gpu else "cpu")
    except ImportError:
        gpu, device = None, None
    try:
        import edge_tts  # noqa: F401, PLC0415

        has_edge = True
    except ImportError:
        has_edge = False
    return {"servico": "alterlife-voz", "dispositivo": device, "gpu": gpu, "carregado": _model is not None,
            "edge": has_edge, "pid": os.getpid()}


class Handler(BaseHTTPRequestHandler):
    server_version = "alterlife-voz/1"

    def log_message(self, fmt: str, *args) -> None:  # sem texto das falas no log
        pass

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/saude":
            self._json(200, health())
        else:
            self._json(404, {"erro": "rota desconhecida"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self._json(400, {"erro": "JSON inválido"})
            return
        if self.path == "/desligar":
            self._json(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        engines = {"/chatterbox": chatterbox, "/edge": edge}
        if self.path not in engines:
            self._json(404, {"erro": "rota desconhecida"})
            return
        try:
            data, mime, info = engines[self.path](body)
        except (KeyError, ValueError) as exc:
            self._json(400, {"erro": str(exc)})
            return
        except Exception as exc:  # noqa: BLE001 - o Estúdio mostra o motivo; o serviço continua de pé
            self._json(500, {"erro": f"{type(exc).__name__}: {exc}"})
            return
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Voz-Info", json.dumps(info))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--porta", type=int, required=True)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.porta), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
