import pytest
from pathlib import Path
from tvideo.config import VideoMetadata, TranscriptSegment, Transcript, Chunk, TVideoConfig

@pytest.fixture
def sample_metadata():
    return VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Rick Astley - Never Gonna Give You Up",
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        duration=212.0,
        author="Rick Astley",
        platform="youtube"
    )

@pytest.fixture
def sample_segments():
    return [
        TranscriptSegment(text=f"Segment {i}", start=i * 10.0, end=(i * 10.0) + 9.5)
        for i in range(20)
    ]

@pytest.fixture
def sample_transcript(sample_segments):
    full_text = " ".join(seg.text for seg in sample_segments)
    return Transcript(
        segments=sample_segments,
        language="en",
        source="auto",
        full_text=full_text
    )

@pytest.fixture
def sample_chunks(sample_transcript):
    chunks = []
    for i, seg in enumerate(sample_transcript.segments):
        chunks.append(Chunk(
            text=seg.text,
            start_time=seg.start,
            end_time=seg.end,
            video_id="dQw4w9WgXcQ",
            chunk_index=i,
            metadata={"source": "test"}
        ))
    return chunks

@pytest.fixture
def tmp_data_dir(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir

@pytest.fixture
def mock_config(tmp_data_dir):
    return TVideoConfig(
        data_dir=str(tmp_data_dir),
        db_path=str(tmp_data_dir / "tvideo.db"),
        chroma_persist_dir=str(tmp_data_dir / "chroma"),
        cache_dir=str(tmp_data_dir / "cache")
    )
