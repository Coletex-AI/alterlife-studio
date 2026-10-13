import logging
from typing import List, Optional, Any
try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None

logger = logging.getLogger(__name__)

class Embedder:
    _model: Optional[Any] = None
    _model_name: str = 'sentence-transformers/all-MiniLM-L6-v2'

    @classmethod
    def _get_model(cls):
        if cls._model is None:
            if SentenceTransformer is None:
                raise ImportError("O pacote sentence-transformers não está instalado. Instale-o com `pip install sentence-transformers`.")
            logger.info(f"Carregando modelo de embeddings: {cls._model_name}")
            cls._model = SentenceTransformer(cls._model_name)
        return cls._model

def get_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Gera embeddings para uma lista de textos usando sentence-transformers.
    
    Args:
        texts (List[str]): Lista de textos para processar.
        
    Returns:
        List[List[float]]: Lista de embeddings (vetores).
    """
    if not texts:
        return []
    
    try:
        model = Embedder._get_model()
        embeddings = model.encode(texts, batch_size=32, show_progress_bar=False)
        return embeddings.tolist()
    except Exception as e:
        logger.error(f"Erro ao gerar embeddings: {e}")
        raise

def get_embedding(text: str) -> List[float]:
    """
    Gera embedding para um único texto.
    
    Args:
        text (str): Texto para processar.
        
    Returns:
        List[float]: Embedding do texto.
    """
    embeddings = get_embeddings([text])
    return embeddings[0] if embeddings else []

def get_ollama_embeddings(texts: List[str], model: str = None) -> List[List[float]]:
    """
    Gera embeddings usando Ollama como alternativa.
    
    Args:
        texts (List[str]): Textos para gerar embeddings.
        model (str, optional): Modelo a usar no Ollama.
        
    Returns:
        List[List[float]]: Vetores de embeddings.
    """
    import requests
    from tvideo.config import config
    
    ollama_url = getattr(config, 'ollama_base_url', 'http://localhost:11434')
    embed_model = model or getattr(config, 'ollama_embed_model', 'nomic-embed-text')
    
    embeddings = []
    for text in texts:
        try:
            response = requests.post(f"{ollama_url}/api/embeddings", json={
                "model": embed_model,
                "prompt": text
            })
            response.raise_for_status()
            data = response.json()
            embeddings.append(data.get("embedding", []))
        except Exception as e:
            logger.error(f"Erro ao gerar embedding com Ollama para texto: {e}")
            embeddings.append([])
            
    return embeddings
