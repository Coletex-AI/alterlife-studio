"""Fase 2, Tarefa 5: perfis da montagem (Contrato 4). A prévia dos projetos com vídeo continua com os MESMOS
argumentos do FFmpeg (referência de ouro gravada com o código anterior à refatoração); o perfil final muda só tamanho,
qualidade e trilha; o MP4 final é conferido por ffprobe; congelar repete o último quadro e preto é preto."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from alterlife.domain.assembly import TimelineClip, TimelineView
from alterlife.exports.ffmpeg import (
    final_size,
    montage_args,
    preview_args,
    render_montage,
    upscaled_results,
    verify_final,
)
from midia_sintetica import FFMPEG, FFPROBE, make_video, needs_ffmpeg

OURO = Path(__file__).parent / "dados" / "previa_argumentos_ouro.json"
S = 1_000_000


def _clip(position: int, start: int, end: int, **extra) -> TimelineClip:
    base = dict(
        block_id=f"b{position}", block_position=position, block_revision=1, block_title=f"Bloco {position}",
        timeline_start_us=start, timeline_end_us=end, status="ready", status_label="pronto",
        result_id=f"r{position}", result_name=f"r{position}.mp4", result_sha256="0" * 64, media_kind="video",
        clip_duration_us=end - start, source_out_us=end - start, fill_us=0, trimmed_us=0, has_generated_audio=False,
        audio_policy="mute", audio_policy_label="mudo", audio_policy_is_default=True, speech_segment_ids=[],
    )  # fmt: skip
    base.update(extra)
    return TimelineClip(**base)


def _timeline(clips: list[TimelineClip], duration: int, complete: bool = True) -> TimelineView:
    return TimelineView(
        project_id="p", duration_us=duration, audio_source={"media_id": "m"}, clips=clips, issues=[],
        complete=complete, label="completa", speech={"total": 0, "approved": 0}, final_blockers=[],
        timeline_sha256="a" * 64, speech_sha256="b" * 64, outputs=[], final=None,
    )  # fmt: skip


def _casos() -> dict[str, dict]:
    """Linhas do tempo sintéticas que cobrem os caminhos da prévia de hoje."""
    full = [
        _clip(1, 0, 3 * S),
        _clip(2, 3 * S, 6 * S, media_kind="image", clip_duration_us=None),
        _clip(
            3,
            6 * S,
            9 * S,
            status="short",
            source_out_us=2 * S,
            fill_us=S,
            has_generated_audio=True,
            audio_policy="preserve",
        ),  # fmt: skip
        _clip(4, 9 * S, 12 * S, status="missing", result_id=None, source_out_us=0, fill_us=3 * S),
        _clip(5, 12 * S, 15 * S, has_generated_audio=True, audio_policy="generated"),
    ]
    files = {f"r{i}": Path(f"C:/dados/r{i}.{'png' if i == 2 else 'mp4'}") for i in (1, 2, 3, 5)}
    trecho = [c.model_copy(update={"timeline_start_us": c.timeline_start_us - 6 * S,
                                   "timeline_end_us": c.timeline_end_us - 6 * S}) for c in full[2:4]]  # fmt: skip
    return {
        "inteira_original": dict(timeline=_timeline(full, 16 * S, complete=False), files=files, has_audio=True,
                                 size=(540, 960), mode="original", offset=0),
        "inteira_adaptacao": dict(timeline=_timeline(full, 16 * S, complete=False), files=files, has_audio=True,
                                  size=(540, 960), mode="adaptation", offset=0),
        "sem_audio_original": dict(timeline=_timeline(full[:2], 6 * S), files=files, has_audio=False,
                                   size=(960, 540), mode="original", offset=0),
        "trecho": dict(timeline=_timeline(trecho, 6 * S, complete=False), files=files, has_audio=True,
                       size=(540, 960), mode="original", offset=6 * S),
    }  # fmt: skip


def _args(case: dict) -> list[str]:
    args = preview_args(
        "ffmpeg", case["timeline"], Path("C:/dados/original.mp4"), case["has_audio"], case["files"], case["size"],
        Path("C:/saida/previa.mp4"), audio_mode=case["mode"], source_offset_us=case["offset"],
    )  # fmt: skip
    return [str(a).replace("\\", "/") for a in args]


def test_gerar_ou_conferir_referencia_de_ouro_da_previa() -> None:
    """Com ALTERLIFE_GERAR_OURO=1 grava a referência (feito UMA vez, com o código anterior à refatoração)."""
    current = {name: _args(case) for name, case in _casos().items()}
    if os.environ.get("ALTERLIFE_GERAR_OURO") == "1":
        OURO.parent.mkdir(exist_ok=True)
        OURO.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")
    assert OURO.is_file(), "referência de ouro ausente"
    assert current == json.loads(OURO.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- perfil final (Tarefa 5)


def test_tamanho_final_tem_lado_menor_720() -> None:
    assert final_size(1080, 1920) == (720, 1280)
    assert final_size(144, 256) == (720, 1280)
    assert final_size(1920, 1080) == (1280, 720)
    assert final_size(720, 720) == (720, 720)
    assert final_size(None, None) == (720, 1280)
    w, h = final_size(1000, 1500)
    assert w == 720 and h % 2 == 0


def test_resultados_ampliados_sao_listados() -> None:
    dims = {"a": (144, 256), "b": (1080, 1920), "c": (None, None), "d": (720, 1280)}
    assert upscaled_results(dims, (720, 1280)) == ["a"]


def _final_args(case: dict, size: tuple[int, int]) -> list[str]:
    args = montage_args(
        "ffmpeg", case["timeline"], Path("C:/dados/original.mp4"), case["has_audio"], case["files"], size,
        Path("C:/saida/final.mp4"), audio_mode=case["mode"], source_offset_us=case["offset"], profile="final",
    )  # fmt: skip
    return [str(a).replace("\\", "/") for a in args]


def _value(args: list[str], flag: str) -> str:
    return args[args.index(flag) + 1]


@pytest.mark.parametrize("nome", ["inteira_original", "inteira_adaptacao", "sem_audio_original", "trecho"])
def test_perfil_final_muda_so_tamanho_qualidade_e_trilha(nome: str) -> None:
    case = _casos()[nome]
    preview = _args(case)
    final = _final_args(case, case["size"])
    assert _value(final, "-filter_complex") == _value(preview, "-filter_complex")  # mesma montagem
    assert final[final.index("-c:v") : final.index("-t", final.index("-c:v"))] == [
        "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
    ]  # fmt: skip
    assert "+faststart" in final
    sized = _final_args(case, (720, 1280))
    assert "scale=720:1280" in _value(sized, "-filter_complex")
    assert all("s=720x1280" in a for a in sized if a.startswith("color="))


def test_modo_de_audio_do_projeto_com_video_e_respeitado() -> None:
    case = _casos()["inteira_original"]
    original = _final_args(case, (720, 1280))
    assert "C:/dados/original.mp4" in original and "anullsrc=r=48000:cl=stereo" not in original
    adapt = _final_args(_casos()["inteira_adaptacao"], (720, 1280))
    assert "C:/dados/original.mp4" not in adapt and "anullsrc=r=48000:cl=stereo" in adapt


def test_congelar_usa_o_ultimo_quadro_e_preto_continua_preto() -> None:
    case = _casos()["inteira_original"]
    clips = [c.model_copy(update={"fill_mode": "freeze"}) if c.block_position == 3 else c
             for c in case["timeline"].clips]  # fmt: skip
    graph = _value(_final_args({**case, "timeline": case["timeline"].model_copy(update={"clips": clips})},
                               (720, 1280)), "-filter_complex")  # fmt: skip
    assert "tpad=stop_mode=clone:stop_duration=1.100000" in graph
    assert "tpad=stop_mode=add" in graph  # os outros blocos continuam com preto


# ---------------------------------------------------------------- render real (FFmpeg)


def _autoral(tmp_path: Path, fill_mode: str) -> tuple[TimelineView, dict[str, Path]]:
    """Obra autoral sintética: dois clipes de 1 s cinza claro com tom; o 2º bloco tem 2 s (1 s a preencher)."""
    a = make_video(tmp_path / "a.mp4", [("cinza", 1.0)], audio=[(0.1, 0.9)])
    b = make_video(tmp_path / "b.mp4", [("cinza", 1.0)], audio=[(0.1, 0.9)])
    clips = [
        _clip(1, 0, S, has_generated_audio=True, audio_policy="preserve"),
        _clip(2, S, 3 * S, status="short", clip_duration_us=S, source_out_us=S, fill_us=S, has_generated_audio=True,
              audio_policy="preserve", fill_mode=fill_mode),
    ]  # fmt: skip
    return _timeline(clips, 3 * S), {"r1": a, "r2": b}


def _luma(path: Path, at_s: float) -> int:
    run = subprocess.run(
        [FFMPEG, "-v", "error", "-ss", f"{at_s}", "-i", str(path), "-frames:v", "1", "-vf", "scale=1:1,format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True, check=True, timeout=60,
    )  # fmt: skip
    return run.stdout[0]


@needs_ffmpeg
def test_mp4_final_autoral_sintetico_passa_na_conferencia(tmp_path: Path) -> None:
    timeline, files = _autoral(tmp_path, "freeze")
    out = tmp_path / "saida" / "final.parcial.mp4"
    seen: list[float] = []
    render_montage(
        FFMPEG, timeline, None, False, files, (720, 1280), out, audio_mode="adaptation", profile="final",
        on_progress=seen.append,
    )  # fmt: skip
    check = verify_final(FFPROBE, out, timeline.duration_us, (720, 1280))
    assert check["ok"], check["problems"]
    assert (check["width"], check["height"], check["fps"]) == (720, 1280, "30/1")
    assert check["video_codec"] == "h264" and check["audio_codec"] == "aac" and check["sample_rate"] == 48000
    assert check["faststart"] is True
    assert not (tmp_path / "saida" / "final.parcial.mp4.progresso").exists()
    assert all(0.0 <= v <= 1.0 for v in seen)


@needs_ffmpeg
def test_congelar_mantem_a_imagem_e_preto_escurece(tmp_path: Path) -> None:
    lumas = {}
    for mode in ("freeze", "black"):
        timeline, files = _autoral(tmp_path / mode, mode)
        out = tmp_path / mode / "final.mp4"
        render_montage(FFMPEG, timeline, None, False, files, (720, 1280), out, audio_mode="adaptation",
                       profile="final")  # fmt: skip
        lumas[mode] = (_luma(out, 2.3), _luma(out, 2.9))  # o clipe acaba em 2 s
    assert min(lumas["freeze"]) > 90  # cinza 0x80 repetido
    assert max(lumas["black"]) < 30


@needs_ffmpeg
def test_conferencia_aponta_o_que_nao_bate(tmp_path: Path) -> None:
    timeline, files = _autoral(tmp_path, "black")
    out = tmp_path / "previa.mp4"
    render_montage(FFMPEG, timeline, None, False, files, (540, 960), out, audio_mode="adaptation")
    check = verify_final(FFPROBE, out, timeline.duration_us + S, (720, 1280))
    assert not check["ok"]
    joined = " | ".join(check["problems"])
    assert "tamanho 540×960" in joined and "duração do vídeo" in joined and "duração do áudio" in joined
