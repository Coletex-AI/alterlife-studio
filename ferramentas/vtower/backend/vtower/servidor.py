"""Montagem do servidor local: banco, fila, broker e app."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI

from vtower.api.app import criar_app
from vtower.credentials import CredentialStore
from vtower.db import inicializar
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.pipeline import recuperar_orfaos, revalidar_arquivos
from vtower.settings_store import garantir_token


def montar(db_path: Path) -> tuple[FastAPI, Fila]:
    Sessao = inicializar(db_path)

    with Sessao() as sessao:
        # Itens presos por um encerramento abrupto voltam ao estado seguro,
        # e o catalogo para de afirmar que arquivos apagados existem.
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        garantir_token(sessao)
        sessao.commit()

    broker = Broker()
    credenciais = CredentialStore()
    fila = Fila(Sessao, broker, credenciais=credenciais)
    fila.iniciar()

    # Sem `@app.on_event`: esta API esta depreciada no FastAPI, e o
    # encerramento fica mais claro no `try/finally` de quem chama `servir`.
    return criar_app(Sessao, fila=fila, broker=broker, credenciais=credenciais), fila
