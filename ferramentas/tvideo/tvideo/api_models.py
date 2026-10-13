from typing import List, Optional, Dict, Any
from pydantic import BaseModel

class ProcessRequest(BaseModel):
    url: str
    format_type: str = 'summary'
    language: Optional[str] = None
    force_reprocess: bool = False
    skip_rag: bool = False

class ChatRequest(BaseModel):
    url: str
    question: str

class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]] = []

class BatchRequest(BaseModel):
    urls: List[str]
    format_type: str = 'summary'
    language: Optional[str] = None

class ExportRequest(BaseModel):
    url: str
    format_type: str = 'md'  # srt, vtt, txt, json, md

class ProcessResponse(BaseModel):
    video_id: str
    title: str
    duration: float
    format_type: str
    output: str
    output_path: str

class HealthResponse(BaseModel):
    status: str
    ollama_connected: bool
    indexed_videos: int
