"""Formato neutro de arvore de curso.

Tanto o extrator de URL (Fase 1) quanto a extensao da Hotmart (Fase 4)
produzem estas estruturas. O catalogo so conhece elas.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AulaCapturada:
    ordem: int
    titulo: str
    url: str
    duracao_s: int | None = None


@dataclass(frozen=True)
class ModuloCapturado:
    ordem: int
    nome: str
    aulas: tuple[AulaCapturada, ...]


@dataclass(frozen=True)
class ArvoreCapturada:
    plataforma: str
    projeto_nome: str
    origem_url: str | None
    modulos: tuple[ModuloCapturado, ...]
