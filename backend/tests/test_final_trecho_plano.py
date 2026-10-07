"""F2-20 (revisão Codex, P3): os bloqueios do final de um trecho seguem o modo de áudio realmente montado.

Base: revisao-f220-codex-2026-10-07/test_plano_sintetico.py (três casos, objetos sintéticos chamando ``plan_segment``).
- modo original com imagem: o som é o original; o clipe não precisa ter áudio;
- modo adaptação sem áudio aprovado no bloco: o trecho sairia em silêncio, então não pode ser final;
- modo adaptação: o aviso de dupla voz é do original somado; sem original, não bloqueia."""

from __future__ import annotations

from types import SimpleNamespace

from alterlife.domain.assembly import TimelineClip, TimelineIssue, TimelineView
from alterlife.timeline.segment_final import plan_segment


def timeline() -> TimelineView:
    clip = TimelineClip.model_construct(
        block_id="b1", block_position=1, block_revision=1, block_title="Bloco sintético", timeline_start_us=0,
        timeline_end_us=1_000_000, status="ready", status_label="pronto", result_id="r1", result_name="imagem.png",
        result_sha256="a" * 64, media_kind="image", clip_duration_us=None, source_out_us=0, fill_us=0, trimmed_us=0,
        has_generated_audio=False, audio_policy="mute", audio_policy_label="mudo", audio_policy_is_default=True,
        decisions=[],
    )  # fmt: skip
    return TimelineView.model_construct(
        project_id="sintetico", duration_us=1_000_000, origin_kind="video", clips=[clip], issues=[], speech_items=[],
        outputs=[], complete=True, timeline_sha256="a" * 64, speech_sha256="b" * 64, final=None, snapshots={},
    )  # fmt: skip


def test_original_com_imagem_e_audio_original_nao_exige_som_no_clipe() -> None:
    plan = plan_segment(SimpleNamespace(segments=[]), timeline(), ["b1"], "original", None)
    assert not plan.blockers


def test_adaptacao_sem_audio_aprovado_nao_pode_ser_final() -> None:
    plan = plan_segment(SimpleNamespace(segments=[]), timeline(), ["b1"], "adaptation", None)
    assert plan.codes == ["no_adaptation_audio"] and "Bloco 01" in plan.blockers[0]


def test_adaptacao_com_audio_aprovado_nao_bloqueia_por_dupla_voz_do_original() -> None:
    view = timeline()
    view.clips[0] = view.clips[0].model_copy(
        update={"media_kind": "video", "has_generated_audio": True, "audio_policy": "generated", "source_out_us": 1_000_000}
    )
    view.issues = [
        TimelineIssue.model_construct(
            kind="double_voice", severity="conflict", block_id="b1", block_position=1, message="Dupla voz no original."
        )
    ]
    assert not plan_segment(SimpleNamespace(segments=[]), view, ["b1"], "adaptation", None).blockers
    original = plan_segment(SimpleNamespace(segments=[]), view, ["b1"], "original", None)
    assert original.codes == ["double_voice"]  # controle: com o original somado, continua bloqueando
