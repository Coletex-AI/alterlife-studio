"""Ingestao idempotente e aditiva de uma arvore capturada.

Reclicar a extensao num curso ja importado e uma operacao corriqueira e
precisa ser segura: nada que ja foi baixado e perdido, e aula que sumiu da
origem e preservada — e justamente quando o instrutor tira algo do ar que
a copia importa.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from vtower.captura import ArvoreCapturada, ModuloCapturado
from vtower.models import Item, Module, Project


@dataclass(frozen=True)
class ResultadoIngestao:
    projeto: Project
    criados: int
    atualizados: int
    removidos: int


def _achar_ou_criar_projeto(sessao: Session, arvore: ArvoreCapturada, categoria: str) -> Project:
    stmt = select(Project).where(Project.nome == arvore.projeto_nome)
    if arvore.origem_url is not None:
        stmt = stmt.where(Project.origem_url == arvore.origem_url)

    projeto = sessao.scalars(stmt).first()
    if projeto is not None:
        return projeto

    projeto = Project(
        nome=arvore.projeto_nome,
        categoria=categoria,
        plataforma=arvore.plataforma,
        origem_url=arvore.origem_url,
    )
    sessao.add(projeto)
    sessao.flush()
    return projeto


def _achar_ou_criar_modulo(sessao: Session, projeto: Project, cap: ModuloCapturado) -> Module:
    modulo = sessao.scalars(
        select(Module).where(Module.project_id == projeto.id, Module.nome == cap.nome)
    ).first()

    if modulo is None:
        modulo = Module(project=projeto, ordem=cap.ordem, nome=cap.nome)
        sessao.add(modulo)
        sessao.flush()
    elif modulo.ordem != cap.ordem:
        modulo.ordem = cap.ordem

    return modulo


def ingerir_detalhado(
    sessao: Session, arvore: ArvoreCapturada, categoria: str = "Sem categoria"
) -> ResultadoIngestao:
    projeto = _achar_ou_criar_projeto(sessao, arvore, categoria)
    criados = atualizados = 0
    urls_vistas: set[tuple[int, str]] = set()

    for cap_modulo in arvore.modulos:
        modulo = _achar_ou_criar_modulo(sessao, projeto, cap_modulo)

        existentes = {i.source_url: i for i in modulo.items}
        for cap_aula in cap_modulo.aulas:
            urls_vistas.add((modulo.id, cap_aula.url))
            item = existentes.get(cap_aula.url)

            if item is None:
                sessao.add(
                    Item(
                        module=modulo,
                        ordem=cap_aula.ordem,
                        titulo=cap_aula.titulo,
                        source_url=cap_aula.url,
                        duracao_s=cap_aula.duracao_s,
                    )
                )
                criados += 1
                continue

            mudou = False
            if item.titulo != cap_aula.titulo:
                item.titulo = cap_aula.titulo
                mudou = True
            if item.ordem != cap_aula.ordem:
                item.ordem = cap_aula.ordem
                mudou = True
            if cap_aula.duracao_s is not None and item.duracao_s != cap_aula.duracao_s:
                item.duracao_s = cap_aula.duracao_s
                mudou = True
            if item.removida_na_origem:
                item.removida_na_origem = False
                mudou = True
            if mudou:
                atualizados += 1

        sessao.flush()

    # Aula que sumiu da origem nunca e apagada: so marcada.
    removidos = 0
    for modulo in projeto.modules:
        for item in modulo.items:
            sumiu = (modulo.id, item.source_url) not in urls_vistas
            if sumiu and not item.removida_na_origem:
                item.removida_na_origem = True
                removidos += 1

    sessao.flush()
    sessao.refresh(projeto)
    return ResultadoIngestao(projeto, criados, atualizados, removidos)


def ingerir(
    sessao: Session, arvore: ArvoreCapturada, categoria: str = "Sem categoria"
) -> Project:
    return ingerir_detalhado(sessao, arvore, categoria).projeto
