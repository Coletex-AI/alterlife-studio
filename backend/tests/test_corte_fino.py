"""Montagem fina, Tarefa 2: quadros, limites, ganho, riscos e impressão da proposta (funções puras, sem banco).

Contratos 2, 4 e 5 do plano (aceito em 628defa): quadros inteiros a 30 fps; limites no recebido e no arredondado;
teto só para AUMENTAR o ganho, pelo pico de amostra medido; riscos de fala planejada e de som retirado; a impressão
da proposta muda com cada valor e insumo (MF-P1)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from alterlife.domain.assembly import ClipEditProposal, IntervalMeasure
from alterlife.domain.authored import PlannedLine
from alterlife.timeline import edits
from alterlife.timeline.edits import EditInputs, Norm
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import clipe, clipe_tom

S = 1_000_000
H = "f" * 64


def test_quadros_arredondam_para_o_mais_proximo_a_30_fps() -> None:
    assert [edits.frame_of(us) for us in (0, 16_666, 16_667, 400_000, 4_700_000)] == [0, 0, 1, 12, 141]
    assert edits.us_of(141) == 4_700_000 and edits.us_of(12) == 400_000 and edits.us_of(1) == 33_333
    assert edits.max_frame(6_016_000) == 180 and edits.max_frame(5_980_000) == 179


def _norm(i=None, o=None, g=0.0, clip=6 * S, default=6 * S):
    return edits.normalize(ClipEditProposal(source_in_us=i, source_out_us=o, gain_db=g), clip, default)


@pytest.mark.parametrize(
    ("i", "o", "clip"),
    [
        (-1, 3 * S, 6 * S),  # −1 µs arredondaria para 0
        (0, 6 * S + 1, 6 * S),  # passa da duração do clipe
        (0, 6_016_000, 6_010_000),  # arredondado passa do último quadro inteiro
        (0, 466_666, 6 * S),  # 14 quadros
        (3 * S, 2 * S, 6 * S),  # invertido
        (2 * S, 2 * S, 6 * S),  # vazio
    ],
)
def test_limites_valem_para_o_recebido_e_para_o_arredondado(i, o, clip) -> None:
    norm, problems = _norm(i, o, clip=clip, default=min(clip, 6 * S))
    assert problems and norm is None


def test_limite_minimo_aceita_15_quadros() -> None:
    norm, problems = _norm(0, 500_000)
    assert not problems and (norm.in_frame, norm.out_frame) == (0, 15)


def test_um_lado_so_assume_o_padrao_do_outro() -> None:
    norm, _ = _norm(400_000, None, default=4 * S)
    assert (norm.in_frame, norm.out_frame) == (12, 120)
    norm, _ = _norm(None, 3 * S)
    assert (norm.in_frame, norm.out_frame) == (0, 90)
    norm, _ = _norm(None, None, g=3.5)
    assert norm.cut_key is None and norm.gain_tenths_db == 35 and not norm.cut


@pytest.mark.parametrize("g", [0.3, 7.25])
def test_ganho_fora_do_passo_e_recusado(g) -> None:
    norm, problems = _norm(None, None, g=g)
    assert problems and norm is None


@pytest.mark.parametrize("g", [-24.5, 12.5, 1e308, float("inf"), float("nan")])
def test_ganho_fora_da_faixa_e_recusado_na_validacao(g) -> None:
    """MF-I4: fora da faixa (ou não finito) nem chega à conta: o modelo recusa (a API responde 422)."""
    with pytest.raises(ValidationError):
        ClipEditProposal(gain_db=g)


def test_teto_de_ganho_pelo_pico_medido() -> None:
    assert edits.gain_ceiling_tenths(-8.3) == 70
    assert edits.gain_ceiling_tenths(-30.0) == 120
    assert edits.gain_ceiling_tenths(-0.5) == -5
    assert edits.gain_ceiling_tenths(None) is None
    ok = dict(has_audio=True, policy="preserve")
    assert edits.gain_problems(70, -8.3, **ok) == []
    assert [c for c, _ in edits.gain_problems(75, -8.3, **ok)] == ["gain_clips"]
    # fonte acima do teto: aumento recusado; 0 e atenuação aceitos
    assert [c for c, _ in edits.gain_problems(5, -0.5, **ok)] == ["gain_clips"]
    assert edits.gain_problems(0, -0.5, **ok) == [] and edits.gain_problems(-60, -0.5, **ok) == []
    # sem medição: recusa aumento, aceita 0 e negativo (sem afirmar nível)
    assert [c for c, _ in edits.gain_problems(10, None, **ok)] == ["gain_unmeasured"]
    assert edits.gain_problems(0, None, **ok) == [] and edits.gain_problems(-10, None, **ok) == []
    # sem trilha ou mudo: só 0
    assert [c for c, _ in edits.gain_problems(-10, -20.0, has_audio=False, policy="mute")] == [
        "gain_not_applicable"
    ]
    assert [c for c, _ in edits.gain_problems(10, -20.0, has_audio=True, policy="mute")] == [
        "gain_not_applicable"
    ]
    assert edits.gain_problems(0, None, has_audio=False, policy="mute") == []


def _linhas() -> list[PlannedLine]:
    return [
        PlannedLine(
            key="l1", speaker_label="Framboesa", text="Mãe, chegamos.", start_us=500_000, end_us=2_000_000
        ),
        PlannedLine(
            key="l2", speaker_label="Mãe", text="Vai dar tudo certo.", start_us=3_000_000, end_us=4_900_000
        ),
    ]


def _risks(i, o, *, status="som_ate", measure=None):
    norm, problems = _norm(i, o)
    assert not problems
    return edits.edit_risks(norm, _linhas(), default_out_us=6 * S, sound_status=status, measure=measure)


def test_riscos_de_fala_planejada_pela_borda() -> None:
    risks, _ = _risks(400_000, 4_700_000)
    assert [r.key for r in risks] == ["fala:l2"]
    assert "4,90 s" in risks[0].message and "0,20 s" in risks[0].message and "planejad" in risks[0].message
    risks, _ = _risks(1_000_000, 6 * S)
    assert [r.key for r in risks] == ["fala:l1"]


def test_fala_perto_da_borda_so_avisa() -> None:
    risks, notices = _risks(
        400_000, 5_000_000
    )  # l1 começa 0,1 s depois da entrada; l2 acaba 0,1 s antes da saída
    assert risks == []
    assert sum("perto" in n for n in notices) == 2
    assert any("ações e reações não são medidas" in n.lower() for n in notices)


def test_sem_retirar_nada_nao_ha_aviso_de_acao() -> None:
    _, notices = _risks(0, 6 * S)
    assert not any("ações e reações" in n.lower() for n in notices)


def _medida(head, tail) -> IntervalMeasure:
    return IntervalMeasure(
        file_sha256=H, in_us=0, out_us=0, peak_dbfs=-12.0, head_sound_us=head, tail_sound_us=tail
    )


def test_risco_de_som_retirado_so_com_medicao_som_ate() -> None:
    risks, _ = _risks(1_000_000, 5_000_000, measure=_medida(150_000, 400_000))
    assert {r.key for r in risks} >= {"som:inicio", "som:fim"}
    risks, _ = _risks(1_000_000, 5_000_000, measure=_medida(50_000, 0))
    assert not {r.key for r in risks} & {"som:inicio", "som:fim"}
    for status in ("continuo", "nao_medido", "muda", "sem_trilha"):
        risks, _ = _risks(1_000_000, 5_000_000, status=status, measure=_medida(900_000, 900_000))
        assert not {r.key for r in risks} & {"som:inicio", "som:fim"}, status


def _inputs(**extra) -> EditInputs:
    base = dict(block_id="b1", result_id="r1", result_revision=1, result_sha256=H, clip_duration_us=6 * S,
                block_duration_us=6 * S, content_sha256=H)  # fmt: skip
    base.update(extra)
    return EditInputs(**base)


def test_impressao_da_proposta_muda_com_cada_valor_e_insumo() -> None:
    norm = Norm(12, 141, 0)
    medida = IntervalMeasure(file_sha256=H, in_us=400_000, out_us=4_700_000, peak_dbfs=-12.0)
    base = edits.proposal_sha256(norm, _inputs(), "t" * 64, None, medida)
    assert base == edits.proposal_sha256(Norm(12, 141, 0), _inputs(), "t" * 64, None, medida)
    variantes = [
        edits.proposal_sha256(Norm(13, 141, 0), _inputs(), "t" * 64, None, medida),
        edits.proposal_sha256(Norm(12, 140, 0), _inputs(), "t" * 64, None, medida),  # mesma fala cortada
        edits.proposal_sha256(Norm(12, 141, 5), _inputs(), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(block_id="b2"), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(result_id="r2"), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(result_revision=2), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(result_sha256="e" * 64), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(content_sha256="e" * 64), "t" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(), "u" * 64, None, medida),
        edits.proposal_sha256(norm, _inputs(), "t" * 64, "e0", medida),
        edits.proposal_sha256(
            norm, _inputs(), "t" * 64, None, medida.model_copy(update={"peak_dbfs": -11.0})
        ),
        edits.proposal_sha256(
            norm, _inputs(), "t" * 64, None, medida.model_copy(update={"file_sha256": "e" * 64})
        ),
    ]
    assert base not in variantes and len(set(variantes)) == len(variantes)
    # mover a saída dentro da mesma fala: a chave do risco é a mesma; a impressão não
    a, _ = _risks(400_000, 4_700_000)
    b, _ = _risks(400_000, 4_666_667)
    assert [r.key for r in a] == [r.key for r in b] == ["fala:l2"]


def test_falas_montadas_deslocam_e_saem_quando_fora_do_trecho() -> None:
    # tempos relativos à cena (planejados) → relativos ao começo do trecho montado
    assert edits.montage_span(500_000, 2_000_000, 400_000, 4_700_000) == (100_000, 1_600_000)
    assert edits.montage_span(3_000_000, 4_900_000, 400_000, 4_700_000) == (2_600_000, 4_300_000)  # limitada
    assert edits.montage_span(100_000, 300_000, 400_000, 4_700_000) is None  # inteira antes da entrada
    assert edits.montage_span(4_800_000, 5_000_000, 400_000, 4_700_000) is None  # inteira depois da saída
    assert edits.montage_span(500_000, 2_000_000, 0, 6 * S) == (500_000, 2_000_000)  # sem corte: igual


# ---------------------------------------------------------------- Tarefa 3: medição do trecho (FFmpeg real)


def _medir(settings, path, in_us, out_us, *, has_audio=True):
    from alterlife.timeline.edit_measure import measure_interval  # noqa: PLC0415

    return measure_interval(settings, path, file_sha256=H, in_us=in_us, out_us=out_us, has_audio=has_audio)


@needs_ffmpeg
def test_mede_pico_de_tom_sintetico_a_menos_20_dbfs(settings, tmp_path) -> None:
    path = clipe_tom(tmp_path, "tom", 6.0, amplitude=0.1)
    m = _medir(settings, path, 400_000, 4_700_000)
    assert m.reason is None and m.peak_dbfs is not None and abs(m.peak_dbfs - (-20.0)) <= 0.5
    assert (m.in_us, m.out_us, m.file_sha256) == (400_000, 4_700_000, H)


@needs_ffmpeg
def test_mede_som_retirado_no_comeco_e_no_fim(settings, tmp_path) -> None:
    path = clipe_tom(tmp_path, "pontas", 6.0, amplitude=0.3, trechos=[(0.0, 0.5), (2.0, 3.0), (5.5, 6.0)])
    m = _medir(settings, path, 1_000_000, 5_000_000)
    assert abs(m.head_sound_us - 500_000) <= 100_000 and abs(m.tail_sound_us - 500_000) <= 100_000
    m = _medir(settings, path, 0, 6_000_000)
    assert m.head_sound_us == 0 and m.tail_sound_us == 0
    m = _medir(settings, path, 1_500_000, 4_000_000)  # o meio (2–3 s) fica; as pontas saem
    assert abs(m.head_sound_us - 500_000) <= 100_000 and abs(m.tail_sound_us - 500_000) <= 100_000


@needs_ffmpeg
def test_sem_trilha_ou_sem_ffmpeg_diz_o_motivo(settings, tmp_path, monkeypatch) -> None:
    path = clipe(tmp_path, "mudo", 3.0, None)
    m = _medir(settings, path, 0, 3_000_000, has_audio=False)
    assert m.reason == "sem_trilha" and m.peak_dbfs is None and m.head_sound_us is None
    from alterlife.timeline import edit_measure  # noqa: PLC0415

    monkeypatch.setattr(edit_measure, "find_ffmpeg", lambda settings: None)
    m = _medir(settings, clipe_tom(tmp_path, "tom2", 3.0), 0, 3_000_000)
    assert m.reason == "ffmpeg_ausente" and m.peak_dbfs is None
