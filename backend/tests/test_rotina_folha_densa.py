"""Folha densa da revisão de cena (rotina): quadros a cada 0,2 s, com o tempo em cada quadro, cobrindo o clipe
inteiro, mais a lista obrigatória de 6 itens. Origem: no ep. 2 da Herança, a folha de 0,5 s (12 quadros fixos)
escondeu óculos que caíam e voltavam (C09) e cortava os 2 últimos segundos de uma cena de 8 s (C12)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from alterlife.routine.frames import CHECKLIST_ITEMS, dense_review_material
from midia_sintetica import FFMPEG, FFPROBE, make_video, needs_ffmpeg


def _size(path: Path) -> tuple[int, int]:
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "stream=width,height", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"]


@needs_ffmpeg
def test_folha_densa_cobre_clipe_de_8s_inteiro(tmp_path: Path) -> None:
    video = make_video(tmp_path / "c12.mp4", [("grade", 8.0)])
    res = dense_review_material(video, tmp_path / "rev", scene="C12", ffmpeg=FFMPEG, ffprobe=FFPROBE)
    assert res.frames == 40  # 8 s × 5 quadros/s: nada cortado no fim
    assert res.rows == 7  # 6 colunas
    width, height = _size(res.dense_path)
    assert width == 6 * res.tile_width
    assert height == 7 * res.tile_height


@needs_ffmpeg
def test_visao_geral_de_meio_segundo_tambem_cobre_tudo(tmp_path: Path) -> None:
    video = make_video(tmp_path / "c12.mp4", [("grade", 8.0)])
    res = dense_review_material(video, tmp_path / "rev", scene="C12", ffmpeg=FFMPEG, ffprobe=FFPROBE)
    assert res.overview_frames == 16
    assert _size(res.overview_path)[1] == 3 * res.tile_height


@needs_ffmpeg
def test_com_fonte_o_tempo_vai_em_cada_quadro(tmp_path: Path) -> None:
    font = next((p for p in (Path(r"C:\Windows\Fonts\arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
                 if p.is_file()), None)  # fmt: skip
    if font is None:
        pytest.skip("sem fonte TrueType conhecida nesta máquina")
    video = make_video(tmp_path / "c01.mp4", [("cinza", 2.0)])
    with_time = dense_review_material(
        video, tmp_path / "a", scene="C01", ffmpeg=FFMPEG, ffprobe=FFPROBE, font=font
    )
    plain = dense_review_material(
        video, tmp_path / "b", scene="C01", ffmpeg=FFMPEG, ffprobe=FFPROBE, font=None
    )
    assert with_time.timestamps is True and plain.timestamps is False
    assert with_time.dense_path.read_bytes() != plain.dense_path.read_bytes()  # o texto mudou os pixels


@needs_ffmpeg
def test_sem_fonte_gera_folha_sem_tempo_e_avisa(tmp_path: Path) -> None:
    video = make_video(tmp_path / "c01.mp4", [("grade", 6.0)])
    res = dense_review_material(video, tmp_path / "rev", scene="C01", ffmpeg=FFMPEG, ffprobe=FFPROBE,
                                font=tmp_path / "nao-existe.ttf")  # fmt: skip
    assert res.dense_path.is_file()
    assert res.timestamps is False
    assert res.frames == 30


@needs_ffmpeg
def test_lista_obrigatoria_tem_os_6_itens_e_nao_sobrescreve(tmp_path: Path) -> None:
    video = make_video(tmp_path / "c09.mp4", [("grade", 6.0)])
    res = dense_review_material(video, tmp_path / "rev", scene="C09", ffmpeg=FFMPEG, ffprobe=FFPROBE)
    text = res.checklist_path.read_text(encoding="utf-8")
    assert len(CHECKLIST_ITEMS) == 6
    for item in CHECKLIST_ITEMS:
        assert item in text
    assert "C09" in text and res.dense_path.name in text
    res.checklist_path.write_text(text + "\nPREENCHIDO", encoding="utf-8")
    again = dense_review_material(video, tmp_path / "rev", scene="C09", ffmpeg=FFMPEG, ffprobe=FFPROBE)
    assert again.checklist_path.read_text(encoding="utf-8").endswith("PREENCHIDO")


@needs_ffmpeg
def test_comando_folha_gera_material_de_um_video_qualquer(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    from alterlife.routine.__main__ import main

    video = make_video(tmp_path / "c05.mp4", [("grade", 6.0)])
    code = main(["folha", str(video), "--cena", "C05", "--saida", str(tmp_path / "rev"), "--ffmpeg", FFMPEG])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["quadros"] == 30
    assert (tmp_path / "rev" / "C05-densa.jpg").is_file() and (
        tmp_path / "rev" / "REVISAO-DENSA-C05.md"
    ).is_file()
