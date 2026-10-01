"""3B/3C sem FFmpeg: blocos candidatos com evidência, frames escolhidos e pontos de atenção.

Limite visual, tempo de fala e frame de referência são camadas separadas: o limite pode ir para uma pausa
perto, mas a fala nunca é cortada nem movida; o frame representativo nunca move o limite.
"""

from __future__ import annotations

import pytest

from alterlife.analysis import boundaries, frames, points
from alterlife.analysis.audio import Span
from alterlife.analysis.visual import FrameMetrics, VisualChange, VisualScan

S = 1_000_000


def change(
    t: float, strength: float = 15, kind: str = "cut", window: tuple[float, float] | None = None
) -> VisualChange:
    start, end = window or (t - 0.03, t)
    return VisualChange(
        time_us=int(t * S),
        score=0.3,
        strength=strength,
        kind=kind,
        window_start_us=int(start * S),
        window_end_us=int(end * S),
    )


def plan(duration: float, changes=(), speech=(), pauses=(), **kwargs) -> boundaries.BlockPlan:
    return boundaries.suggest_blocks(
        int(duration * S),
        list(changes),
        [(int(a * S), int(b * S)) for a, b in speech],
        [Span(int(a * S), int(b * S), -40.0) for a, b in pauses],
        min_us=int(kwargs.get("min", 1.5) * S),
        target_us=int(kwargs.get("target", 6) * S),
        max_us=int(kwargs.get("max", 15) * S),
    )


def assert_partition(
    result: boundaries.BlockPlan, duration: float, minimum: float = 1.5, maximum: float = 15
) -> None:
    assert result.blocks[0][0] == 0 and result.blocks[-1][1] == int(duration * S)
    for (_, b), (c, _) in zip(result.blocks, result.blocks[1:], strict=False):
        assert b == c
    for a, b in result.blocks:
        assert minimum * S <= b - a <= maximum * S


def test_cortes_fortes_viram_limites() -> None:
    result = plan(6, [change(2.0), change(4.0)])
    assert [b.time_us for b in result.boundaries] == [2 * S, 4 * S]
    assert [b.method for b in result.boundaries] == ["visual_change", "visual_change"]
    assert result.boundaries[0].evidence[0]["kind"] == "visual_change"
    assert_partition(result, 6)


def test_limite_dentro_da_fala_vai_para_o_intervalo_vizinho_sem_mexer_na_fala() -> None:
    speech = [(1.0, 2.6), (2.9, 5.0)]
    result = plan(8, [change(2.0)], speech=speech)
    first = result.boundaries[0]
    assert first.time_us == 2_750_000
    assert not first.crosses_speech
    moved = next(e for e in first.evidence if e["kind"] == "moved_out_of_speech")
    assert moved["from_us"] == 2 * S and moved["shift_us"] == 750_000
    assert_partition(result, 8)


def test_sem_pausa_perto_o_limite_fica_e_a_fala_atravessa() -> None:
    result = plan(10, [change(5.0)], speech=[(2.0, 8.0)])
    boundary = next(b for b in result.boundaries if b.method == "visual_change")
    assert boundary.time_us == 5 * S and boundary.crosses_speech
    assert any(e["kind"] == "crosses_speech" for e in boundary.evidence)


def test_trecho_longo_sem_pista_recebe_divisao_regular_dentro_dos_limites() -> None:
    result = plan(30, [])
    assert len(result.blocks) > 1
    assert all(b.method == "regular_split" for b in result.boundaries)
    assert_partition(result, 30)
    assert "sem pista" in " ".join(result.limitations).lower()


def test_video_curto_vira_um_bloco_so() -> None:
    result = plan(1.0, [change(0.5)])
    assert result.blocks == [(0, S)] and result.boundaries == []


def test_mudancas_coladas_nao_criam_bloco_curto_demais() -> None:
    result = plan(8, [change(3.0), change(3.5, strength=8)])
    assert_partition(result, 8)
    assert len([b for b in result.boundaries if 2.9 * S <= b.time_us <= 3.6 * S]) == 1


def test_intervalos_entre_falas_servem_de_pista_sem_mudanca_visual() -> None:
    speech = [(0.5, 4.0), (5.0, 9.0), (10.2, 14.0), (15.0, 19.5)]
    result = plan(20, [], speech=speech)
    assert [b.time_us for b in result.boundaries] == [4_500_000, 9_600_000, 14_500_000]
    assert {b.method for b in result.boundaries} == {"speech_gap"}
    assert not any(b.crosses_speech for b in result.boundaries)


def test_dissolucao_poe_o_limite_no_meio_e_guarda_a_janela() -> None:
    result = plan(8, [change(4.2, kind="gradual", window=(4.0, 4.4))])
    boundary = result.boundaries[0]
    assert boundary.time_us == 4_200_000
    evidence = boundary.evidence[0]
    assert evidence["transition"] == "gradual" and evidence["window_us"] == [4 * S, 4_400_000]


def test_mesma_entrada_mesmos_blocos() -> None:
    args = ([change(2.0), change(7.3, 9)], [(1.0, 2.6), (2.9, 5.0)])
    assert plan(12, *args) == plan(12, *args)


# ------------------------------------------------------------------ frames escolhidos


def scan_of(duration: float, fps: float = 4, *, dark=(), blurry=(), transition=(), changes=()) -> VisualScan:
    times = [int(i * S / fps) for i in range(int(duration * fps))]

    def inside(t, spans):
        return any(a * S <= t <= b * S for a, b in spans)

    metrics = [
        FrameMetrics(
            exposure=10.0 if inside(t, dark) else 120.0,
            contrast=40.0,
            sharpness=2.0 if inside(t, blurry) else 10.0,
            change=0.01,
            dark=inside(t, dark),
            blurry=inside(t, blurry),
            in_transition=inside(t, transition),
            signature=("00" if t < duration * S / 2 else "ff") * 64,
        )
        for t in times
    ]
    return VisualScan(
        times_us=times, metrics=metrics, changes=list(changes), analysis_fps=fps, width=96, height=170,
        params={}, stats={}, limitations=[],
    )  # fmt: skip


def test_frames_amostra_regular_antes_e_depois_da_mudanca_e_representativo() -> None:
    scan = scan_of(10, changes=[change(5.0)])
    result = plan(10, [change(5.0)])
    chosen = frames.select_frames(scan, result, 10 * S, interval_us=2 * S)
    times = [c.time_us for c in chosen.candidates]
    assert {0, 2 * S, 4 * S, 6 * S, 8 * S} <= set(times)
    before = next(c for c in chosen.candidates if any("antes da mudança" in r for r in c.reasons))
    after = next(c for c in chosen.candidates if any("depois da mudança" in r for r in c.reasons))
    assert before.time_us < 5 * S < after.time_us
    reps = [c for c in chosen.candidates if c.block_position is not None]
    assert sorted(c.block_position for c in reps) == [1, 2]
    assert all(c.measures["sharpness"] == 10.0 for c in reps)


def test_representativo_evita_escuro_desfocado_e_transicao_e_avisa_quando_nao_ha_saida() -> None:
    scan = scan_of(6, dark=[(0, 2.4)], blurry=[(2.5, 3.6)], transition=[(3.7, 4.4)])
    result = plan(6, [])
    chosen = frames.select_frames(scan, result, 6 * S, interval_us=2 * S)
    rep = next(c for c in chosen.candidates if c.block_position == 1)
    assert rep.time_us > 4.4 * S and not rep.measures["dark"] and not rep.measures["blurry"]
    all_bad = scan_of(4, dark=[(0, 4)])
    worse = frames.select_frames(all_bad, plan(4, []), 4 * S, interval_us=2 * S)
    assert worse.weak_blocks == [1]


def test_frames_parecidos_ficam_no_mesmo_grupo_sem_perder_o_instante() -> None:
    scan = scan_of(8)
    chosen = frames.select_frames(scan, plan(8, []), 8 * S, interval_us=1 * S)
    groups = {c.group for c in chosen.candidates}
    assert len(groups) == 2  # metade "00", metade "ff"
    assert len(chosen.candidates) >= 8


def test_intervalo_automatico_limita_a_quantidade() -> None:
    assert frames.auto_interval_us(69_400_000) == 2 * S
    assert frames.auto_interval_us(30 * 60 * S) == 30 * S
    scan = scan_of(600, fps=1)
    chosen = frames.select_frames(scan, plan(600, []), 600 * S)
    assert (
        len([c for c in chosen.candidates if any("amostra regular" in r for r in c.reasons)])
        <= frames.MAX_REGULAR
    )


# ------------------------------------------------------------------ pontos de atenção


def test_pontos_de_atencao_com_motivo_e_intervalo() -> None:
    speech = [{"start_us": 4 * S, "end_us": 6 * S, "text": "fala longa", "quality": {}, "words": None},
              {"start_us": 8 * S, "end_us": 9 * S, "text": "dúvida", "quality": {"avg_logprob": -1.4}, "words": None}]  # fmt: skip
    result = plan(12, [change(5.0, kind="gradual", window=(4.8, 5.3)), change(10.0)], speech=[(4, 6), (8, 9)])
    scan = scan_of(12, transition=[(4.8, 5.3)])
    chosen = frames.select_frames(scan, result, 12 * S, interval_us=2 * S)
    found = points.attention_points(
        12 * S,
        result,
        chosen,
        speech,
        sounds=[Span(int(10.5 * S), int(11.5 * S), -20.0)],
        transcription={"available": True},
    )
    kinds = [p.kind for p in found]
    assert "speech_crosses_boundary" in kinds
    assert "ambiguous_transition" in kinds
    assert "sound_without_speech" in kinds
    assert "doubtful_speech" in kinds
    crossing = next(p for p in found if p.kind == "speech_crosses_boundary")
    assert (crossing.start_us, crossing.end_us) == (4 * S, 6 * S) and crossing.level == "attention"
    assert "uma fala só" in crossing.message
    assert found == sorted(found, key=lambda p: (p.start_us, p.kind))


def test_sem_transcricao_vira_ponto_informativo_e_nao_inventa_duvida() -> None:
    result = plan(6, [change(3.0)])
    chosen = frames.select_frames(scan_of(6), result, 6 * S, interval_us=2 * S)
    found = points.attention_points(
        6 * S,
        result,
        chosen,
        [],
        sounds=[],
        transcription={"available": False, "reason": "TVideo não configurado."},
    )
    assert [p.kind for p in found] == ["transcription_unavailable"]
    assert found[0].level == "info" and "TVideo não configurado." in found[0].message


@pytest.mark.parametrize("words", [True, False], ids=["com-palavras", "sem-palavras"])
def test_palavras_sem_alinhamento(words: bool) -> None:
    speech = [{"start_us": 0, "end_us": S, "text": "a", "quality": {}, "words": [{"word": "a", "start_us": 0, "end_us": S}] if words else None},
              {"start_us": 2 * S, "end_us": 3 * S, "text": "b", "quality": {}, "words": None}]  # fmt: skip
    result = plan(4, [])
    chosen = frames.select_frames(scan_of(4), result, 4 * S, interval_us=2 * S)
    found = points.attention_points(
        4 * S, result, chosen, speech, sounds=[], transcription={"available": True, "words_requested": True}
    )
    unaligned = [p for p in found if p.kind == "words_unaligned"]
    if words:
        assert [(p.start_us, p.end_us) for p in unaligned] == [(2 * S, 3 * S)]
    else:
        assert len(unaligned) == 1 and unaligned[0].start_us == 0 and "indisponível" in unaligned[0].message


def test_falas_encostadas_o_limite_vai_para_o_encontro_delas() -> None:
    """Falas que terminam onde a seguinte começa: o encontro é um lugar livre (não corta nenhuma)."""
    result = plan(10, [change(5.9)], speech=[(2.0, 6.0), (6.0, 9.0)])
    boundary = result.boundaries[0]
    assert boundary.time_us == 6 * S and not boundary.crosses_speech
    moved = next(e for e in boundary.evidence if e["kind"] == "moved_out_of_speech")
    assert moved["to"] == "encontro de duas falas"


def test_comparacao_so_reconhece_riso_por_sinal_de_riso() -> None:
    from alterlife.analysis.compare import LAUGH_RE

    assert LAUGH_RE.search("hahaha") and LAUGH_RE.search("Hahaha!")
    assert LAUGH_RE.search("[risos]") and LAUGH_RE.search("(laughs)") and LAUGH_RE.search("hehe")
    assert not LAUGH_RE.search("That's a lot of serum to lose weight.")
    assert not LAUGH_RE.search("Shape, same face")
