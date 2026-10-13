import logging
import base64
from pathlib import Path
from dataclasses import dataclass
from typing import Union, List, Optional
import ollama

from tvideo.config import config

logger = logging.getLogger(__name__)

@dataclass  
class OCRResult:
    """Resultado de OCR de um quadro."""
    frame_path: Path
    timestamp: float
    text: str
    confidence: float


class FrameOCR:
    """Extração de texto visível em quadros do vídeo.
    
    Usa o modelo de visão do Ollama (ex: llava) para extrair texto dos quadros,
    evitando dependência de Tesseract.
    """
    
    def __init__(self, ollama_base_url: Optional[str] = None, model: Optional[str] = None):
        self.base_url = ollama_base_url or config.ollama_base_url
        self.model = model or 'llava'  # Vision model
        self.client = ollama.Client(host=self.base_url)
    
    def extract_text(self, frame_path: Union[str, Path], timestamp: float = 0.0) -> OCRResult:
        """Extrai texto visível em um quadro usando modelo de visão."""
        path = Path(frame_path)
        if not path.exists():
            logger.error(f"Arquivo não encontrado: {path}")
            return OCRResult(frame_path=path, timestamp=timestamp, text="", confidence=0.0)
            
        try:
            b64_img = self._image_to_base64(path)
            
            prompt = "Extract ALL text visible in this image. Return only the text, nothing else."
            
            response = self.client.chat(
                model=self.model,
                messages=[{
                    'role': 'user',
                    'content': prompt,
                    'images': [b64_img]
                }]
            )
            
            text = response.get('message', {}).get('content', '').strip()
            
            return OCRResult(
                frame_path=path,
                timestamp=timestamp,
                text=text,
                confidence=1.0 if text else 0.0
            )
            
        except Exception as e:
            logger.error(f"Erro ao extrair texto do quadro {path}: {e}")
            return OCRResult(frame_path=path, timestamp=timestamp, text="", confidence=0.0)
    
    def extract_text_batch(self, frames: List[OCRResult]) -> List[OCRResult]:
        """Extrai texto de múltiplos quadros.
        
        Args:
            frames: Lista de objetos com atributo path e timestamp (ex: ExtractedFrame)
        """
        results = []
        for frame in frames:
            # Assuming frame is ExtractedFrame or similar object with path and timestamp
            path = getattr(frame, 'path', frame)
            timestamp = getattr(frame, 'timestamp', 0.0)
            
            result = self.extract_text(path, timestamp)
            if result.text:
                results.append(result)
                
        return results
    
    def _image_to_base64(self, image_path: Path) -> str:
        """Converte imagem para base64."""
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        return encoded_string
