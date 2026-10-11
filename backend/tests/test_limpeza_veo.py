"""P30: proveniência, limites das falas e preservação das outras trilhas, com FFmpeg real."""
from __future__ import annotations

import json
import sqlite3
import subprocess

import numpy as np
import pytest

from alterlife.domain.assembly import SpeechItem
from alterlife.exports.audio_cleanup import speech_cleanup_plan
from alterlife.exports.ffmpeg import montage_args
from midia_sintetica import FFMPEG, needs_ffmpeg
from test_montagem_perfis import S, _clip, _timeline


def _speech(start, end):
    return SpeechItem(id=f"s{start}", number=1, revision=1, start_us=start, end_us=end, text="Oi.", text_sha256="a" * 64)


def _receipt(model, origin):
    return json.dumps(dict(model=model, audio_origin=origin, source="formulario", informed_by="teste",
                           informed_kind="agent", at="2026-10-11T00:00:00Z"))


@pytest.mark.parametrize("model,origin,expected", [
    ("VEO 3.1 Fast", "modelo", True), ("veo3_fast", "modelo", True),
    ("Omni 1.1 Flash", "modelo", False), (None, "modelo", False),
    ("VEO 3", "tts_externo", False), ("VEO 3", None, False),
])
def test_so_fala_de_veo_confirmado_recebe_limpeza(model, origin, expected):
    clip = _clip(1, 2 * S, 5 * S, source_in_us=S, source_out_us=4 * S, has_generated_audio=True, audio_policy="preserve")
    timeline = _timeline([clip], 5 * S).model_copy(update={"speech_items": [
        _speech(0, S), _speech(1500000, 2500000), _speech(2400000, 3500000), _speech(4500000, 6 * S),
    ]})
    with sqlite3.connect(":memory:") as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE generation_results (id TEXT, receipt_json TEXT)")
        conn.execute("INSERT INTO generation_results VALUES (?, ?)", ("r1", _receipt(model, origin)))
        plan = speech_cleanup_plan(conn, timeline, "original")
        assert plan == ({"r1": [[0, 1500000], [2500000, 3 * S]]} if expected else {})
        # No trecho deslocado, os mesmos instantes relativos à fala e ao clipe.
        shifted = timeline.model_copy(update={"clips": [clip.model_copy(update={"timeline_start_us": 0, "timeline_end_us": 3 * S})]})
        assert speech_cleanup_plan(conn, shifted, "original", speech_offset_us=2 * S) == plan
        muted = timeline.model_copy(update={"clips": [clip.model_copy(update={"audio_policy": "mute"})]})
        assert speech_cleanup_plan(conn, muted, "original") == {}


@needs_ffmpeg
def test_ffmpeg_limpa_so_intervalo_e_preserva_a_trilha_original(tmp_path):
    # Ruído determinístico + tom de voz; música independente de 3 kHz na fonte original.
    clip_path, music_path = tmp_path / "fala.mkv", tmp_path / "musica.wav"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=144x256:r=30:d=3",
                    "-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.003:seed=42:sample_rate=48000:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=400:sample_rate=48000:duration=3",
                    "-filter_complex", "[1:a][2:a]amix=inputs=2:normalize=0[a]", "-map", "0:v", "-map", "[a]",
                    "-c:v", "ffv1", "-c:a", "pcm_s16le", str(clip_path)], check=True, timeout=30)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=3000:sample_rate=48000:duration=3",
                    str(music_path)], check=True, timeout=30)
    clip = _clip(1, 0, 3 * S, has_generated_audio=True, audio_policy="generated")
    timeline = _timeline([clip], 3 * S)

    def render(clean, music):
        args = montage_args(FFMPEG, timeline, music_path if music else None, music, {"r1": clip_path},
                            (144, 256), None, audio_only=True, speech_cleanup={"r1": [[S, 2 * S]]} if clean else None)
        raw = subprocess.run(args[:-3] + ["-c:a", "pcm_f32le", "-f", "f32le", "-"], capture_output=True, check=True, timeout=30)
        return np.frombuffer(raw.stdout, dtype="<f4").reshape(-1, 2)[:, 0]

    before, after = render(False, False), render(True, False)
    # Fora das bordas: bypass fora da fala preserva as amostras.
    for start, end in ((0.2, 0.8), (2.2, 2.8)):
        a, b = int(start * 48000), int(end * 48000)
        np.testing.assert_allclose(after[a:b], before[a:b], atol=1e-7, rtol=0)
    a, b = 60000, 84000
    frequencies = np.fft.rfftfreq(b - a, 1 / 48000)
    old, new = [np.abs(np.fft.rfft(x[a:b])) for x in (before, after)]
    band = (frequencies >= 4000) & (frequencies <= 12000)
    assert np.sum(new[band] ** 2) < np.sum(old[band] ** 2) * 0.6
    voice = np.argmin(abs(frequencies - 400))
    assert 0.85 < new[voice] / old[voice] < 1.05
    # A contribuição da música continua idêntica durante a fala limpa.
    np.testing.assert_allclose(render(True, True) - after, render(False, True) - before, atol=1e-7, rtol=0)
