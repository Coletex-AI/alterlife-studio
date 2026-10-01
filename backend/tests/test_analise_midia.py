"""3A/3B sobre vídeos sintéticos: leitura das imagens (mudanças, transições, exposição, nitidez) e do áudio
(trilha escolhida, pausas relativas, som sem fala transcrita). Mesmos parâmetros = mesmo resultado."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

from alterlife.analysis import audio, visual
from alterlife.domain.errors import InvalidOperation
from midia_sintetica import FFMPEG, make_video, needs_ffmpeg

pytestmark = needs_ffmpeg


@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("analise")


@pytest.fixture(scope="module")
def cuts(folder: Path) -> Path:
    return make_video(
        folder / "cortes.mp4", [("grade", 2), ("barras", 2), ("cores", 2)], audio=[(0.2, 1.5), (2.5, 4.0)]
    )


@pytest.fixture(scope="module")
def fade(folder: Path) -> Path:
    return make_video(folder / "fade.mp4", [("grade", 2), ("mandelbrot", 2)], fade=0.8)


@pytest.fixture(scope="module")
def static(folder: Path) -> Path:
    return make_video(folder / "parado.mp4", [("cinza", 4)], audio=[(0.0, 4.0)])


def scan(path: Path, duration_s: float, **kwargs) -> visual.VisualScan:
    return visual.scan_video(
        FFMPEG, path, duration_us=int(duration_s * 1_000_000), width=144, height=256, fps="30", **kwargs
    )


# ------------------------------------------------------------------ imagens


def test_cortes_secos_viram_candidatos_no_instante_certo(cuts: Path) -> None:
    result = scan(cuts, 6)
    times = [c.time_us for c in result.changes]
    assert len(times) == 2
    assert abs(times[0] - 2_000_000) <= 250_000 and abs(times[1] - 4_000_000) <= 250_000
    assert all(c.kind == "cut" for c in result.changes)
    assert result.analysis_fps > 0 and result.times_us[0] == 0
    assert result.params["width"] == visual.SCAN_WIDTH


def test_dissolucao_vira_transicao_gradual_com_janela(fade: Path) -> None:
    result = scan(fade, 4)
    assert len(result.changes) == 1
    change = result.changes[0]
    assert change.kind == "gradual"
    assert change.window_end_us - change.window_start_us >= 300_000
    assert 1_800_000 <= change.time_us <= 3_000_000
    inside = [
        m
        for t, m in zip(result.times_us, result.metrics, strict=True)
        if change.window_start_us < t < change.window_end_us
    ]
    assert inside and all(m.in_transition for m in inside)


def test_video_parado_nao_tem_mudanca_e_diz_isso(static: Path) -> None:
    result = scan(static, 4)
    assert result.changes == []
    assert "nenhuma mudança visual" in " ".join(result.limitations).lower()


def test_trecho_escuro_e_trecho_desfocado_sao_medidos(folder: Path) -> None:
    dark = scan(make_video(folder / "escuro.mp4", [("grade", 2), ("escuro", 2)]), 4)
    late = [m for t, m in zip(dark.times_us, dark.metrics, strict=True) if t > 2_400_000]
    early = [m for t, m in zip(dark.times_us, dark.metrics, strict=True) if t < 1_600_000]
    assert late and all(m.dark for m in late) and not any(m.dark for m in early)
    blur = scan(make_video(folder / "desfoque.mp4", [("grade", 2), ("desfocado", 2)]), 4)
    sharp = [m.sharpness for t, m in zip(blur.times_us, blur.metrics, strict=True) if t < 1_600_000]
    soft = [m.sharpness for t, m in zip(blur.times_us, blur.metrics, strict=True) if t > 2_400_000]
    assert max(soft) < 0.5 * min(sharp)


def test_mesma_entrada_mesmo_resultado(cuts: Path) -> None:
    first, second = scan(cuts, 6), scan(cuts, 6)
    assert first.metrics == second.metrics and first.changes == second.changes


def test_frames_extraidos_no_instante_do_quadro(cuts: Path, tmp_path: Path) -> None:
    times = [0, 1_000_000, 2_500_000, 5_966_667]
    extracted = visual.extract_frames(FFMPEG, cuts, times, tmp_path / "frames", fps="30")
    assert [e.time_us for e in extracted] == [0, 1_000_000, 2_500_000, 5_966_667]
    assert all(e.path.is_file() and e.path.stat().st_size > 1000 for e in extracted)
    assert extracted[0].path.read_bytes()[:3] == b"\xff\xd8\xff"
    assert (extracted[0].width, extracted[0].height) == (144, 256)


def test_instante_no_quadro_do_video() -> None:
    assert visual.snap_to_frame(2_510_000, "30") == 2_500_000
    assert visual.snap_to_frame(2_520_000, "30") == 2_533_333
    assert visual.snap_to_frame(2_510_000, None) == 2_510_000


# ------------------------------------------------------------------ áudio


def test_extrai_a_trilha_escolhida_em_wav_mono_16k(folder: Path, tmp_path: Path) -> None:
    two = make_video(folder / "duas.mp4", [("grade", 2)], audio=[(0.0, 2.0)], tracks=["por", "eng"])
    out = audio.extract_wav(FFMPEG, two, 1, tmp_path / "trilha2.wav", tracks=2)
    with wave.open(str(out)) as handle:
        assert (handle.getnchannels(), handle.getframerate(), handle.getsampwidth()) == (1, 16000, 2)
        assert abs(handle.getnframes() - 32000) < 1600
    with pytest.raises(InvalidOperation) as failure:
        audio.extract_wav(FFMPEG, two, 2, tmp_path / "x.wav", tracks=2)
    assert "trilha 3" in failure.value.message.lower()


def test_pausas_relativas_ao_proprio_audio(cuts: Path, tmp_path: Path) -> None:
    wav = audio.extract_wav(FFMPEG, cuts, 0, tmp_path / "a.wav", tracks=1)
    env = audio.envelope(wav)
    pauses = audio.find_pauses(env)
    inner = [p for p in pauses if p.start_us > 1_000_000 and p.end_us < 3_000_000]
    assert len(inner) == 1
    assert abs(inner[0].start_us - 1_500_000) <= 100_000 and abs(inner[0].end_us - 2_500_000) <= 100_000
    assert env.window_us == audio.WINDOW_US and env.params["threshold_db"] < env.params["p90_db"]


def test_som_sem_fala_transcrita(cuts: Path, tmp_path: Path) -> None:
    wav = audio.extract_wav(FFMPEG, cuts, 0, tmp_path / "b.wav", tracks=1)
    env = audio.envelope(wav)
    only_first = [(200_000, 1_500_000)]
    found = audio.sound_without_speech(env, only_first)
    assert len(found) == 1
    assert abs(found[0].start_us - 2_500_000) <= 150_000 and abs(found[0].end_us - 4_000_000) <= 150_000
    assert audio.sound_without_speech(env, [(200_000, 1_500_000), (2_500_000, 4_000_000)]) == []


def test_som_constante_nao_vira_pausa_nem_som_sem_fala(static: Path, tmp_path: Path) -> None:
    wav = audio.extract_wav(FFMPEG, static, 0, tmp_path / "c.wav", tracks=1)
    env = audio.envelope(wav)
    assert audio.find_pauses(env) == []


def test_releitura_na_taxa_original_separa_corte_de_dissolucao(cuts: Path, fade: Path) -> None:
    sharp = visual.refine_changes(FFMPEG, cuts, scan(cuts, 6), "30")
    assert [c.kind for c in sharp.changes] == ["cut", "cut"]
    assert [c.time_us for c in sharp.changes] == [2_000_000, 4_000_000]
    assert all(c.refined for c in sharp.changes)
    soft = visual.refine_changes(FFMPEG, fade, scan(fade, 4), "30")
    change = soft.changes[0]
    assert change.kind == "gradual" and change.refined
    # xfade de 0,8 s começando em 2,0 s
    assert (
        abs(change.window_start_us - 2_000_000) <= 120_000
        and abs(change.window_end_us - 2_800_000) <= 120_000
    )
