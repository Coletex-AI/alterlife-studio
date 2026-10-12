# -*- coding: utf-8 -*-
"""Modelos de dados Pydantic do Laboratório Narrativo."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

from ..domain.authored import AuthoredScriptPropose


class ReferenciaResumo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    codigo: str
    titulo: str
    origem_notion: str
    url_publica: str = ""
    estado: Literal["so_link", "analise_disponivel", "ficha_revisada"]
    metricas_publicas: str = ""
    tem_analise: bool = False
    tem_ficha: bool = False
    estado_ficha: str | None = None
    # Texto de `origem_sessao` da ficha (ex.: "ClaudeOMP5 E07"); None quando a referência não tem ficha.
    origem_ficha: str | None = None
    tipo_gancho: str | None = None
    criado_em: str


class ReferenciaDetalhe(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    codigo: str
    titulo: str
    origem_notion: str
    url_publica: str = ""
    estado: Literal["so_link", "analise_disponivel", "ficha_revisada"]
    metricas_publicas: str = ""
    caminho_dados_analise: str = ""
    dados_analise_json: dict[str, Any] = Field(default_factory=dict)
    tem_analise: bool = False
    tem_ficha: bool = False
    estado_ficha: str | None = None
    tipo_gancho: str | None = None
    criado_em: str
    atualizado_em: str

class OrigemFicha(BaseModel):
    origem: str
    total: int

class EstatisticasLaboratorio(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_referencias: int
    so_link: int
    analise_disponivel: int
    ficha_proposta: int
    ficha_revisada: int
    total_mecanismos: int
    total_exercicios: int
    importacao_automatica_pendente: bool = True
    mensagem_status: str = (
        "307 referências catalogadas: 6 com material de análise, 3 com fichas propostas "
        "(não revisadas por humano). Análise automática de novos links pendente neste recorte."
    )


class SegmentoTranscricao(BaseModel):
    model_config = ConfigDict(extra="ignore")

    inicio_s: float | None = None
    fim_s: float | None = None
    texto: str
    locutor: str | None = None


class QuadroAmostrado(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nome: str
    caminho_relativo: str
    tempo_s: float | None = None
    rotulo_tempo: str = ""

class EvidenciaDetalhe(BaseModel):
    model_config = ConfigDict(extra="ignore")

    valido: bool
    codigo: str
    titulo: str = ""
    caminho: str = ""
    arquivo_transcricao: str | None = None
    tipo_transcricao: Literal["json", "txt"] | None = None
    transcricao_texto: str = ""
    segmentos: list[SegmentoTranscricao] = Field(default_factory=list)
    frames_dir: str | None = None
    folhas_contato: list[str] = Field(default_factory=list)
    frames: list[QuadroAmostrado] = Field(default_factory=list)
    aviso_ambiguidade: str | None = None
    motivo: str | None = None


class FichaDramaticaView(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    referencia_id: int
    codigo_referencia: str
    titulo_ficha: str
    genero: str
    gancho_tempo: str
    gancho_desc: str
    gancho_base: str
    conflito_desc: str
    conflito_base: str
    escalada_tempo: str
    escalada_desc: str
    escalada_base: str
    virada_tempo: str
    virada_desc: str
    virada_base: str
    desfecho_tempo: str
    desfecho_desc: str
    desfecho_base: str
    desfecho_tipo: str
    papeis_json: list[dict[str, Any]] = Field(default_factory=list)
    mecanismos_json: list[dict[str, Any]] = Field(default_factory=list)
    cenas_json: list[dict[str, Any]] = Field(default_factory=list)
    observado_resumo: str = ""
    dito_resumo: str = ""
    inferido_resumo: str = ""
    lacunas: str = ""
    estado_revisao: str = "proposta"
    revisado_por: str = ""
    revisado_em: str = ""
    gancho_2s_detalhe: str = "pendente"
    tipo_gancho: str = "pendente"
    texto_na_tela: str = "pendente"
    origem_sessao: str = ""
    origem_arquivo: str = ""
    origem_hash: str = ""

class MecanismoView(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    nome: str
    categoria: str
    definicao: str
    como_reaproveitar: str
    origem_exemplo: str


class BatidaAutoral(BaseModel):
    model_config = ConfigDict(extra="ignore")

    numero: int = 1
    tempo_estimado_s: int = 15
    titulo: str = ""
    descricao: str = ""
    personagens: list[str] = Field(default_factory=list)


class ExercicioReutilizacaoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mecanismo_nome: str = Field(min_length=1, max_length=200)
    titulo_exercicio: str = Field(min_length=1, max_length=200)
    premissa_autoral: str = Field(min_length=1, max_length=4000)
    personagens_alocados: str = Field(min_length=1, max_length=1000)
    cenarios_previstos: str = Field(min_length=1, max_length=1000)
    grade_batidas: list[BatidaAutoral] = Field(default_factory=list)


class ExercicioReutilizacaoView(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    mecanismo_nome: str
    titulo_exercicio: str
    premissa_autoral: str
    personagens_alocados: str
    cenarios_previstos: str
    grade_batidas: list[BatidaAutoral] = Field(default_factory=list)
    criado_em: str


class ExportarIdeiaAutoralOut(BaseModel):
    """Payload estruturado correspondente ao contrato nativo do Roteiro Autoral (AuthoredScript)."""

    model_config = ConfigDict(extra="ignore")

    titulo: str
    logline: str
    sinopse: str
    mecanismo_origem: str
    personagens_provisorios: list[dict[str, str]]
    cenarios_provisorios: list[dict[str, str]]
    cenas_planejadas: list[dict[str, Any]]
    proposta_roteiro_nativo: AuthoredScriptPropose


class FichaPropostaIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    codigo_referencia: str
    titulo_ficha: str
    genero: str = "Geral"
    gancho_tempo: str = "0s"
    gancho_desc: str = ""
    gancho_base: str = ""
    gancho_2s_detalhe: str = "pendente"
    tipo_gancho: str = "pendente"
    texto_na_tela: str = "pendente"
    conflito_desc: str = ""
    conflito_base: str = ""
    escalada_tempo: str = ""
    escalada_desc: str = ""
    escalada_base: str = ""
    virada_tempo: str = ""
    virada_desc: str = ""
    virada_base: str = ""
    desfecho_tempo: str = ""
    desfecho_desc: str = ""
    desfecho_base: str = ""
    desfecho_tipo: Literal["aberto_cliffhanger", "fechado_moral", "outro"] = "outro"
    papeis_json: list[dict[str, Any]] = Field(default_factory=list)
    mecanismos_json: list[dict[str, Any]] = Field(default_factory=list)
    cenas_json: list[dict[str, Any]] = Field(default_factory=list)
    observado_resumo: str = ""
    dito_resumo: str = ""
    inferido_resumo: str = ""
    lacunas: str = ""
    origem_sessao: str = "agente"
    origem_arquivo: str = ""
    origem_hash: str = ""


class MaterialLeituraRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    video_path: str | None = None
    codigo_referencia: str | None = None
    url: str | None = None
    step_s: float = 0.5
    max_s: float | None = None


class MaterialLeituraResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sucesso: bool
    pendente_download: bool = False
    motivo: str = ""
    video_path: str = ""
    duracao_s: float = 0.0
    total_quadros: int = 0
    total_segmentos: int = 0
    caminho_material: str = ""
    quadros_primeiros_2s: list[str] = Field(default_factory=list)
    segmentos_primeiros_2s: list[dict[str, Any]] = Field(default_factory=list)
