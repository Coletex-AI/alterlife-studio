"""V04 (P08): evidência de voz por fala — altura (F0 mediana), fração vozeada e energia — e o `voz` do pacote.

Heurística, não diarização: grave abaixo de 155 Hz, aguda acima de 175 Hz, indefinida entre os dois ou sem voz.
O pacote só usa a medida da análise cujos tempos são exatamente os da fala atual; a análise mais recente vale."""

from __future__ import annotations

import json
import uuid
import wave
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from alterlife.analysis import voice
from alterlife.api.app import create_app
from alterlife.projects.service import get_workspace
from test_pacote_analise import BASE, _export
from test_propostas import piloto  # noqa: F401 - fixture

RATE = 16_000


def _voice(hz: float, seconds: float = 1.0) -> np.ndarray:
    """Som vozeado sintético: fundamental + harmônicos decrescentes, como uma vogal sustentada."""
    t = np.arange(int(seconds * RATE)) / RATE
    return sum(0.3 / k * np.sin(2 * np.pi * hz * k * t) for k in range(1, 6)).astype(np.float32)


def test_altura_separa_grave_aguda_e_faixa_indefinida() -> None:
    for hz, label in ((110, "grave"), (230, "aguda"), (165, "indefinida")):
        measured = voice.measure_span(_voice(hz), RATE)
        assert abs(measured[voice.F0_KEY] - hz) < 6, (hz, measured)
        assert measured[voice.VOICED_KEY] > 0.8
        assert voice.describe(measured)["voz"] == label


def test_silencio_e_ruido_nao_tem_altura() -> None:
    quiet = voice.measure_span(np.zeros(RATE, dtype=np.float32), RATE)
    assert quiet == {voice.ENERGY_KEY: voice.FLOOR_DB, voice.VOICED_KEY: 0.0}
    noise = voice.measure_span(np.random.default_rng(1).normal(0, 0.2, RATE).astype(np.float32), RATE)
    assert voice.F0_KEY not in noise
    described = voice.describe(noise)
    assert described["voz"] == "indefinida" and described["voz_hz"] is None and described["voz_motivo"]
    assert voice.describe(None)["voz"] == "indefinida"  # fala sem medida (análise antiga ou fala editada)


def test_cada_fala_e_medida_no_proprio_trecho_do_wav(tmp_path: Path) -> None:
    audio = np.concatenate([_voice(110), np.zeros(RATE // 2, dtype=np.float32), _voice(230)])
    path = tmp_path / "audio.wav"
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((audio * 32767).astype("<i2").tobytes())
    spans = [(0, 1_000_000), (1_500_000, 2_500_000), (1_000_000, 1_500_000), (2_000_000, 2_000_000)]
    out = voice.measure_segments(path, [{"start_us": a, "end_us": b} for a, b in spans])
    assert [voice.describe(m)["voz"] for m in out] == ["grave", "aguda", "indefinida", "indefinida"]
    assert out[3] == {}


def _run(conn, project_id: str, media_id: str, created_at: str, rows: list[tuple[int, int, dict]]) -> None:
    run_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO analysis_runs (id, project_id, job_id, source_media_id, mode, params_json, media_json, "
        "speech_json, audio_json, visual_json, blocks_json, limitations_json, timings_json, created_at) "
        "VALUES (?, ?, NULL, ?, 'proposal', '{}', '{}', '{}', '{}', '{}', '{}', '[]', '{}', ?)",
        (run_id, project_id, media_id, created_at),
    )
    for position, (start, end, quality) in enumerate(rows, start=1):
        conn.execute(
            "INSERT INTO analysis_segments (run_id, position, start_us, end_us, text, quality_json) "
            "VALUES (?, ?, ?, ?, 'x', ?)",
            (run_id, position, start, end, json.dumps(quality)),
        )


def test_pacote_leva_a_voz_pelos_tempos_exatos_e_pela_analise_mais_recente(settings, db, store, piloto):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    media = next(m.id for m in ws.media if m.role == "original")
    block = ws.blocks[0]
    segs = [s for s in ws.segments if block.id in s.block_ids][:2]
    assert len(segs) == 2
    first, second = segs
    grave = {voice.F0_KEY: 112.0, voice.VOICED_KEY: 0.6, voice.ENERGY_KEY: -22.0}
    aguda = {voice.F0_KEY: 240.0, voice.VOICED_KEY: 0.5, voice.ENERGY_KEY: -25.0}
    with db.transaction() as conn:
        _run(conn, piloto, media, "2026-01-01T00:00:00Z", [(first.start_us, first.end_us, aguda)])
        # Análise mais nova: corrige a primeira fala; a segunda tem outros tempos (a fala foi editada depois).
        _run(conn, piloto, media, "2026-02-01T00:00:00Z",
             [(first.start_us, first.end_us, grave), (second.start_us, second.end_us + 1, aguda)])  # fmt: skip
    client = TestClient(create_app(settings), base_url=BASE)
    _package, archive = _export(client, piloto, [block.id])
    by_id = {s["segment_id"]: s for s in json.loads(archive.read("transcricao.json"))["segments"]}
    assert (by_id[first.id]["voz"], by_id[first.id]["voz_hz"]) == ("grave", 112.0)
    assert (by_id[second.id]["voz"], by_id[second.id]["voz_hz"]) == ("indefinida", None)
    assert "voz: grave 112 Hz" in archive.read("transcricao.txt").decode("utf-8")
