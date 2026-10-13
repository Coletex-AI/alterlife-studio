import logging
from pathlib import Path
from typing import Union, Dict, Any, List

from tvideo.config import Chunk
from tvideo.visual.frame_extractor import FrameExtractor
from tvideo.visual.ocr import FrameOCR
from tvideo.visual.vision_analyzer import VisionAnalyzer, FrameAnalysis

logger = logging.getLogger(__name__)

class VisualPipeline:
    """Pipeline de análise visual para vídeos.
    
    Orquestra extração de quadros, OCR e análise visual,
    gerando chunks indexáveis para RAG multimodal.
    """
    
    def __init__(self, extraction_mode: str = 'interval', 
                 interval_seconds: float = 30.0,
                 max_frames: int = 50,
                 vision_model: str = None):
        self.extractor = FrameExtractor()
        self.analyzer = VisionAnalyzer(model=vision_model)
        self.ocr = FrameOCR(model=vision_model)
        self.extraction_mode = extraction_mode  # 'interval', 'scene_change', 'keyframes'
        self.interval_seconds = interval_seconds
        self.max_frames = max_frames
    
    def process_video(self, video_path: Union[str, Path], video_id: str,
                      transcript_context: str = None) -> Dict[str, Any]:
        """Pipeline completo de análise visual.
        
        1. Extrai quadros do vídeo
        2. Analisa cada quadro com modelo de visão
        3. Extrai texto via OCR
        4. Gera chunks para indexação
        
        Returns:
            dict with 'frames', 'analyses', 'ocr_results', 'chunks', 'visual_transcript'
        """
        logger.info(f"Iniciando pipeline visual para vídeo {video_id} no modo {self.extraction_mode}")
        
        # 1. Extração de quadros
        frames = []
        if self.extraction_mode == 'interval':
            frames = self.extractor.extract_at_intervals(
                video_path, 
                interval_seconds=self.interval_seconds,
                max_frames=self.max_frames
            )
        elif self.extraction_mode == 'scene_change':
            frames = self.extractor.extract_scene_changes(
                video_path,
                max_frames=self.max_frames
            )
        elif self.extraction_mode == 'keyframes':
            frames = self.extractor.extract_keyframes(
                video_path,
                num_frames=min(10, self.max_frames)
            )
        else:
            logger.error(f"Modo de extração desconhecido: {self.extraction_mode}")
            
        if not frames:
            logger.warning("Nenhum quadro extraído.")
            return {
                'frames': [], 'analyses': [], 'ocr_results': [], 
                'chunks': [], 'visual_transcript': []
            }
            
        # 2. Análise visual
        logger.info(f"Analisando {len(frames)} quadros...")
        analyses = self.analyzer.analyze_frames(frames, context=transcript_context)
        
        # 3. OCR (Opcional, pois a análise visual já extrai text_on_screen, mas incluímos caso seja necessário especificamente)
        logger.info(f"Executando OCR em {len(frames)} quadros...")
        ocr_results = self.ocr.extract_text_batch(frames)
        
        # 4. Geração de chunks
        chunks = self.analyzer.frames_to_chunks(analyses, video_id, interval=self.interval_seconds)
        visual_transcript = self.analyzer.frames_to_segments(analyses, interval=self.interval_seconds)
        
        return {
            'frames': frames,
            'analyses': analyses,
            'ocr_results': ocr_results,
            'chunks': chunks,
            'visual_transcript': visual_transcript
        }
    
    def generate_visual_summary(self, analyses: List[FrameAnalysis]) -> str:
        """Gera um resumo visual do vídeo baseado nos quadros analisados."""
        if not analyses:
            return "Nenhuma análise visual disponível para resumir."
            
        summary_parts = []
        for idx, analysis in enumerate(analyses):
            time_str = f"[{int(analysis.timestamp // 60)}:{int(analysis.timestamp % 60):02d}]"
            part = f"{time_str} Cena ({analysis.scene_type}): {analysis.description}"
            if analysis.text_on_screen:
                part += f" | Texto: {analysis.text_on_screen[:50]}..."
            summary_parts.append(part)
            
        return "\n".join(summary_parts)
    
    def merge_with_audio_transcript(self, visual_chunks: List[Chunk], 
                                    audio_chunks: List[Chunk]) -> List[Chunk]:
        """Mescla chunks visuais com chunks de áudio por timestamp."""
        merged = []
        
        # Simplificação: ordenar todos os chunks por timestamp
        all_chunks = visual_chunks + audio_chunks
        all_chunks.sort(key=lambda c: c.start_time)
        
        # Idealmente, poderia agrupar chunks que ocorrem no mesmo intervalo de tempo.
        # Aqui, estamos apenas retornando-os ordenados temporalmente para fácil indexação sequencial,
        # ou podemos combiná-los. Para não perder informações e manter a simplicidade estrutural,
        # retornamos a lista combinada e ordenada. Outra opção seria agrupar por janelas.
        
        merged_windows = []
        window_size = 30.0 # Segundos
        
        # Implementação básica de agrupamento
        if not all_chunks:
            return []
            
        current_window_start = all_chunks[0].start_time
        current_window_end = current_window_start + window_size
        current_texts = []
        current_metadata = {"types": []}
        
        for chunk in all_chunks:
            if chunk.start_time >= current_window_end:
                if current_texts:
                    merged_windows.append(Chunk(
                        text="\n\n".join(current_texts),
                        start_time=current_window_start,
                        end_time=current_window_end,
                        video_id=all_chunks[0].video_id,
                        chunk_index=len(merged_windows),
                        metadata=current_metadata
                    ))
                current_window_start = chunk.start_time
                current_window_end = current_window_start + window_size
                current_texts = []
                current_metadata = {"types": []}
                
            prefix = "[ÁUDIO]" if chunk.metadata.get("type") != "visual" else "[VISUAL]"
            current_texts.append(f"{prefix} {chunk.text}")
            if chunk.metadata.get("type", "audio") not in current_metadata["types"]:
                current_metadata["types"].append(chunk.metadata.get("type", "audio"))
                
        # Adicionar a última janela
        if current_texts:
            merged_windows.append(Chunk(
                text="\n\n".join(current_texts),
                start_time=current_window_start,
                end_time=current_window_end,
                video_id=all_chunks[0].video_id,
                chunk_index=len(merged_windows),
                metadata=current_metadata
            ))
            
        return merged_windows
