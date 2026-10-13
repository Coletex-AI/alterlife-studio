"""Titulo de aula -> caminho de arquivo seguro, unico e legivel.

Logica pura: nao conhece banco, rede nem yt-dlp. A unica concessao ao mundo
externo e o callback `existe` de `resolver_colisao`, injetavel nos testes.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

MAX_COMPONENTE = 120
MAX_CAMINHO = 240

_PROIBIDOS = re.compile(r'[<>:"/\\|?*]')
_CONTROLE = re.compile(r"[\x00-\x1f\x7f]")
_ESPACOS = re.compile(r"\s+")

_RESERVADOS = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


class CaminhoLongoDemais(Exception):
    """Nem encurtando o nome do arquivo o caminho cabe no limite do sistema."""


def sanitizar(nome: str, max_len: int = MAX_COMPONENTE) -> str:
    """Aplica, nesta ordem, as regras que tornam um titulo utilizavel no Windows."""
    nome = unicodedata.normalize("NFC", nome)
    nome = _CONTROLE.sub("", nome)
    nome = _PROIBIDOS.sub("-", nome)
    nome = _ESPACOS.sub(" ", nome).strip()
    nome = nome.rstrip(". ")

    if nome.split(".")[0].upper() in _RESERVADOS:
        nome = "_" + nome

    if len(nome) > max_len:
        nome = nome[:max_len].rstrip(". ")

    return nome or "sem-nome"


def prefixo_ordem(ordem: int, total: int) -> str:
    """Zero-padded na largura do maior indice, para a ordem alfabetica bater com a do curso."""
    largura = max(2, len(str(total)))
    return f"{ordem:0{largura}d}"


def nome_modulo(ordem: int, nome: str, total: int) -> str:
    return f"{prefixo_ordem(ordem, total)} - {sanitizar(nome)}"


def nome_arquivo(ordem: int, titulo: str, total: int, ext: str) -> str:
    return f"{prefixo_ordem(ordem, total)} - {sanitizar(titulo)}{ext}"


def montar_caminho(raiz: Path, categoria: str, projeto: str, modulo: str, arquivo: str) -> Path:
    return raiz / sanitizar(categoria) / sanitizar(projeto) / modulo / arquivo


def ajustar_limite(caminho: Path, max_total: int = MAX_CAMINHO) -> Path:
    """Encurta o nome do arquivo ate o caminho absoluto caber. Nunca mexe na extensao."""
    if len(str(caminho)) <= max_total:
        return caminho

    ext = caminho.suffix
    espaco_para_stem = max_total - len(str(caminho.parent)) - len(ext) - 1
    if espaco_para_stem < 1:
        raise CaminhoLongoDemais(
            f"o diretorio sozinho ja passa de {max_total} caracteres: {caminho.parent}"
        )

    stem = caminho.stem[:espaco_para_stem].rstrip(". ") or "x"
    return caminho.with_name(f"{stem}{ext}")


def resolver_colisao(caminho: Path, existe: Callable[[Path], bool] | None = None) -> Path:
    """Anexa ' (2)', ' (3)'... ate achar um nome livre."""
    checar = existe if existe is not None else Path.exists

    if not checar(caminho):
        return caminho

    stem, ext = caminho.stem, caminho.suffix
    n = 2
    while True:
        candidato = caminho.with_name(f"{stem} ({n}){ext}")
        if not checar(candidato):
            return candidato
        n += 1
