"""V06: fluxo real com boca sintética, rejeição de silêncio e revisão reversível."""
from __future__ import annotations

import hashlib
import subprocess
import wave
from dataclasses import replace

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.assembly import ClipEditProposal
from alterlife.exports.ffmpeg import montage_args
from alterlife.timeline import edit_service, lip_sync_measure
from alterlife.timeline.outputs import clip_files
from alterlife.timeline.service import get_timeline
from midia_sintetica import FFMPEG, FFPROBE, needs_ffmpeg
from montagem_autoral_apoio import blocos, importar, linha, obra
from obra_autoral_apoio import cena

pytestmark = needs_ffmpeg
MOUTH = (50, 150, 60, 40)
ANCHOR = (30, 30, 100, 90)


def speaking_video(root, lag=2, silent=False):
    """Áudio lag quadros depois da abertura, com textura estável fora da boca."""
    fps, count = 24, 192
    heights = np.random.default_rng(606).integers(2, 30, count)
    texture = np.random.default_rng(607).integers(70, 220, (90, 100, 3), dtype=np.uint8)
    video = root / "mouth.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 240))
    for height in heights:
        frame = np.full((240, 160, 3), 150, dtype=np.uint8)
        frame[30:120, 30:130] = texture
        frame[170 - height // 2:170 - height // 2 + height, 65:95] = 0
        writer.write(frame)
    writer.release()
    amplitudes = np.zeros(count)
    if not silent:
        if lag >= 0:
            amplitudes[lag:] = heights[:count - lag] / 100
        else:
            amplitudes[:lag] = heights[-lag:] / 100
    samples_per_frame = 2000
    t = np.arange(count * samples_per_frame) / 48000
    signal = np.repeat(amplitudes, samples_per_frame) * np.sin(2 * np.pi * 700 * t)
    audio = root / "mouth.wav"
    with wave.open(str(audio), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes((signal * 32767).astype("<i2").tobytes())
    result = root / "speaking.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(video), "-i", str(audio),
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", str(result)],
                   check=True, timeout=60)
    return result


def imported(settings, db, store, path):
    settings = replace(settings, ffmpeg_path=FFMPEG)
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:18966")
    e = obra(db, store, lambda e: [cena(e, "Fala", 8)])
    bid = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, bid, path)
    return client, e.project_id, bid


def measure(client, pid, bid):
    sha = linha(client, pid)["timeline_sha256"]
    base = f"/api/projects/{pid}/timeline/blocks/{bid}/lip-sync"
    r = client.post(base, json={"mouth": MOUTH, "anchor": ANCHOR, "expected_timeline_sha256": sha})
    assert r.status_code == 200, r.text
    return base, sha, r.json()


def test_measure_apply_reset_preserves_source_and_history(settings, db, store, tmp_path):
    path = speaking_video(tmp_path)
    source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    client, pid, bid = imported(settings, db, store, path)
    base, sha, measured = measure(client, pid, bid)
    assert measured["measured"] and measured["correlation"] > 0.9
    assert measured["audio_delay_ms"] == pytest.approx(83.333, abs=0.1)
    assert linha(client, pid)["clips"][0]["edit"] is None
    assert client.get(base + f'/{measured["id"]}/preview').headers["content-type"] == "video/mp4"
    assert client.post(base + f'/{measured["id"]}/apply', headers={"X-Alterlife-Agente": "codex"},
                       json={"expected_timeline_sha256": sha}).status_code == 403
    applied = client.post(base + f'/{measured["id"]}/apply', json={"expected_timeline_sha256": sha})
    assert applied.status_code == 200, applied.text
    timeline = applied.json()
    assert timeline["timeline_sha256"] != sha
    edit = timeline["clips"][0]["edit"]
    assert edit["audio_shift_us"] == -83333
    assert client.post(base + f'/{measured["id"]}/apply', json={"expected_timeline_sha256": sha}).status_code == 409
    reset = client.post(base + "/reset", json={"expected_timeline_sha256": timeline["timeline_sha256"]})
    assert reset.status_code == 200, reset.text
    history = reset.json()["clips"][0]["edits"]
    assert history[0]["action"] == "restore" and history[0]["audio_shift_us"] == 0
    assert history[1]["id"] == edit["id"] and history[1]["audio_shift_us"] == -83333
    assert history[1]["superseded_at"] and not history[1]["applied"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == source_hash


def test_silent_audio_offers_neither_preview_nor_adjustment(settings, db, store, tmp_path):
    client, pid, bid = imported(settings, db, store, speaking_video(tmp_path, silent=True))
    base, sha, measured = measure(client, pid, bid)
    assert measured["message"] == "não deu para medir" and measured["correlation"] < 0.5
    assert not measured["measured"] and measured["correction_ms"] is None and measured["audio_delay_ms"] is None
    assert client.get(base + f'/{measured["id"]}/preview').status_code == 422
    assert client.post(base + f'/{measured["id"]}/apply', json={"expected_timeline_sha256": sha}).status_code == 422
    assert linha(client, pid)["clips"][0]["edits"] == []


def test_apply_and_undo_keep_current_cut_and_volume(settings, db, store, tmp_path):
    client, pid, bid = imported(settings, db, store, speaking_video(tmp_path))
    edit_url = f"/api/projects/{pid}/timeline/blocks/{bid}/edit"
    proposal = {"source_in_us": 1_000_000, "source_out_us": 7_000_000, "gain_db": -3}
    checked = client.post(edit_url + "/check", json=proposal).json()
    saved = client.post(edit_url, json={
        **proposal, "expected_timeline_sha256": checked["timeline_sha256"],
        "base_edit_id": None, "expected_proposal_sha256": checked["proposal_sha256"],
        "acknowledged_risks": [r["key"] for r in checked["risks"]], "note": "Corte ouvido no ensaio.",
    })
    assert saved.status_code == 200, saved.text
    base, sha, measured = measure(client, pid, bid)
    assert measured["measured"]
    applied = client.post(base + f'/{measured["id"]}/apply', json={"expected_timeline_sha256": sha})
    assert applied.status_code == 200, applied.text
    edit = applied.json()["clips"][0]["edit"]
    assert {key: edit[key] for key in proposal} == proposal
    assert edit["audio_shift_us"] == -83333
    reset = client.post(base + "/reset", json={"expected_timeline_sha256": applied.json()["timeline_sha256"]})
    assert reset.status_code == 200, reset.text
    restored = reset.json()["clips"][0]["edit"]
    assert {key: restored[key] for key in proposal} == proposal and restored["audio_shift_us"] == 0
    assert restored["id"] != edit["id"]
    assert reset.json()["clips"][0]["edits"][1]["id"] == edit["id"]


@pytest.mark.parametrize("lag", [-2, 2])
def test_montage_moves_audio_in_both_directions_before_cut(settings, db, store, tmp_path, lag):
    path = speaking_video(tmp_path, lag=lag)
    client, pid, bid = imported(settings, db, store, path)
    before = get_timeline(db, store, pid)
    proposal = ClipEditProposal(source_in_us=1_000_000, source_out_us=7_000_000, gain_db=-3,
                                audio_shift_us=round(-lag * 1e6 / 24))
    checked = edit_service.check_clip_edit(db, store, settings, pid, bid, proposal)
    r = client.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit", json={
        **proposal.model_dump(), "expected_timeline_sha256": before.timeline_sha256,
        "base_edit_id": None, "expected_proposal_sha256": checked.proposal_sha256,
        "acknowledged_risks": [r.key for r in checked.risks], "note": "Trecho conferido no ensaio sintético.",
    })
    assert r.status_code == 200, r.text
    timeline = get_timeline(db, store, pid)
    output = tmp_path / "montage.mp4"
    argv = montage_args(FFMPEG, timeline, None, False, clip_files(db, store, timeline), (160, 240), output,
                        audio_mode="adaptation")
    subprocess.run(argv, check=True, capture_output=True, timeout=120)
    args = type("Args", (), dict(video=output, output=tmp_path / "diagnosed", audio=None, ffmpeg=FFMPEG,
        ffprobe=FFPROBE, mouth=MOUTH, anchor=ANCHOR, dark_threshold=35, min_tracking=0.6,
        max_lag_s=0.75, audio_offset_ms=0))()
    diagnosed = lip_sync_measure.diagnose(args)
    assert diagnosed["mouth_minus_audio_ms"] == pytest.approx(0, abs=1000 / 30)
    assert diagnosed["correlation"] > 0.8
    assert timeline.duration_us == 6_000_000
