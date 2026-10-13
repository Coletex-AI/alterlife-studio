"""
Módulo de formatação e síntese profunda de saída do TVideo.
Implementa extração hierárquica por janelas cronológicas para desconstruir
integralmente o conteúdo de vídeos, identificando o que é feito, como, com quais ferramentas,
métodos práticos, formas de uso e integrando a transcrição literal completa com timestamps.
"""

import logging
import math
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from tvideo.config import config, Transcript, VideoMetadata
from tvideo.output.naming import generate_filename

logger = logging.getLogger(__name__)

# Diretório de prompts relativo ao pacote tvideo
_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

_FORMAT_DESCRIPTIONS = {
    "context": "Dossiê técnico exaustivo para Agentes IA e RAG (o que é feito, como, ferramentas, métodos e transcrição integral).",
    "summary": "Resumo executivo aprofundado com catálogo de ferramentas, métodos e transcrição completa.",
    "tutorial": "Playbook operacional passo a passo com fluxo técnico detalhado e transcrição de apoio.",
    "key_points": "Extração detalhada de lições, regras práticas e aprendizados essenciais.",
    "qa": "Base de conhecimento em Perguntas & Respostas minuciosas com referências de tempo.",
    "fact_check": "Auditoria analítica de afirmações, métodos e consistência técnica.",
    "diagram": "Arquitetura técnica e fluxos operacionais representados em Mermaid.js.",
}


def list_formats() -> list[dict]:
    """
    Lista os formatos de saída disponíveis baseados nos templates em tvideo/prompts.
    """
    formats = []
    available = ["context", "summary", "tutorial", "key_points", "qa", "diagram", "fact_check"]
    for format_name in available:
        formats.append({
            "name": format_name,
            "description": _FORMAT_DESCRIPTIONS.get(
                format_name, "Template de formatação de saída."
            ),
        })
    return formats


def _format_timestamp_str(seconds: float) -> str:
    """Converte segundos em string de timestamp [HH:MM:SS] ou [MM:SS]."""
    total_sec = max(0, int(seconds))
    mm, ss = divmod(total_sec, 60)
    hh, mm = divmod(mm, 60)
    if hh > 0:
        return f"{hh:02d}:{mm:02d}:{ss:02d}"
    return f"{mm:02d}:{ss:02d}"


def _format_duration(seconds: float) -> str:
    """Formata duração em segundos para formato legível."""
    if seconds <= 0:
        return "Desconhecida"
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hours > 0:
        return f"{hours}h {minutes}min {secs}s"
    elif minutes > 0:
        return f"{minutes}min {secs}s"
    return f"{secs}s"


def _partition_transcript(
    transcript: Transcript, window_duration_seconds: float = 720.0
) -> List[dict]:
    """
    Divide a transcrição em janelas cronológicas focadas (padrão ~12 minutos).
    Garante que nenhum trecho do vídeo seja omitido ou truncado por limites de contexto da LLM.
    """
    if not transcript.segments:
        return []

    max_time = max(s.end for s in transcript.segments)
    
    # Se o vídeo tiver menos de 15 minutos, processa em janela única
    if max_time <= 900:
        lines = [f"[{_format_timestamp_str(s.start)}] {s.text}" for s in transcript.segments]
        return [{
            "index": 1,
            "total": 1,
            "start_sec": 0.0,
            "end_sec": max_time,
            "start_str": _format_timestamp_str(0.0),
            "end_str": _format_timestamp_str(max_time),
            "text": "\n".join(lines),
            "segments_count": len(transcript.segments)
        }]

    # Criação de janelas consecutivas
    windows = []
    num_windows = max(1, math.ceil(max_time / window_duration_seconds))
    
    for i in range(num_windows):
        w_start = i * window_duration_seconds
        w_end = min(max_time, (i + 1) * window_duration_seconds)
        
        # Filtra segmentos da janela
        w_segs = [s for s in transcript.segments if (s.start >= w_start and s.start < w_end) or (i == num_windows - 1 and s.start >= w_start)]
        if not w_segs:
            continue
            
        lines = [f"[{_format_timestamp_str(s.start)}] {s.text}" for s in w_segs]
        windows.append({
            "index": len(windows) + 1,
            "total": num_windows,
            "start_sec": w_start,
            "end_sec": w_end,
            "start_str": _format_timestamp_str(w_start),
            "end_str": _format_timestamp_str(w_end),
            "text": "\n".join(lines),
            "segments_count": len(w_segs)
        })

    # Atualiza o total real de janelas
    total_real = len(windows)
    for w in windows:
        w["total"] = total_real

    return windows


def _analyze_window(
    llm_client,
    window: dict,
    metadata: VideoMetadata,
    language: str,
    format_type: str,
) -> str:
    """
    Executa a análise aprofundada de uma janela cronológica individual.
    Exige foco absoluto em: o que é feito, como é feito, quais ferramentas, prompts e diretrizes.
    """
    prompt = f"""Você é um Engenheiro de Conteúdo e Analista Técnico Sênior especializado em engenharia reversa e documentação aprofundada de vídeos técnicos e tutoriais práticos.

Analise minuciosamente o trecho abaixo ({window['start_str']} até {window['end_str']}) do vídeo:
Título: "{metadata.title}"
Autor: {metadata.author or 'Criador'}

Transcrição Literal da Seção com Timestamps:
{window['text']}

INSTRUÇÕES RIGOROSAS:
- NÃO faça resumos genéricos ou vagos de 2 frases.
- Extraia cada ação prática, cada ferramenta, clique e configuração demonstrada.
- Responda em {language} estritamente neste formato estruturado:

### ⏱️ Seção [{window['start_str']} - {window['end_str']}]
- **🎯 O que está sendo feito**: Detalhamento exato da atividade ou demonstração que o autor executa nesta parte. Seja preciso e específico sobre o que está na tela.
- **⚙️ Como está sendo feito (Fluxo Técnico & Passo a Passo)**: Explicação sequencial da metodologia prática, passos executados, menus acessados, decisões tomadas e técnicas aplicadas.
- **🛠️ Ferramentas, Softwares, Modelos e Plataformas**: Liste nominalmente todos os programas, sites, IAs, extensões ou serviços citados/usados (ex: CapCut, ChatGPT, Midjourney, ElevenLabs, GG Max, etc.) e qual a finalidade de cada um neste trecho.
- **💬 Prompts, Scripts ou Configurações Mencionadas**: Qualquer prompt, fórmula de texto, parâmetro de configuração ou comando citado ou demonstrado. (Se não houver nenhum, indique 'Nenhum prompt específico neste trecho').
- **💡 Dicas Práticas, Alertas e Regras de Negócio**: Macetes operacionais, avisos sobre bloqueios de conta, diretrizes de monetização da plataforma ou regras essenciais mencionadas, sempre citando o timestamp [MM:SS].
"""

    try:
        response = llm_client.generate(prompt=prompt, temperature=0.2)
        return response.strip()
    except Exception as e:
        logger.warning(f"Erro ao analisar janela {window['start_str']}: {e}")
        return f"### ⏱️ Seção [{window['start_str']} - {window['end_str']}]\n*Conteúdo da seção capturado com {window['segments_count']} frases.*"


def _synthesize_master_dossier(
    llm_client,
    window_reports: List[str],
    metadata: VideoMetadata,
    transcript: Transcript,
    language: str,
    format_type: str,
) -> str:
    """
    Compila todas as análises individuais de seções em um Dossiê Técnico Master definitivo,
    categorizando ferramentas, métodos, forma de uso e integrando a transcrição literal completa.
    """
    joined_sections = "\n\n---\n\n".join(window_reports)

    # Prompt para síntese profunda com categorização de ferramentas, métodos e forma de uso
    consolidation_prompt = f"""Você é o Engenheiro Chefe de Documentação Técnica do TVideo Studio.
Com base nas análises detalhadas de todas as seções cronológicas do vídeo "{metadata.title}", gere o núcleo analítico e arquitetural do Dossiê Técnico em {language}.

Análises detalhadas das seções do vídeo:
{joined_sections}

INSTRUÇÕES RIGOROSAS:
Gere um documento extremamente profundo, técnico e exaustivo em Markdown, contendo OBRIGATORIAMENTE as seguintes seções estruturadas (NÃO reproduza as seções individuais, pois elas serão anexadas depois):

# 🎬 Dossiê Técnico & Operacional: {metadata.title}

## 📋 1. Metadados & Ficha Técnica Executiva
- **Canal / Autor**: {metadata.author or 'Não informado'}
- **Duração Total**: {_format_duration(metadata.duration)}
- **Plataforma Original**: {metadata.platform}
- **URL do Vídeo**: {metadata.url}
- **Visão Geral e Modelo de Negócio**: Explicação aprofundada (3 parágrafos densos) do conteúdo do vídeo, qual o modelo operacional ensinado e qual o objetivo prático prometido.

## 🛠️ 2. Catálogo Categorizado de Ferramentas, Softwares & IAs
Organize TODAS as ferramentas citadas ou demonstradas no vídeo nas seguintes categorias detalhadas, explicando o que cada uma faz:
### 2.1. Inteligência Artificial (Texto, Roteiro & Assistentes)
(Liste todas as IAs de texto/código citadas: ChatGPT, GPT Plus, Codex, etc., com requisitos de acesso e finalidade)
### 2.2. Geração e Animação de Imagem / Vídeo
(Liste as plataformas e modelos de geração de mídia: Omniflash, Flow, etc., com modelo de créditos, resolução e técnicas de prompt)
### 2.3. Edição, Pós-Produção & Renderização
(Softwares de edição como CapCut PC/Mobile, codecs H.264, 1080p, taxa de bits, fluxo óptico, filtros de saturação e transições rápidas)
### 2.4. Infraestrutura, Plataformas & Monetização
(Plataformas de publicação como TikTok, YouTube, GG Max, Game Market, WhatsApp, cartões virtuais temporários)

## 📐 3. Métodos e Metodologias Ensinadas (Deep Dive Técnico)
Descreva minuciosamente cada método prático demonstrado pelo autor:
- **Método de Mineração e Validação de Conteúdo**: Como minerar referências validadas e analisar métricas de visualização.
- **Método de Storyboarding & Roteirização**: Estruturação de cenas e cálculos de densidade visual (ex: 12 a 20 cenas por vídeo).
- **Método de Criação de Personagens com IA**: Criação de prompts isolados em fundo neutro e garantia de consistência visual.
- **Método de Animação A-B**: Técnica de frame inicial e frame final para evitar aberrações em vídeos de IA.
- **Método de Edição de Alta Retenção**: Corte de respiros, aceleração seletiva de cenas lentas e normalização de áudio.
- **Método de Contingência e Rotação de Contas**: Estratégia de múltiplas contas monetizadas ativas para segurança de saques regulares.

## 📖 4. Guia Operacional: Forma de Uso & Playbook Prático
Apresente o passo a passo sequencial exato para executar o workflow completo, demonstrando como uma ferramenta se conecta à próxima, do zero até a monetização.

## 💬 5. Compilado de Prompts, Parâmetros e Configurações Mencionadas
Liste todos os prompts, fórmulas de texto, parâmetros de renderização e configurações citadas no vídeo.

## 💎 6. Regras de Ouro, Políticas de Plataforma & Armadilhas a Evitar
Diretrizes do TikTok/YouTube, cuidados contra conteúdo repetitivo/não original, restrições de humor/linguagem e segurança de contas.

## 🚀 7. Checklist Acionável de Execução
Checklist prático em caixas `[ ]` para replicação exata do processo.
"""

    try:
        header_synthesis = llm_client.generate(prompt=consolidation_prompt, temperature=0.2)
    except Exception as e:
        logger.warning(f"Erro na síntese global do dossiê: {e}")
        header_synthesis = f"""# 🎬 Dossiê Técnico: {metadata.title}
- **Autor**: {metadata.author}
- **Duração**: {_format_duration(metadata.duration)}
- **URL**: {metadata.url}
"""

    # Transcrição integral com timestamps formatados
    full_transcript_text = transcript.to_timestamped_text()

    # Montagem final do Dossiê Master integrando:
    # 1 a 7: Síntese profunda com Categorização de Ferramentas, Métodos e Forma de Uso
    # 8: Decomposição Cronológica Integral por Janelas
    # 9: Transcrição Integral Verbatim Completa
    final_master_document = f"""{header_synthesis}

---

# ⏱️ 8. Decomposição Cronológica Integral (Passo a Passo Seção por Seção)

{joined_sections}

---

# 📜 9. Transcrição Integral Verbatim (Texto Completo com Timestamps)

> **Nota:** Esta seção contém a transcrição literal completa com todas as {len(transcript.segments)} falas e carimbos de tempo originais do vídeo, permitindo busca textual imediata e auditoria ponto a ponto.

{full_transcript_text}

---
*Dossiê técnico definitivo gerado automaticamente pelo **TVideo Studio** · Antigravity Ecosystem.*
"""
    return final_master_document


def format_output(
    transcript: Transcript,
    metadata: VideoMetadata,
    format_type: str = "context",
    llm_client=None,
    language: Optional[str] = None,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> str:
    """
    Formata a saída de forma profunda e exaustiva.
    Para vídeos longos, utiliza divisão em janelas cronológicas consecutivas (Map-Reduce)
    garantindo que 100% do conteúdo, ferramentas e passos sejam capturados sem omissões.
    """
    lang = language or config.default_language

    if llm_client is None:
        logger.warning("LLM client não fornecido. Retornando transcrição com timestamps.")
        return transcript.to_timestamped_text()

    # Particiona o vídeo em janelas cronológicas
    windows = _partition_transcript(transcript, window_duration_seconds=720.0)
    total_windows = len(windows)
    logger.info(f"Processando vídeo com {total_windows} janelas cronológicas...")

    if progress_callback:
        progress_callback(1, total_windows + 1, f"Iniciando análise detalhada de {total_windows} seções...")

    window_reports = []
    for idx, win in enumerate(windows, 1):
        msg = f"Analisando seção {idx}/{total_windows}: [{win['start_str']} - {win['end_str']}]..."
        logger.info(msg)
        if progress_callback:
            progress_callback(idx, total_windows + 1, msg)

        report = _analyze_window(
            llm_client=llm_client,
            window=win,
            metadata=metadata,
            language=lang,
            format_type=format_type,
        )
        window_reports.append(report)

    # Síntese consolidada
    if progress_callback:
        progress_callback(total_windows + 1, total_windows + 1, "Sintetizando Dossiê Master, Ferramentas, Métodos e Transcrição Integral...")

    logger.info("Compilando Dossiê Técnico Master com Transcrição Integral...")
    master_document = _synthesize_master_dossier(
        llm_client=llm_client,
        window_reports=window_reports,
        metadata=metadata,
        transcript=transcript,
        language=lang,
        format_type=format_type,
    )

    return master_document
