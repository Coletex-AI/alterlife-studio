# -*- coding: utf-8 -*-
"""Rotas FastAPI do Laboratório Narrativo."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from ..config import Settings, load_settings
from ..authored import script as authored_script
from ..domain.authored import AuthoredScriptView
from ..storage.database import Database
from ..domain.jobs import JobView
from .jobs import enqueue as enqueue_link_analysis, latest_job

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DISALLOWED_PATH_PATTERNS = {
    "controle", ".git", ".venv", "__pycache__", "studio.sqlite3", "sessao", ".jsonl", ".log", ".err"
}
def _validar_bytes_imagem(caminho_arquivo: Path) -> str | None:
    try:
        with open(caminho_arquivo, "rb") as f:
            header = f.read(16)
        if len(header) < 4:
            return None
        if header.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
            return "image/webp"
    except Exception:
        return None
    return None

from .models import (
    EstatisticasLaboratorio,
    EvidenciaDetalhe,
    ExercicioReutilizacaoIn,
    ExercicioReutilizacaoView,
    ExportarIdeiaAutoralOut,
    FichaDramaticaView,
    FichaPropostaIn,
    MaterialLeituraRequest,
    MaterialLeituraResponse,
    MecanismoView,
    OrigemFicha,
    ReferenciaDetalhe,
    ReferenciaResumo,
)
from .material import gerar_material_leitura
from .service import (
    atualizar_exercicio,
    criar_exercicio,
    excluir_exercicio,
    exportar_exercicio_como_roteiro,
    get_allowed_evidence_areas,
    get_connection,
    init_laboratory_db,
    is_path_contained,
    listar_exercicios,
    listar_mecanismos,
    listar_origens_ficha,
    listar_referencias,
    localizar_evidencias_referencia,
    obter_estatisticas,
    obter_exercicio,
    obter_ficha_referencia,
    obter_mecanismo,
    obter_referencia,
    salvar_ficha_proposta,
    PropostaExistente,
)

router = APIRouter(prefix="/api/laboratorio", tags=["laboratório"])


def get_settings(request: Request) -> Settings:
    # Obtém settings a partir do app.state se disponível, senão padrão
    return getattr(request.app.state, "settings", None) or load_settings()


def get_db_path(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    p = settings.laboratory_db_path
    if not p.exists():
        init_laboratory_db(p)
    return p


@router.get("/estatisticas", response_model=EstatisticasLaboratorio)
def api_obter_estatisticas(db_path: Annotated[Path, Depends(get_db_path)]) -> EstatisticasLaboratorio:
    with get_connection(db_path) as conn:
        return obter_estatisticas(conn)


@router.get("/referencias", response_model=list[ReferenciaResumo])
def api_listar_referencias(
    db_path: Annotated[Path, Depends(get_db_path)],
    estado: str | None = Query(None, description="Filtrar por estado: so_link, analise_disponivel, ficha_revisada"),
    com_ficha: bool | None = Query(None, description="Filtrar por presença de ficha dramática"),
    origem_ficha: str | None = Query(None, description="Texto exato da origem da ficha (origem_sessao); vazio = sem origem"),
    tipo_gancho: str | None = Query(None, description="Filtrar por tipo de gancho"),
    busca: str | None = Query(None, description="Busca textual por título, código ou origem"),
    limite: int = Query(400, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[ReferenciaResumo]:
    with get_connection(db_path) as conn:
        return listar_referencias(
            conn,
            estado=estado,
            com_ficha=com_ficha,
            origem_ficha=origem_ficha,
            tipo_gancho=tipo_gancho,
            busca=busca,
            limite=limite,
            offset=offset,
        )


@router.get("/fichas/origens", response_model=list[OrigemFicha])
def api_listar_origens_ficha(db_path: Annotated[Path, Depends(get_db_path)]) -> list[OrigemFicha]:
    with get_connection(db_path) as conn:
        return listar_origens_ficha(conn)


@router.get("/referencias/{id_ou_codigo}", response_model=ReferenciaDetalhe)
def api_obter_referencia(
    id_ou_codigo: str,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> ReferenciaDetalhe:
    with get_connection(db_path) as conn:
        ref = obter_referencia(conn, id_ou_codigo)
        if not ref:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referência não encontrada.")
        return ref

@router.get("/referencias/{id_ou_codigo}/evidencias", response_model=EvidenciaDetalhe)
def api_obter_evidencias_referencia(
    id_ou_codigo: str,
    settings: Annotated[Settings, Depends(get_settings)],
    db_path: Annotated[Path, Depends(get_db_path)],
) -> EvidenciaDetalhe:
    with get_connection(db_path) as conn:
        ref = obter_referencia(conn, id_ou_codigo)
        if not ref:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referência não encontrada.")

        workspace_root = settings.workspace_root
        # Garante fallback seguro caso data_dir esteja isolado em testes
        extra_dirs = [settings.data_dir]
        return localizar_evidencias_referencia(
            caminho_str=ref.caminho_dados_analise,
            codigo_ref=ref.codigo,
            titulo_ref=ref.titulo,
            workspace_root=workspace_root,
            extra_dirs=extra_dirs,
        )


@router.get("/referencias/{id_ou_codigo}/ficha", response_model=FichaDramaticaView)
def api_obter_ficha_referencia(
    id_ou_codigo: str,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> FichaDramaticaView:
    with get_connection(db_path) as conn:
        ficha = obter_ficha_referencia(conn, id_ou_codigo)
        if not ficha:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ficha dramática não encontrada para esta referência.",
            )
        return ficha

@router.post("/referencias/{id_ou_codigo}/analisar", response_model=JobView, status_code=202)
def api_analisar_link(
    id_ou_codigo: str,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> JobView:
    return enqueue_link_analysis(request.app.state.db, settings, id_ou_codigo)


@router.get("/referencias/{id_ou_codigo}/analise", response_model=JobView | None)
def api_estado_analise_link(
    id_ou_codigo: str,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> JobView | None:
    return latest_job(request.app.state.db, settings, id_ou_codigo)



@router.post("/fichas/proposta", response_model=FichaDramaticaView, status_code=status.HTTP_201_CREATED)
def api_salvar_proposta_ficha(
    dados: FichaPropostaIn,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> FichaDramaticaView:
    """Insere proposta não aprovada; qualquer ficha existente é preservada."""
    with get_connection(db_path) as conn:
        try:
            return salvar_ficha_proposta(conn, dados)
        except PropostaExistente as e:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/material/gerar", response_model=MaterialLeituraResponse)
def api_gerar_material_leitura(
    dados: MaterialLeituraRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    db_path: Annotated[Path, Depends(get_db_path)],
) -> MaterialLeituraResponse:
    """Gera material de leitura (quadros a cada 0.5s + transcrição com tempos) para um vídeo local.

    Se apenas uma URL externa for informada sem arquivo local, registra explicitamente como pendente.
    """
    if dados.url and not dados.video_path:
        return MaterialLeituraResponse(
            sucesso=False,
            pendente_download=True,
            motivo="Download direto de URL externa (TikTok/YouTube) requer credenciais/cookies externos não integrados no ambiente local. Forneça o arquivo .mp4 local no workspace.",
            video_path=dados.url,
        )

    video_p: Path | None = None
    if dados.video_path:
        p = Path(dados.video_path)
        if not p.is_absolute():
            p = settings.workspace_root / p
        if p.is_file():
            video_p = p

    if not video_p and dados.codigo_referencia:
        with get_connection(db_path) as conn:
            ref = obter_referencia(conn, dados.codigo_referencia)
            if ref and ref.caminho_dados_analise:
                cand_dir = settings.workspace_root / ref.caminho_dados_analise
                for ext in (".mp4", ".mov", ".mkv"):
                    cand_v = cand_dir / f"{dados.codigo_referencia}{ext}"
                    if cand_v.is_file():
                        video_p = cand_v
                        break
                    cand_v2 = cand_dir / f"{ref.codigo.replace('ref_', '')}{ext}"
                    if cand_v2.is_file():
                        video_p = cand_v2
                        break

    if not video_p:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo de vídeo não encontrado. Informe um caminho válido para o arquivo .mp4 local.",
        )

    allowed_areas = get_allowed_evidence_areas(settings.workspace_root)
    if not is_path_contained(video_p, allowed_areas):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Arquivo de vídeo fora das áreas de evidência autorizadas (pesquisa/ e entrega-claude/).",
        )

    out_dir = settings.data_dir / "leituras" / video_p.stem
    try:
        res = gerar_material_leitura(video_p, out_dir, step_s=dados.step_s, max_s=dados.max_s)
        return MaterialLeituraResponse(
            sucesso=True,
            pendente_download=False,
            motivo="Material de leitura gerado com sucesso.",
            video_path=str(video_p.resolve()),
            duracao_s=res.get("duracao_estimada_s", 0.0),
            total_quadros=res.get("total_quadros", 0),
            total_segmentos=res.get("total_segmentos", 0),
            caminho_material=str(out_dir.resolve()),
            quadros_primeiros_2s=[q["arquivo"] for q in res.get("quadros_primeiros_2s", [])],
            segmentos_primeiros_2s=res.get("segmentos_primeiros_2s", []),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao processar vídeo: {e}",
        )


@router.get("/mecanismos", response_model=list[MecanismoView])
def api_listar_mecanismos(db_path: Annotated[Path, Depends(get_db_path)]) -> list[MecanismoView]:
    with get_connection(db_path) as conn:
        return listar_mecanismos(conn)


@router.get("/mecanismos/{id_ou_nome}", response_model=MecanismoView)
def api_obter_mecanismo(
    id_ou_nome: str,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> MecanismoView:
    with get_connection(db_path) as conn:
        mec = obter_mecanismo(conn, id_ou_nome)
        if not mec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mecanismo não encontrado.")
        return mec


@router.get("/ideias", response_model=list[ExercicioReutilizacaoView])
def api_listar_ideias(db_path: Annotated[Path, Depends(get_db_path)]) -> list[ExercicioReutilizacaoView]:
    with get_connection(db_path) as conn:
        return listar_exercicios(conn)


@router.post("/ideias", response_model=ExercicioReutilizacaoView, status_code=status.HTTP_201_CREATED)
def api_criar_ideia(
    dados: ExercicioReutilizacaoIn,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> ExercicioReutilizacaoView:
    with get_connection(db_path) as conn:
        return criar_exercicio(conn, dados)


@router.get("/ideias/{exercicio_id}", response_model=ExercicioReutilizacaoView)
def api_obter_ideia(
    exercicio_id: int,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> ExercicioReutilizacaoView:
    with get_connection(db_path) as conn:
        ex = obter_exercicio(conn, exercicio_id)
        if not ex:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia autoral não encontrada.")
        return ex


@router.put("/ideias/{exercicio_id}", response_model=ExercicioReutilizacaoView)
def api_atualizar_ideia(
    exercicio_id: int,
    dados: ExercicioReutilizacaoIn,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> ExercicioReutilizacaoView:
    with get_connection(db_path) as conn:
        ex = atualizar_exercicio(conn, exercicio_id, dados)
        if not ex:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia autoral não encontrada.")
        return ex


@router.delete("/ideias/{exercicio_id}")
def api_excluir_ideia(
    exercicio_id: int,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> dict[str, bool]:
    with get_connection(db_path) as conn:
        ok = excluir_exercicio(conn, exercicio_id)
        if not ok:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia autoral não encontrada.")
        return {"ok": True}


@router.get("/ideias/{exercicio_id}/exportar-roteiro", response_model=ExportarIdeiaAutoralOut)
def api_exportar_ideia_roteiro(
    exercicio_id: int,
    db_path: Annotated[Path, Depends(get_db_path)],
) -> ExportarIdeiaAutoralOut:
    with get_connection(db_path) as conn:
        try:
            roteiro = exportar_exercicio_como_roteiro(conn, exercicio_id)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        if not roteiro:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia autoral não encontrada.")
        return roteiro


@router.get("/evidencias/frame")
def api_servir_frame(
    caminho: str = Query(..., description="Caminho absoluto ou relativo do quadro"),
    codigo_ref: str | None = Query(None, description="Código da referência proprietária das evidências"),
    settings: Annotated[Settings, Depends(get_settings)] = None,  # type: ignore[assignment]
    db_path: Annotated[Path, Depends(get_db_path)] = None,  # type: ignore[assignment]
) -> FileResponse:
    if not caminho:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Caminho não fornecido.")

    workspace_root = settings.workspace_root
    allowed_areas = get_allowed_evidence_areas(workspace_root, [settings.data_dir])

    p = Path(caminho)
    if not p.is_absolute():
        p = workspace_root / caminho

    try:
        p_resolved = p.resolve()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Caminho inválido.")

    # 1. Contenção estrita em áreas permitidas
    if not is_path_contained(p_resolved, allowed_areas):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: arquivo fora das áreas de evidência autorizadas.",
        )

    # 2. Rejeição categórica de extensões que não sejam de imagem (Codex P1)
    ext = p_resolved.suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Acesso negado: extensão '{ext}' não permitida para visualização de quadros.",
        )

    # 3. Rejeição de padrões sensíveis
    p_str_lower = str(p_resolved).lower()
    if any(pat in p_str_lower for pat in DISALLOWED_PATH_PATTERNS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: caminho contém padrões restritos.",
        )

    if not p_resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado no disco.")

    # 4. Validação estrita de assinatura binária (magic bytes) da imagem (Codex P1)
    mime_type = _validar_bytes_imagem(p_resolved)
    if not mime_type:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado: o arquivo não contém cabeçalho binário de imagem válido (JPEG, PNG ou WebP).",
        )

    # 5. Vinculação estrita às evidências de referências catalogadas (Codex P1)
    with get_connection(db_path) as conn:
        pertence = False
        if codigo_ref:
            ref = obter_referencia(conn, codigo_ref)
            if not ref:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referência informada não encontrada.")
            ev = localizar_evidencias_referencia(
                caminho_str=ref.caminho_dados_analise,
                codigo_ref=ref.codigo,
                titulo_ref=ref.titulo,
                workspace_root=workspace_root,
                extra_dirs=[settings.data_dir],
            )
            if any(Path(fc).resolve() == p_resolved for fc in ev.folhas_contato):
                pertence = True
            elif ev.frames_dir and p_resolved.parent == Path(ev.frames_dir).resolve():
                pertence = True
            elif ref.caminho_dados_analise:
                ref_p = Path(ref.caminho_dados_analise)
                if not ref_p.is_absolute():
                    ref_p = workspace_root / ref_p
                try:
                    if p_resolved.is_relative_to(ref_p.resolve()):
                        slug_base = codigo_ref.replace("ref_", "").lower()
                        candidatos = {slug_base, slug_base.replace("_", "-"), slug_base.replace("-", "_")}
                        if any(s in p_resolved.name.lower() for s in candidatos) or p_resolved.parent.name.lower() in ("frames", f"{slug_base}-quadros"):
                            pertence = True
                except Exception:
                    pass
        else:
            refs_analise = conn.execute(
                "SELECT id, codigo, titulo, caminho_dados_analise FROM referencias WHERE estado = 'analise_disponivel'"
            ).fetchall()
            for r in refs_analise:
                ev = localizar_evidencias_referencia(
                    caminho_str=r["caminho_dados_analise"] or "",
                    codigo_ref=r["codigo"],
                    titulo_ref=r["titulo"],
                    workspace_root=workspace_root,
                    extra_dirs=[settings.data_dir],
                )
                if any(Path(fc).resolve() == p_resolved for fc in ev.folhas_contato):
                    pertence = True
                    break
                if ev.frames_dir and p_resolved.parent == Path(ev.frames_dir).resolve():
                    pertence = True
                    break

        if not pertence:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado: o arquivo não pertence às evidências autorizadas de referência.",
            )

    return FileResponse(
        p_resolved,
        media_type=mime_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.post("/ideias/{exercicio_id}/aplicar-projeto", response_model=AuthoredScriptView)
def api_aplicar_ideia_projeto(
    exercicio_id: int,
    project_id: str = Query(..., description="ID do projeto onde a proposta de roteiro autoral será criada"),
    db_path: Annotated[Path, Depends(get_db_path)] = None,  # type: ignore[assignment]
    request: Request = None,  # type: ignore[assignment]
) -> AuthoredScriptView:
    with get_connection(db_path) as conn:
        try:
            exportado = exportar_exercicio_como_roteiro(conn, exercicio_id)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        if not exportado:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ideia autoral não encontrada.")
    # Conecta ao fluxo autoral nativo de authored_script criando proposta em rascunho
    db: Database = getattr(request.app.state, "db", None)
    settings: Settings = getattr(request.app.state, "settings", None)
    if db is None or settings is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Banco do estúdio não disponível."
        )

    return authored_script.propose_script(
        db,
        project_id,
        exportado.proposta_roteiro_nativo,
        actor="laboratório narrativo",
        actor_kind="agent",
    )
