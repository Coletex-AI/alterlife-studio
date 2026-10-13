"""Interface de linha de comando do vTower."""

from __future__ import annotations

import dataclasses

import typer
from sqlalchemy import select

from vtower.catalog import ingerir_detalhado
from vtower.config import Settings, checar_dependencias
from vtower.db import inicializar
from vtower.downloader import FalhaDownload, Progresso
from vtower.downloader import baixar as baixar_url
from vtower.extrator import extrair_arvore
from vtower.limpeza import liberar_espaco
from vtower.models import Project
from vtower.pipeline import baixar_item, recuperar_orfaos, revalidar_arquivos, subir_item
from vtower.states import Estado
from vtower.uploader import FalhaUpload, enviar, remotes_configurados

app = typer.Typer(help="vTower — arquivo pessoal de cursos em video", no_args_is_help=True)


def _abrir():
    settings = Settings.from_env()
    settings.garantir_diretorios()
    return settings, inicializar(settings.db_path)


@app.command()
def checar() -> None:
    """Confere se ffmpeg e rclone estao no PATH e lista os remotes configurados."""
    for nome, caminho in checar_dependencias().items():
        marca = "ok" if caminho else "AUSENTE"
        typer.echo(f"{nome:10} {marca}  {caminho or ''}")

    remotes = remotes_configurados()
    if remotes:
        typer.echo(f"remotes    {', '.join(remotes)}")
    else:
        typer.echo("remotes    nenhum — rode 'rclone config' para criar um")


@app.command()
def add(
    url: str,
    categoria: str = typer.Option("Sem categoria", help="Area do conhecimento"),
    projeto: str | None = typer.Option(None, help="Nome do projeto (default: titulo da origem)"),
    modulo: str = typer.Option("Geral", help="Nome do modulo"),
) -> None:
    """Captura uma URL e registra as aulas no catalogo, sem baixar nada."""
    _settings, Sessao = _abrir()

    try:
        arvore = extrair_arvore(url, modulo=modulo)
    except FalhaDownload as falha:
        typer.echo(f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}")
        raise typer.Exit(1) from falha

    if projeto is not None:
        arvore = dataclasses.replace(arvore, projeto_nome=projeto)

    with Sessao() as sessao:
        r = ingerir_detalhado(sessao, arvore, categoria=categoria)
        total = sum(len(m.items) for m in r.projeto.modules)
        identificador, nome, cat = r.projeto.id, r.projeto.nome, r.projeto.categoria
        sessao.commit()
        typer.echo(
            f"[{identificador}] {nome} ({cat}) — "
            f"{total} aula(s); {r.criados} nova(s), {r.atualizados} atualizada(s), "
            f"{r.removidos} sumida(s) da origem"
        )


@app.command()
def listar() -> None:
    """Mostra o catalogo com o estado de cada aula."""
    _settings, Sessao = _abrir()
    with Sessao() as sessao:
        projetos = sessao.scalars(select(Project).order_by(Project.categoria, Project.nome)).all()
        if not projetos:
            typer.echo("catalogo vazio")
            return
        for p in projetos:
            typer.echo(f"[{p.id}] {p.categoria} / {p.nome}")
            for m in p.modules:
                typer.echo(f"    {m.ordem:02d} {m.nome}")
                for i in m.items:
                    marca = " (removida da origem)" if i.removida_na_origem else ""
                    typer.echo(f"        {i.ordem:02d} {i.titulo} — {i.estado}{marca}")


@app.command()
def baixar(projeto_id: int = typer.Argument(..., metavar="PROJETO_ID")) -> None:
    """Baixa todas as aulas pendentes de um projeto."""
    settings, Sessao = _abrir()

    with Sessao() as sessao:
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        pendentes = [
            i
            for m in projeto.modules
            for i in m.items
            if i.estado in (Estado.PENDING, Estado.FAILED) and not i.removida_na_origem
        ]
        if not pendentes:
            typer.echo("nada a fazer: todas as aulas ja foram baixadas")
            sessao.commit()
            return

        falhas = 0
        for item in pendentes:
            if item.estado is Estado.FAILED:
                item.estado = Estado.PENDING
                sessao.flush()

            typer.echo(f"  {item.titulo}")

            def progresso(p: Progresso) -> None:
                if p.total:
                    typer.echo(f"\r    {p.fracao:6.1%}", nl=False)

            try:
                baixar_item(sessao, item, settings, on_progress=progresso, downloader=baixar_url)
                typer.echo(f"\r    ok  {item.local_path}")
            except FalhaDownload as falha:
                falhas += 1
                typer.echo(f"\r    falhou ({falha.kind}): {falha.mensagem}")

        sessao.commit()
        typer.echo(f"{len(pendentes) - falhas}/{len(pendentes)} baixadas")
        if falhas:
            raise typer.Exit(1)


@app.command()
def subir(projeto_id: int = typer.Argument(..., metavar="PROJETO_ID")) -> None:
    """Envia para a nuvem todas as aulas ja baixadas de um projeto."""
    settings, Sessao = _abrir()

    with Sessao() as sessao:
        recuperar_orfaos(sessao)
        revalidar_arquivos(sessao)
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        pendentes = [i for m in projeto.modules for i in m.items if i.estado is Estado.DOWNLOADED]
        if not pendentes:
            typer.echo("nada a subir: todas as aulas baixadas ja estao na nuvem")
            sessao.commit()
            return

        falhas = 0
        for item in pendentes:
            typer.echo(f"  {item.titulo}")
            try:
                subir_item(sessao, item, settings, uploader=enviar)
                typer.echo(f"    ok  {item.remote_path}")
            except FalhaUpload as falha:
                falhas += 1
                typer.echo(f"    falhou ({falha.kind}): {falha.mensagem}")

        sessao.commit()
        typer.echo(f"{len(pendentes) - falhas}/{len(pendentes)} enviadas")
        if falhas:
            raise typer.Exit(1)


@app.command("liberar-espaco")
def liberar_espaco_cmd(
    projeto_id: int = typer.Argument(..., metavar="PROJETO_ID"),
    confirmar: bool = typer.Option(
        False, "--confirmar", help="Apaga de verdade. Sem isto, apenas lista."
    ),
) -> None:
    """Apaga do disco as aulas ja verificadas na nuvem."""
    _settings, Sessao = _abrir()

    with Sessao() as sessao:
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            typer.echo(f"projeto {projeto_id} nao encontrado")
            raise typer.Exit(1)

        r = liberar_espaco(sessao, projeto, confirmar=confirmar)

        if not r.candidatos:
            typer.echo("nada a liberar: nenhuma aula verificada na nuvem ocupa disco aqui")
            sessao.commit()
            return

        for c in r.candidatos:
            typer.echo(f"  {c.bytes / 1_048_576:8.1f} MB  {c.titulo}")

        mb = r.bytes_total / 1_048_576
        if confirmar:
            sessao.commit()
            typer.echo(f"{r.apagados} arquivo(s) apagado(s), {mb:.1f} MB liberados")
        else:
            typer.echo(f"{len(r.candidatos)} arquivo(s), {mb:.1f} MB")
            typer.echo("nada foi apagado — repita com --confirmar para apagar de verdade")


@app.command()
def token() -> None:
    """Mostra o token da API, para colar nas opcoes da extensao."""
    _settings, Sessao = _abrir()
    with Sessao() as sessao:
        from vtower.settings_store import garantir_token

        valor = garantir_token(sessao)
        sessao.commit()
    typer.echo(valor)


@app.command()
def servir(porta: int = typer.Option(8765, help="Porta local")) -> None:
    """Sobe o servidor local com a fila ligada."""
    import uvicorn

    from vtower.servidor import montar

    settings, _ = _abrir()
    aplicacao, fila_ativa = montar(settings.db_path)

    typer.echo(f"vTower em http://127.0.0.1:{porta}")
    try:
        # Nunca 0.0.0.0: isso exporia a ferramenta para a rede local inteira.
        uvicorn.run(aplicacao, host="127.0.0.1", port=porta, log_level="info")
    finally:
        typer.echo("encerrando a fila...")
        fila_ativa.parar(timeout=30)
