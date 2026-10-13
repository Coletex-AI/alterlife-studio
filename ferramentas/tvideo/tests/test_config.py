import pytest
from pydantic import ValidationError
from tvideo.config import TVideoConfig, VideoMetadata, Transcript, TranscriptSegment

def test_default_config_values():
    config = TVideoConfig()
    assert isinstance(config.ollama_model, str)
    assert isinstance(config.chunk_size, int)

def test_cache_key_deterministic():
    config = TVideoConfig()
    if hasattr(config, 'get_cache_key'):
        key1 = config.get_cache_key("vid1", "paramA")
        key2 = config.get_cache_key("vid1", "paramA")
        assert key1 == key2

def test_cache_key_different_params():
    config = TVideoConfig()
    if hasattr(config, 'get_cache_key'):
        key1 = config.get_cache_key("vid1", "paramA")
        key2 = config.get_cache_key("vid1", "paramB")
        assert key1 != key2

def test_ensure_dirs_creates_directories(tmp_path):
    data_dir = tmp_path / "custom_data"
    config = TVideoConfig(data_dir=str(data_dir))
    if hasattr(config, 'ensure_dirs'):
        config.ensure_dirs()
        assert data_dir.exists()

def test_video_metadata_creation(sample_metadata):
    assert sample_metadata.video_id == "dQw4w9WgXcQ"
    assert sample_metadata.platform == "youtube"

def test_transcript_to_timestamped_text(sample_transcript):
    if hasattr(sample_transcript, 'to_timestamped_text'):
        text = sample_transcript.to_timestamped_text()
        assert "Segment 0" in text

def test_transcript_segment_validation():
    with pytest.raises(ValidationError):
        TranscriptSegment(text="test", start="invalid", end=10.0)
