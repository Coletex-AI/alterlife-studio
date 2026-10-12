# -*- coding: utf-8 -*-
"""Serviço do Laboratório Narrativo.

Camada de persistência SQLite, contenção de arquivos, localização de evidências
e conversão para o fluxo autoral nativo.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from ..domain.authored import (
    AuthoredScriptPropose,
    AuthoredStory,
    ItemRef,
    MAX_SCENE_US,
    MIN_SCENE_US,
    PlannedScene,
)

from .models import (
    BatidaAutoral,
    EstatisticasLaboratorio,
    EvidenciaDetalhe,
    ExercicioReutilizacaoIn,
    ExercicioReutilizacaoView,
    ExportarIdeiaAutoralOut,
    FichaDramaticaView,
    FichaPropostaIn,
    MecanismoView,
    OrigemFicha,
    QuadroAmostrado,
    ReferenciaDetalhe,
    ReferenciaResumo,
    SegmentoTranscricao,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS referencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT UNIQUE NOT NULL,
    titulo TEXT NOT NULL,
    origem_notion TEXT NOT NULL,
    url_publica TEXT DEFAULT '',
    estado TEXT NOT NULL CHECK(estado IN ('so_link', 'analise_disponivel', 'ficha_revisada')),
    metricas_publicas TEXT DEFAULT '',
    caminho_dados_analise TEXT DEFAULT '',
    dados_analise_json TEXT DEFAULT '{}',
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fichas_dramaticas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    referencia_id INTEGER NOT NULL REFERENCES referencias(id) ON DELETE CASCADE,
    codigo_referencia TEXT NOT NULL,
    titulo_ficha TEXT NOT NULL,
    genero TEXT NOT NULL,
    gancho_tempo TEXT NOT NULL,
    gancho_desc TEXT NOT NULL,
    gancho_base TEXT NOT NULL,
    conflito_desc TEXT NOT NULL,
    conflito_base TEXT NOT NULL,
    escalada_tempo TEXT NOT NULL,
    escalada_desc TEXT NOT NULL,
    escalada_base TEXT NOT NULL,
    virada_tempo TEXT NOT NULL,
    virada_desc TEXT NOT NULL,
    virada_base TEXT NOT NULL,
    desfecho_tempo TEXT NOT NULL,
    desfecho_desc TEXT NOT NULL,
    desfecho_base TEXT NOT NULL,
    desfecho_tipo TEXT NOT NULL CHECK(desfecho_tipo IN ('aberto_cliffhanger', 'fechado_moral', 'outro')),
    papeis_json TEXT NOT NULL DEFAULT '[]',
    mecanismos_json TEXT NOT NULL DEFAULT '[]',
    cenas_json TEXT NOT NULL DEFAULT '[]',
    observado_resumo TEXT NOT NULL DEFAULT '',
    dito_resumo TEXT NOT NULL DEFAULT '',
    inferido_resumo TEXT NOT NULL DEFAULT '',
    lacunas TEXT NOT NULL DEFAULT '',
    estado_revisao TEXT NOT NULL DEFAULT 'proposta',
    revisado_por TEXT DEFAULT '',
    revisado_em TEXT DEFAULT '',
    gancho_2s_detalhe TEXT NOT NULL DEFAULT 'pendente',
    tipo_gancho TEXT NOT NULL DEFAULT 'pendente',
    texto_na_tela TEXT NOT NULL DEFAULT 'pendente',
    origem_sessao TEXT NOT NULL DEFAULT '',
    origem_arquivo TEXT NOT NULL DEFAULT '',
    origem_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS mecanismos_repertorio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT UNIQUE NOT NULL,
    categoria TEXT NOT NULL,
    definicao TEXT NOT NULL,
    como_reaproveitar TEXT NOT NULL,
    origem_exemplo TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exercicios_reutilizacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mecanismo_nome TEXT NOT NULL,
    titulo_exercicio TEXT NOT NULL,
    premissa_autoral TEXT NOT NULL,
    personagens_alocados TEXT NOT NULL,
    cenarios_previstos TEXT NOT NULL,
    grade_batidas_json TEXT NOT NULL DEFAULT '[]',
    criado_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ref_estado ON referencias(estado);
CREATE INDEX IF NOT EXISTS idx_ref_origem ON referencias(origem_notion);
CREATE INDEX IF NOT EXISTS idx_ficha_ref ON fichas_dramaticas(referencia_id);
"""


def utc_iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def semear_dados_iniciais(conn: sqlite3.Connection) -> None:
    seed_file = Path(__file__).parent / "catalog_seed.json"
    if not seed_file.is_file():
        seed_file = Path(__file__).parent / "data" / "laboratorio_seed.json"
    if not seed_file.is_file():
        return
    try:
        data = json.loads(seed_file.read_text(encoding="utf-8"))
    except Exception:
        return

    # 1. Referências
    for r in data.get("referencias", []):
        conn.execute(
            """
            INSERT OR IGNORE INTO referencias (
                codigo, titulo, origem_notion, url_publica, estado,
                metricas_publicas, caminho_dados_analise, dados_analise_json,
                criado_em, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r.get("codigo"),
                r.get("titulo"),
                r.get("origem_notion", ""),
                r.get("url_publica", ""),
                r.get("estado", "so_link"),
                r.get("metricas_publicas", ""),
                r.get("caminho_dados_analise", ""),
                r.get("dados_analise_json", "{}") if isinstance(r.get("dados_analise_json"), str) else json.dumps(r.get("dados_analise_json", {})),
                r.get("criado_em", utc_iso_now()),
                r.get("atualizado_em", utc_iso_now()),
            ),
        )

    # 2. Fichas
    for f in data.get("fichas", []):
        ref_id = f.get("referencia_id")
        if ref_id is None:
            row = conn.execute("SELECT id FROM referencias WHERE codigo = ?", (f.get("codigo_referencia"),)).fetchone()
            ref_id = row[0] if row else 1
        conn.execute(
            """
            INSERT OR IGNORE INTO fichas_dramaticas (
                referencia_id, codigo_referencia, titulo_ficha, genero,
                gancho_tempo, gancho_desc, gancho_base,
                gancho_2s_detalhe, tipo_gancho, texto_na_tela,
                conflito_desc, conflito_base,
                escalada_tempo, escalada_desc, escalada_base,
                virada_tempo, virada_desc, virada_base,
                desfecho_tempo, desfecho_desc, desfecho_base, desfecho_tipo,
                papeis_json, mecanismos_json, cenas_json,
                observado_resumo, dito_resumo, inferido_resumo, lacunas,
                estado_revisao, revisado_por, revisado_em,
                origem_sessao, origem_arquivo, origem_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref_id,
                f.get("codigo_referencia"),
                f.get("titulo_ficha", ""),
                f.get("genero", ""),
                f.get("gancho_tempo", ""),
                f.get("gancho_desc", ""),
                f.get("gancho_base", ""),
                f.get("gancho_2s_detalhe", "pendente"),
                f.get("tipo_gancho", "pendente"),
                f.get("texto_na_tela", "pendente"),
                f.get("conflito_desc", ""),
                f.get("conflito_base", ""),
                f.get("escalada_tempo", ""),
                f.get("escalada_desc", ""),
                f.get("escalada_base", ""),
                f.get("virada_tempo", ""),
                f.get("virada_desc", ""),
                f.get("virada_base", ""),
                f.get("desfecho_tempo", ""),
                f.get("desfecho_desc", ""),
                f.get("desfecho_base", ""),
                f.get("desfecho_tipo", "outro"),
                f.get("papeis_json", "[]") if isinstance(f.get("papeis_json"), str) else json.dumps(f.get("papeis_json", [])),
                f.get("mecanismos_json", "[]") if isinstance(f.get("mecanismos_json"), str) else json.dumps(f.get("mecanismos_json", [])),
                f.get("cenas_json", "[]") if isinstance(f.get("cenas_json"), str) else json.dumps(f.get("cenas_json", [])),
                f.get("observado_resumo", ""),
                f.get("dito_resumo", ""),
                f.get("inferido_resumo", ""),
                f.get("lacunas", ""),
                f.get("estado_revisao", "proposta"),
                f.get("revisado_por", ""),
                f.get("revisado_em", ""),
                f.get("origem_sessao", ""),
                f.get("origem_arquivo", ""),
                f.get("origem_hash", ""),
            ),
        )

    # 3. Mecanismos
    for m in data.get("mecanismos", []):
        conn.execute(
            """
            INSERT OR IGNORE INTO mecanismos_repertorio (
                nome, categoria, definicao, como_reaproveitar, origem_exemplo
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                m.get("nome"),
                m.get("categoria", ""),
                m.get("definicao", ""),
                m.get("como_reaproveitar", ""),
                m.get("origem_exemplo", ""),
            ),
        )
    conn.commit()

def exportar_catalog_seed(conn: sqlite3.Connection, output_path: Path | None = None) -> dict[str, Any]:
    """Exporta o estado atual do catálogo de referências, fichas e mecanismos para catalog_seed.json."""
    if output_path is None:
        output_path = Path(__file__).parent / "catalog_seed.json"

    cursor_refs = conn.execute("SELECT * FROM referencias ORDER BY id ASC")
    refs = [dict(row) for row in cursor_refs.fetchall()]

    cursor_fichas = conn.execute("SELECT * FROM fichas_dramaticas ORDER BY id ASC")
    fichas = [dict(row) for row in cursor_fichas.fetchall()]

    cursor_mecs = conn.execute("SELECT * FROM mecanismos_repertorio ORDER BY id ASC")
    mecs = [dict(row) for row in cursor_mecs.fetchall()]

    data = {
        "exportado_em": utc_iso_now(),
        "total_referencias": len(refs),
        "total_fichas": len(fichas),
        "total_mecanismos": len(mecs),
        "referencias": refs,
        "fichas": fichas,
        "mecanismos": mecs,
    }

    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data



def aplicar_migracoes(conn: sqlite3.Connection) -> None:
    """Garante a existência das novas colunas de metadados em bancos já existentes."""
    cursor = conn.execute("PRAGMA table_info(fichas_dramaticas)")
    cols = {row["name"] for row in cursor.fetchall()}
    if cols:
        novas = [
            ("gancho_2s_detalhe", "TEXT DEFAULT 'pendente'"),
            ("tipo_gancho", "TEXT DEFAULT 'pendente'"),
            ("texto_na_tela", "TEXT DEFAULT 'pendente'"),
            ("origem_sessao", "TEXT DEFAULT ''"),
            ("origem_arquivo", "TEXT DEFAULT ''"),
            ("origem_hash", "TEXT DEFAULT ''"),
        ]
        for col_nome, col_tipo in novas:
            if col_nome not in cols:
                conn.execute(f"ALTER TABLE fichas_dramaticas ADD COLUMN {col_nome} {col_tipo}")
        conn.commit()

def init_laboratory_db(db_path: Path, seed: bool = True) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA)
        aplicar_migracoes(conn)
        if seed:
            count = conn.execute("SELECT COUNT(*) FROM referencias").fetchone()[0]
            if count == 0:
                semear_dados_iniciais(conn)

def get_allowed_evidence_areas(workspace_root: Path, extra_dirs: list[Path] | None = None) -> list[Path]:
    areas = [
        (workspace_root / "pesquisa").resolve(),
        (workspace_root / "entrega-claude").resolve(),
    ]
    if extra_dirs:
        for ed in extra_dirs:
            if ed.is_dir():
                areas.append(ed.resolve())
    return areas


def is_path_contained(target_path: Path, allowed_areas: list[Path]) -> bool:
    try:
        resolved = target_path.resolve()
        return any(resolved.is_relative_to(area) for area in allowed_areas)
    except Exception:
        return False


# ------------------------------------------------------------------ EVIDÊNCIAS


def localizar_evidencias_referencia(
    caminho_str: str,
    codigo_ref: str,
    titulo_ref: str,
    workspace_root: Path,
    extra_dirs: list[Path] | None = None,
) -> EvidenciaDetalhe:
    allowed_areas = get_allowed_evidence_areas(workspace_root, extra_dirs)

    if not caminho_str:
        return EvidenciaDetalhe(
            valido=False,
            codigo=codigo_ref,
            titulo=titulo_ref,
            motivo="Caminho de análise não configurado para esta referência.",
        )

    p = Path(caminho_str)
    if not p.is_absolute():
        p = workspace_root / caminho_str
    else:
        # Se for caminho absoluto mas contiver pasta de evidências autorizada, relativiza contra workspace_root
        parts = p.parts
        for trigger in ("pesquisa", "entrega-claude"):
            if trigger in parts:
                idx = parts.index(trigger)
                cand = workspace_root / Path(*parts[idx:])
                if cand.exists() or not p.exists():
                    p = cand
                    break
    try:
        p_resolved = p.resolve()
    except Exception as e:
        return EvidenciaDetalhe(
            valido=False,
            codigo=codigo_ref,
            titulo=titulo_ref,
            motivo=f"Caminho inválido: {e}",
        )

    if not is_path_contained(p_resolved, allowed_areas):
        return EvidenciaDetalhe(
            valido=False,
            codigo=codigo_ref,
            titulo=titulo_ref,
            motivo="Caminho fora das áreas de evidência autorizadas (pesquisa/ e entrega-claude/).",
        )

    if not p_resolved.exists() or not p_resolved.is_dir():
        return EvidenciaDetalhe(
            valido=False,
            codigo=codigo_ref,
            titulo=titulo_ref,
            motivo=f"Diretório não existe no disco: {caminho_str}",
        )

    slug_base = codigo_ref.replace("ref_", "").lower()
    slug_hifen = slug_base.replace("_", "-")
    slug_underline = slug_base.replace("-", "_")
    candidatos_slug = {slug_base, slug_hifen, slug_underline}
    if "drika" in slug_base:
        candidatos_slug.update({"drika", "drika7020", "l-5eade3"})

    # Transcrição ASR
    arquivo_transcricao: Path | None = None
    aviso_ambiguidade: str | None = None

    if (p_resolved / "transcricao.json").exists():
        arquivo_transcricao = p_resolved / "transcricao.json"
    elif (p_resolved / "transcricao.txt").exists():
        arquivo_transcricao = p_resolved / "transcricao.txt"
    else:
        todos_asr = list(p_resolved.glob("*transcricao*.json")) + list(p_resolved.glob("*transcricao*.txt"))
        matches_slug: list[Path] = []
        for cand in todos_asr:
            cand_nome_lower = cand.name.lower()
            if any(s in cand_nome_lower for s in candidatos_slug):
                matches_slug.append(cand)

        if len(matches_slug) == 1:
            arquivo_transcricao = matches_slug[0]
        elif len(matches_slug) > 1:
            matches_slug.sort(key=lambda x: len(x.name), reverse=True)
            arquivo_transcricao = matches_slug[0]
        elif len(todos_asr) == 1:
            # Aceita apenas se corresponder explicitamente ao slug ou pacote dedicado da referência
            if any(s in todos_asr[0].name.lower() for s in candidatos_slug) or any(s in p_resolved.name.lower() for s in candidatos_slug):
                arquivo_transcricao = todos_asr[0]
            else:
                aviso_ambiguidade = f"Arquivo ASR '{todos_asr[0].name}' não corresponde especificamente a '{codigo_ref}'."
        elif len(todos_asr) > 1:
            aviso_ambiguidade = (
                f"Pasta compartilhada contém {len(todos_asr)} arquivos de ASR distintos e "
                f"nenhum corresponde especificamente a '{codigo_ref}'. Seleção explícita necessária."
            )

    if not arquivo_transcricao:
        sub_trans = p_resolved / "transcricoes"
        if sub_trans.exists() and sub_trans.is_dir():
            for slug in candidatos_slug:
                cand_st = sub_trans / f"{slug}.json"
                if cand_st.exists():
                    arquivo_transcricao = cand_st
                    break
    tipo_transcricao: Any = None
    texto_transcricao = ""
    segmentos: list[SegmentoTranscricao] = []

    if arquivo_transcricao and arquivo_transcricao.exists():
        ext = arquivo_transcricao.suffix.lower()
        if ext == ".json":
            tipo_transcricao = "json"
            try:
                raw_json = json.loads(arquivo_transcricao.read_text(encoding="utf-8", errors="replace"))
                if isinstance(raw_json, list):
                    for item in raw_json:
                        if isinstance(item, dict):
                            segmentos.append(
                                SegmentoTranscricao(
                                    inicio_s=float(item.get("start") or item.get("inicio") or 0.0),
                                    fim_s=float(item.get("end") or item.get("fim") or 0.0),
                                    texto=str(item.get("text") or item.get("texto") or "").strip(),
                                    locutor=item.get("speaker") or item.get("locutor"),
                                )
                            )
                elif isinstance(raw_json, dict):
                    segs = raw_json.get("segments") or raw_json.get("segmentos") or []
                    for item in segs:
                        if isinstance(item, dict):
                            segmentos.append(
                                SegmentoTranscricao(
                                    inicio_s=float(item.get("start") or item.get("inicio") or 0.0),
                                    fim_s=float(item.get("end") or item.get("fim") or 0.0),
                                    texto=str(item.get("text") or item.get("texto") or "").strip(),
                                    locutor=item.get("speaker") or item.get("locutor"),
                                )
                            )
                    texto_transcricao = str(raw_json.get("text") or raw_json.get("texto") or "")
                if not texto_transcricao and segmentos:
                    texto_transcricao = "\n".join(s.texto for s in segmentos)
            except Exception as e:
                texto_transcricao = f"[Erro ao ler JSON da transcrição: {e}]"
        else:
            tipo_transcricao = "txt"
            texto_transcricao = arquivo_transcricao.read_text(encoding="utf-8", errors="replace")
            linhas = [line.strip() for line in texto_transcricao.splitlines() if line.strip()]
            for l in linhas:
                segmentos.append(SegmentoTranscricao(texto=l))

    # Frames / Quadros
    frames_dir: Path | None = None
    folhas_especificas: list[str] = []
    frames_amostrados: list[QuadroAmostrado] = []

    if (p_resolved / "frames").exists() and (p_resolved / "frames").is_dir():
        frames_dir = p_resolved / "frames"
    else:
        for slug in candidatos_slug:
            cand_dir = p_resolved / f"{slug}-quadros"
            if cand_dir.exists() and cand_dir.is_dir():
                frames_dir = cand_dir
                break
            cand_dir_u = p_resolved / f"{slug}_quadros"
            if cand_dir_u.exists() and cand_dir_u.is_dir():
                frames_dir = cand_dir_u
                break

    # Folhas de contato específicas
    todas_folhas = list(p_resolved.glob("*.jpg")) + list(p_resolved.glob("*.png"))
    for f in todas_folhas:
        f_nome_lower = f.name.lower()
        if "folha" in f_nome_lower or "contact" in f_nome_lower or "sheet" in f_nome_lower:
            if any(s in f_nome_lower for s in candidatos_slug) or any(s in p_resolved.name.lower() for s in candidatos_slug):
                folhas_especificas.append(str(f.resolve()))
    # SEM fallback cego: se nenhuma folha pertencer a esta referência, folhas_especificas permanece vazia

    sub_quadros = p_resolved / "quadros"
    if sub_quadros.exists() and sub_quadros.is_dir():
        for slug in candidatos_slug:
            cand_q = sub_quadros / f"{slug}.jpg"
            if cand_q.exists():
                folhas_especificas.append(str(cand_q.resolve()))
        if not frames_dir and list(sub_quadros.glob("q*.jpg")):
            frames_dir = sub_quadros

    sub_folhas = p_resolved / "folhas"
    if sub_folhas.exists() and sub_folhas.is_dir():
        for f in sorted(sub_folhas.glob("*.jpg")):
            folhas_especificas.append(str(f.resolve()))
    if frames_dir and frames_dir.exists() and frames_dir.is_dir():
        todos_quadros = sorted(
            list(frames_dir.glob("*.jpg")) + list(frames_dir.glob("*.png")),
            key=lambda x: x.name,
        )
        # Amostra até 24 quadros
        step = max(1, len(todos_quadros) // 24) if len(todos_quadros) > 24 else 1
        amostra = todos_quadros[::step][:24]
        for f in amostra:
            # Extrai tempo apenas se houver formato explícito comprovado (ex.: C01_5,87s ou _12.5s)
            # NÃO interpreta prefixos como 'C01' ou índices 'q001' como segundos!
            m_tempo = re.search(r"[_\-](?:t)?(\d+(?:[.,]\d+)?)\s*s(?:\b|_|\.)", f.name, re.IGNORECASE)
            t = float(m_tempo.group(1).replace(",", ".")) if m_tempo else None

            # Detecta índice numérico do quadro para rotular honestamente sem inventar segundos
            m_idx = re.search(r"(?:q|frame|quadro)[_\-]?(\d+)", f.stem, re.IGNORECASE)
            idx_num = int(m_idx.group(1)) if m_idx else None

            if t is not None:
                rotulo = f"{t:.2f}s"
            elif idx_num is not None:
                rotulo = f"Quadro #{idx_num}"
            else:
                rotulo = f"{f.name} (tempo n/d)"

            frames_amostrados.append(
                QuadroAmostrado(
                    nome=f.name,
                    caminho_relativo=str(f.resolve()),
                    tempo_s=t,
                    rotulo_tempo=rotulo,
                )
            )
    tem_evidencias = bool(arquivo_transcricao or frames_dir or folhas_especificas)

    return EvidenciaDetalhe(
        valido=tem_evidencias,
        codigo=codigo_ref,
        titulo=titulo_ref,
        caminho=str(p_resolved),
        arquivo_transcricao=str(arquivo_transcricao.resolve()) if arquivo_transcricao else None,
        tipo_transcricao=tipo_transcricao,
        transcricao_texto=texto_transcricao,
        segmentos=segmentos,
        frames_dir=str(frames_dir.resolve()) if frames_dir else None,
        folhas_contato=folhas_especificas,
        frames=frames_amostrados,
        aviso_ambiguidade=aviso_ambiguidade,
        motivo=None if tem_evidencias else "Nenhuma transcrição ou diretório de quadros encontrado no caminho.",
    )


# ------------------------------------------------------------------ CONSULTAS


def obter_estatisticas(conn: sqlite3.Connection) -> EstatisticasLaboratorio:
    totais_estado = dict(conn.execute("SELECT estado, COUNT(*) FROM referencias GROUP BY estado").fetchall())
    fichas_estado = dict(
        conn.execute("SELECT estado_revisao, COUNT(*) FROM fichas_dramaticas GROUP BY estado_revisao").fetchall()
    )
    total_mecanismos = conn.execute("SELECT COUNT(*) FROM mecanismos_repertorio").fetchone()[0]
    total_exercicios = conn.execute("SELECT COUNT(*) FROM exercicios_reutilizacao").fetchone()[0]
    total_refs = conn.execute("SELECT COUNT(*) FROM referencias").fetchone()[0]
    analise_disp = totais_estado.get("analise_disponivel", 0)

    ficha_proposta = sum(count for estado, count in fichas_estado.items() if estado != "revisada")
    ficha_revisada = fichas_estado.get("revisada", 0)

    mensagem = (
        f"{total_refs} referências catalogadas: {analise_disp} com material de análise, "
        f"{ficha_proposta} com fichas propostas (não revisadas por humano). "
        "Análise automática de novos links pendente neste recorte."
    )

    return EstatisticasLaboratorio(
        total_referencias=total_refs,
        so_link=totais_estado.get("so_link", 0),
        analise_disponivel=analise_disp,
        ficha_proposta=ficha_proposta,
        ficha_revisada=ficha_revisada,
        total_mecanismos=total_mecanismos,
        total_exercicios=total_exercicios,
        importacao_automatica_pendente=True,
        mensagem_status=mensagem,
    )

def listar_referencias(
    conn: sqlite3.Connection,
    estado: str | None = None,
    com_ficha: bool | None = None,
    origem_ficha: str | None = None,
    tipo_gancho: str | None = None,
    busca: str | None = None,
    limite: int = 400,
    offset: int = 0,
) -> list[ReferenciaResumo]:
    query = """
        SELECT r.id, r.codigo, r.titulo, r.origem_notion, r.url_publica, r.estado,
               r.metricas_publicas, r.criado_em,
               (f.id IS NOT NULL) AS tem_ficha,
               f.estado_revisao AS estado_ficha,
               f.origem_sessao AS origem_ficha,
               f.tipo_gancho AS tipo_gancho
        FROM referencias r
        LEFT JOIN fichas_dramaticas f ON f.referencia_id = r.id
        WHERE 1=1
    """
    params: list[Any] = []

    if estado:
        query += " AND r.estado = ?"
        params.append(estado)

    if com_ficha is True:
        query += " AND f.id IS NOT NULL"
    elif com_ficha is False:
        query += " AND f.id IS NULL"

    # Texto exato de `origem_sessao` gravado com a ficha; "" seleciona as fichas sem origem registrada.
    if origem_ficha is not None:
        query += " AND f.id IS NOT NULL AND COALESCE(f.origem_sessao, '') = ?"
        params.append(origem_ficha)

    if tipo_gancho and tipo_gancho.strip() and tipo_gancho.strip().lower() != "todos":
        query += " AND LOWER(f.tipo_gancho) = LOWER(?)"
        params.append(tipo_gancho.strip())

    if busca and busca.strip():
        termo = f"%{busca.strip()}%"
        query += " AND (r.titulo LIKE ? OR r.codigo LIKE ? OR r.origem_notion LIKE ?)"
        params.extend([termo, termo, termo])

    query += " ORDER BY (r.estado = 'analise_disponivel') DESC, (f.id IS NOT NULL) DESC, r.id ASC LIMIT ? OFFSET ?"
    params.extend([limite, offset])

    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()

    out: list[ReferenciaResumo] = []
    for r in rows:
        out.append(
            ReferenciaResumo(
                id=r["id"],
                codigo=r["codigo"],
                titulo=r["titulo"],
                origem_notion=r["origem_notion"],
                url_publica=r["url_publica"] or "",
                estado=r["estado"],
                metricas_publicas=r["metricas_publicas"] or "",
                tem_analise=(r["estado"] == "analise_disponivel"),
                tem_ficha=bool(r["tem_ficha"]),
                estado_ficha=r["estado_ficha"],
                origem_ficha=r["origem_ficha"] if r["tem_ficha"] else None,
                tipo_gancho=r["tipo_gancho"] if "tipo_gancho" in r.keys() else None,
                criado_em=r["criado_em"],
            )
        )
    return out


def listar_origens_ficha(conn: sqlite3.Connection) -> list[OrigemFicha]:
    rows = conn.execute(
        "SELECT COALESCE(origem_sessao, '') AS origem, COUNT(*) AS total FROM fichas_dramaticas GROUP BY 1 ORDER BY 1"
    ).fetchall()
    return [OrigemFicha(origem=r["origem"], total=r["total"]) for r in rows]


def obter_referencia(conn: sqlite3.Connection, id_ou_codigo: int | str) -> ReferenciaDetalhe | None:
    query = """
        SELECT r.*, (f.id IS NOT NULL) AS tem_ficha, f.estado_revisao AS estado_ficha, f.tipo_gancho AS tipo_gancho
        FROM referencias r
        LEFT JOIN fichas_dramaticas f ON f.referencia_id = r.id
        WHERE r.id = ? OR r.codigo = ?
    """
    row = conn.execute(query, (id_ou_codigo, str(id_ou_codigo))).fetchone()
    if not row:
        return None

    try:
        dados_json = json.loads(row["dados_analise_json"]) if row["dados_analise_json"] else {}
    except Exception:
        dados_json = {}

    return ReferenciaDetalhe(
        id=row["id"],
        codigo=row["codigo"],
        titulo=row["titulo"],
        origem_notion=row["origem_notion"],
        url_publica=row["url_publica"] or "",
        estado=row["estado"],
        metricas_publicas=row["metricas_publicas"] or "",
        caminho_dados_analise=row["caminho_dados_analise"] or "",
        dados_analise_json=dados_json,
        tem_analise=(row["estado"] == "analise_disponivel"),
        tem_ficha=bool(row["tem_ficha"]),
        estado_ficha=row["estado_ficha"],
        tipo_gancho=row["tipo_gancho"] if "tipo_gancho" in row.keys() else None,
        criado_em=row["criado_em"],
        atualizado_em=row["atualizado_em"],
    )

def obter_ficha_referencia(conn: sqlite3.Connection, id_ou_codigo: int | str) -> FichaDramaticaView | None:
    # A rota recebe strings: números identificam referências, nunca fichas ou códigos numéricos.
    numeric = isinstance(id_ou_codigo, int) or str(id_ou_codigo).isdecimal()
    column = "r.id" if numeric else "r.codigo"
    value = int(id_ou_codigo) if numeric else str(id_ou_codigo)
    query = f"""
        SELECT f.* FROM fichas_dramaticas f
        JOIN referencias r ON r.id = f.referencia_id
        WHERE {column} = ?
    """
    row = conn.execute(query, (value,)).fetchone()
    if not row:
        return None

    def _loads(val: Any) -> list:
        if not val:
            return []
        try:
            return json.loads(val)
        except Exception:
            return []

    return FichaDramaticaView(
        id=row["id"],
        referencia_id=row["referencia_id"],
        codigo_referencia=row["codigo_referencia"],
        titulo_ficha=row["titulo_ficha"],
        genero=row["genero"],
        gancho_tempo=row["gancho_tempo"],
        gancho_desc=row["gancho_desc"],
        gancho_base=row["gancho_base"],
        conflito_desc=row["conflito_desc"],
        conflito_base=row["conflito_base"],
        escalada_tempo=row["escalada_tempo"],
        escalada_desc=row["escalada_desc"],
        escalada_base=row["escalada_base"],
        virada_tempo=row["virada_tempo"],
        virada_desc=row["virada_desc"],
        virada_base=row["virada_base"],
        desfecho_tempo=row["desfecho_tempo"],
        desfecho_desc=row["desfecho_desc"],
        desfecho_base=row["desfecho_base"],
        desfecho_tipo=row["desfecho_tipo"],
        papeis_json=_loads(row["papeis_json"]),
        mecanismos_json=_loads(row["mecanismos_json"]),
        cenas_json=_loads(row["cenas_json"]),
        observado_resumo=row["observado_resumo"] or "",
        dito_resumo=row["dito_resumo"] or "",
        inferido_resumo=row["inferido_resumo"] or "",
        lacunas=row["lacunas"] or "",
        estado_revisao=row["estado_revisao"] or "proposta",
        revisado_por=row["revisado_por"] or "",
        revisado_em=row["revisado_em"] or "",
        gancho_2s_detalhe=row["gancho_2s_detalhe"] if "gancho_2s_detalhe" in row.keys() and row["gancho_2s_detalhe"] else "pendente",
        tipo_gancho=row["tipo_gancho"] if "tipo_gancho" in row.keys() and row["tipo_gancho"] else "pendente",
        texto_na_tela=row["texto_na_tela"] if "texto_na_tela" in row.keys() and row["texto_na_tela"] else "pendente",
        origem_sessao=row["origem_sessao"] if "origem_sessao" in row.keys() and row["origem_sessao"] else "",
        origem_arquivo=row["origem_arquivo"] if "origem_arquivo" in row.keys() and row["origem_arquivo"] else "",
        origem_hash=row["origem_hash"] if "origem_hash" in row.keys() and row["origem_hash"] else "",
    )


def salvar_ficha_proposta(conn: sqlite3.Connection, proposta: FichaPropostaIn) -> FichaDramaticaView:
    """Insere ou atualiza uma proposta de ficha dramática submetida por um agente ou estudo.

    A ficha é SEMPRE gravada no estado 'ficha proposta (estudo Gemini)' e NUNCA como revisada.
    """
    row_ref = conn.execute(
        "SELECT id, codigo, caminho_dados_analise FROM referencias WHERE codigo = ? OR id = ?",
        (proposta.codigo_referencia, proposta.codigo_referencia),
    ).fetchone()

    if not row_ref:
        raise ValueError(f"Referência '{proposta.codigo_referencia}' não encontrada.")

    ref_id = row_ref["id"]
    cod_ref = row_ref["codigo"]

    estado_rev = "ficha proposta (estudo Gemini)"

    papeis_str = json.dumps(proposta.papeis_json, ensure_ascii=False)
    mecanismos_str = json.dumps(proposta.mecanismos_json, ensure_ascii=False)
    cenas_str = json.dumps(proposta.cenas_json, ensure_ascii=False)

    existente = conn.execute("SELECT id FROM fichas_dramaticas WHERE referencia_id = ?", (ref_id,)).fetchone()

    if existente:
        ficha_id = existente["id"]
        conn.execute(
            """
            UPDATE fichas_dramaticas SET
                titulo_ficha = ?,
                genero = ?,
                gancho_tempo = ?,
                gancho_desc = ?,
                gancho_base = ?,
                gancho_2s_detalhe = ?,
                tipo_gancho = ?,
                texto_na_tela = ?,
                conflito_desc = ?,
                conflito_base = ?,
                escalada_tempo = ?,
                escalada_desc = ?,
                escalada_base = ?,
                virada_tempo = ?,
                virada_desc = ?,
                virada_base = ?,
                desfecho_tempo = ?,
                desfecho_desc = ?,
                desfecho_base = ?,
                desfecho_tipo = ?,
                papeis_json = ?,
                mecanismos_json = ?,
                cenas_json = ?,
                observado_resumo = ?,
                dito_resumo = ?,
                inferido_resumo = ?,
                lacunas = ?,
                estado_revisao = ?,
                origem_sessao = ?,
                origem_arquivo = ?,
                origem_hash = ?
            WHERE id = ?
            """,
            (
                proposta.titulo_ficha,
                proposta.genero,
                proposta.gancho_tempo,
                proposta.gancho_desc,
                proposta.gancho_base,
                proposta.gancho_2s_detalhe,
                proposta.tipo_gancho,
                proposta.texto_na_tela,
                proposta.conflito_desc,
                proposta.conflito_base,
                proposta.escalada_tempo,
                proposta.escalada_desc,
                proposta.escalada_base,
                proposta.virada_tempo,
                proposta.virada_desc,
                proposta.virada_base,
                proposta.desfecho_tempo,
                proposta.desfecho_desc,
                proposta.desfecho_base,
                proposta.desfecho_tipo,
                papeis_str,
                mecanismos_str,
                cenas_str,
                proposta.observado_resumo,
                proposta.dito_resumo,
                proposta.inferido_resumo,
                proposta.lacunas,
                estado_rev,
                proposta.origem_sessao,
                proposta.origem_arquivo,
                proposta.origem_hash,
                ficha_id,
            ),
        )
    else:
        conn.execute(
            """
            INSERT INTO fichas_dramaticas (
                referencia_id, codigo_referencia, titulo_ficha, genero,
                gancho_tempo, gancho_desc, gancho_base,
                gancho_2s_detalhe, tipo_gancho, texto_na_tela,
                conflito_desc, conflito_base,
                escalada_tempo, escalada_desc, escalada_base,
                virada_tempo, virada_desc, virada_base,
                desfecho_tempo, desfecho_desc, desfecho_base, desfecho_tipo,
                papeis_json, mecanismos_json, cenas_json,
                observado_resumo, dito_resumo, inferido_resumo, lacunas,
                estado_revisao, revisado_por, revisado_em,
                origem_sessao, origem_arquivo, origem_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref_id,
                cod_ref,
                proposta.titulo_ficha,
                proposta.genero,
                proposta.gancho_tempo,
                proposta.gancho_desc,
                proposta.gancho_base,
                proposta.gancho_2s_detalhe,
                proposta.tipo_gancho,
                proposta.texto_na_tela,
                proposta.conflito_desc,
                proposta.conflito_base,
                proposta.escalada_tempo,
                proposta.escalada_desc,
                proposta.escalada_base,
                proposta.virada_tempo,
                proposta.virada_desc,
                proposta.virada_base,
                proposta.desfecho_tempo,
                proposta.desfecho_desc,
                proposta.desfecho_base,
                proposta.desfecho_tipo,
                papeis_str,
                mecanismos_str,
                cenas_str,
                proposta.observado_resumo,
                proposta.dito_resumo,
                proposta.inferido_resumo,
                proposta.lacunas,
                estado_rev,
                "",
                "",
                proposta.origem_sessao,
                proposta.origem_arquivo,
                proposta.origem_hash,
            ),
        )

    conn.execute(
        "UPDATE referencias SET atualizado_em = ? WHERE id = ?",
        (utc_iso_now(), ref_id),
    )
    conn.commit()

    ficha_gravada = obter_ficha_referencia(conn, ref_id)
    if not ficha_gravada:
        raise RuntimeError("Falha ao recuperar ficha gravada.")
    return ficha_gravada


def listar_mecanismos(conn: sqlite3.Connection) -> list[MecanismoView]:
    rows = conn.execute("SELECT * FROM mecanismos_repertorio ORDER BY id ASC").fetchall()
    return [
        MecanismoView(
            id=r["id"],
            nome=r["nome"],
            categoria=r["categoria"],
            definicao=r["definicao"],
            como_reaproveitar=r["como_reaproveitar"],
            origem_exemplo=r["origem_exemplo"],
        )
        for r in rows
    ]


def obter_mecanismo(conn: sqlite3.Connection, id_ou_nome: int | str) -> MecanismoView | None:
    row = conn.execute(
        "SELECT * FROM mecanismos_repertorio WHERE id = ? OR nome = ?",
        (id_ou_nome, str(id_ou_nome)),
    ).fetchone()
    if not row:
        return None
    return MecanismoView(
        id=row["id"],
        nome=row["nome"],
        categoria=row["categoria"],
        definicao=row["definicao"],
        como_reaproveitar=row["como_reaproveitar"],
        origem_exemplo=row["origem_exemplo"],
    )


# ------------------------------------------------------------------ EXERCÍCIOS / AUTORIA


def listar_exercicios(conn: sqlite3.Connection) -> list[ExercicioReutilizacaoView]:
    rows = conn.execute("SELECT * FROM exercicios_reutilizacao ORDER BY id DESC").fetchall()
    out: list[ExercicioReutilizacaoView] = []
    for r in rows:
        batidas = []
        try:
            raw = json.loads(r["grade_batidas_json"]) if r["grade_batidas_json"] else []
            if isinstance(raw, list):
                for b in raw:
                    batidas.append(BatidaAutoral.model_validate(b))
        except Exception:
            pass
        out.append(
            ExercicioReutilizacaoView(
                id=r["id"],
                mecanismo_nome=r["mecanismo_nome"],
                titulo_exercicio=r["titulo_exercicio"],
                premissa_autoral=r["premissa_autoral"],
                personagens_alocados=r["personagens_alocados"],
                cenarios_previstos=r["cenarios_previstos"],
                grade_batidas=batidas,
                criado_em=r["criado_em"],
            )
        )
    return out


def obter_exercicio(conn: sqlite3.Connection, exercicio_id: int) -> ExercicioReutilizacaoView | None:
    row = conn.execute("SELECT * FROM exercicios_reutilizacao WHERE id = ?", (exercicio_id,)).fetchone()
    if not row:
        return None
    batidas = []
    try:
        raw = json.loads(row["grade_batidas_json"]) if row["grade_batidas_json"] else []
        if isinstance(raw, list):
            for b in raw:
                batidas.append(BatidaAutoral.model_validate(b))
    except Exception:
        pass
    return ExercicioReutilizacaoView(
        id=row["id"],
        mecanismo_nome=row["mecanismo_nome"],
        titulo_exercicio=row["titulo_exercicio"],
        premissa_autoral=row["premissa_autoral"],
        personagens_alocados=row["personagens_alocados"],
        cenarios_previstos=row["cenarios_previstos"],
        grade_batidas=batidas,
        criado_em=row["criado_em"],
    )


def criar_exercicio(conn: sqlite3.Connection, dados: ExercicioReutilizacaoIn) -> ExercicioReutilizacaoView:
    now = utc_iso_now()
    batidas_json = json.dumps([b.model_dump() for b in dados.grade_batidas], ensure_ascii=False)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO exercicios_reutilizacao (
            mecanismo_nome, titulo_exercicio, premissa_autoral,
            personagens_alocados, cenarios_previstos, grade_batidas_json, criado_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            dados.mecanismo_nome,
            dados.titulo_exercicio,
            dados.premissa_autoral,
            dados.personagens_alocados,
            dados.cenarios_previstos,
            batidas_json,
            now,
        ),
    )
    conn.commit()
    new_id = cur.lastrowid
    return obter_exercicio(conn, new_id)  # type: ignore[return-value]


def atualizar_exercicio(
    conn: sqlite3.Connection, exercicio_id: int, dados: ExercicioReutilizacaoIn
) -> ExercicioReutilizacaoView | None:
    row = conn.execute("SELECT id FROM exercicios_reutilizacao WHERE id = ?", (exercicio_id,)).fetchone()
    if not row:
        return None
    batidas_json = json.dumps([b.model_dump() for b in dados.grade_batidas], ensure_ascii=False)
    conn.execute(
        """
        UPDATE exercicios_reutilizacao
        SET mecanismo_nome = ?, titulo_exercicio = ?, premissa_autoral = ?,
            personagens_alocados = ?, cenarios_previstos = ?, grade_batidas_json = ?
        WHERE id = ?
        """,
        (
            dados.mecanismo_nome,
            dados.titulo_exercicio,
            dados.premissa_autoral,
            dados.personagens_alocados,
            dados.cenarios_previstos,
            batidas_json,
            exercicio_id,
        ),
    )
    conn.commit()
    return obter_exercicio(conn, exercicio_id)


def excluir_exercicio(conn: sqlite3.Connection, exercicio_id: int) -> bool:
    cur = conn.cursor()
    cur.execute("DELETE FROM exercicios_reutilizacao WHERE id = ?", (exercicio_id,))
    conn.commit()
    return cur.rowcount > 0


# ------------------------------------------------------------------ CONEXÃO COM FLUXO AUTORAL NATIVO


def exportar_exercicio_como_roteiro(
    conn: sqlite3.Connection, exercicio_id: int
) -> ExportarIdeiaAutoralOut | None:
    exercicio = obter_exercicio(conn, exercicio_id)
    if not exercicio:
        return None

    # Extrai 2 a 3 personagens provisórios a partir do texto de personagens alocados
    # Exemplo: "Mentora, aprendiz e cliente" -> divide por vírgula, 'e', ';'
    raw_chars = re.split(r"[,;]|\be\b", exercicio.personagens_alocados)
    personagens = []
    for idx, c in enumerate(raw_chars):
        c_clean = c.strip(" .—-")
        if c_clean:
            personagens.append(
                {
                    "nome": c_clean,
                    "papel_provisorio": f"Papel autoral {idx + 1}",
                    "nota": f"Derivado da oficina de reutilização: {exercicio.mecanismo_nome}",
                }
            )
    if not personagens:
        personagens = [{"nome": "Protagonista", "papel_provisorio": "Papel autoral principal", "nota": ""}]

    # Cenários provisórios
    raw_locs = re.split(r"[,;]|\be\b", exercicio.cenarios_previstos)
    cenarios = []
    for idx, loc in enumerate(raw_locs):
        loc_clean = loc.strip(" .—-")
        if loc_clean:
            cenarios.append({"nome": loc_clean, "tipo": "cenário planejado"})
    if not cenarios:
        cenarios = [{"nome": "Ambiente principal", "tipo": "cenário planejado"}]

    # Cenas planejadas a partir da grade de batidas (validando limite nativo de max 20s por cena)
    planned_scenes: list[PlannedScene] = []
    if exercicio.grade_batidas:
        for idx, b in enumerate(exercicio.grade_batidas):
            dur_s = b.tempo_estimado_s
            where_text = cenarios[0]["nome"] if cenarios else "Locação principal"
            what_text = b.descricao or exercicio.premissa_autoral

            # Valida estritamente a duração máxima nativa de 20s (MAX_SCENE_US = 20_000_000).
            # Não inventa ou clona cenas silenciosamente: recusa com instrução explícita para o autor decompor.
            if dur_s > 20:
                raise ValueError(
                    f"A batida #{b.numero} ('{b.titulo or 'Sem título'}') tem {dur_s}s, "
                    f"excedendo o limite nativo de 20s por cena. Decomponha explicitamente a batida em cenas menores."
                )
            if dur_s < 1:
                raise ValueError(
                    f"A batida #{b.numero} ('{b.titulo or 'Sem título'}') tem duração inválida ({dur_s}s). "
                    f"A duração mínima por cena é de 1s."
                )

            planned_scenes.append(
                PlannedScene(
                    title=b.titulo or f"Cena {idx + 1}: {exercicio.titulo_exercicio}",
                    planned_duration_us=dur_s * 1_000_000,
                    where=where_text,
                    what=what_text,
                    starts=f"Início da batida {idx + 1}",
                    ends=f"Transição da batida {idx + 1}",
                )
            )
    else:
        # Padrão: 3 batidas básicas (situação, virada do mecanismo, desfecho), cada uma <= 20s
        planned_scenes = [
            PlannedScene(
                title=f"Cena 1: Estabelecimento — {exercicio.titulo_exercicio}",
                planned_duration_us=8_000_000,
                where=cenarios[0]["nome"] if cenarios else "Locação principal",
                what=f"Apresentação da situação dramática inicial: {exercicio.premissa_autoral[:200]}",
                starts="Início da situação",
                ends="Ponto de tensão",
            ),
            PlannedScene(
                title=f"Cena 2: Aplicação do Mecanismo ({exercicio.mecanismo_nome})",
                planned_duration_us=12_000_000,
                where=cenarios[0]["nome"] if cenarios else "Locação principal",
                what="O mecanismo dramático entra em ação e altera o equilíbrio das personagens.",
                starts="Entrada do mecanismo",
                ends="Virada de expectativa",
            ),
            PlannedScene(
                title="Cena 3: Consequência e Desfecho",
                planned_duration_us=8_000_000,
                where=cenarios[-1]["nome"] if cenarios else "Locação principal",
                what="Resolução do conflito e consequências da virada observada.",
                starts="Confronto da nova realidade",
                ends="Fechamento da situação",
            ),
        ]

    # Constrói AuthoredStory nativo (título, logline, sinopse, cast vazio pois elenco real será definido na obra)
    story = AuthoredStory(
        title=exercicio.titulo_exercicio[:160],
        logline=exercicio.premissa_autoral[:600],
        synopsis=(
            f"{exercicio.premissa_autoral}\n\n"
            f"Mecanismo de repertório aplicado: {exercicio.mecanismo_nome}.\n"
            f"Personagens provisórios sugeridos: {exercicio.personagens_alocados}.\n"
            f"Cenários sugeridos: {exercicio.cenarios_previstos}."
        )[:6000],
        cast=[],
    )

    proposta = AuthoredScriptPropose(
        expected_revision=0,
        story=story,
        scenes=planned_scenes,
        sources_read=[],
        note=f"Rascunho derivado da Oficina do Laboratório a partir do mecanismo: {exercicio.mecanismo_nome}",
    )

    return ExportarIdeiaAutoralOut(
        titulo=exercicio.titulo_exercicio,
        logline=exercicio.premissa_autoral[:300],
        sinopse=story.synopsis,
        mecanismo_origem=exercicio.mecanismo_nome,
        personagens_provisorios=personagens,
        cenarios_provisorios=cenarios,
        cenas_planejadas=[s.model_dump() for s in planned_scenes],
        proposta_roteiro_nativo=proposta,
    )
