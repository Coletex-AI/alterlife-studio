"""
Módulo de configuração do TVideo e modelos de dados principais.
"""

from typing import Optional
from pathlib import Path
import hashlib
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

class TVideoConfig(BaseSettings):
    """Configurações globais para o TVideo."""
    # Directories
    data_dir: Path = Field(default=Path('data'))
    downloads_dir: Path = Field(default=Path('data/downloads'))
    transcripts_dir: Path = Field(default=Path('data/transcripts'))
    chromadb_dir: Path = Field(default=Path('data/chromadb'))
    cache_dir: Path = Field(default=Path('data/cache'))
    
    # Ollama
    ollama_base_url: str = 'http://localhost:11434'
    ollama_model: str = 'llama3.2'
    ollama_embed_model: str = 'nomic-embed-text'
    
    # Transcription
    whisper_model: str = 'base'  # tiny, base, small, medium, large-v3
    whisper_device: str = 'auto'  # auto, cpu, cuda
    whisper_compute_type: str = 'int8'
    prefer_subtitles: bool = True  # Try existing subtitles first
    subtitle_languages: list[str] = ['pt', 'en', 'es']
    
    # Chunking
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    # Output
    default_format: str = 'summary'
    default_language: str = 'pt-BR'
    
    model_config = {'env_prefix': 'TVIDEO_', 'env_file': '.env'}
    
    def ensure_dirs(self):
        """Garante que todos os diretórios necessários existem."""
        for d in [self.data_dir, self.downloads_dir, self.transcripts_dir, self.chromadb_dir, self.cache_dir]:
            d.mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def cache_key(url: str, **params) -> str:
        """Gera uma chave de cache baseada na URL e parâmetros adicionais."""
        key = f'{url}|' + '|'.join(f'{k}={v}' for k, v in sorted(params.items()))
        return hashlib.sha256(key.encode()).hexdigest()

config = TVideoConfig()

class VideoMetadata(BaseModel):
    """Metadados de um vídeo processado."""
    video_id: str
    title: str
    url: str
    duration: float = 0.0  # seconds
    author: str = ''
    platform: str = 'youtube'
    thumbnail_url: str = ''
    description: str = ''
    upload_date: str = ''

class TranscriptSegment(BaseModel):
    """Um segmento da transcrição do vídeo."""
    text: str
    start: float  # seconds
    end: float  # seconds
    speaker: Optional[str] = None

class Transcript(BaseModel):
    """A transcrição completa de um vídeo."""
    segments: list[TranscriptSegment]
    language: str = ''
    source: str = ''  # 'subtitle', 'whisper', 'cache'
    full_text: str = ''
    
    def to_timestamped_text(self) -> str:
        """Converte a transcrição para um formato de texto com timestamps."""
        lines = []
        for seg in self.segments:
            mm, ss = divmod(int(seg.start), 60)
            lines.append(f'[{mm:02d}:{ss:02d}] {seg.text}')
        return '\n'.join(lines)

class Chunk(BaseModel):
    """Um fragmento de texto extraído do vídeo para indexação."""
    text: str
    start_time: float
    end_time: float
    video_id: str
    chunk_index: int
    metadata: dict = {}

class ProcessResult(BaseModel):
    """O resultado do processamento de um vídeo."""
    metadata: VideoMetadata
    transcript: Transcript
    chunks: list[Chunk] = []
    output: str = ''
    output_format: str = ''
    output_path: str = ''
