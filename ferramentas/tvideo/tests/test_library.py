import pytest
from tvideo.storage.library import VideoLibrary

@pytest.fixture
def library(tmp_path):
    return VideoLibrary(db_path=str(tmp_path / "test.db"))

def test_add_and_get_video(library, sample_metadata):
    library.add_video(sample_metadata)
    video = library.get_video("dQw4w9WgXcQ")
    assert video is not None
    assert video["title"] == "Rick Astley - Never Gonna Give You Up"

def test_list_videos(library, sample_metadata):
    library.add_video(sample_metadata)
    videos = library.list_videos()
    assert len(videos) == 1

def test_search_videos(library, sample_metadata):
    library.add_video(sample_metadata)
    results = library.search_videos("Astley")
    assert len(results) >= 1

def test_delete_video(library, sample_metadata):
    library.add_video(sample_metadata)
    library.delete_video("dQw4w9WgXcQ")
    assert library.get_video("dQw4w9WgXcQ") is None

def test_add_tags(library, sample_metadata):
    library.add_video(sample_metadata)
    library.add_tags("dQw4w9WgXcQ", ["music", "pop"])
    video = library.get_video("dQw4w9WgXcQ")
    assert "tags" in video

def test_search_by_tags(library, sample_metadata):
    library.add_video(sample_metadata)
    library.add_tags("dQw4w9WgXcQ", ["music"])
    results = library.search_by_tags(["music"])
    assert isinstance(results, list)

def test_save_and_get_chat_session(library):
    library.save_chat_session("vid123", [{"role": "user", "content": "hi"}])
    sessions = library.get_chat_sessions("vid123")
    assert isinstance(sessions, list)

def test_get_stats(library, sample_metadata):
    library.add_video(sample_metadata)
    stats = library.get_stats()
    assert stats is not None
    assert "total_videos" in stats

def test_duplicate_video_update(library, sample_metadata):
    library.add_video(sample_metadata)
    sample_metadata.title = "Updated Title"
    library.add_video(sample_metadata)
    video = library.get_video("dQw4w9WgXcQ")
    assert video["title"] == "Updated Title"
