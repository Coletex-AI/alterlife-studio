"""Frames perto do fim do vídeo. Falha real no Windows com 885f8c4 (vídeo de 378,2 s a 30 fps, 11346 quadros): a
seleção pedia 378,199999 s, o arredondamento ao quadro mais próximo dava 378,2 s — o fim EXCLUSIVO, onde não há
quadro — e o FFmpeg não gerava imagem. O último quadro (378,166667 s) é extraído normalmente.

Aqui: o mesmo caso em escala pequena (fim exato do contêiner), áudio mais longo que a imagem, taxa fracionária,
vídeo de um quadro só, falha real de decodificação dita como tal e a seleção limitada ao último quadro.
"""

from __future__ import annotations

import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from alterlife.analysis import boundaries, frames, visual
from alterlife.domain.errors import ToolFailed
from midia_sintetica import FFMPEG, FFPROBE, make_video, needs_ffmpeg

pytestmark = needs_ffmpeg


def _probe(args: list[str], path: Path) -> list[str]:
    assert FFPROBE is not None
    out = subprocess.run([FFPROBE, "-v", "error", *args, "-of", "csv=p=0", str(path)], capture_output=True,
                         text=True, check=True, timeout=120)  # fmt: skip
    return [line for line in out.stdout.splitlines() if line.strip()]


def container_duration_us(path: Path) -> int:
    return round(Fraction(_probe(["-show_entries", "format=duration"], path)[0].split(",")[0]) * 1_000_000)


def last_frame_us(path: Path) -> int:
    """Último quadro decodificado da trilha de vídeo, lendo o arquivo inteiro (referência independente)."""
    times = _probe(["-select_streams", "v:0", "-show_entries", "frame=best_effort_timestamp_time"], path)
    return max(round(Fraction(t.split(",")[0]) * 1_000_000) for t in times)


@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("fim")


@pytest.fixture(scope="module")
def exact(folder: Path) -> Path:
    """2 s a 30 fps, só imagem: 60 quadros, contêiner com 2,000000 s (como o vídeo do relato, em escala)."""
    return make_video(folder / "exato.mp4", [("grade", 1), ("barras", 1)])


def test_pedido_no_fim_exclusivo_vira_o_ultimo_quadro(exact: Path, tmp_path: Path) -> None:
    duration = container_duration_us(exact)
    assert duration == 2_000_000 and last_frame_us(exact) == 1_966_667
    # A seleção de 885f8c4 limitava a duration_us - 1; o arredondamento levava ao fim exclusivo.
    extracted = visual.extract_frames(FFMPEG, exact, [duration - 1], tmp_path / "f", fps="30")
    assert [e.time_us for e in extracted] == [1_966_667]
    assert extracted[0].path.read_bytes()[:3] == b"\xff\xd8\xff" and extracted[0].size_bytes > 1000


def test_linha_do_tempo_vem_dos_quadros_decodificados(exact: Path) -> None:
    timeline = visual.video_timeline(FFPROBE, exact, duration_us=2_000_000, fps="30")
    assert (timeline.first_us, timeline.last_us, timeline.source) == (0, 1_966_667, "quadros decodificados")
    assert timeline.snap(1_999_999) == 1_966_667  # nunca o fim exclusivo
    assert timeline.snap(2_500_000) == 1_966_667  # nem depois do último quadro
    assert timeline.snap(-10) == 0
    assert timeline.snap(1_000_000) == 1_000_000 and timeline.snap(1_010_000) == 1_000_000


def test_audio_mais_longo_que_a_imagem(folder: Path, tmp_path: Path) -> None:
    path = folder / "audio-longo.mp4"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", "3", "-i",
         "testsrc2=size=144x256:rate=30", "-f", "lavfi", "-t", "4.5", "-i", "sine=frequency=330:sample_rate=16000",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    duration = container_duration_us(path)
    assert duration > 4_000_000  # o contêiner vai até o fim do áudio
    timeline = visual.video_timeline(FFPROBE, path, duration_us=duration, fps="30")
    assert timeline.last_us == last_frame_us(path) == 2_966_667
    extracted = visual.extract_frames(FFMPEG, path, [duration - 1, 2_000_000], tmp_path / "f", fps="30",
                                      timeline=timeline)  # fmt: skip
    assert [e.time_us for e in extracted] == [2_000_000, 2_966_667]


def test_taxa_fracionaria(folder: Path, tmp_path: Path) -> None:
    path = folder / "ntsc.mp4"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", "2", "-i",
         "testsrc2=size=144x256:rate=30000/1001", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    duration = container_duration_us(path)
    extracted = visual.extract_frames(FFMPEG, path, [duration - 1, 0], tmp_path / "f", fps="29.97")
    assert extracted[0].time_us == 0
    assert abs(extracted[-1].time_us - last_frame_us(path)) <= 1


def test_video_de_um_quadro(folder: Path, tmp_path: Path) -> None:
    path = make_video(folder / "um-quadro.mp4", [("grade", 1 / 30)])
    assert last_frame_us(path) == 0
    extracted = visual.extract_frames(
        FFMPEG, path, [0, container_duration_us(path) - 1], tmp_path / "f", fps="30"
    )
    assert [e.time_us for e in extracted] == [0]


def test_quadro_dentro_do_video_que_nao_decodifica_e_erro_explicito(exact: Path, tmp_path: Path) -> None:
    # Metadados errados dizem que há quadros até 10 s: o quadro de 8 s "deveria existir" e não sai. É falha real,
    # dita como tal; nenhuma outra imagem é usada no lugar.
    wrong = visual.FrameTimeline(0, 10_000_000, Fraction(30), "metadados da trilha de vídeo")
    with pytest.raises(ToolFailed) as failure:
        visual.extract_frames(FFMPEG, exact, [8_000_000], tmp_path / "f", fps="30", timeline=wrong)
    assert failure.value.code == "frame_not_decoded"
    assert "dentro do vídeo" in failure.value.message and "metadados" in failure.value.message
    assert not list((tmp_path / "f").glob("*.jpg"))


def test_selecao_nunca_passa_do_ultimo_quadro(exact: Path) -> None:
    scan = visual.scan_video(FFMPEG, exact, duration_us=2_000_000, width=144, height=256, fps="30")
    plan = boundaries.suggest_blocks(
        2_000_000, scan.changes, [], [], min_us=500_000, target_us=1_000_000, max_us=2_000_000
    )
    # Amostra regular a cada 0,995 s pedia 1,99 s, que arredondava para 2,0 s (o fim exclusivo).
    selection = frames.select_frames(scan, plan, 2_000_000, interval_us=995_000, last_frame_us=1_966_667)
    times = [c.time_us for c in selection.candidates]
    assert max(times) <= 1_966_667 and 1_966_667 in times
    assert selection.params["last_frame_us"] == 1_966_667
