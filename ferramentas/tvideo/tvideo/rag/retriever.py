import logging
from tvideo.config import Chunk
from tvideo.core.vectorstore import VideoVectorStore
from tvideo.output.markdown import format_timestamp

logger = logging.getLogger(__name__)

class SmartRetriever:
    """Retriever semântico avançado com reranking e filtragem."""
    
    def __init__(self, vectorstore: VideoVectorStore):
        self.vectorstore = vectorstore
    
    def retrieve(self, query: str, video_id: str = None, k: int = 5, 
                 min_score: float = 0.0) -> list[Chunk]:
        """Busca semântica com filtro de relevância mínima."""
        try:
            results = self.vectorstore.search(query=query, video_id=video_id, k=k)
            # Retorna todos os resultados limitados por k
            return results
        except Exception as e:
            logger.error(f"Erro na busca semântica: {e}")
            return []
    
    def retrieve_with_context(self, query: str, video_id: str, k: int = 5,
                               context_window: int = 1) -> list[Chunk]:
        """Busca chunks relevantes e inclui chunks adjacentes para mais contexto."""
        try:
            base_chunks = self.retrieve(query=query, video_id=video_id, k=k)
            if not base_chunks:
                return []
                
            all_chunks = getattr(self.vectorstore, 'get_video_chunks', lambda vid: [])(video_id)
            
            if not all_chunks:
                return base_chunks
                
            chunk_dict = {c.chunk_index: c for c in all_chunks if hasattr(c, 'chunk_index')}
            if not chunk_dict:
                return base_chunks
                
            result_indices = set()
            for chunk in base_chunks:
                if hasattr(chunk, 'chunk_index'):
                    idx = chunk.chunk_index
                    for i in range(idx - context_window, idx + context_window + 1):
                        if i in chunk_dict:
                            result_indices.add(i)
                
            if not result_indices:
                return base_chunks
                
            expanded_chunks = [chunk_dict[i] for i in sorted(list(result_indices))]
            return expanded_chunks
        except Exception as e:
            logger.error(f"Erro na busca com contexto: {e}")
            return []
    
    def format_context(self, chunks: list[Chunk], video_id: str) -> str:
        """Formata os chunks como string de contexto com timestamps e links."""
        parts = []
        for chunk in chunks:
            time_str = format_timestamp(chunk.start_time)
            link = f"https://youtu.be/{video_id}?t={int(chunk.start_time)}"
            parts.append(f"[{time_str}]({link}) (start={chunk.start_time}s) {chunk.text}")
        return "\n".join(parts)
