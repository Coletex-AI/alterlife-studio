import re
import logging
from tvideo.config import Chunk

logger = logging.getLogger(__name__)

def extract_timestamps_from_text(text: str) -> list[dict]:
    """Extrai referências de timestamp [MM:SS] ou [HH:MM:SS] do texto."""
    results = []
    pattern = r'\[(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\]'
    for match in re.finditer(pattern, text):
        hours, minutes, seconds = match.groups()
        
        total_seconds = 0.0
        if hours:
            total_seconds += int(hours) * 3600
        total_seconds += int(minutes) * 60 + int(seconds)
        
        results.append({
            'text': match.group(0),
            'seconds': total_seconds,
            'position': match.start()
        })
    return results

def add_youtube_links_to_text(text: str, video_id: str) -> str:
    """Substitui referências [MM:SS] no texto por links clicáveis do YouTube."""
    try:
        pattern = r'\[(?:(?P<h>\d{1,2}):)?(?P<m>\d{1,2}):(?P<s>\d{2})\]'
        
        def replace_func(match):
            h_str = match.group('h')
            m_str = match.group('m')
            s_str = match.group('s')
            
            total_sec = int(m_str) * 60 + int(s_str)
            if h_str:
                total_sec += int(h_str) * 3600
                
            orig_text = match.group(0)
            return f"[{orig_text[1:-1]}](https://youtu.be/{video_id}?t={total_sec})"
            
        return re.sub(pattern, replace_func, text)
    except Exception as e:
        logger.error(f"Erro ao adicionar links: {e}")
        return text

def find_best_timestamp(chunks: list[Chunk], answer: str) -> float:
    """Identifica o melhor timestamp baseado na sobreposição entre resposta e chunks."""
    if not chunks:
        return -1.0
        
    try:
        timestamps_in_answer = extract_timestamps_from_text(answer)
        if timestamps_in_answer:
            return timestamps_in_answer[0]['seconds']
            
        return chunks[0].start_time
    except Exception as e:
        logger.error(f"Erro ao buscar melhor timestamp: {e}")
        return chunks[0].start_time if chunks else -1.0
