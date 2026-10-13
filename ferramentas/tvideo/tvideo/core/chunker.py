import logging
from typing import List, Optional, Dict, Any
from tvideo.config import config, Transcript, TranscriptSegment, Chunk

logger = logging.getLogger(__name__)

def chunk_transcript(transcript: Transcript, video_id: str, chunk_size: int = None, chunk_overlap: int = None) -> List[Chunk]:
    """
    Agrupa segmentos consecutivos de transcrição em blocos (chunks).
    
    Args:
        transcript (Transcript): Objeto de transcrição contendo os segmentos.
        video_id (str): ID do vídeo.
        chunk_size (int, optional): Número de segmentos por chunk. Padrão vem da configuração ou 10.
        chunk_overlap (int, optional): Número de segmentos sobrepostos. Padrão vem da configuração ou 2.
        
    Returns:
        List[Chunk]: Lista de blocos gerados.
    """
    size = chunk_size if chunk_size is not None else getattr(config, 'chunk_size', 10)
    overlap = chunk_overlap if chunk_overlap is not None else getattr(config, 'chunk_overlap', 2)
    
    if size <= overlap:
        logger.warning("chunk_size deve ser maior que chunk_overlap. Ajustando valores para os padrões.")
        size = 10
        overlap = 2

    chunks = []
    segments = transcript.segments
    
    if not segments:
        return chunks

    chunk_index = 0
    i = 0
    while i < len(segments):
        end_idx = min(i + size, len(segments))
        chunk_segs = segments[i:end_idx]
        
        text = " ".join([seg.text.strip() for seg in chunk_segs])
        start_time = chunk_segs[0].start
        end_time = chunk_segs[-1].end
        
        chunk = Chunk(
            text=text,
            start_time=start_time,
            end_time=end_time,
            video_id=video_id,
            chunk_index=chunk_index,
            metadata={"source": getattr(transcript, 'source', ''), "language": getattr(transcript, 'language', '')}
        )
        chunks.append(chunk)
        chunk_index += 1
        
        if end_idx == len(segments):
            break
            
        i += (size - overlap)
        
    return chunks

def chunk_by_chapters(transcript: Transcript, video_id: str, chapters: List[Dict[str, Any]]) -> List[Chunk]:
    """
    Divide a transcrição em blocos com base nos capítulos do vídeo.
    
    Args:
        transcript (Transcript): A transcrição.
        video_id (str): ID do vídeo.
        chapters (List[Dict[str, Any]]): Lista de capítulos contendo 'start_time' e 'title'.
        
    Returns:
        List[Chunk]: Lista de blocos correspondentes aos capítulos.
    """
    chunks = []
    segments = transcript.segments
    if not segments or not chapters:
        return chunks
        
    sorted_chapters = sorted(chapters, key=lambda x: x.get('start_time', 0))
    
    for idx, chapter in enumerate(sorted_chapters):
        start_time = chapter.get('start_time', 0.0)
        end_time = sorted_chapters[idx+1].get('start_time', float('inf')) if idx + 1 < len(sorted_chapters) else float('inf')
        
        chapter_segs = [s for s in segments if s.start >= start_time and s.start < end_time]
        
        if chapter_segs:
            text = " ".join([seg.text.strip() for seg in chapter_segs])
            actual_start = chapter_segs[0].start
            actual_end = chapter_segs[-1].end
            
            chunk = Chunk(
                text=text,
                start_time=actual_start,
                end_time=actual_end,
                video_id=video_id,
                chunk_index=idx,
                metadata={"chapter_title": chapter.get('title', f"Chapter {idx+1}")}
            )
            chunks.append(chunk)
            
    return chunks
