import pytest
from unittest.mock import patch, MagicMock
from tvideo.core.downloader import extract_video_id, extract_metadata

def test_extract_video_id_youtube_standard():
    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("youtube.com/watch?v=12345678901") == "12345678901"

def test_extract_video_id_youtube_short():
    assert extract_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

def test_extract_video_id_youtu_be():
    assert extract_video_id("youtu.be/12345678901") == "12345678901"

def test_extract_video_id_shorts():
    assert extract_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

def test_extract_video_id_non_youtube_fallback():
    res = extract_video_id("https://vimeo.com/123456")
    assert isinstance(res, str)
    assert len(res) > 0

@patch("tvideo.core.downloader.yt_dlp.YoutubeDL")
def test_extract_metadata(mock_ytdl):
    mock_instance = MagicMock()
    mock_ytdl.return_value.__enter__.return_value = mock_instance
    mock_instance.extract_info.return_value = {
        "id": "dQw4w9WgXcQ",
        "title": "Never Gonna Give You Up",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "duration": 212,
        "uploader": "Rick Astley"
    }

    metadata = extract_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert metadata.video_id == "dQw4w9WgXcQ"
    assert metadata.title == "Never Gonna Give You Up"
    assert metadata.author == "Rick Astley"
    assert metadata.duration == 212
