"""Fase 2, Tarefa 5: perfis da montagem (Contrato 4). A prévia dos projetos com vídeo continua com os MESMOS
argumentos do FFmpeg (referência de ouro gravada com o código anterior à refatoração); o perfil final muda só tamanho,
qualidade e trilha; o MP4 final é conferido por ffprobe; congelar repete o último quadro e preto é preto."""

from __future__ import annotations

import json
import os
from pathlib import Path

from alterlife.domain.assembly import TimelineClip, TimelineView
from alterlife.exports.ffmpeg import preview_args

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
