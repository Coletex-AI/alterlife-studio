import logging
import base64
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Union, List, Dict
import ollama

from tvideo.config import config, Chunk, TranscriptSegment

logger = logging.getLogger(__name__)

@dataclass
class FrameAnalysis:
    """Análise visual de um quadro."""
    frame_path: Path
    timestamp: float
    description: str        # Descrição do que está visível
    objects: List[str]      # Objetos detectados
    text_on_screen: str     # Texto na tela (código, slides, etc.)
    scene_type: str         # Tipo de cena (slide, código, pessoa, demonstração, etc.)


class VisionAnalyzer:
    """Analisador visual de quadros usando modelos multimodais via Ollama."""
    
    def __init__(self, model: Optional[str] = None, base_url: Optional[str] = None):
        self.model = model or 'llava'  # or 'llava:13b', 'bakllava', etc.
        self.base_url = base_url or config.ollama_base_url
        self.client = ollama.Client(host=self.base_url)
    
    def analyze_frame(self, frame_path: Union[str, Path], 
                      context: Optional[str] = None,
                      timestamp: float = 0.0) -> FrameAnalysis:
        """Analisa um único quadro do vídeo."""
        path = Path(frame_path)
        if not path.exists():
            logger.error(f"Arquivo não encontrado: {path}")
            return self._empty_analysis(path, timestamp)
            
        try:
            b64_img = self._image_to_base64(path)
            
            prompt = """Analyze this video frame. Provide your response as a JSON object with the following structure:
{
    "description": "A detailed description of the scene",
    "objects": ["object1", "object2", "etc"],
    "text_on_screen": "Any text visible in the frame",
    "scene_type": "The type of scene (e.g. presentation, code, talking head, outdoor, demo)"
}
Output ONLY valid JSON."""

            if context:
                prompt = f"Video context: {context}\n\n" + prompt
            
            response = self.client.chat(
                model=self.model,
                messages=[{
                    'role': 'user',
                    'content': prompt,
                    'images': [b64_img]
                }],
                format='json'
            )
            
            content = response.get('message', {}).get('content', '{}')
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                logger.warning(f"Falha ao decodificar JSON do Ollama para o quadro {path}. Conteúdo bruto: {content}")
                data = {}
                
            return FrameAnalysis(
                frame_path=path,
                timestamp=timestamp,
                description=data.get('description', 'No description available'),
                objects=data.get('objects', []),
                text_on_screen=data.get('text_on_screen', ''),
                scene_type=data.get('scene_type', 'unknown')
            )
            
        except Exception as e:
            logger.error(f"Erro ao analisar quadro {path}: {e}")
            return self._empty_analysis(path, timestamp)

    def _empty_analysis(self, path: Path, timestamp: float) -> FrameAnalysis:
        return FrameAnalysis(
            frame_path=path,
            timestamp=timestamp,
            description="Failed to analyze",
            objects=[],
            text_on_screen="",
            scene_type="unknown"
        )
    
    def analyze_frames(self, frames: List[Dict], 
                       context: Optional[str] = None) -> List[FrameAnalysis]:
        """Analisa múltiplos quadros em sequência.
        
        Args:
            frames: Lista de dicionários ou objetos com atributos 'path' e 'timestamp'
        """
        analyses = []
        for frame in frames:
            path = getattr(frame, 'path', frame)
            timestamp = getattr(frame, 'timestamp', 0.0)
            analysis = self.analyze_frame(path, context=context, timestamp=timestamp)
            analyses.append(analysis)
        return analyses
    
    def frames_to_segments(self, analyses: List[FrameAnalysis], interval: float = 30.0) -> List[TranscriptSegment]:
        """Converte análises visuais em segmentos de transcrição para indexação."""
        segments = []
        for analysis in analyses:
            text = f"[VISUAL] {analysis.description} "
            if analysis.text_on_screen:
                text += f"Texto na tela: {analysis.text_on_screen} "
            if analysis.objects:
                text += f"Objetos detectados: {', '.join(analysis.objects)}. "
            text += f"Tipo de cena: {analysis.scene_type}."
            
            segment = TranscriptSegment(
                text=text.strip(),
                start=analysis.timestamp,
                end=analysis.timestamp + interval,
                speaker="[VISÃO]"
            )
            segments.append(segment)
        return segments
    
    def frames_to_chunks(self, analyses: List[FrameAnalysis], 
                         video_id: str, interval: float = 30.0) -> List[Chunk]:
        """Converte análises visuais em chunks para indexação no ChromaDB."""
        chunks = []
        for i, analysis in enumerate(analyses):
            text = f"[ANÁLISE VISUAL]\nDescrição: {analysis.description}\n"
            if analysis.text_on_screen:
                text += f"Texto visível: {analysis.text_on_screen}\n"
            if analysis.objects:
                text += f"Objetos: {', '.join(analysis.objects)}\n"
            text += f"Cena: {analysis.scene_type}"
            
            chunk = Chunk(
                text=text,
                start_time=analysis.timestamp,
                end_time=analysis.timestamp + interval,
                video_id=video_id,
                chunk_index=i,
                metadata={
                    "type": "visual",
                    "scene_type": analysis.scene_type
                }
            )
            chunks.append(chunk)
        return chunks
    
    def _image_to_base64(self, image_path: Path) -> str:
        """Converte imagem para base64."""
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        return encoded_string
    
    def check_model_available(self) -> bool:
        """Verifica se o modelo de visão está disponível no Ollama."""
        try:
            models = self.client.list()
            model_names = [m.get('name', '') for m in models.get('models', [])]
            
            # Simple check if self.model is in the list of available models
            for name in model_names:
                if self.model in name:
                    return True
            return False
        except Exception as e:
            logger.error(f"Erro ao verificar modelos no Ollama: {e}")
            return False
