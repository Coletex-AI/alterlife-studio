"""Configuracao do vTower e descoberta de binarios externos."""

from __future__ import annotations

import os
import secrets
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

FORMATO_PADRAO = (
    "bestvideo[height<=1080][vcodec^=avc]+bestaudio[acodec^=mp4a]/"
    "bestvideo[height<=1080]+bestaudio/best[height<=1080]"
)

#: Rotulo curto -> formato do yt-dlp. O banco guarda o rotulo, nao a string:
#: quando o formato ideal mudar, muda aqui e vale para todos os projetos que
#: ja existem. Prioriza H.264/AAC para compatibilidade universal no Windows (Filmes e TV).
QUALIDADES = {
    "1080p": (
        "bestvideo[height<=1080][vcodec^=avc]+bestaudio[acodec^=mp4a]/"
        "bestvideo[height<=1080]+bestaudio/best[height<=1080]"
    ),
    "720p": (
        "bestvideo[height<=720][vcodec^=avc]+bestaudio[acodec^=mp4a]/"
        "bestvideo[height<=720]+bestaudio/best[height<=720]"
    ),
    "480p": (
        "bestvideo[height<=480][vcodec^=avc]+bestaudio[acodec^=mp4a]/"
        "bestvideo[height<=480]+bestaudio/best[height<=480]"
    ),
    "audio": "bestaudio[ext=m4a]/bestaudio",
}

#: O rotulo do audio, para nao repetir a literal por ai.
QUALIDADE_AUDIO = "audio"


def formato_de_qualidade(qualidade: str | None, padrao: str) -> str:
    """Traduz o rotulo guardado no projeto para o formato do yt-dlp.

    Nunca levanta: rotulo vazio, ausente ou desconhecido devolve `padrao`. Um
    valor estranho no banco degrada para o comportamento de sempre, em vez de
    derrubar o download.
    """
    return QUALIDADES.get(qualidade or "", padrao)


BINARIOS_NECESSARIOS = ("ffmpeg", "rclone")


def encontrar_binario(nome: str) -> str | None:
    """Devolve o caminho do binario no PATH, ou None se nao existir."""
    return shutil.which(nome)


def checar_dependencias() -> dict[str, str | None]:
    """Mapeia cada binario externo para seu caminho, ou None se ausente."""
    return {nome: encontrar_binario(nome) for nome in BINARIOS_NECESSARIOS}


def js_runtimes_opt() -> dict:
    """Descobre o runtime JavaScript para o yt-dlp resolver desafios do YouTube.

    O yt-dlp precisa de um runtime JS (Deno, Node, Bun ou QuickJS) para
    decifrar o parametro ``n`` das URLs de stream do YouTube. Dentro de um
    venv no Windows, o PATH pode nao propagar para subprocessos do yt-dlp,
    entao localizamos o binario explicitamente.

    O formato esperado pela API Python do yt-dlp e::

        {"js_runtimes": {"node": {"path": "C:/Program Files/nodejs/node.exe"}}}
    """
    for nome in ("deno", "node", "bun", "qjs"):
        caminho = shutil.which(nome)
        if caminho:
            return {"js_runtimes": {nome: {"path": caminho}}}
    return {}


@dataclass(frozen=True)
class Settings:
    raiz_local: Path
    db_path: Path
    rclone_remote: str = ""
    rclone_prefixo: str = "vtower"
    concorrencia: int = 2
    formato_preferido: str = FORMATO_PADRAO
    api_token: str = ""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        raiz = Path(env.get("VTOWER_RAIZ", str(Path.home() / "vTower"))).expanduser()
        return cls(
            raiz_local=raiz,
            db_path=raiz / ".vtower" / "vtower.db",
            rclone_remote=env.get("VTOWER_RCLONE_REMOTE", ""),
            rclone_prefixo=env.get("VTOWER_RCLONE_PREFIXO", "vtower"),
            concorrencia=int(env.get("VTOWER_CONCORRENCIA", "2")),
            formato_preferido=env.get("VTOWER_FORMATO", FORMATO_PADRAO),
            api_token=env.get("VTOWER_TOKEN", ""),
        )

    def garantir_diretorios(self) -> None:
        """Cria a raiz local e a pasta de metadados se ainda nao existirem."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


def gerar_token() -> str:
    """Token compartilhado entre backend e extensao."""
    return secrets.token_urlsafe(32)
