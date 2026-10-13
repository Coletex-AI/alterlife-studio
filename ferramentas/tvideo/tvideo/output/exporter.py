import json
from pathlib import Path
from tvideo.output.markdown import transcript_to_markdown, format_timestamp

def _format_srt_time(seconds: float) -> str:
    """Formata tempo para SRT: HH:MM:SS,mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    msecs = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{msecs:03d}"

def _format_vtt_time(seconds: float) -> str:
    """Formata tempo para VTT: HH:MM:SS.mmm"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    msecs = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{msecs:03d}"

def export_srt(transcript, output_path: str | Path) -> Path:
    """Exporta a transcrição para formato SRT."""
    output_path = Path(output_path)
    lines = []
    
    for i, segment in enumerate(transcript.segments, 1):
        start_time = _format_srt_time(segment.start)
        end_time = _format_srt_time(segment.end)
        
        lines.append(str(i))
        lines.append(f"{start_time} --> {end_time}")
        if segment.speaker:
            lines.append(f"[{segment.speaker}] {segment.text}")
        else:
            lines.append(segment.text)
        lines.append("")
        
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path

def export_vtt(transcript, output_path: str | Path) -> Path:
    """Exporta a transcrição para formato WebVTT."""
    output_path = Path(output_path)
    lines = ["WEBVTT", ""]
    
    for segment in transcript.segments:
        start_time = _format_vtt_time(segment.start)
        end_time = _format_vtt_time(segment.end)
        
        lines.append(f"{start_time} --> {end_time}")
        if segment.speaker:
            lines.append(f"<v {segment.speaker}>{segment.text}</v>")
        else:
            lines.append(segment.text)
        lines.append("")
        
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path

def export_txt(transcript, output_path: str | Path) -> Path:
    """Exporta a transcrição em texto puro com timestamps."""
    output_path = Path(output_path)
    text = transcript.to_timestamped_text()
    output_path.write_text(text, encoding="utf-8")
    return output_path

def export_json(transcript, metadata, output_path: str | Path) -> Path:
    """Exporta os dados completos como JSON."""
    output_path = Path(output_path)
    
    data = {
        "metadata": metadata.model_dump(),
        "transcript": transcript.model_dump()
    }
    
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path

def export_markdown(content: str, output_path: str | Path) -> Path:
    """Exporta conteúdo para arquivo Markdown."""
    output_path = Path(output_path)
    output_path.write_text(content, encoding="utf-8")
    return output_path

def export(transcript, metadata, format_type: str, output_path: str | Path) -> Path:
    """
    Função universal de exportação.
    Suporta: srt, vtt, txt, json, md
    """
    format_type = format_type.lower()
    
    if format_type == 'srt':
        return export_srt(transcript, output_path)
    elif format_type == 'vtt':
        return export_vtt(transcript, output_path)
    elif format_type == 'txt':
        return export_txt(transcript, output_path)
    elif format_type == 'json':
        return export_json(transcript, metadata, output_path)
    elif format_type == 'md':
        md_content = transcript_to_markdown(transcript, metadata)
        return export_markdown(md_content, output_path)
    else:
        raise ValueError(f"Formato de exportação não suportado: {format_type}")


def list_formats() -> list[str]:
    """Lista formatos de exportação suportados."""
    return ["srt", "vtt", "txt", "json", "md"]
