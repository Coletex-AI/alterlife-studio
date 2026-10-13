import pytest
from tvideo.rag.timestamps import extract_timestamps_from_text, add_youtube_links_to_text, find_best_timestamp

def test_extract_timestamps_from_text():
    text = "Look at this [00:01:23] and this [01:23]."
    timestamps = extract_timestamps_from_text(text)
    assert len(timestamps) >= 1

def test_extract_timestamps_multiple():
    text = "Start at [00:05], go to [01:00:00]"
    timestamps = extract_timestamps_from_text(text)
    assert len(timestamps) == 2

def test_add_youtube_links():
    text = "Look at [00:01:23]"
    linked = add_youtube_links_to_text(text, "vid123")
    assert "youtu.be/vid123" in linked

def test_find_best_timestamp(sample_chunks):
    ts = find_best_timestamp(sample_chunks, "Segment 5")
    assert isinstance(ts, float)
    assert ts >= 0.0
