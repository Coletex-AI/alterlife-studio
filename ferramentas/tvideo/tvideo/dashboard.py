"""
TVideo — Professional Executive Dashboard & Studio Analytics
Desenvolvido com o ecossistema de design premium do Antigravity.
Camadas visuais: Canvas Obsidian, Superfícies Elevated, Tipografia Semântica e Visualização de Dados.
Tudo integrado: Processamento, Chat RAG com timestamps, Transcrição, Biblioteca, Métricas e Diagnóstico.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
import json
import streamlit as st

# Configuração da página - deve ser o primeiro comando Streamlit
st.set_page_config(
    page_title="TVideo — Executive Studio & Analytics",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Adiciona o diretório raiz ao sys.path se necessário
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tvideo.config import config
from tvideo.core.pipeline import TVideoPipeline
from tvideo.storage.library import VideoLibrary
from tvideo.output.formatter import list_formats
from tvideo.output.markdown import format_timestamp, create_youtube_link
from tvideo.output.naming import generate_filename

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

# ==============================================================================
# DESIGN SYSTEM: CSS & TOKENS PREMIUM (AAS & EMIL KOWALSKI CRAFT)
# ==============================================================================
st.markdown("""
<style>
    :root {
        --bg-main: #0a0d14;
        --surface-card: #111622;
        --surface-hover: #171e2e;
        --border-subtle: rgba(255, 255, 255, 0.07);
        --border-focus: rgba(99, 102, 241, 0.5);
        --text-primary: #f3f4f6;
        --text-secondary: #94a3b8;
        --text-muted: #64748b;
        --accent-primary: #6366f1;
        --accent-emerald: #10b981;
        --accent-amber: #f59e0b;
        --accent-cyan: #06b6d4;
    }

    .stApp {
        background-color: var(--bg-main);
        color: var(--text-primary);
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", sans-serif;
    }

    .dashboard-header {
        padding: 22px 26px;
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.9) 100%);
        border: 1px solid var(--border-subtle);
        border-radius: 14px;
        margin-bottom: 22px;
        position: relative;
        overflow: hidden;
    }

    .dashboard-header::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0; height: 1px;
        background: linear-gradient(90deg, transparent, rgba(99, 102, 241, 0.6), transparent);
    }

    .dashboard-title {
        font-size: 24px;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #ffffff;
        margin-bottom: 4px;
        display: flex;
        align-items: center;
        gap: 12px;
    }

    .dashboard-subtitle {
        color: var(--text-secondary);
        font-size: 13px;
    }

    .kpi-card {
        background: var(--surface-card);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 16px 18px;
        transition: transform 0.18s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.18s ease;
    }

    .kpi-card:hover {
        transform: translateY(-2px);
        border-color: rgba(255, 255, 255, 0.15);
    }

    .kpi-label {
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--text-muted);
        margin-bottom: 6px;
    }

    .kpi-value {
        font-size: 26px;
        font-weight: 700;
        letter-spacing: -0.03em;
        font-variant-numeric: tabular-nums;
        color: #ffffff;
    }

    .kpi-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 11px;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 9999px;
        margin-top: 6px;
    }

    .badge-emerald {
        background: rgba(16, 185, 129, 0.12);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.25);
    }

    .badge-indigo {
        background: rgba(99, 102, 241, 0.12);
        color: #a5b4fc;
        border: 1px solid rgba(99, 102, 241, 0.25);
    }

    .badge-amber {
        background: rgba(245, 158, 11, 0.12);
        color: #fbbf24;
        border: 1px solid rgba(245, 158, 11, 0.25);
    }

    .badge-cyan {
        background: rgba(6, 182, 212, 0.12);
        color: #67e8f9;
        border: 1px solid rgba(6, 182, 212, 0.25);
    }

    .video-card {
        background: var(--surface-card);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 12px;
        transition: all 0.18s ease;
    }

    .video-card:hover {
        background: var(--surface-hover);
        border-color: rgba(99, 102, 241, 0.3);
    }

    .chip {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 11px;
        font-weight: 500;
        text-transform: uppercase;
    }

    .chip-platform {
        background: rgba(239, 68, 68, 0.15);
        color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.25);
    }

    .chip-format {
        background: rgba(59, 130, 246, 0.15);
        color: #60a5fa;
        border: 1px solid rgba(59, 130, 246, 0.25);
    }

    div.stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.15s ease;
    }

    div.stButton > button:hover {
        border-color: var(--accent-primary);
        box-shadow: 0 0 12px rgba(99, 102, 241, 0.2);
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# SINGLETONS E ESTADO
# ==============================================================================
@st.cache_resource
def get_library() -> VideoLibrary:
    return VideoLibrary()

@st.cache_resource
def get_pipeline() -> TVideoPipeline:
    return TVideoPipeline()

library = get_library()
pipeline = get_pipeline()

# Session State para Chat e Navegação
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "selected_video_url" not in st.session_state:
    st.session_state.selected_video_url = ""

# ==============================================================================
# SIDEBAR UNIFICADA (STATUS & MENU)
# ==============================================================================
with st.sidebar:
    st.markdown("### 🎬 TVideo Studio")
    st.caption("Painel Central Unificado")
    st.markdown("---")

    menu_choice = st.radio(
        "Módulos:",
        options=[
            "🎬 Processar Vídeo",
            "💬 Chat RAG Interativo",
            "🗂️ Biblioteca & Gestão",
            "📄 Transcrição & Legendas",
            "📊 Métricas & Analytics",
            "🔍 Explorer Vetorial",
            "⚙️ Diagnóstico & Sistema"
        ],
        index=0
    )

    st.markdown("---")
    st.markdown("#### Status dos Motores:")
    
    # Checagem Ollama
    ollama_online = False
    try:
        ollama_online = pipeline.llm.check_connection()
    except Exception:
        ollama_online = False

    if ollama_online:
        models = pipeline.llm.list_models()
        if models:
            cur_idx = 0
            for idx, m in enumerate(models):
                if m == pipeline.llm.model or m.startswith(pipeline.llm.model):
                    cur_idx = idx
                    break
            selected_model = st.selectbox(
                "Modelo LLM:",
                options=models,
                index=cur_idx,
                key="sidebar_ollama_model"
            )
            if selected_model != pipeline.llm.model:
                pipeline.llm.model = selected_model
                config.ollama_model = selected_model
        st.markdown(f"🟢 **Ollama:** Conectado")
    else:
        st.markdown("🔴 **Ollama:** Desconectado")
        st.caption("Inicie `ollama serve`")

    # Checagem ChromaDB
    try:
        stats_vs = pipeline.vectorstore.get_collection_stats()
        chunks_count = stats_vs.get("total_chunks", 0)
        vids_indexed = stats_vs.get("total_videos", 0)
        st.markdown("🟣 **ChromaDB:** Ativo")
        st.caption(f"{chunks_count} chunks · {vids_indexed} indexados")
    except Exception:
        st.markdown("🟡 **ChromaDB:** Inicializando")

    st.markdown("---")
    st.caption("TVideo v0.1.0 · Motor Antigravity")


# ==============================================================================
# 1. PROCESSAR VÍDEO (ESTÚDIO PRINCIPAL)
# ==============================================================================
if menu_choice == "🎬 Processar Vídeo":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>🎬</span> Estúdio de Processamento de Vídeo
        </div>
        <div class="dashboard-subtitle">
            Ingestão automática via yt-dlp, transcrição inteligente (subtitle-first + Whisper), RAG e formatação com IA.
        </div>
    </div>
    """, unsafe_allow_html=True)

    c_input, c_opts = st.columns([2, 1])

    with c_input:
        url_input = st.text_input("Cole a URL do Vídeo (YouTube, TikTok, Twitter, Facebook, etc.):", placeholder="https://www.youtube.com/watch?v=...")
        if url_input.strip() and ("youtube.com" in url_input or "youtu.be" in url_input):
            try:
                st.video(url_input.strip())
            except Exception:
                pass

    with c_opts:
        formats_list = list_formats() or [
            {"name": "summary", "description": "Resumo estruturado com pontos-chave"},
            {"name": "context", "description": "Documento otimizado para Agentes IA"},
            {"name": "qa", "description": "Perguntas e Respostas detalhadas"},
            {"name": "tutorial", "description": "Guia prático passo-a-passo"},
            {"name": "key_points", "description": "Lista direta dos principais aprendizados"},
            {"name": "fact_check", "description": "Verificação minuciosa de afirmações"},
            {"name": "diagram", "description": "Diagrama conceitual Mermaid.js"}
        ]
        
        fmt_names = [f["name"] for f in formats_list]
        selected_fmt = st.selectbox(
            "Formato de Saída com IA:",
            options=fmt_names,
            index=0,
            help="Selecione o modelo de transformação desejado"
        )
        
        # Descrição do formato
        for f in formats_list:
            if f["name"] == selected_fmt:
                st.caption(f"ℹ️ {f['description']}")
                break

        selected_lang = st.selectbox("Idioma da Análise:", options=["pt-BR", "en-US", "es-ES"], index=0)
        force_chk = st.checkbox("Forçar Reprocessamento (Ignorar Cache)", value=False)
        skip_rag_chk = st.checkbox("Pular Indexação Vetorial (Apenas Transcrição)", value=False)

    if st.button("🚀 Processar Vídeo Agora", type="primary", use_container_width=True):
        if not url_input.strip():
            st.warning("Por favor, informe uma URL válida.")
        else:
            with st.status("Iniciando extração profunda do TVideo...", expanded=True) as status:
                st.write("📥 1. Identificando mídia e extraindo metadados...")

                def update_progress(current, total, msg):
                    status.update(label=f"[{current}/{total}] {msg}", state="running")
                    st.write(f"🔄 {msg}")

                try:
                    result = pipeline.process(
                        url=url_input.strip(),
                        format_type=selected_fmt,
                        language=selected_lang,
                        force_reprocess=force_chk,
                        skip_rag=skip_rag_chk,
                        progress_callback=update_progress
                    )
                    status.update(label="✓ Dossiê Técnico profundo gerado e indexado com sucesso!", state="complete")
                    
                    st.success(f"🎬 **{result.metadata.title}** ({format_timestamp(result.metadata.duration)}) por *{result.metadata.author}*")
                    st.session_state.selected_video_url = url_input.strip()

                    # Tabs de Resultado
                    tab_out, tab_raw, tab_actions = st.tabs(["📄 Dossiê Técnico Completo (Markdown)", "📝 Transcrição Bruta", "⚡ Ações Rápidas"])
                    
                    clean_filename = generate_filename(result.metadata.title, result.metadata.video_id, selected_fmt)

                    with tab_out:
                        st.markdown(result.output)
                        st.download_button(
                            label=f"📥 Baixar Dossiê Técnico Completo ({clean_filename})",
                            data=result.output,
                            file_name=clean_filename,
                            mime="text/markdown",
                            use_container_width=True
                        )

                    with tab_raw:
                        st.text_area("Texto com Timestamps", value=result.transcript.to_timestamped_text(), height=300)

                    with tab_actions:
                        col_a1, col_a2 = st.columns(2)
                        with col_a1:
                            if st.button("💬 Abrir no Chat RAG", use_container_width=True):
                                st.session_state.selected_video_url = url_input.strip()
                                st.rerun()
                        with col_a2:
                            st.caption(f"Salvo em disco: `{result.output_path}`")

                except Exception as e:
                    status.update(label="Falha no processamento", state="error")
                    st.error(f"Erro detalhado: {str(e)}")


# ==============================================================================
# 2. CHAT RAG INTERATIVO COM TIMESTAMPS
# ==============================================================================
elif menu_choice == "💬 Chat RAG Interativo":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>💬</span> Chat Interativo com RAG & Timestamps
        </div>
        <div class="dashboard-subtitle">
            Converse diretamente com o conteúdo do vídeo. As respostas incluem links que abrem o YouTube no segundo exato.
        </div>
    </div>
    """, unsafe_allow_html=True)

    all_vids = library.list_videos(limit=200)
    
    col_c1, col_c2 = st.columns([3, 1])
    with col_c1:
        if all_vids:
            options_dict = {f"{v['title']} ({v['video_id']})": v['url'] for v in all_vids}
            selected_label = st.selectbox("Selecione um Vídeo da Biblioteca:", options=list(options_dict.keys()))
            active_url = options_dict.get(selected_label) or st.session_state.selected_video_url
        else:
            active_url = st.text_input("URL do Vídeo:", value=st.session_state.selected_video_url, placeholder="https://www.youtube.com/watch?v=...")
    with col_c2:
        if st.button("🗑️ Limpar Chat", use_container_width=True):
            st.session_state.chat_messages = []
            st.rerun()

    st.markdown("---")

    # Exibir Histórico do Chat
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander("📍 Fontes e Timestamps Citados"):
                    for s in msg["sources"]:
                        st.markdown(f"• [{s['time']}]({s['link']}) — *{s['text']}*")

    # Input do Usuário
    user_prompt = st.chat_input("Faça uma pergunta sobre o vídeo...")
    if user_prompt:
        if not active_url:
            st.error("Informe ou selecione a URL de um vídeo primeiro.")
        else:
            st.session_state.chat_messages.append({"role": "user", "content": user_prompt})
            with st.chat_message("user"):
                st.markdown(user_prompt)

            with st.chat_message("assistant"):
                with st.spinner("Buscando trechos relevantes no ChromaDB e gerando resposta..."):
                    try:
                        res = pipeline.chat(url=active_url, question=user_prompt)
                        ans = res.get("answer", "Sem resposta.")
                        srcs = res.get("sources", [])

                        st.markdown(ans)
                        if srcs:
                            with st.expander("📍 Fontes e Timestamps Citados"):
                                for s in srcs:
                                    st.markdown(f"• [{s['time']}]({s['link']}) — *{s['text']}*")

                        st.session_state.chat_messages.append({
                            "role": "assistant",
                            "content": ans,
                            "sources": srcs
                        })
                    except Exception as e:
                        st.error(f"Erro ao responder: {e}")


# ==============================================================================
# 3. BIBLIOTECA & GESTÃO COMPLETA
# ==============================================================================
elif menu_choice == "🗂️ Biblioteca & Gestão":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>🗂️</span> Biblioteca Central de Vídeos
        </div>
        <div class="dashboard-subtitle">
            Gerencie todo o acervo processado, pesquise por metadados, consulte tags e exclua registros.
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_s1, col_s2 = st.columns([3, 1])
    with col_s1:
        search_query = st.text_input("🔍 Buscar por título, autor ou palavra-chave:", placeholder="Digite para filtrar...")
    with col_s2:
        platform_filter = st.selectbox("Filtrar Plataforma:", options=["Todas", "youtube", "tiktok", "twitter"])

    plat = None if platform_filter == "Todas" else platform_filter
    
    if search_query.strip():
        videos_found = library.search_videos(search_query.strip())
    else:
        videos_found = library.list_videos(platform=plat, limit=100)

    st.markdown(f"**Registros encontrados:** {len(videos_found)} vídeos")

    if not videos_found:
        st.info("Nenhum vídeo registrado com os filtros aplicados.")
    else:
        for item in videos_found:
            vid_id = item.get("video_id")
            title = item.get("title") or "Vídeo sem título"
            author = item.get("author") or "Desconhecido"
            duration = format_timestamp(item.get("duration", 0) or 0)
            out_path = item.get("output_path")
            processed_at = item.get("processed_at", "")[:19].replace("T", " ")

            with st.expander(f"🎬 {title} ({duration}) — {author}"):
                c_details, c_actions = st.columns([2, 1])
                
                with c_details:
                    st.markdown(f"**URL:** [{item.get('url')}]({item.get('url')})")
                    st.markdown(f"**Processado em:** `{processed_at}` | **Formato:** `{item.get('format_type')}`")
                    
                    tags = json.loads(item.get("tags") or "[]")
                    if tags:
                        st.markdown("**Tags:** " + " ".join([f"`#{t}`" for t in tags]))
                    
                    if out_path and Path(out_path).exists():
                        try:
                            content = Path(out_path).read_text(encoding="utf-8")
                            st.markdown("##### 📄 Prévia da Análise:")
                            st.text_area("Conteúdo", value=content[:1500] + ("..." if len(content) > 1500 else ""), height=180, key=f"preview_{vid_id}")
                            dl_filename = generate_filename(title, vid_id, item.get('format_type') or 'analise')
                            st.download_button(
                                label=f"📥 Baixar Dossiê ({dl_filename})",
                                data=content,
                                file_name=dl_filename,
                                mime="text/markdown",
                                key=f"dl_{vid_id}"
                            )
                        except Exception as e:
                            st.error(f"Erro ao ler arquivo: {e}")

                with c_actions:
                    st.markdown("##### ⚡ Ações")
                    new_tag = st.text_input("Adicionar Tag:", key=f"tag_in_{vid_id}")
                    if st.button("Salvar Tag", key=f"btn_tag_{vid_id}"):
                        if new_tag.strip():
                            library.add_tags(vid_id, [new_tag.strip()])
                            st.success("Tag salva!")
                            st.rerun()

                    if st.button("🗑️ Excluir Vídeo e Chunks", key=f"del_{vid_id}", type="secondary"):
                        library.delete_video(vid_id)
                        try:
                            pipeline.vectorstore.delete_video(vid_id)
                        except Exception:
                            pass
                        st.warning(f"Vídeo {vid_id} removido da biblioteca e do ChromaDB!")
                        st.rerun()


# ==============================================================================
# 4. TRANSCRIÇÃO & LEGENDAS (EXPORTADOR MULTI-FORMATO)
# ==============================================================================
elif menu_choice == "📄 Transcrição & Legendas":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>📄</span> Extração de Transcrição & Exportação
        </div>
        <div class="dashboard-subtitle">
            Exporte transcrições limpas com timestamps para SRT, WebVTT, TXT, JSON ou Markdown.
        </div>
    </div>
    """, unsafe_allow_html=True)

    all_vids_t = library.list_videos(limit=200)
    col_t1, col_t2 = st.columns([3, 1])

    with col_t1:
        if all_vids_t:
            opts_t = {f"{v['title']} ({v['video_id']})": v['url'] for v in all_vids_t}
            sel_label = st.selectbox("Selecione um Vídeo da Biblioteca:", options=list(opts_t.keys()), key="sel_t")
            url_target = opts_t[sel_label]
        else:
            url_target = st.text_input("URL do Vídeo:", placeholder="https://www.youtube.com/watch?v=...")

    with col_t2:
        export_format = st.selectbox("Formato de Exportação:", options=["srt", "vtt", "txt", "md", "json"], index=0)

    if st.button("📥 Extrair / Baixar Arquivo", type="primary", use_container_width=True):
        if not url_target:
            st.error("Informe a URL do vídeo.")
        else:
            with st.spinner(f"Gerando exportação no formato {export_format.upper()}..."):
                try:
                    file_path = pipeline.export(url=url_target, format_type=export_format)
                    if file_path and Path(file_path).exists():
                        content_bytes = Path(file_path).read_bytes()
                        st.success(f"✓ Transcrição gerada com sucesso: `{Path(file_path).name}`")
                        st.download_button(
                            label=f"⬇️ Baixar Arquivo ({export_format.upper()})",
                            data=content_bytes,
                            file_name=Path(file_path).name,
                            mime="application/octet-stream",
                            use_container_width=True
                        )
                    else:
                        st.error("Não foi possível gerar o arquivo de exportação.")
                except Exception as e:
                    st.error(f"Erro na exportação: {e}")


# ==============================================================================
# 5. MÉTRICAS & VISUALIZAÇÃO DE DADOS
# ==============================================================================
elif menu_choice == "📊 Métricas & Analytics":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>📊</span> Analytics Executivo & Monitoramento
        </div>
        <div class="dashboard-subtitle">
            Indicadores de performance, volume de ingestão e distribuição da base vetorial.
        </div>
    </div>
    """, unsafe_allow_html=True)

    lib_stats = library.get_stats()
    vs_stats = pipeline.vectorstore.get_collection_stats()
    all_videos = library.list_videos(limit=500)

    total_videos = lib_stats.get("total_videos", 0)
    total_chunks = vs_stats.get("total_chunks", 0)
    total_seconds = sum(v.get("duration", 0) or 0 for v in all_videos)
    total_hours = total_seconds / 3600.0 if total_seconds > 0 else 0.0

    chat_sessions_count = 0
    try:
        with library._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM chat_sessions")
            chat_sessions_count = cursor.fetchone()[0]
    except Exception:
        chat_sessions_count = 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Vídeos Ingeridos</div>
            <div class="kpi-value">{total_videos}</div>
            <span class="kpi-badge badge-emerald">● SQLite Ativo</span>
        </div>
        """, unsafe_allow_html=True)

    with c2:
        hours_display = f"{total_hours:.1f}h" if total_hours >= 1 else f"{int(total_seconds // 60)} min"
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Tempo Analisado</div>
            <div class="kpi-value">{hours_display}</div>
            <span class="kpi-badge badge-cyan">● {int(total_seconds)}s áudio</span>
        </div>
        """, unsafe_allow_html=True)

    with c3:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Fragmentos Vetoriais</div>
            <div class="kpi-value">{total_chunks}</div>
            <span class="kpi-badge badge-indigo">● ChromaDB MMR</span>
        </div>
        """, unsafe_allow_html=True)

    with c4:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Sessões RAG</div>
            <div class="kpi-value">{chat_sessions_count}</div>
            <span class="kpi-badge badge-amber">● Histórico de Chats</span>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    g1, g2 = st.columns([1.5, 1])
    with g1:
        st.markdown("#### 📈 Formatos Mais Utilizados")
        by_format = lib_stats.get("total_by_format", {})
        if by_format and HAS_PLOTLY:
            df_formats = [{"Formato": k or "summary", "Contagem": v} for k, v in by_format.items()]
            fig = px.bar(
                df_formats,
                x="Formato",
                y="Contagem",
                color="Formato",
                color_discrete_sequence=["#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#8b5cf6"],
                template="plotly_dark"
            )
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=20, r=20, t=20, b=20),
                showlegend=False,
                height=280
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Nenhum dado estatístico disponível ainda.")

    with g2:
        st.markdown("#### 🌐 Origem das Mídias")
        by_platform = lib_stats.get("total_by_platform", {})
        if by_platform and HAS_PLOTLY:
            labels = list(by_platform.keys())
            values = list(by_platform.values())
            fig_pie = go.Figure(data=[go.Pie(
                labels=labels,
                values=values,
                hole=.55,
                marker=dict(colors=["#ef4444", "#3b82f6", "#10b981", "#8b5cf6"])
            )])
            fig_pie.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                template="plotly_dark",
                margin=dict(l=10, r=10, t=10, b=10),
                height=280
            )
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("Aguardando ingestão de mídias.")


# ==============================================================================
# 6. EXPLORER VETORIAL (TESTADOR DE BUSCA MMR)
# ==============================================================================
elif menu_choice == "🔍 Explorer Vetorial":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>🔍</span> Explorer Vetorial & Busca Semântica
        </div>
        <div class="dashboard-subtitle">
            Teste buscas semânticas diretamente contra a base ChromaDB e inspecione os scores de relevância.
        </div>
    </div>
    """, unsafe_allow_html=True)

    q_col1, q_col2 = st.columns([3, 1])
    with q_col1:
        query_text = st.text_input("Consulta Semântica:", placeholder="Ex: O que o vídeo fala sobre infraestrutura?")
    with q_col2:
        all_vids_list = library.list_videos()
        vid_options = ["Todos os Vídeos"] + [f"{v['video_id']} - {v.get('title', '')[:30]}" for v in all_vids_list]
        selected_vid_opt = st.selectbox("Filtrar Vídeo:", options=vid_options)

    filter_vid_id = None
    if selected_vid_opt != "Todos os Vídeos":
        filter_vid_id = selected_vid_opt.split(" - ")[0].strip()

    if st.button("🔎 Buscar Chunks no ChromaDB", type="primary", use_container_width=True):
        if not query_text.strip():
            st.warning("Digite uma pergunta ou termo de busca.")
        else:
            with st.spinner("Buscando no ChromaDB via MMR..."):
                try:
                    chunks = pipeline.vectorstore.search(query=query_text, video_id=filter_vid_id, k=5)
                    if not chunks:
                        st.info("Nenhum fragmento encontrado.")
                    else:
                        st.success(f"Encontrados {len(chunks)} blocos relevantes!")
                        for i, chk in enumerate(chunks, 1):
                            time_str = format_timestamp(chk.start_time)
                            yt_link = create_youtube_link(chk.video_id, chk.start_time)
                            
                            st.markdown(f"""
                            <div class="video-card">
                                <div style="display: flex; justify-content: space-between;">
                                    <strong>Resultado #{i} — Timestamp: [{time_str}]</strong>
                                    <a href="{yt_link}" target="_blank" style="color: #6366f1; text-decoration: none; font-weight: 600;">Abrir no YouTube ↗</a>
                                </div>
                                <p style="margin-top: 8px; color: #cbd5e1; font-size: 14px; line-height: 1.5;">{chk.text}</p>
                                <div style="font-size: 12px; color: #64748b;">
                                    <span>Vídeo ID: <code>{chk.video_id}</code></span> · <span>Índice: {chk.chunk_index}</span>
                                </div>
                            </div>
                            """, unsafe_allow_html=True)
                except Exception as e:
                    st.error(f"Erro na busca: {e}")


# ==============================================================================
# 7. DIAGNÓSTICO & SAÚDE DO SISTEMA
# ==============================================================================
elif menu_choice == "⚙️ Diagnóstico & Sistema":
    st.markdown("""
    <div class="dashboard-header">
        <div class="dashboard-title">
            <span>⚙️</span> Diagnóstico de Infraestrutura & Configuração
        </div>
        <div class="dashboard-subtitle">
            Monitore o uso de armazenamento em disco, conexão do Ollama e parâmetros de inteligência artificial.
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_d1, col_d2 = st.columns(2)

    with col_d1:
        st.markdown("#### 📁 Armazenamento Local no Disco")
        dirs_to_check = {
            "Downloads (vídeo/áudio temporários)": config.downloads_dir,
            "Transcrições e Análises Markdown": config.transcripts_dir,
            "ChromaDB (Embeddings Persistentes)": config.chromadb_dir,
            "Cache SHA-256 de Transcrições": config.cache_dir,
            "Quadros Extraídos (Visual/OCR)": Path("data/frames"),
        }

        for label, d_path in dirs_to_check.items():
            path_obj = Path(d_path)
            total_size_bytes = 0
            file_count = 0
            if path_obj.exists():
                for f in path_obj.rglob("*"):
                    if f.is_file():
                        total_size_bytes += f.stat().st_size
                        file_count += 1
            
            size_mb = total_size_bytes / (1024 * 1024)
            st.markdown(f"""
            <div style="background: #111622; border: 1px solid rgba(255,255,255,0.07); padding: 12px 16px; border-radius: 8px; margin-bottom: 8px;">
                <div style="display: flex; justify-content: space-between;">
                    <strong>{label}</strong>
                    <span style="font-weight: 600; color: #38bdf8;">{size_mb:.2f} MB</span>
                </div>
                <div style="font-size: 12px; color: #64748b; margin-top: 4px;">
                    Caminho: <code>{d_path}</code> · {file_count} arquivos
                </div>
            </div>
            """, unsafe_allow_html=True)

    with col_d2:
        st.markdown("#### 🤖 Configuração de Modelos IA")
        st.write({
            "Ollama Host": config.ollama_base_url,
            "Modelo Principal": config.ollama_model,
            "Modelo Embeddings": config.ollama_embed_model,
            "Whisper Modelo": config.whisper_model,
            "Whisper Dispositivo": config.whisper_device,
            "Idioma Padrão": config.default_language,
        })
        
        st.markdown("---")
        st.markdown("#### 🌐 Documentação Interativa da API")
        st.caption("A API FastAPI também está pronta para ser consumida por fluxos do n8n ou outros agentes:")
        st.markdown("[Abrir Swagger UI (/docs)](http://localhost:8000/docs)")
