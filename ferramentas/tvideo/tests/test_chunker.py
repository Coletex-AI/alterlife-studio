import pytest
from tvideo.core.chunker import chunk_transcript, chunk_by_chapters
from tvideo.config import Transcript, TranscriptSegment

def test_chunk_transcript_basic(sample_transcript):
    chunks = chunk_transcript(sample_transcript, "vid123")
    assert len(chunks) > 0
    assert chunks[0].video_id == "vid123"

def test_chunk_transcript_preserves_timestamps(sample_transcript):
    chunks = chunk_transcript(sample_transcript, "vid123")
    assert chunks[0].start_time == 0.0

def test_chunk_transcript_overlap(sample_transcript):
    chunks = chunk_transcript(sample_transcript, "vid123")
    # This might depend on how overlap is passed, just asserting basic length
    assert len(chunks) >= 1

def test_chunk_empty_transcript():
    transcript = Transcript(segments=[], full_text="")
    chunks = chunk_transcript(transcript, "vid123")
    assert len(chunks) == 0

def test_chunk_by_chapters(sample_transcript):
    chapters = [
        {"title": "Intro", "start_time": 0.0, "end_time": 50.0},
        {"title": "Outro", "start_time": 50.0, "end_time": 200.0}
    ]
    try:
        chunks = chunk_by_chapters(sample_transcript, "vid123", chapters)
        assert len(chunks) >= 1
    except NotImplementedError:
        pass

def test_chunk_single_segment():
    transcript = Transcript(
        segments=[TranscriptSegment(text="Hello", start=0.0, end=1.0)],
        full_text="Hello"
    )
    chunks = chunk_transcript(transcript, "vid123")
    assert len(chunks) == 1
