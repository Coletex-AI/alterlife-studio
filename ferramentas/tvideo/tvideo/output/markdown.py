import urllib.parse

def format_timestamp(seconds: float) -> str:
    """Converte segundos para o formato MM:SS ou HH:MM:SS."""
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"

def create_youtube_link(video_id: str, timestamp_seconds: float) -> str:
    """Cria uma URL do YouTube com um timestamp específico."""
    time_int = int(timestamp_seconds)
    return f"https://youtu.be/{video_id}?t={time_int}"

def transcript_to_markdown(transcript, metadata) -> str:
    """
    Converte uma transcrição em Markdown limpo com cabeçalho de metadados 
    e texto com timestamps baseados em links.
    """
    lines = []
    
    # Cabeçalho
    lines.append(f"# Transcrição: {metadata.title}")
    lines.append("")
    lines.append("## Metadados")
    lines.append(f"- **Autor:** {metadata.author}")
    lines.append(f"- **Duração:** {format_timestamp(metadata.duration)}")
    lines.append(f"- **Idioma:** {transcript.language}")
    if metadata.platform == 'youtube':
        lines.append(f"- **Link Original:** [Assistir no YouTube](https://youtube.com/watch?v={metadata.video_id})")
    lines.append("")
    lines.append("## Conteúdo")
    lines.append("")
    
    for segment in transcript.segments:
        time_str = format_timestamp(segment.start)
        
        # Criar link para timestamp se for youtube
        if metadata.platform == 'youtube':
            link = create_youtube_link(metadata.video_id, segment.start)
            time_display = f"[[{time_str}]]({link})"
        else:
            time_display = f"[{time_str}]"
            
        speaker_prefix = f"**{segment.speaker}:** " if segment.speaker else ""
        lines.append(f"{time_display} {speaker_prefix}{segment.text}")
        lines.append("")
        
    return "\n".join(lines)

def create_context_markdown(transcript, metadata, summary: str = "") -> str:
    """
    Cria um documento de contexto otimizado para agentes de IA e RAG,
    combinando metadados, resumo gerado e a transcrição completa com timestamps.
    """
    lines = []
    
    lines.append(f"# Documento de Contexto: {metadata.title}")
    lines.append("")
    lines.append("## 1. Informações Básicas")
    lines.append(f"- ID: {metadata.video_id}")
    lines.append(f"- Título: {metadata.title}")
    lines.append(f"- Autor: {metadata.author}")
    lines.append(f"- Plataforma: {metadata.platform}")
    lines.append("")
    
    if summary:
        lines.append("## 2. Resumo/Análise Estruturada")
        lines.append(summary)
        lines.append("")
        
    lines.append("## 3. Transcrição Completa com Timestamps")
    for segment in transcript.segments:
        time_str = format_timestamp(segment.start)
        lines.append(f"[{time_str}] {segment.text}")
        
    return "\n".join(lines)
