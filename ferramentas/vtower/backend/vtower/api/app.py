"""API local do vTower.

Seguranca: um servidor em localhost e alcancavel por qualquer aba do
navegador. CORS sozinho nao impede escrita — um site pode disparar um POST
"simples" e o CORS apenas bloqueia a leitura da resposta. Por isso o token
Bearer e obrigatorio: alem de ser segredo, o header `Authorization` nao e
safelisted, o que forca preflight e faz a politica de origem valer de fato.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import secrets
from pathlib import Path

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.catalog import ingerir_detalhado
from vtower.config import checar_dependencias
from vtower.credentials import Cookie, CredentialStore, escrever_cookiefile
from vtower.deteccao import melhor_arvore
from vtower.downloader import FalhaDownload
from vtower.eventos import Broker
from vtower.extrator import extrair_arvore, plataforma_de
from vtower.fila import DOWNLOAD, UPLOAD, Fila
from vtower.limpeza import liberar_espaco
from vtower.models import Item, Module, Project
from vtower.settings_store import (
    CampoDesconhecido,
    ValorInvalido,
    carregar_settings,
    garantir_token,
    salvar_settings,
)
from vtower.states import Estado

CAMPOS_EDITAVEIS = (
    "raiz_local",
    "rclone_remote",
    "rclone_prefixo",
    "concorrencia",
    "formato_preferido",
)


WEB = Path(__file__).resolve().parents[3] / "web"


def _sse(tipo: str, dados: dict) -> str:
    return f"event: {tipo}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


def criar_app(
    sessionmaker_, *, fila: Fila, broker: Broker, credenciais: CredentialStore
) -> FastAPI:
    app = FastAPI(title="vTower", docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]+$",
        allow_methods=["GET", "POST", "PATCH", "PUT", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def add_no_cache_for_static(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response

    def exigir_token(authorization: str | None = Header(default=None)) -> None:
        with sessionmaker_() as sessao:
            token = garantir_token(sessao)
            sessao.commit()
        if authorization is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token ausente")
        if not secrets.compare_digest(authorization, f"Bearer {token}"):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token invalido")

    protegido = [Depends(exigir_token)]

    def _projeto_ou_404(sessao, projeto_id: int) -> Project:
        projeto = sessao.get(Project, projeto_id)
        if projeto is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"projeto {projeto_id} nao encontrado")
        return projeto

    # ----------------------------------------------------------------- saude

    @app.get("/api/health")
    def health() -> dict:
        with sessionmaker_() as sessao:
            settings = carregar_settings(sessao)
        deps = checar_dependencias()
        return {
            "ok": True,
            "dependencias": {nome: caminho is not None for nome, caminho in deps.items()},
            "raiz_local": str(settings.raiz_local),
            "fila": {
                "estado": str(fila.estado),
                "motivo": fila.motivo_pausa,
                "jobs": len(fila.snapshot()),
            },
        }

    # --------------------------------------------------------------- captura

    # `def`, nao `async def`: `extrair_arvore` vai a rede e bloqueia. O
    # FastAPI roda handler sincrono num threadpool, entao uma consulta lenta
    # nao congela o SSE de quem esta olhando a fila.
    @app.post("/api/preview", dependencies=protegido)
    def preview(corpo: dict = Body(default={})) -> dict:
        """Mostra o que existe no link, sem gravar nada.

        `def` e nao `async def`: `extrair_arvore` vai a rede e bloqueia, e
        handler sincrono roda em threadpool — um canal grande nao congela o
        SSE de quem esta olhando a fila.
        """
        url = str(corpo.get("url", "")).strip()
        if not url:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "informe a url")

        try:
            arvore = extrair_arvore(url, modulo=str(corpo.get("modulo") or "Geral"))
        except FalhaDownload as falha:
            raise HTTPException(
                status.HTTP_502_BAD_GATEWAY,
                f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}",
            ) from falha

        return {
            "plataforma": arvore.plataforma,
            "projeto_nome": arvore.projeto_nome,
            "origem_url": arvore.origem_url,
            "itens": [
                {"ordem": a.ordem, "titulo": a.titulo, "url": a.url, "duracao_s": a.duracao_s}
                for m in arvore.modulos
                for a in m.aulas
            ],
        }

    @app.post("/api/resolve", dependencies=protegido)
    def resolve(corpo: dict = Body(default={})) -> dict:
        url = str(corpo.get("url", "")).strip()
        if not url:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "informe a url")

        modulo = str(corpo.get("modulo") or "Geral")
        escolhidos = corpo.get("itens")

        if escolhidos is None:
            # Sem selecao: traz tudo o que a origem tiver.
            try:
                arvore = extrair_arvore(url, modulo=modulo)
            except FalhaDownload as falha:
                raise HTTPException(
                    status.HTTP_502_BAD_GATEWAY,
                    f"falhou ao ler a origem ({falha.kind}): {falha.mensagem}",
                ) from falha
        else:
            # Com selecao: a previa ja consultou a origem, entao nao
            # consultamos de novo. Os itens vem prontos do cliente.
            validos = [x for x in escolhidos if isinstance(x, dict) and x.get("url")]
            if not validos:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "nenhum video selecionado")

            aulas = tuple(
                AulaCapturada(
                    ordem=i + 1,
                    titulo=str(item.get("titulo") or f"Video {i + 1}"),
                    url=str(item["url"]),
                    duracao_s=item.get("duracao_s"),
                )
                for i, item in enumerate(validos)
            )
            arvore = ArvoreCapturada(
                plataforma=plataforma_de(url),
                projeto_nome=str(corpo.get("projeto") or url),
                origem_url=url,
                modulos=(ModuloCapturado(ordem=1, nome=modulo, aulas=aulas),),
            )

        if corpo.get("projeto"):
            arvore = dataclasses.replace(arvore, projeto_nome=str(corpo["projeto"]))

        with sessionmaker_() as sessao:
            r = ingerir_detalhado(
                sessao, arvore, categoria=str(corpo.get("categoria") or "Sem categoria")
            )
            if "qualidade" in corpo:
                r.projeto.qualidade = str(corpo["qualidade"] or "")
            saida = {
                "id": r.projeto.id,
                "nome": r.projeto.nome,
                "categoria": r.projeto.categoria,
                "qualidade": r.projeto.qualidade,
                "criados": r.criados,
                "atualizados": r.atualizados,
                "removidos": r.removidos,
            }
            sessao.commit()
            return saida

    def _url_da_aula(identificador: str, base_url: str) -> str:
        """Identificador pode ser hash relativo ou URL pronta."""
        if identificador.startswith(("http://", "https://")):
            return identificador
        if not base_url:
            return identificador
        return base_url.rstrip("/") + "/" + identificador.lstrip("/")

    @app.post("/api/ingest", dependencies=protegido)
    def ingest(corpo: dict = Body(default={})) -> dict:
        capturas = corpo.get("capturas") or []
        if not capturas:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "nenhuma captura recebida")

        modulos = melhor_arvore(capturas)
        if not modulos:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "nao reconheci a estrutura do curso nas capturas — "
                "abra a pagina do curso, deixe a lista de aulas carregar e tente de novo",
            )

        origem = str(corpo.get("origem_url") or "")
        base_url = str(corpo.get("base_url") or "")

        modulos = tuple(
            dataclasses.replace(
                m,
                aulas=tuple(
                    dataclasses.replace(a, url=_url_da_aula(a.url, base_url)) for a in m.aulas
                ),
            )
            for m in modulos
        )

        arvore = ArvoreCapturada(
            plataforma=str(corpo.get("plataforma") or "generico"),
            projeto_nome=str(corpo.get("titulo") or origem or "Curso sem nome"),
            origem_url=origem or None,
            modulos=modulos,
        )

        with sessionmaker_() as sessao:
            r = ingerir_detalhado(
                sessao, arvore, categoria=str(corpo.get("categoria") or "Sem categoria")
            )
            # A captura veio de uma sessao valida: se o projeto estava marcado
            # para reautenticar, acabou de deixar de estar.
            r.projeto.precisa_reautenticar = False
            projeto_id = r.projeto.id
            saida = {
                "id": projeto_id,
                "nome": r.projeto.nome,
                "categoria": r.projeto.categoria,
                "modulos": len(r.projeto.modules),
                "criados": r.criados,
                "atualizados": r.atualizados,
                "removidos": r.removidos,
            }
            sessao.commit()

        brutos = corpo.get("cookies") or []
        cookies_salvar = [
            Cookie(
                name=str(c.get("name", "")),
                value=str(c.get("value", "")),
                domain=str(c.get("domain", "")),
                path=str(c.get("path") or "/"),
                secure=bool(c.get("secure", False)),
                http_only=bool(c.get("httpOnly", c.get("http_only", False))),
                expires=int(c.get("expirationDate") or c.get("expires") or 0),
            )
            for c in brutos
            if c.get("name")
        ]

        auth_header = corpo.get("auth_header") or corpo.get("auth")
        if auth_header:
            cookies_salvar.append(
                Cookie(name="__authorization__", value=str(auth_header).strip())
            )

        if cookies_salvar:
            credenciais.guardar(projeto_id, cookies_salvar)

        print(
            f"\n[vTower] >>> Captura recebida: '{arvore.projeto_nome}'\n"
            f"[vTower]     {len(modulos)} modulo(s), {sum(len(m.aulas) for m in modulos)} aula(s)\n"
            f"[vTower]     Cookies: {len(brutos)}, Token Auth presente: {bool(auth_header)}"
        )

        # A resposta nunca menciona cookie: quem mandou ja os tem.
        return saida

    # ---------------------------------------------------------------- projetos

    @app.get("/api/projects", dependencies=protegido)
    def projects() -> list[dict]:
        with sessionmaker_() as sessao:
            projetos = sessao.scalars(
                select(Project).order_by(Project.categoria, Project.nome)
            ).all()
            saida = []
            for p in projetos:
                contagem: dict[str, int] = {}
                for modulo in p.modules:
                    for item in modulo.items:
                        chave = str(item.estado)
                        contagem[chave] = contagem.get(chave, 0) + 1
                saida.append(
                    {
                        "id": p.id,
                        "nome": p.nome,
                        "categoria": p.categoria,
                        "plataforma": p.plataforma,
                        "precisa_reautenticar": p.precisa_reautenticar,
                        "qualidade": p.qualidade,
                        "contagem": contagem,
                    }
                )
            return saida

    @app.get("/api/completed", dependencies=protegido)
    def completed() -> dict:
        with sessionmaker_() as sessao:
            itens = sessao.scalars(
                select(Item)
                .join(Item.module)
                .join(Module.project)
                .where(Item.estado.in_([Estado.DOWNLOADED, Estado.ARCHIVED, Estado.ARCHIVED_REMOTO]))
                .order_by(Project.categoria, Project.nome, Module.ordem, Item.ordem)
            ).all()
            total_bytes = sum(i.bytes_local or 0 for i in itens)
            return {
                "total": len(itens),
                "bytes_total": total_bytes,
                "itens": [
                    {
                        "id": i.id,
                        "ordem": i.ordem,
                        "titulo": i.titulo,
                        "estado": str(i.estado),
                        "duracao_s": i.duracao_s,
                        "bytes_local": i.bytes_local,
                        "local_path": i.local_path,
                        "modulo_id": i.module.id,
                        "modulo_nome": i.module.nome,
                        "modulo_ordem": i.module.ordem,
                        "projeto_id": i.module.project.id,
                        "projeto_nome": i.module.project.nome,
                        "categoria": i.module.project.categoria,
                    }
                    for i in itens
                ],
            }

    @app.post("/api/open-folder", dependencies=protegido)
    def open_folder(corpo: dict = Body(default={})) -> dict:
        caminho = corpo.get("path")
        item_id = corpo.get("item_id")
        project_id = corpo.get("project_id") or corpo.get("projeto_id")
        with sessionmaker_() as sessao:
            settings = carregar_settings(sessao)
            alvo = None
            selecionar_arquivo = False
            if item_id:
                item = sessao.get(Item, item_id)
                if item and item.local_path:
                    p_item = Path(item.local_path)
                    if p_item.exists():
                        alvo = p_item
                        selecionar_arquivo = True
                    else:
                        alvo = p_item.parent
            elif project_id:
                p = sessao.get(Project, project_id)
                if p:
                    itens = sessao.scalars(
                        select(Item)
                        .join(Item.module)
                        .where(Module.project_id == p.id, Item.local_path.is_not(None))
                    ).all()
                    for i in itens:
                        if i.local_path and Path(i.local_path).exists():
                            pai_curso = Path(i.local_path).parent.parent
                            if pai_curso.exists() and pai_curso != settings.raiz_local:
                                alvo = pai_curso
                            else:
                                alvo = Path(i.local_path).parent
                            break
                    if not alvo or not alvo.exists():
                        candidato = settings.raiz_local / (p.categoria or "") / p.nome
                        if candidato.exists():
                            alvo = candidato
            elif caminho:
                alvo = Path(caminho)

            if not alvo or not alvo.exists():
                alvo = Path(settings.raiz_local)

            if alvo and alvo.exists():
                import os
                import subprocess
                try:
                    if os.name == "nt":
                        if selecionar_arquivo and alvo.is_file():
                            subprocess.Popen(["explorer.exe", f"/select,{alvo}"])
                        else:
                            subprocess.Popen(["explorer.exe", str(alvo)])
                    elif hasattr(os, "startfile"):
                        os.startfile(str(alvo))
                    else:
                        subprocess.Popen(["xdg-open", str(alvo)])
                    return {"ok": True, "path": str(alvo)}
                except Exception as exc:
                    return {"ok": False, "error": str(exc)}
            return {"ok": False, "error": "pasta nao encontrada"}

    @app.get("/api/projects/{projeto_id}", dependencies=protegido)
    def projeto(projeto_id: int) -> dict:
        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            return {
                "id": p.id,
                "nome": p.nome,
                "categoria": p.categoria,
                "plataforma": p.plataforma,
                "precisa_reautenticar": p.precisa_reautenticar,
                "qualidade": p.qualidade,
                "modulos": [
                    {
                        "id": m.id,
                        "ordem": m.ordem,
                        "nome": m.nome,
                        "itens": [
                            {
                                "id": i.id,
                                "ordem": i.ordem,
                                "titulo": i.titulo,
                                "estado": str(i.estado),
                                "duracao_s": i.duracao_s,
                                "bytes_local": i.bytes_local,
                                "removida_na_origem": i.removida_na_origem,
                                "failure_kind": str(i.failure_kind) if i.failure_kind else None,
                                "failure_msg": i.failure_msg,
                            }
                            for i in m.items
                        ],
                    }
                    for m in p.modules
                ],
            }

    @app.patch("/api/projects/{projeto_id}", dependencies=protegido)
    def renomear(projeto_id: int, corpo: dict = Body(default={})) -> dict:
        # Mover arquivo debaixo de um worker que esta escrevendo nele corrompe
        # o download. Renomear e raro; download em andamento e comum.
        #
        # A guarda e sobre o arquivo: so vale para o que mexe em pasta. Trocar
        # qualidade nao move nada, e e justamente com a fila rodando que voce
        # percebe que escolheu errado.
        mexe_em_pasta = "nome" in corpo or "categoria" in corpo
        if mexe_em_pasta:
            ativos = [j for j in fila.snapshot() if j["projeto_id"] == projeto_id]
            if ativos:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"{len(ativos)} job(s) ativo(s) neste projeto — pause a fila e aguarde",
                )

        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            if "nome" in corpo:
                p.nome = str(corpo["nome"])
            if "categoria" in corpo:
                p.categoria = str(corpo["categoria"])
            if "qualidade" in corpo:
                p.qualidade = str(corpo["qualidade"] or "")
            saida = {
                "id": p.id,
                "nome": p.nome,
                "categoria": p.categoria,
                "qualidade": p.qualidade,
            }
            sessao.commit()
            return saida

    @app.post("/api/projects/{projeto_id}/start", dependencies=protegido)
    def start(projeto_id: int) -> dict:
        with sessionmaker_() as sessao:
            _projeto_ou_404(sessao, projeto_id)
        fila.iniciar()
        return {"enfileirados": fila.enfileirar_projeto(projeto_id)}

    @app.post("/api/projects/{projeto_id}/cookies", dependencies=protegido)
    def salvar_cookies_projeto(projeto_id: int, corpo: dict = Body(...)) -> dict:
        with sessionmaker_() as sessao:
            _projeto_ou_404(sessao, projeto_id)

        cookies_salvar: list[Cookie] = []
        brutos = corpo.get("cookies") or []
        for c in brutos:
            if isinstance(c, dict) and c.get("name"):
                cookies_salvar.append(
                    Cookie(
                        name=str(c.get("name")),
                        value=str(c.get("value", "")),
                        domain=str(c.get("domain", "")),
                        path=str(c.get("path", "/")),
                    )
                )

        cookie_str = corpo.get("cookie_string") or corpo.get("cookie_raw") or corpo.get("cookie")
        if isinstance(cookie_str, str) and cookie_str.strip():
            for part in cookie_str.split(";"):
                if "=" in part:
                    k, v = part.strip().split("=", 1)
                    cookies_salvar.append(Cookie(name=k.strip(), value=v.strip(), domain="aluno.enzoneto.com"))

        if cookies_salvar:
            credenciais.guardar(projeto_id, cookies_salvar)
            return {"ok": True, "cookies_salvos": len(cookies_salvar)}
        return {"ok": False, "error": "nenhum cookie fornecido"}

    @app.post("/api/cookies/sync", dependencies=protegido)
    def sync_cookies(corpo: dict = Body(...)) -> dict:
        cookies_salvar: list[Cookie] = []
        brutos = corpo.get("cookies") or []
        for c in brutos:
            if isinstance(c, dict) and c.get("name"):
                cookies_salvar.append(
                    Cookie(
                        name=str(c.get("name")),
                        value=str(c.get("value", "")),
                        domain=str(c.get("domain", "")),
                        path=str(c.get("path", "/")),
                        secure=bool(c.get("secure", False)),
                        http_only=bool(c.get("httpOnly", c.get("http_only", False))),
                        expires=int(c.get("expirationDate") or c.get("expires") or 0),
                    )
                )

        cookie_str = corpo.get("cookie_string") or corpo.get("cookie_raw") or corpo.get("cookie")
        if isinstance(cookie_str, str) and cookie_str.strip():
            linhas = cookie_str.strip().splitlines()
            if any("\t" in linha for linha in linhas if not linha.startswith("#")):
                destino = Path.home() / "vTower" / ".vtower" / "cookies.txt"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(cookie_str.strip() + "\n", encoding="utf-8")
                return {"ok": True, "cookies_salvos": len(linhas), "arquivo": str(destino)}
            dominio = str(corpo.get("dominio") or ".youtube.com")
            for part in cookie_str.split(";"):
                if "=" in part:
                    k, v = part.strip().split("=", 1)
                    cookies_salvar.append(Cookie(name=k.strip(), value=v.strip(), domain=dominio))

        if cookies_salvar:
            nomes_auth = {
                "SAPISID",
                "__Secure-3PAPISID",
                "__Secure-1PAPISID",
                "SID",
                "HSID",
                "SSID",
                "APISID",
                "__Secure-1PSID",
                "__Secure-3PSID",
                "__Secure-1PSIDTS",
                "__Secure-3PSIDTS",
                "LOGIN_INFO",
            }
            chaves = {(c.name, c.domain) for c in cookies_salvar}
            extras = [
                Cookie(
                    name=c.name,
                    value=c.value,
                    domain=".youtube.com",
                    path=c.path,
                    secure=c.secure,
                    http_only=c.http_only,
                    expires=c.expires,
                )
                for c in cookies_salvar
                if c.name in nomes_auth and "google.com" in c.domain and (c.name, ".youtube.com") not in chaves
            ]
            cookies_salvar.extend(extras)

            destino = Path.home() / "vTower" / ".vtower" / "cookies.txt"
            destino.parent.mkdir(parents=True, exist_ok=True)
            escrever_cookiefile(cookies_salvar, destino)
            return {"ok": True, "cookies_salvos": len(cookies_salvar), "arquivo": str(destino)}

        return {"ok": False, "error": "nenhum cookie fornecido"}

    @app.post("/api/projects/{projeto_id}/free-space", dependencies=protegido)
    def free_space(projeto_id: int, corpo: dict = Body(default={})) -> dict:
        confirmar = bool(corpo.get("confirmar", False))
        with sessionmaker_() as sessao:
            p = _projeto_ou_404(sessao, projeto_id)
            r = liberar_espaco(sessao, p, confirmar=confirmar)
            saida = {
                "candidatos": [
                    {"item_id": c.item_id, "titulo": c.titulo, "bytes": c.bytes}
                    for c in r.candidatos
                ],
                "bytes_total": r.bytes_total,
                "apagados": r.apagados,
            }
            sessao.commit()
            return saida

    # -------------------------------------------------------------------- fila

    @app.get("/api/jobs", dependencies=protegido)
    def jobs() -> list[dict]:
        return fila.snapshot()

    @app.post("/api/jobs/{job_id}/cancel", dependencies=protegido)
    def cancelar(job_id: int) -> dict:
        if not fila.cancelar(job_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"job {job_id} nao esta na fila")
        return {"cancelado": job_id}

    @app.post("/api/items/{item_id}/retry", dependencies=protegido)
    def retentar(item_id: int) -> dict:
        with sessionmaker_() as sessao:
            item = sessao.get(Item, item_id)
            if item is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, f"item {item_id} nao encontrado")
            tipo = UPLOAD if item.estado is Estado.DOWNLOADED else DOWNLOAD
            projeto_id = item.module.project_id

        fila.iniciar()
        job_id = fila.enfileirar_item(item_id, tipo)
        return {"item_id": item_id, "projeto_id": projeto_id, "job_id": job_id, "tipo": tipo}

    @app.post("/api/queue/pause", dependencies=protegido)
    def pausar() -> dict:
        fila.pausar("pausada pelo usuario")
        return {"estado": str(fila.estado)}

    @app.post("/api/queue/resume", dependencies=protegido)
    def retomar() -> dict:
        fila.iniciar()
        fila.retomar()
        return {"estado": str(fila.estado)}

    # -------------------------------------------------------------- ajustes

    def _settings_publicos(sessao) -> dict:
        s = carregar_settings(sessao)
        # O token nunca sai por aqui: quem precisa dele ja o tem.
        return {
            "raiz_local": str(s.raiz_local),
            "rclone_remote": s.rclone_remote,
            "rclone_prefixo": s.rclone_prefixo,
            "concorrencia": s.concorrencia,
            "formato_preferido": s.formato_preferido,
        }

    @app.get("/api/settings", dependencies=protegido)
    def ler_settings() -> dict:
        with sessionmaker_() as sessao:
            return _settings_publicos(sessao)

    @app.put("/api/settings", dependencies=protegido)
    def gravar_settings(corpo: dict = Body(default={})) -> dict:
        desconhecidos = set(corpo) - set(CAMPOS_EDITAVEIS)
        if desconhecidos:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"campo(s) nao editavel(is): {', '.join(sorted(desconhecidos))}",
            )
        with sessionmaker_() as sessao:
            try:
                salvar_settings(sessao, **corpo)
            except (CampoDesconhecido, ValorInvalido) as exc:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
            saida = _settings_publicos(sessao)
            sessao.commit()
            return saida

    # ------------------------------------------------------------------- SSE

    @app.get("/api/stream")
    async def stream(request: Request, token: str = Query(default="")) -> StreamingResponse:
        # O EventSource do navegador nao permite header customizado, entao o
        # token vem na query. Vale so aqui: a rota e somente leitura e o
        # servidor escuta apenas em 127.0.0.1.
        with sessionmaker_() as sessao:
            esperado = garantir_token(sessao)
            sessao.commit()
        if not token or not secrets.compare_digest(token, esperado):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token invalido")

        async def gerar():
            with broker.inscrever() as inscricao:
                yield _sse("ola", {"estado_fila": str(fila.estado)})
                while True:
                    if await request.is_disconnected():
                        return
                    evento = await asyncio.to_thread(inscricao.receber, 1.0)
                    if evento is None:
                        # Comentario SSE: mantem a conexao viva sem virar evento.
                        yield ": keepalive\n\n"
                        continue
                    yield _sse(evento.tipo, evento.dados)

        return StreamingResponse(
            gerar(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # ------------------------------------------------------------ interface

    if WEB.is_dir():
        app.mount("/static", StaticFiles(directory=WEB), name="static")

        @app.get("/", response_class=HTMLResponse)
        def interface() -> HTMLResponse:
            # O token e injetado aqui, e nao pedido ao usuario: a pagina vem
            # do mesmo servidor que o guarda, em 127.0.0.1, e o CORS so
            # permite origens chrome-extension — um site pode disparar um
            # fetch para esta rota, mas nao consegue LER a resposta.
            with sessionmaker_() as sessao:
                token = garantir_token(sessao)
                sessao.commit()
            html = (WEB / "index.html").read_text(encoding="utf-8")
            return HTMLResponse(
                html.replace("__TOKEN__", token),
                headers={"Cache-Control": "no-store"},
            )

    return app
