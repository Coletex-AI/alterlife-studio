"""
Orquestrador principal do pipeline TVideo.
Combina download, transcrição, chunking, indexação vetorial e geração de conteúdo.
"""

import logging
from pathlib import Path
from typing import Optional, Callable

from tvideo.config import config, ProcessResult, VideoMetadata
from tvideo.core.downloader import extract_metadata, download_audio, extract_video_id
from tvideo.core.transcriber import transcribe
from tvideo.core.chunker import chunk_transcript
from tvideo.core.vectorstore import VideoVectorStore
from tvideo.core.llm import LLMClient
from tvideo.output.formatter import format_output
from tvideo.output.naming import generate_filename
from tvideo.output.markdown import create_youtube_link, format_timestamp
from tvideo.output.exporter import export as export_transcript
from tvideo.storage.library import VideoLibrary
logger = logging.getLogger(__name__)


class TVideoPipeline:
    """Pipeline completo para processar vídeos e gerar conteúdo com IA."""

    def __init__(self, cfg=None):
        """
        Inicializa o pipeline com configuração, vectorstore e cliente LLM.

        Args:
            cfg: Instância de TVideoConfig. Usa a configuração global se não fornecida.
        """
        self.config = cfg or config
        self.config.ensure_dirs()
        self.vectorstore = VideoVectorStore(
            persist_dir=str(self.config.chromadb_dir)
        )
        self.library = VideoLibrary()
        self.llm = LLMClient(
            base_url=self.config.ollama_base_url,
            model=self.config.ollama_model,
        )

    def process(
        self,
        url: str,
        format_type: str = "summary",
        language: Optional[str] = None,
        force_reprocess: bool = False,
        skip_rag: bool = False,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> ProcessResult:
        """
        Pipeline completo: download → transcrição → chunking → embedding → LLM → output.

        Args:
            url: URL do vídeo a processar.
            format_type: Tipo de formato de saída (summary, context, qa, tutorial, etc).
            language: Idioma desejado para a saída.
            force_reprocess: Forçar reprocessamento mesmo se já indexado.
            skip_rag: Pular a indexação no vectorstore.
            progress_callback: Callback opcional para progresso (atual, total, mensagem).

        Returns:
            ProcessResult com metadados, transcrição, chunks e saída formatada.
        """
        logger.info(f"Processando URL: {url}")

        # 1. Extrair ID do vídeo
        video_id = extract_video_id(url)
        logger.info(f"ID do vídeo identificado: {video_id}")

        # 2. Extrair metadados
        try:
            metadata = extract_metadata(url)
        except Exception as e:
            logger.warning(f"Erro ao extrair metadados completos: {e}. Usando metadados básicos.")
            metadata = VideoMetadata(
                video_id=video_id,
                title="Vídeo sem título",
                url=url,
            )

        # 3. Verificar se já está indexado (deduplicação)
        if not force_reprocess and not skip_rag and self.vectorstore.video_exists(video_id):
            logger.info(f"Vídeo {video_id} já indexado. Pulando download e transcrição.")
            # Ainda precisa transcrever para gerar o output formatado
            transcript = transcribe(url, language=language)
            chunks = chunk_transcript(transcript, video_id)
        else:
            # 4. Transcrição (subtitle-first, depois faster-whisper)
            logger.info("Iniciando transcrição...")
            transcript = transcribe(url, language=language)

            # 5. Chunking com timestamps preservados
            logger.info("Criando chunks com timestamps...")
            chunks = chunk_transcript(transcript, video_id)

            # 6. Indexar no ChromaDB
            if not skip_rag:
                try:
                    self.vectorstore.add_chunks(chunks)
                    logger.info(f"Indexados {len(chunks)} chunks no VectorStore.")
                except Exception as e:
                    logger.warning(f"Erro ao indexar no VectorStore: {e}")

        # 7. Formatar saída com LLM (com extração profunda)
        logger.info(f"Gerando saída no formato '{format_type}' com extração profunda...")
        try:
            output_content = format_output(
                transcript=transcript,
                metadata=metadata,
                format_type=format_type,
                llm_client=self.llm,
                language=language or self.config.default_language,
                progress_callback=progress_callback,
            )
        except Exception as e:
            logger.warning(f"Erro ao gerar formato com LLM: {e}. Usando transcrição bruta.")
            output_content = transcript.to_timestamped_text()

        # 8. Salvar arquivo de saída com nome amigável e legível
        output_dir = self.config.transcripts_dir
        filename = generate_filename(metadata.title, video_id, format_type, ext="md")
        output_path = output_dir / filename
        try:
            output_path.write_text(output_content, encoding="utf-8")
            logger.info(f"Saída salva em: {output_path}")
        except Exception as e:
            logger.error(f"Erro ao salvar arquivo de saída: {e}")

        # 9. Salvar na biblioteca
        try:
            transcript_path = str(self.config.transcripts_dir / f"{video_id}.json")
            self.library.add_video(
                metadata=metadata,
                transcript_path=transcript_path,
                output_path=str(output_path),
                format_type=format_type,
                language=getattr(transcript, "language", language or ""),
                tags=[]
            )
        except Exception as e:
            logger.error(f"Erro ao salvar na biblioteca: {e}")

        return ProcessResult(
            metadata=metadata,
            transcript=transcript,
            chunks=chunks,
            output=output_content,
            output_format=format_type,
            output_path=str(output_path),
        )

    def chat(self, url: str, question: str) -> dict:
        """
        RAG chat: recupera chunks relevantes e responde com timestamps.

        Args:
            url: URL do vídeo.
            question: Pergunta do usuário.

        Returns:
            Dicionário com 'answer' (str) e 'sources' (lista de referências com timestamps).
        """
        video_id = extract_video_id(url)
        logger.info(f"Chat RAG: buscando resposta para '{question}' no vídeo {video_id}")

        # Garantir que o vídeo está indexado
        if not self.vectorstore.video_exists(video_id):
            logger.info("Vídeo não indexado. Processando antes do chat...")
            self.process(url, format_type="summary", skip_rag=False)

        # Buscar chunks relevantes
        results = self.vectorstore.search(question, video_id=video_id, k=5)
        if not results:
            return {
                "answer": "Não encontrei informações relevantes no vídeo para responder à sua pergunta.",
                "sources": [],
            }

        # Montar contexto com timestamps
        context_parts = []
        sources = []
        for chunk in results:
            time_str = format_timestamp(chunk.start_time)
            link = create_youtube_link(video_id, chunk.start_time)
            context_parts.append(f"[{time_str}] (start={chunk.start_time}s) {chunk.text}")
            sources.append({
                "time": time_str,
                "link": link,
                "text": chunk.text[:80] + "..." if len(chunk.text) > 80 else chunk.text,
            })

        context_text = "\n\n".join(context_parts)

        # Consultar LLM com contexto
        try:
            result = self.llm.answer_with_context(
                question=question,
                context=context_text,
                video_id=video_id,
            )
            answer = result.get("answer", "Sem resposta.")
            best_time = result.get("start_time", 0.0)

            # Adicionar link do timestamp principal à resposta
            if best_time > 0:
                best_link = create_youtube_link(video_id, best_time)
                answer += f"\n\n📍 [Ir para o trecho no vídeo]({best_link})"

        except Exception as e:
            logger.error(f"Erro ao consultar LLM: {e}")
            answer = f"Erro ao gerar resposta: {e}"

        # Salvar sessão de chat
        try:
            messages = [
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer}
            ]
            self.library.save_chat_session(video_id, messages)
        except Exception as e:
            logger.error(f"Erro ao salvar sessão de chat: {e}")

        return {
            "answer": answer,
            "sources": sources,
        }

    def batch_process(
        self, urls: list[str], format_type: str = "summary", language: Optional[str] = None
    ) -> list[ProcessResult]:
        """
        Processa múltiplas URLs sequencialmente.

        Args:
            urls: Lista de URLs para processar.
            format_type: Formato de saída desejado.
            language: Idioma da saída.

        Returns:
            Lista de ProcessResult para cada URL processada com sucesso.
        """
        results = []
        for i, url in enumerate(urls, 1):
            logger.info(f"Processando vídeo {i}/{len(urls)}: {url}")
            try:
                res = self.process(url, format_type=format_type, language=language)
                results.append(res)
                logger.info(f"✓ Vídeo {i}/{len(urls)} processado com sucesso.")
            except Exception as e:
                logger.error(f"✗ Erro ao processar {url}: {e}")
        return results

    def export(
        self, url: str, format_type: str, output_path: Optional[str] = None
    ) -> Path:
        """
        Exporta a transcrição em diversos formatos (SRT, VTT, TXT, JSON, MD).

        Args:
            url: URL do vídeo.
            format_type: Formato de exportação (srt, vtt, txt, json, md).
            output_path: Caminho de saída personalizado.

        Returns:
            Path do arquivo exportado.
        """
        video_id = extract_video_id(url)

        # Extrair metadados
        try:
            metadata = extract_metadata(url)
        except Exception:
            metadata = VideoMetadata(video_id=video_id, title="Vídeo", url=url)

        # Transcrever (usa cache automaticamente)
        transcript = transcribe(url)

        # Definir caminho de saída
        if not output_path:
            output_path = str(
                self.config.transcripts_dir / f"{video_id}.{format_type}"
            )

        return export_transcript(transcript, metadata, format_type, output_path)

    def search(self, query: str) -> dict:
        """
        Busca vídeos na biblioteca e no vectorstore.

        Args:
            query: Termo de busca.

        Returns:
            Dicionário com resultados da biblioteca e vectorstore.
        """
        lib_results = self.library.search_videos(query)
        try:
            vs_results = self.vectorstore.search(query, k=5)
        except Exception:
            vs_results = []
        return {
            "library": lib_results,
            "vectorstore": vs_results,
        }

    def get_video_info(self, video_id: str) -> dict:
        """
        Retorna informações da biblioteca e status do vectorstore para um vídeo.
        """
        info = self.library.get_video(video_id)
        if not info:
            return {}
        info["in_vectorstore"] = self.vectorstore.video_exists(video_id)
        return info

    def list_library(self, platform: Optional[str] = None, limit: int = 50) -> list[dict]:
        """
        Lista as entradas da biblioteca.
        """
        return self.library.list_videos(platform=platform, limit=limit, offset=0)

    def add_tags(self, video_id: str, tags: list[str]) -> None:
        """
        Adiciona tags a um vídeo.
        """
        self.library.add_tags(video_id, tags)

    def get_stats(self) -> dict:
        """
        Combina estatísticas da biblioteca e do vectorstore.
        """
        lib_stats = self.library.get_stats()
        try:
            vs_count = self.vectorstore.collection.count() if hasattr(self.vectorstore, 'collection') else 0
        except Exception:
            vs_count = 0
        lib_stats['vectorstore_count'] = vs_count
        return lib_stats
