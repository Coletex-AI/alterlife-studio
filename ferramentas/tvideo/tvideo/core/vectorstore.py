import logging
import os
from typing import List, Dict, Any, Optional
import chromadb
import numpy as np

from tvideo.config import config, Chunk
from tvideo.core.embedder import get_embeddings

logger = logging.getLogger(__name__)

class VideoVectorStore:
    """
    Gerenciador de armazenamento vetorial ChromaDB com persistência.
    """
    
    def __init__(self, persist_dir: Optional[str] = None):
        """
        Inicializa o ChromaDB com suporte à persistência.
        
        Args:
            persist_dir (str, optional): Diretório para salvar os dados.
        """
        self.persist_dir = persist_dir or getattr(config, 'chroma_persist_dir', './chroma_db')
        os.makedirs(self.persist_dir, exist_ok=True)
        
        try:
            self.client = chromadb.PersistentClient(path=self.persist_dir)
            self.collection = self.client.get_or_create_collection(
                name="tvideo_chunks",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info(f"VectorStore inicializado no diretório: {self.persist_dir}")
        except Exception as e:
            logger.error(f"Falha ao inicializar ChromaDB: {e}")
            raise

    def add_chunks(self, chunks: List[Chunk], embeddings: Optional[List[List[float]]] = None) -> None:
        """
        Adiciona os chunks de vídeo à base de dados vetorial.
        
        Args:
            chunks (List[Chunk]): Lista de chunks para adicionar.
            embeddings (List[List[float]], optional): Vetores pré-computados. Se não fornecidos, serão gerados.
        """
        if not chunks:
            return

        if embeddings is None:
            logger.info("Gerando embeddings para os chunks...")
            texts = [chunk.text for chunk in chunks]
            embeddings = get_embeddings(texts)
            
        if len(chunks) != len(embeddings):
            raise ValueError(f"O número de chunks ({len(chunks)}) não corresponde ao número de embeddings ({len(embeddings)})")

        ids = []
        documents = []
        metadatas = []
        
        for chunk in chunks:
            chunk_id = f"{chunk.video_id}_{chunk.chunk_index}"
            ids.append(chunk_id)
            documents.append(chunk.text)
            
            meta = {
                "video_id": chunk.video_id,
                "start_time": chunk.start_time,
                "end_time": chunk.end_time,
                "chunk_index": chunk.chunk_index
            }
            if chunk.metadata:
                for k, v in chunk.metadata.items():
                    if isinstance(v, (str, int, float, bool)):
                        meta[k] = v
                    else:
                        meta[k] = str(v)
            metadatas.append(meta)

        try:
            self.collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            logger.info(f"Adicionados {len(chunks)} chunks para a coleção com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao inserir chunks no ChromaDB: {e}")
            raise

    def search(self, query: str, video_id: Optional[str] = None, k: int = 5) -> List[Chunk]:
        """
        Busca semântica usando MMR (Maximal Marginal Relevance) para promover diversidade.
        
        Args:
            query (str): Texto da busca.
            video_id (str, optional): Filtrar por ID de vídeo.
            k (int): Número de resultados a retornar.
            
        Returns:
            List[Chunk]: Chunks relevantes encontrados.
        """
        try:
            query_embedding = get_embeddings([query])[0]
            
            where_clause = {"video_id": video_id} if video_id else None
            
            fetch_k = min(k * 2, 20)
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=fetch_k,
                where=where_clause,
                include=["documents", "metadatas", "embeddings"]
            )
            
            if not results['documents'] or not results['documents'][0]:
                return []
                
            docs = results['documents'][0]
            metas = results['metadatas'][0]
            embs = results['embeddings'][0]
            
            def cosine_similarity(a, b):
                return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
            
            mmr_indices = []
            if len(docs) > 0:
                mmr_indices.append(0)
                while len(mmr_indices) < min(k, len(docs)):
                    best_score = -float('inf')
                    best_idx = -1
                    for i in range(len(docs)):
                        if i in mmr_indices:
                            continue
                        sim_to_query = cosine_similarity(query_embedding, embs[i])
                        sim_to_selected = max([cosine_similarity(embs[i], embs[j]) for j in mmr_indices])
                        
                        lambda_param = 0.5
                        mmr_score = lambda_param * sim_to_query - (1 - lambda_param) * sim_to_selected
                        
                        if mmr_score > best_score:
                            best_score = mmr_score
                            best_idx = i
                    if best_idx != -1:
                        mmr_indices.append(best_idx)
            
            ret_chunks = []
            for idx in mmr_indices:
                meta = metas[idx]
                chunk = Chunk(
                    text=docs[idx],
                    start_time=meta.get("start_time", 0.0),
                    end_time=meta.get("end_time", 0.0),
                    video_id=meta.get("video_id", ""),
                    chunk_index=meta.get("chunk_index", 0),
                    metadata={k_m: v_m for k_m, v_m in meta.items() if k_m not in ["start_time", "end_time", "video_id", "chunk_index"]}
                )
                ret_chunks.append(chunk)
                
            return ret_chunks
        except Exception as e:
            logger.error(f"Erro na busca: {e}")
            return []

    def video_exists(self, video_id: str) -> bool:
        """
        Verifica se um vídeo já está indexado na coleção.
        
        Args:
            video_id (str): ID do vídeo a verificar.
            
        Returns:
            bool: Verdadeiro se existir pelo menos um chunk do vídeo.
        """
        try:
            results = self.collection.get(
                where={"video_id": video_id},
                limit=1,
                include=["metadatas"]
            )
            return len(results.get("ids", [])) > 0
        except Exception as e:
            logger.error(f"Erro ao verificar se o vídeo existe: {e}")
            return False

    def delete_video(self, video_id: str) -> None:
        """
        Remove todos os chunks de um vídeo da coleção.
        
        Args:
            video_id (str): ID do vídeo.
        """
        try:
            self.collection.delete(where={"video_id": video_id})
            logger.info(f"Vídeo {video_id} removido da coleção com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao deletar o vídeo {video_id}: {e}")

    def list_videos(self) -> List[str]:
        """
        Lista todos os IDs de vídeos únicos indexados na coleção.
        
        Returns:
            List[str]: Lista de IDs de vídeos.
        """
        try:
            results = self.collection.get(include=["metadatas"])
            videos = set()
            for meta in results.get("metadatas", []):
                if meta and "video_id" in meta:
                    videos.add(meta["video_id"])
            return list(videos)
        except Exception as e:
            logger.error(f"Erro ao listar vídeos: {e}")
            return []

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Retorna estatísticas da coleção de vetores.
        
        Returns:
            Dict[str, Any]: Estatísticas contendo total de documentos e número de vídeos.
        """
        try:
            count = self.collection.count()
            videos = self.list_videos()
            return {
                "total_chunks": count,
                "total_videos": len(videos)
            }
        except Exception as e:
            logger.error(f"Erro ao obter estatísticas da coleção: {e}")
            return {}
