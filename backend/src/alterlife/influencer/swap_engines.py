"""Motores F2-35: sem rede no simulado; contrato oficial Genjutsu com transporte substituível."""

from __future__ import annotations

import json
import os
import shutil
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from ..domain.errors import InvalidOperation, ToolFailed
from ..storage.media import mime_type_for
from .motions import _ffmpeg

API = "https://api.higgsfield.ai"
ENDPOINT = "/higgsfield/genjutsu/motion-transfer/v1.0"


class Transport(Protocol):
    def json(self, method: str, url: str, headers: dict, body: dict | None = None) -> dict: ...
    def upload(self, url: str, headers: dict, path: Path) -> None: ...
    def download(self, url: str, path: Path) -> None: ...


def https_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ToolFailed("URL de mídia inválida do provedor.", code="swap_provider")
    return url


class NoCredentialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ToolFailed("Redirecionamento da API recusado.", code="swap_provider")


class HTTPTransport:
    def json(self, method, url, headers, body=None):
        req = Request(  # noqa: S310 - https_url valida o esquema
            https_url(url),
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers,
            method=method,
        )
        with build_opener(NoCredentialRedirect()).open(req, timeout=60) as response:
            return json.load(response)

    def upload(self, url, headers, path):
        # Stream do arquivo evita carregar vídeos inteiros na memória.
        with path.open("rb") as source:
            req = Request(  # noqa: S310 - https_url valida o esquema
                https_url(url),
                data=source,
                headers={**headers, "Content-Length": str(path.stat().st_size)},
                method="PUT",
            )
            with urlopen(req, timeout=180):  # noqa: S310
                pass

    def download(self, url, path):
        part = path.with_suffix(".part")
        try:
            with urlopen(https_url(url), timeout=180) as source, part.open("wb") as target:  # noqa: S310
                shutil.copyfileobj(source, target)
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)


class Engine(Protocol):
    def estimate(self, duration: int, rate: Decimal) -> int: ...
    def prepare(self, source: Path, images: list[Path], prompt: str, resolution: str) -> dict: ...
    def send(self, key: str, submission: dict, folder: Path) -> str: ...
    def query(self, handle: str, folder: Path) -> dict: ...
    def download(self, result: dict, path: Path) -> None: ...


class Simulated:
    def __init__(self, settings):
        self.settings = settings

    def estimate(self, duration, rate):
        return 0

    def prepare(self, source, images, prompt, resolution):
        return {"source": str(source), "images": [str(p) for p in images]}

    def send(self, key, submission, folder):
        target = folder / "simulado.mp4"
        args = ["-i", submission["source"]]
        for image in submission["images"]:
            args += ["-loop", "1", "-i", image]
        filters = []
        last = "0:v"
        for index, _ in enumerate(submission["images"], 1):
            filters += [
                f"[{index}:v]scale=80:-2[img{index}]",
                f"[{last}][img{index}]overlay=x={10 + (index - 1) * 85}:y=60:shortest=1[v{index}]",
            ]
            last = f"v{index}"
        filters += [
            f"[{last}]drawtext=text=SIMULADO:fontsize=28:fontcolor=white:box=1:boxcolor=black:x=10:y=10[out]"
        ]
        _ffmpeg(
            self.settings,
            [
                *args,
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[out]",
                "-map",
                "0:a?",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                "-movflags",
                "+faststart",
                str(target),
            ],
        )
        return key

    def query(self, handle, folder):
        return {"status": "completed", "path": str(folder / "simulado.mp4")}

    def download(self, result, path):
        shutil.copyfile(result["path"], path)


class Genjutsu:
    def __init__(self, transport: Transport | None = None):
        self.transport = transport or HTTPTransport()

    def headers(self):
        key = os.environ.get("HIGGSFIELD_API_KEY", "")
        if not key or ":" not in key or any(ch.isspace() for ch in key):
            raise InvalidOperation(
                "Genjutsu desativado: configure HIGGSFIELD_API_KEY como ID:SECRET no ambiente.",
                code="swap_key_missing",
            )
        return {"Authorization": f"Key {key}", "Content-Type": "application/json"}

    def estimate(self, duration, rate):
        return int((duration * rate * 100).to_integral_value(rounding=ROUND_CEILING))

    def _upload(self, path):
        mime = mime_type_for(path.name)
        receipt = self.transport.json(
            "POST", API + "/files/generate-upload-url", self.headers(), {"content_type": mime}
        )
        self.transport.upload(https_url(receipt["upload_url"]), receipt["upload_headers"], path)
        return https_url(receipt["public_url"])

    def prepare(self, source, images, prompt, resolution):
        return {
            "video_url": self._upload(source),
            "image_urls": [self._upload(p) for p in images],
            "prompt": prompt,
            "resolution": resolution,
        }

    def send(self, key, submission, folder):
        receipt = self.transport.json(
            "POST", API + ENDPOINT, {**self.headers(), "Idempotency-Key": key}, submission
        )
        return str(receipt["request_id"])

    def query(self, handle, folder):
        # Não envia credencial para status_url arbitrário retornado pelo provedor.
        from urllib.parse import quote

        return self.transport.json(
            "GET", API + "/requests/" + quote(handle, safe="") + "/status", self.headers()
        )

    def download(self, result, path):
        self.transport.download(https_url(result["video"]["url"]), path)


def engine_for(name, settings, transport=None) -> Engine:
    if name == "simulado":
        return Simulated(settings)
    if name == "genjutsu":
        return Genjutsu(transport)
    raise InvalidOperation("Motor usa a fila da extensão, não o transporte HTTP.", code="swap_engine")
