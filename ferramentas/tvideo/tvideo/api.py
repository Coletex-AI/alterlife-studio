import logging
from contextlib import asynccontextmanager
from typing import List, Dict, Any
from pathlib import Path
import os
import requests

from fastapi import FastAPI, HTTPException, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from tvideo.config import config
from tvideo.core.pipeline import TVideoPipeline
from tvideo.output.formatter import list_formats
from tvideo.output.exporter import export as export_transcript

from tvideo.api_models import (
    ProcessRequest,
    ChatRequest,
    ChatResponse,
    BatchRequest,
    ExportRequest,
    ProcessResponse,
    HealthResponse
)

logger = logging.getLogger(__name__)

# Global pipeline instance
pipeline: TVideoPipeline = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Inicializa o pipeline do TVideo na inicialização da aplicação.
    """
    global pipeline
    logger.info("Initializing TVideoPipeline...")
    try:
        pipeline = TVideoPipeline()
    except Exception as e:
        logger.error(f"Failed to initialize TVideoPipeline: {e}")
        # Not failing hard to allow health check endpoint to report status
    yield
    logger.info("Shutting down TVideo API...")

app = FastAPI(
    title='TVideo API',
    description='API RESTful para processamento e interação com vídeos do YouTube usando TVideo.',
    version='0.1.0',
    lifespan=lifespan
)

# Adiciona middleware de CORS permitindo todas as origens (para desenvolvimento)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _check_ollama() -> bool:
    """Verifica se o servidor Ollama está acessível."""
    try:
        # Padrão é localhost:11434, pode ser alterado se o config expor a URL
        host = getattr(config, 'ollama_host', 'http://localhost:11434')
        response = requests.get(f"{host}/api/tags", timeout=2)
        return response.status_code == 200
    except Exception:
        return False

@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Verifica o status da API, conexão com o Ollama e quantidade de vídeos indexados.
    """
    ollama_ok = _check_ollama()
    
    indexed = 0
    if pipeline and hasattr(pipeline, 'vectorstore') and pipeline.vectorstore:
        try:
            stats = pipeline.vectorstore.get_collection_stats()
            indexed = stats.get("total_videos", 0)
        except Exception:
            pass
            
    return HealthResponse(
        status="ok" if pipeline else "degraded",
        ollama_connected=ollama_ok,
        indexed_videos=indexed
    )

@app.get("/formats", response_model=List[Dict[str, str]])
async def get_formats():
    """
    Lista todos os formatos de saída disponíveis para os vídeos.
    """
    try:
        return list_formats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/process", response_model=ProcessResponse)
async def process_video(request: ProcessRequest):
    """
    Processa um vídeo do YouTube a partir de uma URL.
    """
    if not pipeline:
        raise HTTPException(status_code=503, detail="TVideoPipeline not initialized")
        
    try:
        result = pipeline.process(
            url=request.url,
            format_type=request.format_type,
            language=request.language,
            force_reprocess=request.force_reprocess,
            skip_rag=request.skip_rag
        )
        return ProcessResponse(
            video_id=result.metadata.video_id,
            title=result.metadata.title,
            duration=result.metadata.duration,
            format_type=request.format_type,
            output=result.output,
            output_path=result.output_path
        )
    except Exception as e:
        logger.error(f"Error processing video: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat", response_model=ChatResponse)
async def chat_video(request: ChatRequest):
    """
    Envia uma pergunta sobre um vídeo específico e retorna a resposta com fontes.
    """
    if not pipeline:
        raise HTTPException(status_code=503, detail="TVideoPipeline not initialized")
        
    try:
        response_data = pipeline.chat(request.url, request.question)
        return ChatResponse(
            answer=response_data.get('answer', ''),
            sources=response_data.get('sources', [])
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/batch", response_model=List[ProcessResponse])
async def batch_process(request: BatchRequest, background_tasks: BackgroundTasks):
    """
    Processa uma lista de URLs de vídeos em lote.
    Pode ser executado em segundo plano se implementado no background.
    Aqui é síncrono para retornar a lista de ProcessResponse, mas utiliza o método nativo.
    """
    if not pipeline:
        raise HTTPException(status_code=503, detail="TVideoPipeline not initialized")
        
    try:
        results = pipeline.batch_process(
            urls=request.urls,
            format_type=request.format_type,
            language=request.language
        )
        
        responses = []
        for result in results:
            responses.append(ProcessResponse(
                video_id=result.metadata.video_id,
                title=result.metadata.title,
                duration=result.metadata.duration,
                format_type=request.format_type,
                output=result.output,
                output_path=result.output_path
            ))
        return responses
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/export")
async def export_video_transcript(request: ExportRequest):
    """
    Exporta a transcrição de um vídeo processado para um formato específico.
    Retorna o arquivo para download.
    """
    if not pipeline:
        raise HTTPException(status_code=503, detail="TVideoPipeline not initialized")
        
    try:
        output_path = pipeline.export(
            url=request.url,
            format_type=request.format_type
        )
        if not output_path or not os.path.exists(output_path):
            raise HTTPException(status_code=404, detail="Export file not found")
            
        return FileResponse(
            path=output_path, 
            filename=os.path.basename(output_path),
            media_type="application/octet-stream"
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/videos")
async def list_videos():
    """
    Lista todos os vídeos indexados no banco de dados vetorial.
    """
    if not pipeline or not hasattr(pipeline, 'vectorstore'):
        raise HTTPException(status_code=503, detail="Vector store not initialized")
        
    try:
        videos = pipeline.vectorstore.list_videos()
        stats = pipeline.vectorstore.get_collection_stats()
        return {"videos": videos, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/videos/{video_id}")
async def delete_video(video_id: str):
    """
    Remove um vídeo indexado do banco de dados vetorial usando o video_id.
    """
    if not pipeline or not hasattr(pipeline, 'vectorstore'):
        raise HTTPException(status_code=503, detail="Vector store not initialized")
        
    try:
        if not pipeline.vectorstore.video_exists(video_id):
            raise HTTPException(status_code=404, detail=f"Vídeo {video_id} não encontrado")
        pipeline.vectorstore.delete_video(video_id)
        return {"status": "success", "message": f"Vídeo {video_id} removido com sucesso"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/videos/{video_id}/info")
async def get_video_info(video_id: str):
    """
    Recupera as informações de um vídeo indexado específico.
    """
    if not pipeline or not hasattr(pipeline, 'vectorstore'):
        raise HTTPException(status_code=503, detail="Vector store not initialized")
        
    try:
        if not pipeline.vectorstore.video_exists(video_id):
            raise HTTPException(status_code=404, detail="Vídeo não encontrado")
        stats = pipeline.vectorstore.get_collection_stats()
        return {
            "video_id": video_id,
            "indexed": True,
            "stats": stats,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
