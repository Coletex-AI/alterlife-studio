import json
import logging
from pathlib import Path
from tvideo.config import Chunk
from tvideo.core.llm import LLMClient
from tvideo.core.vectorstore import VideoVectorStore
from tvideo.output.markdown import create_youtube_link, format_timestamp
from tvideo.rag.timestamps import add_youtube_links_to_text, find_best_timestamp

logger = logging.getLogger(__name__)

class ChatSession:
    """Sessão de chat RAG com histórico de conversas."""
    
    def __init__(self, video_id: str, video_url: str, vectorstore: VideoVectorStore, llm: LLMClient):
        self.video_id = video_id
        self.video_url = video_url
        self.vectorstore = vectorstore
        self.llm = llm
        self.history: list[dict] = []  # {'role': 'user'|'assistant', 'content': str, 'sources': list}
    
    def ask(self, question: str) -> dict:
        """Faz uma pergunta com contexto do vídeo e histórico da conversa."""
        try:
            # 2. Search relevant chunks from vectorstore
            chunks = self.vectorstore.search(query=question, video_id=self.video_id, k=5)
            
            # 3. Build context with timestamps
            context_parts = []
            for chunk in chunks:
                time_str = format_timestamp(chunk.start_time)
                context_parts.append(f"[{time_str}] (start={chunk.start_time}s) {chunk.text}")
            
            context_str = "\n".join(context_parts)
            
            # 4. Include last 4 messages of history for conversational context
            history_context = ""
            if self.history:
                recent_history = self.history[-4:]
                hist_parts = [f"{msg['role'].capitalize()}: {msg['content']}" for msg in recent_history]
                history_context = "\n".join(hist_parts)
                context_str = f"Histórico Recente:\n{history_context}\n\nContexto do Vídeo:\n{context_str}"

            # 5. Query LLM with full context
            # We assume llm.answer_with_context returns a dict or object with answer and maybe other fields
            response_data = self.llm.answer_with_context(question=question, context=context_str)
            
            answer_text = response_data.get('answer', str(response_data)) if isinstance(response_data, dict) else str(response_data)
            
            # 6. Parse response and extract timestamp references / best timestamp
            best_time = find_best_timestamp(chunks, answer_text)
            youtube_links = []
            if best_time >= 0:
                youtube_links.append(create_youtube_link(self.video_url, best_time))
            
            answer_with_links = add_youtube_links_to_text(answer_text, self.video_id)
            
            sources = [{"text": c.text, "start_time": c.start_time, "end_time": c.end_time} for c in chunks]
            
            # 7. Add response to history
            self.history.append({'role': 'user', 'content': question})
            self.history.append({'role': 'assistant', 'content': answer_with_links, 'sources': sources})
            
            # 8. Return dict
            return {
                'answer': answer_with_links,
                'sources': sources,
                'youtube_links': youtube_links
            }
        except Exception as e:
            logger.error(f"Erro ao processar a pergunta: {e}")
            return {
                'answer': f"Desculpe, ocorreu um erro: {str(e)}",
                'sources': [],
                'youtube_links': []
            }
    
    def get_history(self) -> list[dict]:
        """Retorna o histórico de mensagens."""
        return self.history
    
    def clear_history(self) -> None:
        """Limpa o histórico de conversas."""
        self.history = []
    
    def export_chat(self, output_path: str) -> Path:
        """Exporta o histórico de chat como Markdown."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(f"# Chat Histórico - Vídeo {self.video_id}\n\n")
            for msg in self.history:
                role = "Você" if msg['role'] == 'user' else "Assistente"
                f.write(f"**{role}:**\n")
                f.write(f"{msg['content']}\n\n")
                if msg.get('sources'):
                    f.write("*Fontes usadas:*\n")
                    for src in msg['sources']:
                        f.write(f"- [{format_timestamp(src['start_time'])}] {src['text'][:100]}...\n")
                    f.write("\n")
                f.write("---\n\n")
        
        return path
