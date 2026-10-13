"""Liberacao de espaco local.

A regra inteira desta fase cabe numa frase: so se apaga do disco o que ja
foi verificado na nuvem. Item em `downloaded` — baixado mas nao confirmado
— nunca aparece na lista, por mais espaco que esteja ocupando.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from vtower.models import Item, Project
from vtower.states import Estado, elegivel_para_limpeza


@dataclass(frozen=True)
class Candidato:
    item_id: int
    titulo: str
    local_path: str
    bytes: int


@dataclass(frozen=True)
class ResultadoLimpeza:
    candidatos: tuple[Candidato, ...]
    bytes_total: int
    apagados: int


def _itens(projeto: Project) -> list[Item]:
    return [item for modulo in projeto.modules for item in modulo.items]


def candidatos_para_limpeza(sessao: Session, projeto: Project) -> tuple[Candidato, ...]:
    """Itens verificados na nuvem que ainda ocupam espaco em disco."""
    achados: list[Candidato] = []
    for item in _itens(projeto):
        if not elegivel_para_limpeza(item.estado):
            continue
        if not item.local_path:
            continue
        caminho = Path(item.local_path)
        if not caminho.exists():
            continue
        achados.append(
            Candidato(
                item_id=item.id,
                titulo=item.titulo,
                local_path=item.local_path,
                bytes=caminho.stat().st_size,
            )
        )
    return tuple(achados)


def liberar_espaco(
    sessao: Session, projeto: Project, *, confirmar: bool = False
) -> ResultadoLimpeza:
    """Sem `confirmar`, apenas relata o que apagaria. Apagar e irreversivel."""
    candidatos = candidatos_para_limpeza(sessao, projeto)
    total = sum(c.bytes for c in candidatos)

    if not confirmar:
        return ResultadoLimpeza(candidatos=candidatos, bytes_total=total, apagados=0)

    por_id = {item.id: item for item in _itens(projeto)}
    apagados = 0
    for candidato in candidatos:
        Path(candidato.local_path).unlink()
        item = por_id[candidato.item_id]
        item.estado = Estado.ARCHIVED_REMOTO
        item.local_path = None
        item.bytes_local = None
        apagados += 1

    sessao.flush()
    return ResultadoLimpeza(candidatos=candidatos, bytes_total=total, apagados=apagados)
