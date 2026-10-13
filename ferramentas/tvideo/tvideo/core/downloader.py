import os
import re
import logging
from pathlib import Path
from typing import Optional, Callable, Any, Tuple
from urllib.parse import urlparse, parse_qs
import yt_dlp
from yt_dlp.utils import sanitize_filename

from tvideo.config import config, VideoMetadata

logger = logging.getLogger(__name__)

class DownloadError(Exception):
    """Exceção customizada para erros de download."""
    pass

class MetadataError(Exception):
    """Exceção customizada para erros de extração de metadados."""
    pass

def extract_video_id(url: str) -> str:
    """
    Extrai o ID do vídeo de vários formatos de URL (youtube.com, youtu.be, shorts, etc)
    ou de outras plataformas.
    """
    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
        
    parsed_url = urlparse(clean_url)
    hostname = parsed_url.hostname or ""
    
    # YouTube
    if "youtube.com" in hostname:
        if "/shorts/" in parsed_url.path:
            return parsed_url.path.split("/shorts/")[1].split("?")[0]
        elif "/v/" in parsed_url.path:
            return parsed_url.path.split("/v/")[1].split("?")[0]
        query = parse_qs(parsed_url.query)
        if "v" in query:
            return query["v"][0]
    elif "youtu.be" in hostname:
        return parsed_url.path.lstrip("/").split("?")[0]
        
    # Fallback genérico: utiliza hash md5 para URLs de outras plataformas
    import hashlib
    return hashlib.md5(url.encode()).hexdigest()

def _ydl_progress_hook(d: dict, progress_callback: Optional[Callable[[dict], None]] = None) -> None:
    if progress_callback:
        progress_callback(d)

def _get_ydl_options(
    output_dir: Path, 
    format_spec: str, 
    is_audio: bool = False, 
    progress_callback: Optional[Callable[[dict], None]] = None
) -> dict[str, Any]:
    
    outtmpl = str(output_dir / "%(title)s [%(id)s].%(ext)s")
    
    ydl_opts = {
        'format': format_spec,
        'outtmpl': outtmpl,
        'quiet': True,
        'no_warnings': True,
        'ignoreerrors': False,
        'extract_flat': False,
    }
    
    if progress_callback:
        ydl_opts['progress_hooks'] = [lambda d: _ydl_progress_hook(d, progress_callback)]
        
    if is_audio:
        ydl_opts.update({
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        })
        
    return ydl_opts

def extract_metadata(url: str) -> VideoMetadata:
    """
    Extrai metadados do vídeo sem realizar o download.
    Suporta YouTube, TikTok, Twitter/X, Instagram, Facebook, Twitch, etc.
    """
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                raise MetadataError("Nenhuma informação encontrada para a URL fornecida.")
            
            return VideoMetadata(
                video_id=info.get('id', extract_video_id(url)),
                title=info.get('title', 'Unknown Title'),
                url=url,
                duration=float(info.get('duration') or 0.0),
                author=info.get('uploader', ''),
                platform=info.get('extractor', 'unknown'),
                thumbnail_url=info.get('thumbnail', ''),
                description=info.get('description', ''),
                upload_date=info.get('upload_date', '')
            )
    except Exception as e:
        logger.error(f"Erro ao extrair metadados para {url}: {e}")
        raise MetadataError(f"Falha ao extrair metadados: {e}") from e

def _download(
    url: str, 
    output_dir: Optional[Path], 
    format_spec: str, 
    is_audio: bool, 
    progress_callback: Optional[Callable[[dict], None]] = None
) -> Tuple[Path, VideoMetadata]:
    
    out_dir = Path(output_dir) if output_dir else Path(getattr(config, 'downloads_dir', getattr(config, 'download_dir', 'data/downloads')))
    out_dir.mkdir(parents=True, exist_ok=True)
    
    ydl_opts = _get_ydl_options(out_dir, format_spec, is_audio, progress_callback)
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                raise DownloadError("Falha ao recuperar informações de download.")
            
            # Quando baixamos áudio e usamos postprocessor, a extensão do arquivo final muda
            filepath_str = ydl.prepare_filename(info)
            if is_audio:
                filepath_str = os.path.splitext(filepath_str)[0] + '.mp3'
                
            filepath = Path(filepath_str)
            if not filepath.exists():
                logger.warning(f"Arquivo esperado não encontrado em {filepath}, buscando alternativas.")
                # Tenta encontrar arquivos com nomes semelhantes gerados
                base_name = sanitize_filename(info.get('title', '')) + f" [{info.get('id', '')}]"
                possible_files = list(out_dir.glob(f"*{info.get('id', '')}*"))
                if possible_files:
                    filepath = possible_files[0]
                else:
                    raise DownloadError(f"Arquivo não encontrado após download: {filepath}")
            
            metadata = VideoMetadata(
                video_id=info.get('id', extract_video_id(url)),
                title=info.get('title', 'Unknown Title'),
                url=url,
                duration=float(info.get('duration') or 0.0),
                author=info.get('uploader', ''),
                platform=info.get('extractor', 'unknown'),
                thumbnail_url=info.get('thumbnail', ''),
                description=info.get('description', ''),
                upload_date=info.get('upload_date', '')
            )
            return filepath, metadata
    except Exception as e:
        logger.error(f"Erro ao baixar {url}: {e}")
        raise DownloadError(f"Falha no download: {e}") from e

def download_video(url: str, output_dir: Optional[Path] = None, progress_callback: Optional[Callable[[dict], None]] = None) -> Tuple[Path, VideoMetadata]:
    """
    Baixa o vídeo e retorna o caminho do arquivo e seus metadados.
    """
    logger.info(f"Iniciando download de vídeo: {url}")
    format_spec = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
    return _download(url, output_dir, format_spec, is_audio=False, progress_callback=progress_callback)

def download_audio(url: str, output_dir: Optional[Path] = None, progress_callback: Optional[Callable[[dict], None]] = None) -> Tuple[Path, VideoMetadata]:
    """
    Baixa apenas o áudio do vídeo, converte para mp3 e retorna o caminho do arquivo e seus metadados.
    """
    logger.info(f"Iniciando download de áudio: {url}")
    format_spec = 'bestaudio/best'
    return _download(url, output_dir, format_spec, is_audio=True, progress_callback=progress_callback)
