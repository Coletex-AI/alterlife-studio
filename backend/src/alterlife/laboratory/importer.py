# -*- coding: utf-8 -*-
"""Importador de fichas de estudo para o acervo do Laboratório Narrativo.

Importa fichas geradas pelas sessões de estudo (lotes a, b, c) mantendo:
- Estado: SEMPRE 'ficha proposta (estudo Gemini)', NUNCA 'revisada'.
- Origem rastreável: sessão (a/b/c), arquivo de origem e hash SHA-256.
- Idempotência: prevenção estrita de duplicatas por ID de vídeo.
- Campo '2 primeiros segundos': preenchido apenas se presente na ficha;
  caso contrário, marcado honestamente como 'pendente' (sem invenção).
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

from .service import (
    aplicar_migracoes,
    get_connection,
    init_laboratory_db,
    obter_referencia,
    utc_iso_now,
)


def _mapear_tipo_desfecho(tipo_raw: str) -> str:
    t = (tipo_raw or "").lower()
    if "fecha" in t or "moral" in t or "fechado" in t:
        return "fechado_moral"
    if "gancho" in t or "cliffhanger" in t or "aberto" in t:
        return "aberto_cliffhanger"
    return "outro"


def importar_fichas_estudo(
    db_path: Path,
    raiz_estudo: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Importa as fichas de estudo JSON para o banco SQLite do laboratório.

    Retorna um dicionário com métricas do processo de importação.
    """
    if raiz_estudo is None:
        env_ws = os.environ.get("ALTERLIFE_WORKSPACE_ROOT")
        if env_ws:
            cand_ws = Path(env_ws) / "entrega-claude" / "frentes" / "gemini-estudo"
            if cand_ws.is_dir():
                raiz_estudo = cand_ws
        if raiz_estudo is None:
            base_candidates = [
                Path("C:/Users/Coletex/Desktop/AlterLife Studio/entrega-claude/frentes/gemini-estudo"),
                Path(__file__).resolve().parents[5] / "entrega-claude" / "frentes" / "gemini-estudo",
                Path(__file__).resolve().parents[4] / "entrega-claude" / "frentes" / "gemini-estudo",
            ]
            for cand in base_candidates:
                if cand.is_dir():
                    raiz_estudo = cand
                    break
        if raiz_estudo is None:
            raise FileNotFoundError(
                "Diretório raiz de gemini-estudo não encontrado. Forneça o caminho via argumento "
                "'raiz_estudo' ou configure a variável de ambiente ALTERLIFE_WORKSPACE_ROOT."
            )
    padrao = str(raiz_estudo / "*" / "fichas" / "*.json")
    arquivos = sorted(glob.glob(padrao))
    if not arquivos:
        # Tenta busca recursiva direta
        arquivos = sorted(glob.glob(str(raiz_estudo / "**" / "fichas" / "*.json"), recursive=True))

    total_arquivos = len(arquivos)
    importadas = 0
    ignoradas_duplicadas = 0
    erros = 0
    detalhes: list[dict[str, Any]] = []

    if not db_path.exists():
        init_laboratory_db(db_path, seed=True)

    with get_connection(db_path) as conn:
        aplicar_migracoes(conn)

        for caminho_arquivo in arquivos:
            p_arq = Path(caminho_arquivo)
            # Determina a sessão (a, b, c)
            sessao = p_arq.parent.parent.name.lower()
            if sessao not in {"a", "b", "c"}:
                # fallback se a estrutura tiver outro nível
                sessao = "estudo"

            try:
                conteudo_bytes = p_arq.read_bytes()
                hash_sha256 = hashlib.sha256(conteudo_bytes).hexdigest()
                dados = json.loads(conteudo_bytes.decode("utf-8"))
            except Exception as e:
                erros += 1
                detalhes.append({"arquivo": p_arq.name, "status": "erro_leitura", "erro": str(e)})
                continue

            video_id = str(dados.get("video_id") or "").strip()
            if not video_id:
                erros += 1
                detalhes.append({"arquivo": p_arq.name, "status": "sem_video_id"})
                continue

            cod_notion = f"notion_{video_id}"
            ref_id_num = dados.get("ref_id")
            url_video = dados.get("url", "")

            # 1. Checagem estrita de duplicatas
            row_dup = conn.execute(
                """
                SELECT f.id, f.codigo_referencia FROM fichas_dramaticas f
                WHERE f.codigo_referencia = ?
                   OR f.origem_arquivo = ?
                   OR f.origem_hash = ?
                """,
                (cod_notion, p_arq.name, hash_sha256),
            ).fetchone()

            if row_dup:
                ignoradas_duplicadas += 1
                detalhes.append({
                    "arquivo": p_arq.name,
                    "video_id": video_id,
                    "status": "duplicata_ignorada",
                    "ficha_existente_id": row_dup["id"],
                })
                continue

            # 2. Localização ou criação da referência correspondente
            row_ref = conn.execute(
                """
                SELECT id, codigo, estado, caminho_dados_analise FROM referencias
                WHERE codigo = ? OR id = ? OR url_publica = ?
                """,
                (cod_notion, ref_id_num, url_video),
            ).fetchone()

            caminho_analise_rel = f"entrega-claude/frentes/gemini-estudo/{sessao}"

            if row_ref:
                target_ref_id = row_ref["id"]
                target_codigo = row_ref["codigo"]
                if not dry_run:
                    conn.execute(
                        """
                        UPDATE referencias SET
                            estado = 'analise_disponivel',
                            caminho_dados_analise = ?,
                            atualizado_em = ?
                        WHERE id = ?
                        """,
                        (caminho_analise_rel, utc_iso_now(), target_ref_id),
                    )
            else:
                target_codigo = cod_notion
                tema = dados.get("tema_notion") or "Referência de Estudo"
                if not dry_run:
                    cur_new = conn.execute(
                        """
                        INSERT INTO referencias (
                            codigo, titulo, origem_notion, url_publica, estado,
                            metricas_publicas, caminho_dados_analise, dados_analise_json,
                            criado_em, atualizado_em
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            target_codigo,
                            f"{tema} ({video_id[:8]})",
                            f"Estudo Gemini Lote {sessao.upper()}",
                            url_video,
                            "analise_disponivel",
                            f"{dados.get('views_na_coleta', 0)} views / {dados.get('curtidas_na_coleta', 0)} curtidas",
                            caminho_analise_rel,
                            json.dumps(dados, ensure_ascii=False),
                            utc_iso_now(),
                            utc_iso_now(),
                        ),
                    )
                    target_ref_id = cur_new.lastrowid
                else:
                    target_ref_id = 9999

            # 3. Mapeamento dos campos dramáticos
            logline = dados.get("logline", "")
            tema_notion = dados.get("tema_notion", "")
            parte = dados.get("parte", "")
            titulo_ficha = logline[:100] if logline else f"{tema_notion} ({parte})"

            gancho = dados.get("gancho") or {}
            conflito = dados.get("conflito") or {}
            escada = dados.get("escada") or []
            virada = dados.get("virada") or {}
            desfecho = dados.get("desfecho") or {}

            # Escalada a partir dos degraus da escada
            if escada:
                esc_tempo = f"{escada[0].get('segundo', 0)}s - {escada[-1].get('segundo', 0)}s"
                esc_desc = " -> ".join(item.get("texto", "") for item in escada[:3] if item.get("texto"))
                esc_base = ", ".join(item.get("base", "") for item in escada[:2] if item.get("base"))
            else:
                esc_tempo = "n/d"
                esc_desc = "Sem escalada registrada."
                esc_base = "n/d"

            desfecho_tipo = _mapear_tipo_desfecho(desfecho.get("tipo", ""))

            # Divisão epistemológica
            cenarios = dados.get("cenarios") or []
            estilo = dados.get("estilo_visual") or ""
            obs_resumo = f"{estilo}. Cenários: {', '.join(c.get('nome', '') for c in cenarios if isinstance(c, dict))}".strip(". ")
            falas = dados.get("falas") or {}
            dito_resumo = f"Total de falas: {falas.get('total_falas', 'n/d')}. Idioma: {dados.get('idioma', 'n/d')}."
            reaproveitar = dados.get("reaproveitar") or ""
            cuidados = dados.get("cuidados") or ""
            inf_resumo = f"Reaproveitamento: {reaproveitar}. Cuidados: {cuidados}."
            lacunas = dados.get("duvidas") or "Nenhuma dúvida crítica registrada no estudo."

            # Mecanismos sugeridos
            mecanismos_lista = []
            if reaproveitar:
                mecanismos_lista.append({
                    "nome": f"Mecanismo {tema_notion or 'Estudo'}",
                    "categoria": "reaproveitamento",
                    "como_reaproveitar": reaproveitar,
                })

            # Campo NOVO: '2 primeiros segundos'
            # Regra estrita: só preenche se a ficha já possuir a informação explícita; senão 'pendente' (não inventar)
            gancho_2s_detalhe = str(dados.get("gancho_2s_detalhe") or dados.get("visto_e_ouvido_0_a_2s") or "pendente")
            tipo_gancho = str(dados.get("tipo_gancho") or "pendente")
            texto_na_tela = str(dados.get("texto_na_tela") or "pendente")

            estado_revisao = "ficha proposta (estudo Gemini)"

            if not dry_run:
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
                        target_ref_id,
                        target_codigo,
                        titulo_ficha,
                        tema_notion or "TikTok Drama",
                        f"{gancho.get('segundo', 0)}s",
                        gancho.get("texto", ""),
                        gancho.get("base", ""),
                        gancho_2s_detalhe,
                        tipo_gancho,
                        texto_na_tela,
                        conflito.get("texto", ""),
                        conflito.get("base", ""),
                        esc_tempo,
                        esc_desc,
                        esc_base,
                        f"{virada.get('segundo', 0)}s",
                        virada.get("texto", ""),
                        virada.get("base", ""),
                        f"{desfecho.get('segundo', 0)}s",
                        desfecho.get("texto", ""),
                        desfecho.get("base", ""),
                        desfecho_tipo,
                        json.dumps(dados.get("personagens") or [], ensure_ascii=False),
                        json.dumps(mecanismos_lista, ensure_ascii=False),
                        json.dumps(escada, ensure_ascii=False),
                        obs_resumo,
                        dito_resumo,
                        inf_resumo,
                        lacunas,
                        estado_revisao,
                        "",
                        "",
                        sessao,
                        p_arq.name,
                        hash_sha256,
                    ),
                )
            importadas += 1
            detalhes.append({
                "arquivo": p_arq.name,
                "video_id": video_id,
                "codigo": target_codigo,
                "status": "importada",
                "sessao": sessao,
            })

        if not dry_run:
            conn.commit()

    return {
        "total_arquivos": total_arquivos,
        "importadas": importadas,
        "duplicatas_ignoradas": ignoradas_duplicadas,
        "erros": erros,
        "detalhes": detalhes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Importador de fichas de estudo Gemini para o Laboratório")
    parser.add_argument("--db", type=str, default="", help="Caminho para o banco sqlite do laboratório")
    parser.add_argument("--raiz", type=str, default="", help="Caminho para a raiz de gemini-estudo")
    parser.add_argument("--dry-run", action="store_true", help="Executa simulação sem gravar no banco")
    args = parser.parse_args()

    if args.db:
        db_path = Path(args.db)
    else:
        # Usa caminho padrão do backend
        from ..config import load_settings
        settings = load_settings()
        db_path = settings.laboratory_db_path

    raiz = Path(args.raiz) if args.raiz else None
    res = importar_fichas_estudo(db_path, raiz_estudo=raiz, dry_run=args.dry_run)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
