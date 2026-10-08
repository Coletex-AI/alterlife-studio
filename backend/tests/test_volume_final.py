"""F2-23: volume padronizado no MP4 montado. ``loudnorm`` em duas passadas sobre a mistura final (alvo −14 LUFS,
pico verdadeiro −1,0 dBTP, LRA 11), conferido aqui por um ``ebur128`` próprio do teste no arquivo pronto.

Mídia sintética (ruído rosa), no caminho real da montagem: áudio original (modo ``original``) e áudio do clipe somado
pelo ``amix`` (modo ``adaptation``)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from alterlife.domain.assembly import TimelineClip, TimelineView
from alterlife.exports import ffmpeg
from alterlife.exports.ffmpeg import render_montage, verify_final
from midia_sintetica import FFMPEG, FFPROBE, needs_ffmpeg
from montagem_autoral_apoio import linha
from test_exportacao_final import _pronta, client, worker  # noqa: F401 - fixtures

S = 1_000_000
DURATION = 6 * S

# Ruído rosa em estéreo; o “pico” tem duas rajadas cortadas em 16 bits (picos entre amostras acima de 0 dBTP),
# como o ep. 3 (−15,8 LUFS, +0,2 dBTP).
AUDIO = {
    "baixo": "anoisesrc=color=pink:amplitude=0.04:sample_rate=48000:seed=1",
    "alto": "anoisesrc=color=pink:amplitude=0.8:sample_rate=48000:seed=2,volume=8dB",
    "pico": "anoisesrc=color=pink:amplitude=0.5:sample_rate=48000:seed=3,"
    "volume=enable='between(t,2,2.2)+between(t,4,4.2)':volume=14dB",
}


def _video(path: Path, audio: str) -> Path:
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", "6", "-i",
         "testsrc2=size=144x256:rate=30", "-f", "lavfi", "-t", "6", "-i",
         f"{audio},aformat=sample_fmts=s16:channel_layouts=stereo", "-c:v", "libx264", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


def _ebur128(path: Path) -> dict[str, float]:
    """Medida independente da do estúdio: o resumo do ``ebur128`` (integrado, LRA, pico verdadeiro)."""
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0", "-af",
         "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, timeout=120,
    )  # fmt: skip
    summary = run.stderr[run.stderr.rindex("Summary:") :]
    value = {k: float(re.search(rf"{k}:\s+(\S+)", summary)[1]) for k in ("I", "LRA", "Peak")}
    return {"integrated_lufs": value["I"], "lra_lu": value["LRA"], "true_peak_dbtp": value["Peak"]}


def _timeline(generated_audio: bool) -> TimelineView:
    clip = TimelineClip(
        block_id="b1", block_position=1, block_revision=1, block_title="Bloco 1", timeline_start_us=0,
        timeline_end_us=DURATION, status="ready", status_label="pronto", result_id="r1", result_name="r1.mp4",
        result_sha256="0" * 64, media_kind="video", clip_duration_us=DURATION, source_out_us=DURATION, fill_us=0,
        trimmed_us=0, has_generated_audio=generated_audio, audio_policy="mute", audio_policy_label="mudo",
        audio_policy_is_default=True, speech_segment_ids=[],
    )  # fmt: skip
    return TimelineView(
        project_id="p", duration_us=DURATION, audio_source={"media_id": "m"}, clips=[clip], issues=[],
        complete=True, label="completa", speech={"total": 0, "approved": 0}, final_blockers=[],
        timeline_sha256="a" * 64, speech_sha256="b" * 64, outputs=[], final=None,
    )  # fmt: skip


def _render(tmp_path: Path, kind: str, mode: str, **extra) -> tuple[Path, dict, dict]:
    """``original``: o som vem do vídeo original (clipe mudo); ``adaptation``: do clipe (``amix`` com o silêncio)."""
    sound = _video(tmp_path / f"{kind}.mp4", AUDIO[kind])
    before = _ebur128(sound)
    if mode == "original":
        timeline, source, files = _timeline(False), sound, {"r1": sound}
    else:
        timeline, source, files = _timeline(True), None, {"r1": sound}
    out = tmp_path / "saida" / f"{kind}-final.mp4"
    loudness = render_montage(
        FFMPEG, timeline, source, source is not None, files, (720, 1280), out, audio_mode=mode, profile="final",
        **extra,
    )  # fmt: skip
    check = verify_final(FFPROBE, out, DURATION, (720, 1280))
    assert check["ok"], check["problems"]  # o volume não muda duração, codec nem taxa
    return out, before, loudness


@needs_ffmpeg
@pytest.mark.parametrize(
    ("kind", "mode"), [("baixo", "original"), ("alto", "adaptation"), ("pico", "original")]
)
def test_baixo_alto_e_pico_saem_em_14_lufs_com_pico_ate_1_dbtp(tmp_path: Path, kind: str, mode: str) -> None:
    out, before, loudness = _render(tmp_path, kind, mode)
    # o insumo é mesmo o caso descrito
    if kind == "baixo":
        assert before["integrated_lufs"] < -24
    elif kind == "alto":
        assert before["integrated_lufs"] > -11
    else:
        assert before["true_peak_dbtp"] > 0
    after = _ebur128(out)
    assert abs(after["integrated_lufs"] + 14) <= 1.0, after
    assert after["true_peak_dbtp"] <= -1.0, after
    # o registro guarda a 1ª passada (antes) e a medida do arquivo pronto (depois)
    assert loudness["applied"] and loudness["requested"] and loudness["on_target"]
    assert abs(loudness["before"]["integrated_lufs"] - before["integrated_lufs"]) <= 0.5
    assert loudness["after"]["integrated_lufs"] == pytest.approx(after["integrated_lufs"], abs=0.1)
    assert loudness["after"]["true_peak_dbtp"] == pytest.approx(after["true_peak_dbtp"], abs=0.1)
    if kind == "pico":  # o pico acima de 0 dBTP não cabe num ganho único: o loudnorm limita
        assert loudness["mode"] == "dynamic"


@needs_ffmpeg
def test_pico_do_aac_acima_do_limite_recodifica_com_limitador_mais_baixo(tmp_path: Path, monkeypatch) -> None:
    """O AAC sobe o pico verdadeiro: com o limitador começando alto demais (−0,3 dBTP), a 1ª codificação passa de
    −1,0 dBTP; o som é codificado de novo com o limitador mais baixo, e o arquivo sai dentro."""
    monkeypatch.setitem(ffmpeg.LOUDNESS_TARGET, "limiter_dbtp", -0.3)
    out, _, loudness = _render(tmp_path, "pico", "original")
    after = _ebur128(out)
    assert loudness["attempts"] >= 2 and loudness["limiter_dbtp"] < -0.3, loudness
    assert after["true_peak_dbtp"] <= -1.0 and abs(after["integrated_lufs"] + 14) <= 1.0, after
    assert not list((tmp_path / "saida").glob("*.som.m4a"))  # o som intermediário não fica


@needs_ffmpeg
def test_desligado_no_pedido_o_som_sai_como_entrou(tmp_path: Path) -> None:
    out, before, loudness = _render(tmp_path, "baixo", "original", normalize_audio=False)
    after = _ebur128(out)
    assert abs(after["integrated_lufs"] - before["integrated_lufs"]) <= 0.5
    assert not loudness["applied"] and not loudness["requested"] and loudness["before"] is None
    assert loudness["after"]["integrated_lufs"] == pytest.approx(after["integrated_lufs"], abs=0.1)


@needs_ffmpeg
def test_mistura_em_silencio_nao_e_mexida(tmp_path: Path) -> None:
    sound = _video(tmp_path / "baixo.mp4", AUDIO["baixo"])
    out = tmp_path / "saida" / "mudo.mp4"
    loudness = render_montage(
        FFMPEG, _timeline(False), None, False, {"r1": sound}, (720, 1280), out, audio_mode="adaptation",
        profile="final",
    )  # fmt: skip
    assert verify_final(FFPROBE, out, DURATION, (720, 1280))["ok"]
    assert loudness["requested"] and not loudness["applied"] and "silêncio" in loudness["note"]
    assert loudness["before"]["integrated_lufs"] is None


@needs_ffmpeg
def test_api_registra_o_volume_e_o_pedido_sem_volume_e_outra_tarefa(client, db, store, worker, tmp_path) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    snapshot = linha(client, e.project_id)["snapshots"]["adaptation"]
    url = f"/api/projects/{e.project_id}/assembly/final-mp4"
    com = client.post(url, json={"expected_snapshot_sha256": snapshot}).json()
    sem = client.post(url, json={"expected_snapshot_sha256": snapshot, "normalize_audio": False}).json()
    assert sem["job_id"] != com["job_id"] and not sem["reused"]  # não reaproveita a tarefa com o volume
    assert worker.run_once() == com["job_id"] and worker.run_once() == sem["job_id"]
    outs = {o["job_id"]: o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4"}
    applied, untouched = outs[com["job_id"]]["loudness"], outs[sem["job_id"]]["loudness"]
    assert applied["requested"] and applied["applied"] and applied["on_target"]
    assert applied["before"]["integrated_lufs"] is not None
    assert abs(applied["after"]["integrated_lufs"] + 14) <= 1.0 and applied["after"]["true_peak_dbtp"] <= -1.0
    assert not untouched["requested"] and not untouched["applied"] and untouched["before"] is None
    # sem o volume, o arquivo fica no nível da mistura medida antes da normalização
    assert abs(untouched["after"]["integrated_lufs"] - applied["before"]["integrated_lufs"]) <= 0.5
