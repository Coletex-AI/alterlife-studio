import os
import json
import hashlib
import logging
from pathlib import Path
from typing import Optional, Union, List
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound

# Monkeypatch defensivo para compatibilidade com PyAV 14+
try:
    import av
    _orig_av_open = av.open
    def _safe_av_open(*args, **kwargs):
        if "metadata_errors" in kwargs:
            try:
                return _orig_av_open(*args, **kwargs)
            except TypeError:
                kwargs_copy = dict(kwargs)
                kwargs_copy.pop("metadata_errors", None)
                return _orig_av_open(*args, **kwargs_copy)
        return _orig_av_open(*args, **kwargs)
    av.open = _safe_av_open
except Exception:
    pass

from faster_whisper import WhisperModel
from tvideo.config import config, Transcript, TranscriptSegment
from tvideo.core.downloader import extract_video_id, download_audio, DownloadError

logger = logging.getLogger(__name__)

def _get_cache_dir() -> Path:
    """Obtém o diretório de cache para transcrições."""
    cache_dir = Path(getattr(config, 'cache_dir', '.cache/transcripts'))
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir

def _generate_cache_key(identifier: str, language: Optional[str] = None) -> str:
    """Gera uma chave SHA-256 única para o cache."""
    key_content = f"{identifier}_{language or 'auto'}"
    return hashlib.sha256(key_content.encode('utf-8')).hexdigest()

def load_cached_transcript(cache_key: str) -> Optional[Transcript]:
    """
    Carrega a transcrição do cache se existir.
    """
    cache_file = _get_cache_dir() / f"{cache_key}.json"
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return Transcript(**data)
        except Exception as e:
            logger.warning(f"Falha ao ler cache {cache_key}: {e}")
    return None

def save_transcript_cache(cache_key: str, transcript: Transcript) -> None:
    """
    Salva a transcrição no cache para uso futuro.
    """
    cache_file = _get_cache_dir() / f"{cache_key}.json"
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(transcript.model_dump(), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Falha ao salvar cache {cache_key}: {e}")

def fetch_subtitles(video_id: str, languages: Optional[List[str]] = None) -> Optional[Transcript]:
    """
    Tenta obter legendas do YouTube usando youtube-transcript-api.
    Prioriza legendas criadas manualmente e depois as geradas automaticamente.
    Compatível com versões legadas e modernas do youtube-transcript-api.
    """
    if not languages:
        languages = getattr(config, 'subtitle_languages', ['pt', 'pt-BR', 'en', 'es'])

    try:
        # Obter lista de transcrições de forma compatível
        transcript_list = None
        if hasattr(YouTubeTranscriptApi, 'list_transcripts'):
            try:
                transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            except Exception:
                pass
                
        if not transcript_list:
            try:
                ytt = YouTubeTranscriptApi() if callable(YouTubeTranscriptApi) else None
                if ytt and hasattr(ytt, 'list'):
                    transcript_list = ytt.list(video_id)
                elif hasattr(YouTubeTranscriptApi, 'list'):
                    transcript_list = YouTubeTranscriptApi.list(video_id)
            except Exception as e:
                logger.info(f"Falha ao listar legendas para {video_id}: {e}")
                return None
                
        if not transcript_list:
            return None

        transcript_obj = None

        # 1. Tentar encontrar transcrição nos idiomas preferidos (manuais ou geradas)
        for lang in languages:
            try:
                transcript_obj = transcript_list.find_manually_created_transcript([lang])
                if transcript_obj:
                    break
            except Exception:
                pass
            try:
                transcript_obj = transcript_list.find_generated_transcript([lang])
                if transcript_obj:
                    break
            except Exception:
                pass
            try:
                transcript_obj = transcript_list.find_transcript([lang])
                if transcript_obj:
                    break
            except Exception:
                pass

        # 2. Fallback: primeira legenda disponível
        if not transcript_obj:
            for t in transcript_list:
                transcript_obj = t
                break

        if transcript_obj:
            data = transcript_obj.fetch()
            segments = []
            full_text_parts = []

            for item in data:
                raw_text = getattr(item, 'text', None) if not isinstance(item, dict) else item.get('text', '')
                if raw_text is None:
                    continue
                text = str(raw_text).replace('\n', ' ').strip()
                if not text:
                    continue
                start = float(getattr(item, 'start', 0.0) if not isinstance(item, dict) else item.get('start', 0.0))
                duration = float(getattr(item, 'duration', 0.0) if not isinstance(item, dict) else item.get('duration', 0.0))
                
                segments.append(TranscriptSegment(
                    text=text,
                    start=start,
                    end=start + duration
                ))
                full_text_parts.append(text)

            lang_code = getattr(transcript_obj, 'language_code', 'pt')
            return Transcript(
                segments=segments,
                language=lang_code,
                source='subtitle',
                full_text=" ".join(full_text_parts)
            )

    except Exception as e:
        logger.info(f"Não foi possível obter legendas nativas para {video_id}: {e}")

    return None

def transcribe_audio(audio_path: Union[str, Path], language: Optional[str] = None) -> Transcript:
    """
    Transcreve um arquivo de áudio local usando faster-whisper.
    """
    model_size = getattr(config, 'whisper_model', 'base')
    
    # Detecção automática de aceleração por GPU (CUDA)
    has_cuda = False
    try:
        import ctranslate2
        has_cuda = ctranslate2.get_cuda_device_count() > 0
    except Exception:
        has_cuda = False
        
    device = "cuda" if has_cuda else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    
    logger.info(f"Carregando modelo Whisper ({model_size}) no dispositivo {device}...")
    try:
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
    except Exception as e:
        logger.warning(f"Falha ao carregar WhisperModel no dispositivo {device}: {e}. Tentando fallback em CPU...")
        device = "cpu"
        compute_type = "int8"
        try:
            model = WhisperModel(model_size, device=device, compute_type=compute_type)
        except Exception as err:
            logger.error(f"Erro fatal ao carregar WhisperModel: {err}")
            raise RuntimeError(f"Falha ao carregar modelo Whisper: {err}") from err

    logger.info(f"Iniciando transcrição de {audio_path}")
    try:
        segments_gen, info = model.transcribe(
            str(audio_path), 
            language=language,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        
        segments = []
        full_text_parts = []
        
        for seg in segments_gen:
            segments.append(TranscriptSegment(
                text=seg.text.strip(),
                start=seg.start,
                end=seg.end
            ))
            full_text_parts.append(seg.text.strip())
            
        return Transcript(
            segments=segments,
            language=info.language,
            source='whisper',
            full_text=" ".join(full_text_parts)
        )
    except Exception as e:
        logger.error(f"Erro durante a transcrição de áudio: {e}")
        raise RuntimeError(f"Falha na transcrição do áudio: {e}") from e

def transcribe(url_or_path: Union[str, Path], language: Optional[str] = None) -> Transcript:
    """
    Ponto de entrada principal para transcrição.
    Estratégia:
    1. Verifica o cache por SHA-256.
    2. Tenta usar youtube-transcript-api para legendas existentes (se for URL).
    3. Se não houver legendas, baixa o áudio (se for URL) e usa faster-whisper.
    4. Faz o cache do resultado.
    """
    url_or_path_str = str(url_or_path)
    is_url = url_or_path_str.startswith("http://") or url_or_path_str.startswith("https://")
    identifier = extract_video_id(url_or_path_str) if is_url else Path(url_or_path).stem
    cache_key = _generate_cache_key(identifier, language)
    
    # 1. Verificar Cache
    cached = load_cached_transcript(cache_key)
    if cached:
        logger.info(f"Transcrição carregada do cache para {identifier}.")
        # Atualiza a fonte para indicar que veio do cache
        cached.source = 'cache'
        return cached

    transcript = None
    
    # 2. Tentar legendas do YouTube se for URL
    if is_url:
        logger.info(f"Tentando obter legendas nativas para vídeo ID: {identifier}")
        transcript = fetch_subtitles(identifier, [language] if language else None)
        
    # 3. Download do áudio e uso do faster-whisper se não houver legenda
    if not transcript:
        logger.info("Legendas nativas não encontradas ou não aplicável. Procedendo com Whisper.")
        audio_path_to_use = url_or_path
        tmp_audio_path = None
        
        if is_url:
            try:
                # Usa diretório temporário para áudio
                tmp_dir = Path(".temp_audio")
                tmp_dir.mkdir(exist_ok=True)
                tmp_audio_path, _ = download_audio(url_or_path_str, output_dir=tmp_dir)
                audio_path_to_use = tmp_audio_path
            except DownloadError as e:
                logger.error(f"Erro ao baixar áudio para transcrição: {e}")
                raise RuntimeError(f"Falha ao baixar áudio para transcrição: {e}") from e
                
        try:
            transcript = transcribe_audio(audio_path_to_use, language)
        finally:
            # Limpar arquivo de áudio temporário baixado
            if tmp_audio_path and tmp_audio_path.exists():
                try:
                    tmp_audio_path.unlink()
                except Exception as e:
                    logger.warning(f"Não foi possível remover arquivo temporário {tmp_audio_path}: {e}")

    # 4. Salvar no cache
    if transcript:
        save_transcript_cache(cache_key, transcript)
        
    return transcript
