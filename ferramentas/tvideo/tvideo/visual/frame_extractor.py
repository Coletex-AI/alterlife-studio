import cv2
import logging
from pathlib import Path
from typing import Optional, Union, List
from dataclasses import dataclass
import numpy as np

logger = logging.getLogger(__name__)

@dataclass
class ExtractedFrame:
    """Um quadro extraído do vídeo."""
    path: Path            # Caminho do arquivo de imagem
    timestamp: float      # Timestamp em segundos
    frame_index: int      # Índice do quadro
    scene_change: bool    # Se é uma mudança de cena


class FrameExtractor:
    """Extrator de quadros de vídeo usando OpenCV."""
    
    def __init__(self, output_dir: Optional[Union[str, Path]] = None):
        self.output_dir = Path(output_dir) if output_dir else Path('data/frames')
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def extract_at_intervals(self, video_path: Union[str, Path], interval_seconds: float = 30.0,
                             max_frames: int = 100) -> List[ExtractedFrame]:
        """Extrai quadros em intervalos regulares.
        
        Args:
            video_path: Caminho do vídeo
            interval_seconds: Intervalo entre quadros (padrão: 30s = ~2 por minuto)
            max_frames: Número máximo de quadros
        """
        video_path_str = str(video_path)
        cap = cv2.VideoCapture(video_path_str)
        if not cap.isOpened():
            logger.error(f"Não foi possível abrir o vídeo: {video_path}")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0:
            logger.warning("FPS inválido detectado, assumindo 30 FPS")
            fps = 30.0
            
        interval_frames = int(fps * interval_seconds)
        extracted = []
        video_id = Path(video_path).stem
        
        try:
            for count in range(max_frames):
                target_frame = count * interval_frames
                if target_frame >= total_frames:
                    break
                    
                cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
                ret, frame = cap.read()
                
                if not ret:
                    break
                    
                timestamp = target_frame / fps
                saved_path = self._save_frame(frame, video_id, timestamp, target_frame)
                
                extracted.append(ExtractedFrame(
                    path=saved_path,
                    timestamp=timestamp,
                    frame_index=target_frame,
                    scene_change=False
                ))
        finally:
            cap.release()
            
        logger.info(f"Extraídos {len(extracted)} quadros por intervalo do vídeo {video_id}.")
        return extracted
    
    def extract_scene_changes(self, video_path: Union[str, Path], threshold: float = 30.0,
                              min_scene_duration: float = 5.0,
                              max_frames: int = 50) -> List[ExtractedFrame]:
        """Extrai quadros nas mudanças de cena usando diferença de histograma."""
        video_path_str = str(video_path)
        cap = cv2.VideoCapture(video_path_str)
        if not cap.isOpened():
            logger.error(f"Não foi possível abrir o vídeo: {video_path}")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0
            
        extracted = []
        video_id = Path(video_path).stem
        
        prev_hist = None
        last_extract_time = -min_scene_duration
        
        frame_idx = 0
        try:
            while cap.isOpened() and len(extracted) < max_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                
                timestamp = frame_idx / fps
                
                # Convert to HSV and calculate histogram for better scene detection
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                hist = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
                cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
                
                is_scene_change = False
                if prev_hist is not None:
                    # Compare histograms
                    diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CHISQR)
                    if diff > threshold and (timestamp - last_extract_time) >= min_scene_duration:
                        is_scene_change = True
                else:
                    is_scene_change = True # Always extract the first frame
                
                if is_scene_change:
                    saved_path = self._save_frame(frame, video_id, timestamp, frame_idx)
                    extracted.append(ExtractedFrame(
                        path=saved_path,
                        timestamp=timestamp,
                        frame_index=frame_idx,
                        scene_change=True
                    ))
                    last_extract_time = timestamp
                
                prev_hist = hist
                frame_idx += 1
        finally:
            cap.release()

        logger.info(f"Extraídos {len(extracted)} quadros por mudança de cena do vídeo {video_id}.")
        return extracted
    
    def extract_keyframes(self, video_path: Union[str, Path], 
                          num_frames: int = 10) -> List[ExtractedFrame]:
        """Extrai N quadros uniformemente distribuídos pelo vídeo."""
        video_path_str = str(video_path)
        cap = cv2.VideoCapture(video_path_str)
        if not cap.isOpened():
            logger.error(f"Não foi possível abrir o vídeo: {video_path}")
            return []
            
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0:
            fps = 30.0
            
        if total_frames == 0:
            cap.release()
            return []
            
        # Calcula posições uniformemente espaçadas
        step = max(1, total_frames // num_frames)
        target_frames = [i * step for i in range(num_frames)]
        
        extracted = []
        video_id = Path(video_path).stem
        
        try:
            for target_frame in target_frames:
                if target_frame >= total_frames:
                    break
                    
                cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
                ret, frame = cap.read()
                
                if not ret:
                    continue
                    
                timestamp = target_frame / fps
                saved_path = self._save_frame(frame, video_id, timestamp, target_frame)
                
                extracted.append(ExtractedFrame(
                    path=saved_path,
                    timestamp=timestamp,
                    frame_index=target_frame,
                    scene_change=False
                ))
        finally:
            cap.release()
            
        logger.info(f"Extraídos {len(extracted)} quadros-chave do vídeo {video_id}.")
        return extracted
    
    def _save_frame(self, frame: np.ndarray, video_id: str, timestamp: float, index: int) -> Path:
        """Salva um quadro como arquivo PNG."""
        video_dir = self.output_dir / video_id
        video_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"frame_{index:05d}_{timestamp:.0f}s.png"
        filepath = video_dir / filename
        
        cv2.imwrite(str(filepath), frame)
        return filepath
