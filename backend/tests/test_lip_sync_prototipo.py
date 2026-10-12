"""P59: convenção de sinal e recusa de deslocamentos não identificáveis."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ARQUIVO = Path(__file__).resolve().parents[2] / "scripts" / "vozes" / "diagnosticar_lip_sync.py"
_spec = importlib.util.spec_from_file_location("lip_sync_p59", ARQUIVO)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


@pytest.mark.parametrize("lag", [-6, 0, 6])
def test_estimate_preserves_audio_shift_sign_without_wrapping(lag):
    audio = np.random.default_rng(59).uniform(size=144)
    mouth = np.zeros_like(audio)
    if lag > 0:
        mouth[lag:] = audio[:-lag]
    elif lag < 0:
        mouth[:lag] = audio[-lag:]
    else:
        mouth[:] = audio
    result = script.estimate(mouth, audio, 24, 0.75)
    assert result["mouth_minus_audio_ms"] == lag * 1000 / 24
    assert result["audio_shift_proposal_ms"] == lag * 1000 / 24
    assert result["correlation"] == 1


def test_silence_cannot_propose_shift():
    result = script.estimate(np.arange(144), np.zeros(144), 24, 0.75)
    assert not result["reliable_peak"]
    assert result["audio_shift_proposal_ms"] is None


def test_peak_at_search_boundary_cannot_propose_shift():
    audio = np.random.default_rng(60).uniform(size=144)
    mouth = np.zeros_like(audio)
    mouth[18:] = audio[:-18]
    result = script.estimate(mouth, audio, 24, 0.75)
    assert result["mouth_minus_audio_ms"] == 750
    assert result["at_search_boundary"]
    assert result["audio_shift_proposal_ms"] is None


def test_repeated_openings_cannot_choose_unique_shift():
    audio = np.tile([0.0, 1.0, 1.0, 0.0], 36)
    result = script.estimate(audio, audio, 24, 0.75)
    assert result["peak_margin"] == 0
    assert result["audio_shift_proposal_ms"] is None


def test_aperture_ignores_dark_face_edge_and_measures_inner_cavity():
    image = np.full((60, 95), 80, dtype=np.uint8)
    image[:, :8] = 10
    image[25:37, 30:65] = 10
    opening, mask = script.aperture(image, 35)
    assert opening == 12 / 60
    assert np.all(mask[25:37, 30:65] == 255)
    assert not mask[:, :8].any()
