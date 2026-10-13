"""URL -> ArvoreCapturada, usando o yt-dlp so para descobrir, nunca para baixar.

Na Fase 4 a extensao da Hotmart vira uma segunda fonte da mesma estrutura.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from urllib.parse import urlparse

from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.config import js_runtimes_opt
from vtower.downloader import FalhaDownload, classificar_erro
from vtower.states import FailureKind

_PLATAFORMAS = {
    "youtube.com": "youtube",
    "www.youtube.com": "youtube",
    "m.youtube.com": "youtube",
    "youtu.be": "youtube",
    "hotmart.com": "hotmart",
    "www.hotmart.com": "hotmart",
}


def _cookiefile_padrao() -> Path | None:
    padrao = Path.home() / "vTower" / ".vtower" / "cookies.txt"
    return padrao if padrao.is_file() else None


#: Plataformas que o yt-dlp nao resolve sozinho. Sao aplicacoes JavaScript
#: atras de login: os videos nao estao no HTML, vem de uma API interna depois
#: da autenticacao. Quem captura a arvore delas e a extensao do navegador.
PLATAFORMAS_COM_EXTENSAO = {
    "hotmart": (
        "cursos da Hotmart entram pela extensao do navegador: abra o curso, "
        "deixe a lista de aulas carregar e clique em Enviar curso. Links do "
        "YouTube e de sites publicos podem ser colados aqui normalmente."
    ),
}


def plataforma_de(url: str) -> str:
    return _PLATAFORMAS.get(urlparse(url).netloc.lower(), "generico")


@contextmanager
def _ydl_real(opts: dict):
    import yt_dlp

    with yt_dlp.YoutubeDL(opts) as ydl:
        yield ydl


def extrair_arvore(
    url: str,
    *,
    modulo: str = "Geral",
    ydl_factory: Callable[[dict], AbstractContextManager] | None = None,
    cookiefile: Path | str | None = None,
) -> ArvoreCapturada:
    plataforma = plataforma_de(url)

    # Falhar aqui, antes de gastar uma consulta: sabemos de antemao que o
    # yt-dlp nao resolve estas, e "Unsupported URL" nao diz o que fazer.
    if plataforma in PLATAFORMAS_COM_EXTENSAO:
        raise FalhaDownload(FailureKind.UNKNOWN, PLATAFORMAS_COM_EXTENSAO[plataforma])

    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        **js_runtimes_opt(),
    }
    cfile = cookiefile if cookiefile is not None else _cookiefile_padrao()
    if cfile is not None:
        opts["cookiefile"] = str(cfile)

    factory = ydl_factory if ydl_factory is not None else _ydl_real

    try:
        with factory(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:  # noqa: BLE001
        raise FalhaDownload(classificar_erro(exc), str(exc)) from exc

    if not info:
        raise FalhaDownload(FailureKind.UNKNOWN, f"o yt-dlp nao devolveu informacao para {url}")

    origem = info.get("webpage_url") or url

    if info.get("_type") == "playlist":
        aulas = []
        for entrada in info.get("entries") or []:
            if not entrada:
                continue
            aulas.append(
                AulaCapturada(
                    ordem=len(aulas) + 1,
                    titulo=entrada.get("title") or "Sem titulo",
                    url=entrada.get("url") or entrada.get("webpage_url") or entrada.get("id") or "",
                    duracao_s=entrada.get("duration"),
                )
            )
        nome = info.get("title") or "Sem titulo"
    else:
        titulo = info.get("title") or "Sem titulo"
        aulas = [AulaCapturada(ordem=1, titulo=titulo, url=origem, duracao_s=info.get("duration"))]
        nome = titulo

    return ArvoreCapturada(
        plataforma=plataforma,
        projeto_nome=nome,
        origem_url=origem,
        modulos=(ModuloCapturado(ordem=1, nome=modulo, aulas=tuple(aulas)),),
    )
