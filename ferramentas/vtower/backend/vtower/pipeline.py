"""O unico modulo que conhece ORM, organizer e downloader ao mesmo tempo.

Manter essa costura num lugar so e o que permite `organizer` e `states`
serem logica pura e testaveis sem banco nem disco.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.config import QUALIDADE_AUDIO, Settings, formato_de_qualidade
from vtower.credentials import Cookie, cookiefile_temporario
from vtower.downloader import FalhaDownload, Progresso, baixar
from vtower.resolver import resolver_url
from vtower.models import Item
from vtower.organizer import (
    ajustar_limite,
    montar_caminho,
    nome_arquivo,
    nome_modulo,
    resolver_colisao,
)
from vtower.states import (
    Estado,
    FailureKind,
    estado_orfao_para_pendente,
    validar_transicao,
)
from vtower.uploader import FalhaUpload, ResultadoUpload, enviar


def caminho_do_item(item: Item, settings: Settings, ext: str = ".mp4") -> Path:
    modulo = item.module
    projeto = modulo.project

    caminho = montar_caminho(
        settings.raiz_local,
        projeto.categoria,
        projeto.nome,
        nome_modulo(modulo.ordem, modulo.nome, total=len(projeto.modules)),
        nome_arquivo(item.ordem, item.titulo, total=len(modulo.items), ext=ext),
    )
    return ajustar_limite(caminho)


def baixar_item(
    sessao: Session,
    item: Item,
    settings: Settings,
    *,
    on_progress: Callable[[Progresso], None] | None = None,
    downloader: Callable[..., object] = baixar,
    cookies: tuple[Cookie, ...] | None = None,
) -> Item:
    """Move o item por downloading -> downloaded, ou o marca failed com motivo."""
    validar_transicao(item.estado, Estado.DOWNLOADING)
    item.estado = Estado.DOWNLOADING
    sessao.commit()

    qualidade = item.module.project.qualidade
    formato = formato_de_qualidade(qualidade, settings.formato_preferido)
    # Sem video nao faz sentido nomear .mp4. O _achar_produzido do downloader
    # localiza o arquivo em qualquer extensao, entao isto e so o nome certo.
    extensao = ".m4a" if qualidade == QUALIDADE_AUDIO else ".mp4"

    destino = resolver_colisao(caminho_do_item(item, settings, ext=extensao))

    try:
        # O cookiefile existe so durante o download e some no `finally` do
        # context manager, inclusive se o download explodir.
        url_real, referer = resolver_url(item.source_url, cookies)
        with cookiefile_temporario(cookies or ()) as arquivo_cookies:
            resultado = downloader(
                url_real,
                destino,
                formato,
                on_progress=on_progress,
                cookiefile=arquivo_cookies,
                referer=referer,
            )
    except FalhaDownload as falha:
        item.estado = Estado.FAILED
        item.failure_kind = falha.kind
        item.failure_msg = falha.mensagem
        item.tentativas += 1
        sessao.commit()
        raise

    item.estado = Estado.DOWNLOADED
    item.local_path = str(resultado.caminho)
    item.bytes_local = resultado.bytes
    item.failure_kind = None
    item.failure_msg = None
    sessao.commit()
    return item


def recuperar_orfaos(sessao: Session) -> int:
    """Na inicializacao, itens sem worker cuidando deles voltam ao estado seguro."""
    presos = sessao.scalars(
        select(Item).where(Item.estado.in_([Estado.DOWNLOADING, Estado.UPLOADING]))
    ).all()
    for item in presos:
        item.estado = estado_orfao_para_pendente(item.estado)
    sessao.flush()
    return len(presos)


#: Estados que afirmam existir uma copia local.
#: `archived_remoto` nao entra: por definicao ele ja teve o arquivo apagado.
#: `uploading` nao entra: `recuperar_orfaos` roda antes e ja o rebaixou para
#: `downloaded`, e uploading -> pending nao e transicao valida.
_COM_COPIA_LOCAL = (Estado.DOWNLOADED, Estado.ARCHIVED)


def revalidar_arquivos(sessao: Session) -> int:
    """Rebaixa para pendente todo item cujo arquivo local sumiu do disco.

    O usuario pode apagar arquivos a mao, e o catalogo nao pode continuar
    afirmando que eles existem.
    """
    suspeitos = sessao.scalars(select(Item).where(Item.estado.in_(_COM_COPIA_LOCAL))).all()
    corrigidos = 0
    for item in suspeitos:
        if item.local_path and Path(item.local_path).exists():
            continue
        item.estado = Estado.PENDING
        item.local_path = None
        item.bytes_local = None
        corrigidos += 1
    sessao.flush()
    return corrigidos


class RaizDivergente(Exception):
    """O arquivo local nao esta sob a raiz configurada, entao nao da para espelhar."""


def caminho_remoto_do_item(item: Item, settings: Settings) -> str:
    """Espelha o caminho local sob o remote.

    Derivado do caminho local relativo a raiz, e nao remontado a partir do
    banco: assim o sufixo ' (2)' de uma colisao sobrevive ao espelhamento.
    """
    if not item.local_path:
        raise RaizDivergente(f"item {item.id} nao tem arquivo local")

    try:
        relativo = Path(item.local_path).relative_to(settings.raiz_local)
    except ValueError as exc:
        raise RaizDivergente(
            f"{item.local_path} nao esta sob a raiz {settings.raiz_local}"
        ) from exc

    prefixo = settings.rclone_prefixo.strip("/")
    partes = f"{prefixo}/{relativo.as_posix()}" if prefixo else relativo.as_posix()
    return f"{settings.rclone_remote}:{partes}"


def subir_item(
    sessao: Session,
    item: Item,
    settings: Settings,
    *,
    uploader: Callable[..., ResultadoUpload] = enviar,
) -> Item:
    """Move o item por uploading -> archived, ou o devolve para downloaded.

    Falha de upload nunca vira `failed`: o arquivo local continua intacto, e
    `failed` e vocabulario de download. O item volta para `downloaded`, de
    onde e retentavel e de onde nunca sera elegivel para limpeza.
    """
    validar_transicao(item.estado, Estado.UPLOADING)

    if not settings.rclone_remote:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            "nenhum remote do rclone configurado — defina VTOWER_RCLONE_REMOTE",
        )

    local = Path(item.local_path) if item.local_path else None
    if local is None or not local.exists():
        raise FalhaUpload(
            FailureKind.UNKNOWN, f"arquivo local sumiu antes do upload: {item.local_path}"
        )

    destino = caminho_remoto_do_item(item, settings)

    item.estado = Estado.UPLOADING
    sessao.flush()

    try:
        resultado = uploader(local, destino)
    except FalhaUpload as falha:
        item.estado = Estado.DOWNLOADED
        item.failure_kind = falha.kind
        item.failure_msg = falha.mensagem
        item.tentativas += 1
        sessao.flush()
        raise

    item.estado = Estado.ARCHIVED
    item.remote_path = resultado.remote_path
    item.bytes_remote = resultado.bytes
    item.hash_local = resultado.hash_md5
    item.failure_kind = None
    item.failure_msg = None
    sessao.flush()
    return item
