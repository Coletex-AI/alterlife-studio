"""Wrapper do yt-dlp: progresso e erros estruturados em vez de texto de terminal."""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path

from vtower.config import FORMATO_PADRAO, js_runtimes_opt
from vtower.states import FailureKind

# Ordem importa: DRM e definitivo e ganha de qualquer outra pista na mensagem.
_PISTAS: tuple[tuple[FailureKind, tuple[str, ...]], ...] = (
    (FailureKind.DRM, ("drm", "widevine", "playready", "fairplay", "license server")),
    (FailureKind.DISK, ("no space left", "errno 28", "disk full")),
    (
        FailureKind.AUTH,
        (
            "403",
            "forbidden",
            "sign in",
            "log in",
            "login",
            "unauthorized",
            "--cookies",
            "private video",
            "members-only",
            "subscribe",
        ),
    ),
    (
        FailureKind.NETWORK,
        (
            "timed out",
            "timeout",
            "connection",
            "network",
            "unreachable",
            "temporary failure",
            "500",
            "502",
            "503",
            "504",
            "reset by peer",
        ),
    ),
)


def classificar_erro(exc: BaseException) -> FailureKind:
    texto = str(exc).lower()
    for kind, pistas in _PISTAS:
        if any(p in texto for p in pistas):
            return kind
    return FailureKind.UNKNOWN


@dataclass(frozen=True)
class Progresso:
    baixados: int
    total: int | None
    velocidade_bps: int | None
    eta_s: int | None
    fragment_index: int | None = None
    fragment_count: int | None = None

    @property
    def fracao(self) -> float:
        if self.total and self.total > 0:
            return min(1.0, self.baixados / self.total)
        if self.fragment_count and self.fragment_count > 0 and self.fragment_index is not None:
            return min(1.0, (self.fragment_index + 1) / self.fragment_count)
        return 0.0


@dataclass(frozen=True)
class ResultadoDownload:
    caminho: Path
    bytes: int


class FalhaDownload(Exception):
    def __init__(self, kind: FailureKind, mensagem: str) -> None:
        super().__init__(mensagem)
        self.kind = kind
        self.mensagem = mensagem


@contextmanager
def _ydl_real(opts: dict):
    import yt_dlp

    with yt_dlp.YoutubeDL(opts) as ydl:
        yield ydl


def _achar_produzido(destino: Path) -> Path | None:
    """Localiza o arquivo que o yt-dlp escreveu, qualquer que tenha sido a extensao."""
    pasta, stem = destino.parent, destino.stem
    if not pasta.is_dir():
        return None
    candidatos = [
        pasta / nome
        for nome in os.listdir(pasta)
        if nome.startswith(stem + ".") and not nome.endswith((".part", ".ytdl"))
    ]
    return candidatos[0] if candidatos else None


def baixar(
    url: str,
    destino: Path,
    formato: str = FORMATO_PADRAO,
    *,
    cookiefile: Path | None = None,
    referer: str | None = None,
    on_progress: Callable[[Progresso], None] | None = None,
    ydl_factory: Callable[[dict], AbstractContextManager] | None = None,
) -> ResultadoDownload:
    """Baixa `url` para exatamente `destino`. Levanta FalhaDownload classificada."""
    destino.parent.mkdir(parents=True, exist_ok=True)

    def hook(d: dict) -> None:
        if on_progress is None or d.get("status") != "downloading":
            return
        velocidade = d.get("speed")
        frag_idx = d.get("fragment_index")
        frag_count = d.get("fragment_count")
        baixados = d.get("downloaded_bytes") or 0
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if not total and frag_count and frag_idx and baixados > 0:
            total = int((baixados / max(1, frag_idx)) * frag_count)

        on_progress(
            Progresso(
                baixados=baixados,
                total=total,
                velocidade_bps=int(velocidade) if velocidade else None,
                eta_s=d.get("eta"),
                fragment_index=frag_idx,
                fragment_count=frag_count,
            )
        )

    opts: dict = {
        "format": formato,
        "outtmpl": str(destino.parent / f"{destino.stem}.%(ext)s"),
        "merge_output_format": destino.suffix.lstrip(".") or "mp4",
        "continuedl": True,
        "hls_prefer_native": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "progress_hooks": [hook],
        "retries": 3,
        "concurrent_fragment_downloads": 1,
        **js_runtimes_opt(),
    }
    cfile = cookiefile
    if cfile is None:
        padrao = Path.home() / "vTower" / ".vtower" / "cookies.txt"
        if padrao.is_file():
            cfile = padrao
    if cfile is not None:
        opts["cookiefile"] = str(cfile)
    if referer is not None:
        opts["http_headers"] = {"Referer": referer}

    factory = ydl_factory if ydl_factory is not None else _ydl_real

    try:
        with factory(opts) as ydl:
            ydl.download([url])
    except Exception as exc:  # noqa: BLE001 — classificamos e re-levantamos
        raise FalhaDownload(classificar_erro(exc), str(exc)) from exc

    produzido = _achar_produzido(destino)
    if produzido is None:
        raise FalhaDownload(
            FailureKind.UNKNOWN, f"o yt-dlp terminou sem escrever arquivo em {destino.parent}"
        )

    if produzido != destino:
        produzido.replace(destino)

    return ResultadoDownload(caminho=destino, bytes=destino.stat().st_size)
