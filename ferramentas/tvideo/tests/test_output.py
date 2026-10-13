import pytest
from tvideo.output.markdown import format_timestamp, create_youtube_link, transcript_to_markdown, create_context_markdown
from tvideo.output.exporter import export_srt, export_vtt, export_txt, export_json, list_formats

def test_format_timestamp_seconds():
    assert "00:" in format_timestamp(45)

def test_format_timestamp_minutes():
    assert "02:" in format_timestamp(125)

def test_format_timestamp_hours():
    assert "01:" in format_timestamp(3665)

def test_create_youtube_link():
    link = create_youtube_link("dQw4w9WgXcQ", 65)
    assert "t=65" in link
    assert "dQw4w9WgXcQ" in link

def test_transcript_to_markdown(sample_transcript, sample_metadata):
    md = transcript_to_markdown(sample_transcript, sample_metadata)
    assert sample_metadata.title in md
    assert "Segment 0" in md

def test_create_context_markdown(sample_transcript, sample_metadata):
    md = create_context_markdown(sample_transcript, sample_metadata)
    assert "Segment 0" in md

def test_export_srt(tmp_path, sample_transcript):
    out_file = tmp_path / "out.srt"
    export_srt(sample_transcript, str(out_file))
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "00:00:" in content
    assert "Segment 0" in content

def test_export_vtt(tmp_path, sample_transcript):
    out_file = tmp_path / "out.vtt"
    export_vtt(sample_transcript, str(out_file))
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "WEBVTT" in content
    assert "Segment 0" in content

def test_export_txt(tmp_path, sample_transcript):
    out_file = tmp_path / "out.txt"
    export_txt(sample_transcript, str(out_file))
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "Segment 0" in content

def test_export_json(tmp_path, sample_transcript, sample_metadata):
    out_file = tmp_path / "out.json"
    export_json(sample_transcript, sample_metadata, str(out_file))
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "Segment 0" in content

def test_list_formats():
    formats = list_formats()
    assert "srt" in formats
    assert "vtt" in formats
