import streamlit as st
import os
import requests
from pathlib import Path

# Configuração da página - DEVE ser o primeiro comando Streamlit
st.set_page_config(page_title='TVideo', page_icon='🎬', layout='wide')

from tvideo.config import config, VideoMetadata, Transcript, ProcessResult
from tvideo.core.pipeline import TVideoPipeline
from tvideo.output.formatter import list_formats

@st.cache_resource
def get_pipeline():
    return TVideoPipeline()

pipeline = get_pipeline()

def check_ollama():
    try:
        # Verifica se o endpoint base do Ollama está respondendo
        base_url = getattr(config, 'OLLAMA_BASE_URL', 'http://localhost:11434')
        response = requests.get(base_url, timeout=2)
        return response.status_code == 200
    except:
        return False

# CSS Personalizado
st.markdown("""
<style>
    .stButton>button {
        width: 100%;
        border-radius: 5px;
    }
    .stAlert {
        border-radius: 5px;
    }
</style>
""", unsafe_allow_html=True)

# Inicialização do Session State
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "last_url" not in st.session_state:
    st.session_state.last_url = ""

# ================= SIDEBAR =================
with st.sidebar:
    st.title("🎬 TVideo")
    st.markdown("Processamento Inteligente de Vídeos com IA")
    
    with st.expander("⚙️ Configurações", expanded=False):
        ollama_model = getattr(config, 'OLLAMA_MODEL', 'llama2')
        st.text_input("Modelo Ollama", value=ollama_model)
        st.selectbox("Modelo Whisper", ["tiny", "base", "small", "medium", "large", "large-v2", "large-v3"], index=2)
        st.selectbox("Idioma de Preferência", ["pt-BR", "en-US", "es-ES", "auto"])
        
    st.markdown("### 📊 Status")
    
    ollama_ok = check_ollama()
    if ollama_ok:
        st.success("🟢 Ollama Conectado")
    else:
        st.error("🔴 Ollama Desconectado")
        
    try:
        if hasattr(pipeline, 'vectorstore') and pipeline.vectorstore:
            stats = pipeline.vectorstore.get_collection_stats()
            total_vids = stats.get("total_videos", 0)
        else:
            total_vids = 0
    except:
        try:
            total_vids = len(pipeline.vectorstore.list_videos())
        except:
            total_vids = 0
            
    st.metric("Vídeos Indexados", total_vids)
    
    st.markdown("---")
    st.markdown("### ℹ️ Sobre")
    st.info("O TVideo extrai conhecimento de vídeos do YouTube, gerando resumos e permitindo interações RAG usando modelos de linguagem locais.")

# ================= TABS =================
tab1, tab2, tab3, tab4 = st.tabs(["🎬 Processar Vídeo", "💬 Chat RAG", "📝 Transcrição", "📊 Biblioteca"])

# TAB 1: Processar Vídeo
with tab1:
    st.header("Processar Novo Vídeo")
    
    url_input = st.text_input("URL do Vídeo (YouTube)", value=st.session_state.last_url, placeholder="https://www.youtube.com/watch?v=...")
    
    try:
        formats = list_formats()
        if formats and isinstance(formats[0], dict) and 'name' in formats[0]:
            format_options = {f['name']: f.get('description', f['name']) for f in formats}
        else:
            format_options = {f: str(f) for f in formats}
    except Exception:
        format_options = {"summary": "Resumo", "detailed": "Detalhado", "mindmap": "Mapa Mental"}
    
    col1, col2, col3 = st.columns(3)
    with col1:
        selected_format = st.selectbox("Formato de Saída", options=list(format_options.keys()), format_func=lambda x: f"{x} - {format_options.get(x, x)}")
    with col2:
        language = st.selectbox("Idioma de Processamento", ["auto", "pt-BR", "en-US", "es-ES"])
    with col3:
        force_reprocess = st.checkbox("Forçar Reprocessamento", help="Baixa e processa o vídeo novamente, ignorando o cache.")
        skip_rag = st.checkbox("Pular Indexação RAG", help="Não indexa o vídeo para uso no Chat.")
        
    if st.button("🚀 Processar", type="primary"):
        if url_input:
            st.session_state.last_url = url_input
            with st.spinner("Processando vídeo... Isso pode levar alguns minutos dependendo do tamanho do vídeo e do modelo."):
                try:
                    lang_param = language if language != "auto" else None
                    result = pipeline.process(
                        url=url_input,
                        format_type=selected_format,
                        language=lang_param,
                        force_reprocess=force_reprocess,
                        skip_rag=skip_rag
                    )
                    
                    st.success("✅ Vídeo processado com sucesso!")
                    
                    col_vid, col_meta = st.columns([1, 1])
                    
                    with col_vid:
                        st.video(url_input)
                        
                    with col_meta:
                        with st.expander("📋 Metadados do Vídeo", expanded=True):
                            st.write(f"**Título:** {result.metadata.title}")
                            st.write(f"**Canal/Autor:** {result.metadata.author}")
                            
                            duration_min = result.metadata.duration // 60
                            duration_sec = result.metadata.duration % 60
                            st.write(f"**Duração:** {duration_min}m {duration_sec}s")
                            st.write(f"**Plataforma:** {result.metadata.platform}")
                            
                    st.markdown("### 📝 Resultado Gerado")
                    with st.container(border=True):
                        st.markdown(result.output)
                        
                    st.download_button(
                        label="⬇️ Baixar Resultado (.md)",
                        data=result.output,
                        file_name=f"{result.metadata.video_id}_{selected_format}.md",
                        mime="text/markdown",
                        use_container_width=True
                    )
                except Exception as e:
                    st.error(f"❌ Erro ao processar o vídeo: {str(e)}")
        else:
            st.warning("⚠️ Por favor, insira uma URL válida.")

# TAB 2: Chat RAG
with tab2:
    st.header("Chat de Perguntas e Respostas (RAG)")
    st.write("Faça perguntas sobre os vídeos que você já processou.")
    
    chat_url = st.text_input("Focar em um vídeo específico (URL opcional)", value=st.session_state.last_url, key="chat_url")
    
    col1, col2 = st.columns([4, 1])
    with col2:
        if st.button("🗑️ Limpar Chat"):
            st.session_state.chat_history = []
            st.rerun()
            
    # Container for chat messages
    chat_container = st.container(height=500)
    
    with chat_container:
        if not st.session_state.chat_history:
            st.info("👋 Olá! Sou o assistente do TVideo. Pergunte-me qualquer coisa sobre seus vídeos indexados.")
            
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                
    if prompt := st.chat_input("Ex: Qual é o resumo do vídeo?"):
        if chat_url:
            st.session_state.last_url = chat_url
            
        # Add user message
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"):
                st.markdown(prompt)
                
            with st.chat_message("assistant"):
                with st.spinner("Buscando informações e pensando..."):
                    try:
                        response = pipeline.chat(url=chat_url if chat_url else None, question=prompt)
                        answer = response.get("answer", "Desculpe, não consegui formular uma resposta.")
                        sources = response.get("sources", [])
                        
                        st.markdown(answer)
                        
                        if sources:
                            st.divider()
                            st.write("**Fontes Consultadas:**")
                            for idx, src in enumerate(sources):
                                time_str = src.get('time', 'N/A')
                                link = src.get('link', '#')
                                text_snippet = src.get('text', '')[:100] + '...' if src.get('text') else ''
                                
                                st.markdown(f"{idx+1}. [{time_str}]({link}) - _{text_snippet}_")
                                
                        # Salva a resposta completa no histórico
                        history_content = answer
                        if sources:
                            history_content += "\n\n**Fontes Consultadas:**\n"
                            for idx, src in enumerate(sources):
                                time_str = src.get('time', 'N/A')
                                link = src.get('link', '#')
                                history_content += f"- [{time_str}]({link})\n"
                                
                        st.session_state.chat_history.append({"role": "assistant", "content": history_content})
                        
                    except Exception as e:
                        error_msg = f"❌ Ocorreu um erro ao consultar: {str(e)}"
                        st.error(error_msg)
                        st.session_state.chat_history.append({"role": "assistant", "content": error_msg})

# TAB 3: Transcrição
with tab3:
    st.header("Extrair Transcrição Bruta")
    
    trans_url = st.text_input("URL do Vídeo", value=st.session_state.last_url, key="trans_url_input")
    
    col1, col2 = st.columns(2)
    with col1:
        export_format = st.selectbox("Formato de Exportação", ["md", "srt", "vtt", "txt", "json"])
    
    if st.button("📄 Extrair e Exportar Transcrição", type="primary"):
        if trans_url:
            st.session_state.last_url = trans_url
            with st.spinner(f"Extraindo transcrição e formatando como {export_format}..."):
                try:
                    export_path = pipeline.export(url=trans_url, format_type=export_format)
                    
                    st.success(f"✅ Transcrição exportada com sucesso!")
                    st.info(f"Salvo em: `{export_path}`")
                    
                    try:
                        with open(export_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            
                        st.text_area("Pré-visualização da Transcrição", value=content, height=400)
                        
                        st.download_button(
                            label=f"⬇️ Baixar Arquivo .{export_format}",
                            data=content,
                            file_name=Path(export_path).name,
                            mime="text/plain",
                            use_container_width=True
                        )
                    except Exception as file_e:
                        st.warning(f"O arquivo foi gerado, mas não pôde ser lido para pré-visualização. {file_e}")
                        
                except Exception as e:
                    st.error(f"❌ Erro ao extrair transcrição: {str(e)}")
        else:
            st.warning("⚠️ Insira uma URL válida.")

# TAB 4: Biblioteca
with tab4:
    st.header("Biblioteca de Vídeos Indexados")
    st.write("Gerencie os vídeos que estão salvos na base de conhecimento (VectorStore).")
    
    try:
        try:
            stats = pipeline.vectorstore.get_collection_stats()
            videos = pipeline.vectorstore.list_videos()
        except:
            videos = []
            stats = {"total_videos": 0, "total_chunks": 0}
            try:
                videos = pipeline.vectorstore.list_videos()
                stats["total_videos"] = len(videos)
            except:
                pass
                
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total de Vídeos Indexados", stats.get("total_videos", len(videos)))
        with col2:
            st.metric("Total de Chunks (Trechos RAG)", stats.get("total_chunks", "N/A"))
            
        st.divider()
        st.subheader("Vídeos na Base")
        
        if not videos:
            st.info("Sua biblioteca está vazia. Processe alguns vídeos na aba 'Processar Vídeo'!")
        else:
            for video_id in videos:
                with st.container(border=True):
                    col_info, col_del = st.columns([5, 1])
                    with col_info:
                        st.write(f"🎥 **ID do Vídeo:** `{video_id}`")
                        st.markdown(f"[Assistir no YouTube](https://youtube.com/watch?v={video_id})")
                    with col_del:
                        if st.button("🗑️ Deletar", key=f"del_{video_id}"):
                            try:
                                if hasattr(pipeline.vectorstore, "delete_video"):
                                    pipeline.vectorstore.delete_video(video_id)
                                    st.success(f"Vídeo {video_id} deletado com sucesso!")
                                    st.rerun()
                                else:
                                    st.warning("Método delete_video não implementado no VectorStore.")
                            except Exception as e:
                                st.error(f"Erro ao deletar: {e}")
                                
        if st.button("🔄 Atualizar Biblioteca"):
            st.rerun()
            
    except Exception as e:
        st.error(f"❌ Erro ao carregar a biblioteca: {str(e)}")
        st.info("Certifique-se de que o ChromaDB ou o VectorStore está rodando corretamente.")
