"""Maquina de estados do item, sem nenhuma dependencia externa."""

from __future__ import annotations

from enum import StrEnum


class Estado(StrEnum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    UPLOADING = "uploading"
    ARCHIVED = "archived"
    ARCHIVED_REMOTO = "archived_remoto"
    FAILED = "failed"


class FailureKind(StrEnum):
    DRM = "drm"
    NETWORK = "network"
    AUTH = "auth"
    DISK = "disk"
    UNKNOWN = "unknown"


class TransicaoInvalida(Exception):
    """Tentativa de mover um item para um estado inalcancavel a partir do atual."""


#: Unica fonte de verdade sobre o que pode virar o que.
TRANSICOES: dict[Estado, frozenset[Estado]] = {
    Estado.PENDING: frozenset({Estado.DOWNLOADING}),
    Estado.DOWNLOADING: frozenset({Estado.DOWNLOADED, Estado.FAILED, Estado.PENDING}),
    Estado.DOWNLOADED: frozenset({Estado.UPLOADING, Estado.PENDING}),
    Estado.UPLOADING: frozenset({Estado.ARCHIVED, Estado.FAILED, Estado.DOWNLOADED}),
    Estado.ARCHIVED: frozenset({Estado.ARCHIVED_REMOTO, Estado.PENDING}),
    Estado.ARCHIVED_REMOTO: frozenset({Estado.PENDING}),
    Estado.FAILED: frozenset({Estado.PENDING}),
}

#: Falhas que fazem sentido tentar de novo. As demais sao definitivas.
RETRIAVEIS = frozenset({FailureKind.NETWORK})


def pode_transitar(de: Estado, para: Estado) -> bool:
    return para in TRANSICOES[de]


def validar_transicao(de: Estado, para: Estado) -> None:
    if not pode_transitar(de, para):
        raise TransicaoInvalida(f"transicao invalida: {de} -> {para}")


def elegivel_para_limpeza(estado: Estado) -> bool:
    """So o que ja foi verificado na nuvem pode ser apagado do disco."""
    return estado is Estado.ARCHIVED


def deve_retentar(kind: FailureKind, tentativas: int, max_tentativas: int = 3) -> bool:
    return kind in RETRIAVEIS and tentativas < max_tentativas


def backoff_segundos(tentativas: int) -> int:
    """5s, 10s, 20s."""
    return 5 * (2**tentativas)


def estado_orfao_para_pendente(estado: Estado) -> Estado:
    """Na inicializacao, itens sem worker cuidando deles voltam ao estado seguro anterior."""
    if estado is Estado.DOWNLOADING:
        return Estado.PENDING
    if estado is Estado.UPLOADING:
        return Estado.DOWNLOADED
    return estado
