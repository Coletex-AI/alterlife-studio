"""Linha do tempo da obra autoral (Fase 2): sem vídeo original, a duração é a soma das cenas na montagem e o áudio vem
de cada clipe aprovado (preservado, nunca trocado por outra voz).

Contratos (plano da Fase 2, revisão 2):
- duração planejada × clipe (Contrato 1): curto sem fala no fim pede decisão (congelar ou preto, D-F2-1); curto com
  fala planejada depois do fim é conflito; longo é cortado com aviso; som medido além do fim é ``speech_cut``, que só
  sai trocando o clipe, ajustando o roteiro ou declarando “o som depois de X não é fala” (D-F2-2);
- som (Contrato 2, MF1): sem trilha ou trilha muda com fala planejada é ``no_audio``; som contínuo ou não medido com
  fala planejada pede conferência; ``som_ate`` é fim do SOM, não da fala;
- decisões (MF4): só valem com os insumos iguais aos de quando foram tomadas;
- emendas novas: dois clipes vizinhos agora que nunca foram aprovados vizinhos; confirmadas no “Marcar como final”.

Montagem fina (plano de 06/10/2026, aceito em 628defa):
- cada cena pode ter um ajuste (``timeline_clip_edits``): corte de entrada/saída (quadros a 30 fps) e/ou ganho; ele só
  se aplica com os insumos iguais aos de agora e os riscos recalculados iguais aos confirmados; senão fica “não
  aplicado” (aviso informativo) e a cena usa o padrão;
- com corte, a cena dura o trecho escolhido (sem preencher até a planejada) e as seguintes andam; os avisos de
  preencher, sobra e som cortado dão lugar a ``edited``; a passagem que o corte muda é emenda a confirmar;
- sem nenhum ajuste, posições, hash e snapshot são exatamente os de antes.
Nada aqui grava; ``decide_block`` (em ``service``) grava decisões e ``edit_service`` grava ajustes.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from ..authored.origin import timeline_duration_us
from ..authored.script import approved_revisions
from ..domain.assembly import (
    AUTHORED_AUDIO_LABEL,
    CLIP_STATUS_LABELS,
    FRAME_RATE,
    GAIN_MAX_TENTHS_DB,
    GAIN_MIN_TENTHS_DB,
    INCOMPLETE_LABEL,
    MIN_EDIT_FRAMES,
    BlockDecisionView,
    ClipEditView,
    DecisionInputs,
    JunctionView,
    TimelineClip,
    TimelineIssue,
    TimelineView,
)
from ..domain.authored import AuthoredScriptRevision, PlannedLine, PlannedScene
from ..domain.models import ReviewState, Workspace
from ..production.audio_measure import SoundMeasure
from ..production.audio_measure import label as sound_label
from ..production.flow import _positions, _stale, approved_results
from ..storage.media import MediaStore
from . import decisions as block_decisions
from . import edits as clip_edits
from .joins import apply_joins

AUTHORED_POLICY_LABELS = {
    "preserve": "áudio aprovado do próprio clipe (padrão da obra autoral)",
    "mute": "áudio do clipe mudo (silêncio neste bloco)",
}


@dataclass
class BlockState:
    """O que a decisão ou o ajuste de um bloco precisa conferir na escrita (aplicabilidade e impressão dos insumos)."""

    block_id: str
    position: int
    length_us: int
    usable_video: bool = False
    clip_us: int | None = None
    used_us: int = 0
    fill_us: int = 0
    uncovered: bool = False
    has_planned_speech: bool = False
    measure: SoundMeasure | None = None
    inputs: DecisionInputs | None = None
    decisions: list[BlockDecisionView] = field(default_factory=list)
    # montagem fina
    edit_inputs: clip_edits.EditInputs | None = None
    default_out_us: int = 0
    lines: list[PlannedLine] = field(default_factory=list)
    sound_status: str | None = None
    has_audio: bool = False
    policy: str = "mute"
    cut_key: str | None = None
    current_edit: sqlite3.Row | None = None
    applied_edit_id: str | None = None
    result_path: tuple[str, str] | None = None  # (project_id, relative_path) do resultado aprovado


def _s(us: int) -> str:
    from .service import _s as fmt  # noqa: PLC0415

    return fmt(us)


def _db(tenths: int) -> str:
    return f"{tenths / 10:+.1f} dB".replace(".", ",")


def content_sha256(scene: PlannedScene | None) -> str:
    """Conteúdo da cena sem a posição, com as falas e seus tempos relativos (``content()`` exclui as falas)."""
    if scene is None:
        return "sem-cena"
    data = {
        "content": scene.content(),
        "lines": [
            [ln.key, ln.text, ln.speaker_entity_id, ln.speaker_label, ln.start_us, ln.end_us]
            for ln in scene.lines
        ],
    }
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def authored_default_policy(row: sqlite3.Row | None) -> tuple[str, str]:
    if row is None or row["media_kind"] != "video":
        return "mute", "sem vídeo aprovado: silêncio neste bloco"
    if row["has_audio"]:
        return "preserve", "padrão da obra autoral: o áudio aprovado do próprio clipe"
    return "mute", "o clipe aprovado não tem áudio: silêncio neste bloco"


def _review_mode(row: sqlite3.Row) -> str | None:
    if not row["review_json"]:
        return None
    try:
        return json.loads(row["review_json"]).get("mode")
    except (TypeError, ValueError):
        return None


def _junctions(
    clips: list[TimelineClip],
    keys: dict[str, str],
    decided: dict[str, str],
    revisions: list[AuthoredScriptRevision],
) -> list[JunctionView]:
    """Par vizinho (A, B) cuja vizinhança é nova: na revisão aprovada mais recente decidida até a última aprovação
    dos dois resultados, A não vinha logo antes de B."""
    out: list[JunctionView] = []
    ordered = sorted(clips, key=lambda c: c.block_position)
    for a, b in zip(ordered, ordered[1:], strict=False):
        if not (a.result_id and b.result_id) or a.status != "ready" and a.status != "short":
            continue
        if b.status not in ("ready", "short"):
            continue
        last = max(decided.get(a.result_id) or "", decided.get(b.result_id) or "")
        reference = next((r for r in revisions if (r.decided_at or "") <= last), None)
        ka, kb = keys.get(a.block_id), keys.get(b.block_id)
        if reference is None or ka is None or kb is None:
            continue
        order = [s.key for s in reference.scenes]
        adjacent = ka in order and kb in order and order.index(kb) == order.index(ka) + 1
        if adjacent:
            continue
        out.append(
            JunctionView(
                key=f"{ka}>{kb}", before_block_id=a.block_id, after_block_id=b.block_id,
                before_position=a.block_position, after_position=b.block_position,
                message=f"Emenda nova entre as cenas {a.block_position:02d} ({ka}) e {b.block_position:02d} ({kb}): os "
                "dois vídeos nunca foram aprovados um depois do outro. Assista à passagem e confirme no “Marcar como final”.",
            )
        )  # fmt: skip
    return out


def _cut_junctions(clips: list[TimelineClip], keys: dict[str, str], known: set[str]) -> list[JunctionView]:
    """Montagem fina (R-MF-5): a passagem A>B que um corte muda (o fim de A ou o começo de B) é emenda a confirmar."""
    out: list[JunctionView] = []
    ordered = sorted(clips, key=lambda c: c.block_position)
    for a, b in zip(ordered, ordered[1:], strict=False):
        if a.status not in ("ready", "short") or b.status not in ("ready", "short"):
            continue
        a_cut = a.edit is not None and a.edit.in_frame is not None
        b_cut = b.edit is not None and b.edit.in_frame is not None
        tail = a_cut and a.source_out_us != a.edit_limits.get("default_out_us")
        head = b_cut and b.source_in_us > 0
        ka, kb = keys.get(a.block_id), keys.get(b.block_id)
        if not (tail or head) or ka is None or kb is None or f"{ka}>{kb}" in known:
            continue
        what = " e ".join(
            part for part, on in ((f"o fim da {a.block_position:02d}", tail), (f"o começo da {b.block_position:02d}", head))
            if on
        )  # fmt: skip
        out.append(JunctionView(
            key=f"{ka}>{kb}", before_block_id=a.block_id, after_block_id=b.block_id,
            before_position=a.block_position, after_position=b.block_position, reason="corte",
            message=f"Emenda alterada pelo corte entre as cenas {a.block_position:02d} ({ka}) e {b.block_position:02d} "
            f"({kb}): {what} mudou. Assista à passagem e confirme no “Marcar como final”.",
        ))  # fmt: skip
    return out


def _hash(
    duration_us: int,
    script_revision: int | None,
    clips: list[TimelineClip],
    extra: list[list[Any]],
    joins: list[list[Any]] | None = None,
) -> str:
    data: list[Any] = ["autoral", duration_us, script_revision]
    for c, more in zip(clips, extra, strict=True):
        data.append([c.block_id, c.block_revision, c.timeline_start_us, c.timeline_end_us, c.result_id,
                     c.result_sha256, c.source_out_us, c.fill_mode, c.audio_policy, *more])  # fmt: skip
    if joins:  # F2-34: só com continuação (o hash dos projetos sem continuação não muda)
        data.append(joins)
    return hashlib.sha256(json.dumps(data, separators=(",", ":"), default=str).encode()).hexdigest()


@dataclass
class _Edit:
    """O ajuste vigente de uma cena, já avaliado."""

    row: sqlite3.Row | None = None
    applied: bool = False
    reason: str | None = None
    norm: clip_edits.Norm | None = None


def _evaluate_edit(
    rows: list[sqlite3.Row],
    inputs: clip_edits.EditInputs | None,
    *,
    lines: list[PlannedLine],
    default_out_us: int,
    sound_status: str | None,
    has_audio: bool,
    unusable: str | None = None,
) -> _Edit:
    cur = clip_edits.current_row(rows)
    if cur is None or cur["action"] != "set":
        return _Edit(row=cur)
    reason = clip_edits.mismatch(cur, inputs, unusable)
    norm = clip_edits.row_norm(cur)
    if reason is None and inputs is not None:
        if norm.cut and (
            norm.in_frame < 0
            or norm.out_frame > clip_edits.max_frame(inputs.clip_duration_us)
            or norm.out_frame - norm.in_frame < MIN_EDIT_FRAMES
        ):
            reason = "dado fora das regras: o trecho não cabe no clipe"
        elif norm.gain_tenths_db and not has_audio:
            reason = "o clipe não tem áudio para o ganho"
        elif clip_edits.sound_measure_problem(norm, clip_us=inputs.clip_duration_us, sound_status=sound_status,
                                              measure=clip_edits.row_measure(cur)):  # fmt: skip
            # MF-I1 na leitura: uma linha gravada com a medição falha não libera a montagem
            reason = "a medição do som do trecho falhou quando o ajuste foi gravado: confira de novo"
        else:
            risks, _ = clip_edits.edit_risks(norm, lines, default_out_us=default_out_us, sound_status=sound_status,
                                             measure=clip_edits.row_measure(cur))  # fmt: skip
            if sorted(r.key for r in risks) != sorted(json.loads(cur["acknowledged_risks_json"])):
                reason = "os riscos do corte mudaram desde a confirmação"
    return _Edit(row=cur, applied=reason is None, reason=reason, norm=norm)


def _edit_views(rows: list[sqlite3.Row], ev: _Edit) -> list[ClipEditView]:
    views = []
    for row in reversed(rows):
        if ev.row is not None and row["id"] == ev.row["id"]:
            views.append(clip_edits.edit_view(row, applied=ev.applied, reason=ev.reason))
        else:
            views.append(clip_edits.edit_view(row, applied=False, reason="substituído por um ajuste mais novo"
                                              if row["superseded_at"] else None))  # fmt: skip
    return views


def build_authored_timeline(
    conn: sqlite3.Connection, ws: Workspace, store: MediaStore, states: dict[str, BlockState] | None = None
) -> TimelineView:
    from .service import TOLERANCE_US, _choices, _unusable, output_view, speech_items  # noqa: PLC0415

    project_id = ws.project.id
    planned_duration = timeline_duration_us(conn, project_id)
    positions = _positions(conn, project_id)
    approved = approved_results(conn, project_id, include_stale=True)
    choices = _choices(conn, project_id)
    revisions = approved_revisions(conn, project_id)
    script = revisions[0] if revisions else None
    scenes = {s.key: s for s in script.scenes} if script else {}
    saved = block_decisions.load_decisions(conn, project_id)
    saved_edits = clip_edits.load_edits(conn, project_id)
    segments = sorted(ws.segments, key=lambda s: s.start_us)
    states = states if states is not None else {}
    clips: list[TimelineClip] = []
    extra: list[list[Any]] = []
    issues: list[TimelineIssue] = []
    keys = {b.id: b.scene_key for b in ws.blocks if b.scene_key}
    decided_at: dict[str, str] = {}

    blocks = sorted(ws.blocks, key=lambda b: b.source_start_us)
    cursor = 0
    for block in blocks:
        if block.source_start_us != cursor:
            issues.append(TimelineIssue(
                kind="coverage", severity="conflict", block_id=block.id, block_position=block.position,
                message=f"As cenas não se encostam em {_s(cursor)} (buraco ou sobreposição na obra).",
                options=["Conferir o roteiro autoral aprovado"],
            ))  # fmt: skip
        cursor = block.source_end_us

    montage_cursor = 0  # posições na montagem: a soma das durações montadas das cenas anteriores
    for block in sorted(ws.blocks, key=lambda b: b.position):
        pstart, pend = block.source_start_us, block.source_end_us
        length = pend - pstart
        code = f"Cena {block.position:02d}"
        speech = [s for s in segments if s.start_us < pend and s.end_us > pstart]
        row = approved.get(block.id)
        choice = choices.get(block.id)
        default, why = authored_default_policy(row)
        policy = choice["policy"] if choice and choice["policy"] in AUTHORED_POLICY_LABELS else default
        state = BlockState(block_id=block.id, position=block.position, length_us=length,
                           has_planned_speech=bool(speech), policy=policy)  # fmt: skip
        states[block.id] = state
        stale = problem = None
        if row is not None:
            decided_at[row["id"]] = row["decided_at"] or ""
            item = conn.execute(
                "SELECT * FROM flow_export_items WHERE export_id = ? AND item_code = ?",
                (row["export_id"], row["item_code"]),
            ).fetchone()
            stale = _stale(conn, item, positions)
            if not stale:
                problem = _unusable(row, store, code)
        measure = SoundMeasure.from_json(row["speech_measure_json"]) if row is not None else None
        scene = scenes.get(block.scene_key or "")
        usable = row is not None and not stale and not problem
        video = usable and row["media_kind"] == "video"
        has_audio = row is not None and bool(row["has_audio"]) and row["media_kind"] == "video"
        sound_status = "sem_trilha" if row is not None and row["media_kind"] == "video" and not has_audio else (
            measure.status if measure else None)  # fmt: skip
        clip_us = (row["duration_us"] or 0) if row is not None and row["media_kind"] == "video" else None

        # ---- ajuste da montagem fina (só com vídeo utilizável; senão, nunca se aplica)
        default_used = 0
        if video:
            default_used = min(clip_us, length)
            if length - default_used <= TOLERANCE_US:
                default_used = length
        edit_inputs = (
            clip_edits.EditInputs(
                block_id=block.id, result_id=row["id"], result_revision=row["revision"], result_sha256=row["sha256"],
                clip_duration_us=clip_us, block_duration_us=length, content_sha256=content_sha256(scene),
            ) if video else None
        )  # fmt: skip
        lines = list(scene.lines) if scene is not None else []
        rows = saved_edits.get(block.id, [])
        ev = _evaluate_edit(rows, edit_inputs, lines=lines, default_out_us=min(default_used, clip_us or 0),
                            sound_status=sound_status, has_audio=has_audio,
                            unusable="o vídeo aprovado está desatualizado ou inutilizável" if row is not None
                            and not usable else None)  # fmt: skip
        cut = ev.applied and ev.norm is not None and ev.norm.cut
        cut_key = ev.norm.cut_key if cut else None
        edit_views = _edit_views(rows, ev)
        applied_view = next((v for v in edit_views if v.applied), None)
        gain_tenths = ev.norm.gain_tenths_db if ev.applied and ev.norm is not None else 0
        gain_applied = bool(gain_tenths) and policy == "preserve" and has_audio
        state.edit_inputs, state.lines, state.sound_status, state.has_audio = (
            edit_inputs,
            lines,
            sound_status,
            has_audio,
        )
        state.default_out_us, state.cut_key, state.current_edit = (
            min(default_used, clip_us or 0),
            cut_key,
            ev.row,
        )
        state.applied_edit_id = applied_view.id if applied_view else None
        if row is not None:
            state.result_path = (row["project_id"], row["relative_path"])

        montage_len = (
            clip_edits.us_of(ev.norm.out_frame) - clip_edits.us_of(ev.norm.in_frame) if cut else length
        )
        start, end = montage_cursor, montage_cursor + montage_len
        montage_cursor = end
        limits = (
            {"frame_rate": FRAME_RATE, "max_out_us": clip_edits.us_of(clip_edits.max_frame(clip_us)),
             "default_out_us": state.default_out_us, "min_frames": MIN_EDIT_FRAMES,
             "gain_min_db": GAIN_MIN_TENTHS_DB / 10, "gain_max_db": GAIN_MAX_TENTHS_DB / 10}
            if video else {}
        )  # fmt: skip
        common: dict[str, Any] = {
            "block_id": block.id, "block_position": block.position, "block_revision": block.revision,
            "block_title": block.title, "timeline_start_us": start, "timeline_end_us": end,
            "audio_policy": policy, "audio_policy_label": AUTHORED_POLICY_LABELS.get(policy, policy),
            "audio_policy_is_default": choice is None,
            "audio_policy_reason": why if choice is None else f"escolhido por {choice['actor']}"
            + (f" — {choice['note']}" if choice["note"] else ""),
            "speech_segment_ids": [s.id for s in speech],
            "planned_start_us": pstart, "planned_duration_us": length, "montage_duration_us": montage_len,
            "gain_db": gain_tenths / 10, "gain_applied": gain_applied, "edit": applied_view, "edits": edit_views,
            "edit_limits": limits,
        }  # fmt: skip
        inputs = None
        if row is not None:  # também desatualizado: a decisão diz o que mudou
            inputs = DecisionInputs(
                result_id=row["id"], result_revision=row["revision"], result_sha256=row["sha256"],
                review_state=_review_mode(row), block_duration_us=length,
                clip_duration_us=row["duration_us"] if row["media_kind"] == "video" else None,
                measure_sha256=measure.sha256() if measure else None, content_sha256=content_sha256(scene),
                cut_key=cut_key,
            )  # fmt: skip
        views = [block_decisions.view(d, inputs, usable) for d in saved.get(block.id, [])]
        state.decisions, state.inputs, state.measure = views, inputs if usable else None, measure
        valid = {v.kind: v for v in views if v.valid}
        edit_extra = (
            [["edit", applied_view.id, clip_edits.us_of(ev.norm.in_frame) if cut else None,
              clip_edits.us_of(ev.norm.out_frame) if cut else None, gain_tenths, gain_applied]]
            if applied_view else []
        )  # fmt: skip
        if applied_view and applied_view.audio_shift_us:
            edit_extra.append(["audio_shift_us", applied_view.audio_shift_us])
        if ev.row is not None and ev.row["action"] == "set" and not ev.applied:
            issues.append(TimelineIssue(
                kind="edit_not_applied", severity="info", block_id=block.id, block_position=block.position,
                message=f"{code}: o ajuste de {ev.row['actor']} não se aplica: {ev.reason}. A cena usa o padrão; o "
                "ajuste fica no histórico.",
                options=["Usar estes valores no vídeo de agora (confere de novo)", "Voltar ao padrão"],
            ))  # fmt: skip

        if row is None or stale or problem:
            status = "missing" if row is None else "stale" if stale else "unusable"
            clips.append(TimelineClip(
                **common, status=status, status_label=CLIP_STATUS_LABELS[status],
                result_id=row["id"] if row is not None else None,
                result_name=row["original_name"] if row is not None else None,
                result_sha256=row["sha256"] if row is not None else None,
                media_kind=row["media_kind"] if row is not None else None,
                clip_duration_us=row["duration_us"] if row is not None else None,
                source_out_us=0, fill_us=length, trimmed_us=0, has_generated_audio=False, decisions=views,
            ))  # fmt: skip
            extra.append([None, sorted(v.id for v in valid.values()), *edit_extra])
            if row is None:
                issues.append(TimelineIssue(
                    kind="missing", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"{code} sem vídeo aprovado: a cena falta ({_s(length)}).",
                    options=["Gerar o vídeo desta cena e aprovar o resultado", "Ajustar a cena no Roteiro autoral"],
                ))  # fmt: skip
            elif stale:
                issues.append(TimelineIssue(
                    kind="stale", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"{code}: o vídeo aprovado está desatualizado. {stale}",
                    options=["Exportar de novo, gerar outra vez e aprovar o novo resultado"],
                ))  # fmt: skip
            else:
                issues.append(
                    problem.model_copy(update={"block_id": block.id, "block_position": block.position})
                )
            continue

        fill_mode = None
        source_in = 0
        if row["media_kind"] == "image":
            used, fill, trimmed, status = length, 0, 0, "ready"
            issues.append(TimelineIssue(
                kind="image_still", severity="info", block_id=block.id, block_position=block.position,
                message=f"{code}: imagem parada durante a cena inteira ({_s(length)}).",
            ))  # fmt: skip
        elif cut:
            source_in = clip_edits.us_of(ev.norm.in_frame)
            used = clip_edits.us_of(ev.norm.out_frame)
            fill, trimmed, status = 0, max(0, clip_us - used), "ready"
            state.usable_video, state.clip_us, state.used_us, state.fill_us = (
                True,
                clip_us,
                used - source_in,
                0,
            )
            acknowledged = json.loads(ev.row["acknowledged_risks_json"])
            gain = (f"; ganho {_db(gain_tenths)}" + ("" if gain_applied else " (sem efeito: áudio do clipe mudo)")
                    if gain_tenths else "")  # fmt: skip
            outside = [ln.text for ln in lines if clip_edits.montage_span(ln.start_us, ln.end_us, source_in, used)
                       is None]  # fmt: skip
            issues.append(TimelineIssue(
                kind="edited", severity="info", block_id=block.id, block_position=block.position,
                message=f"{code}: corte de montagem {_s(source_in)}–{_s(used)} do clipe (montada {_s(used - source_in)}; "
                f"planejada {_s(length)}; clipe {_s(clip_us)}){gain}, por {ev.row['actor']}"
                + (f". Riscos confirmados ({', '.join(acknowledged)}): {ev.row['note']}" if acknowledged else "")
                + (f". Fora do trecho (sai do falas.srt): {'; '.join(outside)}" if outside else "") + ".",
            ))  # fmt: skip
        else:
            used = min(clip_us, length)
            fill = length - used
            trimmed = max(0, clip_us - length)
            if fill <= TOLERANCE_US:
                used, fill = length, 0
            if trimmed <= TOLERANCE_US:
                trimmed = 0
            status = "short" if fill else "ready"
            state.usable_video, state.clip_us, state.used_us, state.fill_us = True, clip_us, used, fill
            if gain_tenths:
                issues.append(TimelineIssue(
                    kind="edited", severity="info", block_id=block.id, block_position=block.position,
                    message=f"{code}: ganho {_db(gain_tenths)}, sem corte"
                    + ("" if gain_applied else " (sem efeito: áudio do clipe mudo)") + f", por {ev.row['actor']}.",
                ))  # fmt: skip
            if fill:
                hole_start = start + used
                uncovered = [s for s in speech if s.end_us - pstart + start > hole_start + TOLERANCE_US]
                state.uncovered = bool(uncovered)
                options = [
                    "Trocar o vídeo por um que cubra a cena",
                    "Ajustar a duração da cena no Roteiro autoral",
                ]
                if uncovered:
                    first = uncovered[0]
                    issues.append(TimelineIssue(
                        kind="speech_uncovered", severity="conflict", block_id=block.id, block_position=block.position,
                        message=f"{code}: o vídeo tem {_s(clip_us)}, mas a fala planejada “{first.text}” vai até "
                        f"{_s(min(first.end_us, pend) - pstart)} na cena. Congelar não resolve: a voz acaba com o vídeo.",
                        options=options,
                    ))  # fmt: skip
                else:
                    chosen = valid.get("fill_freeze") or valid.get("fill_black")
                    if chosen:
                        fill_mode = "freeze" if chosen.kind == "fill_freeze" else "black"
                        issues.append(TimelineIssue(
                            kind="filled", severity="info", block_id=block.id, block_position=block.position,
                            message=f"{code}: faltam {_s(fill)} de vídeo; preenchidos com “{chosen.label}” "
                            f"(decisão de {chosen.actor}).",
                        ))  # fmt: skip
                    else:
                        issues.append(TimelineIssue(
                            kind="short", severity="warning", block_id=block.id, block_position=block.position,
                            message=f"{code}: o vídeo tem {_s(clip_us)}; faltam {_s(fill)} no fim da cena, sem fala "
                            "planejada nesse trecho. Decida como preencher: congelar o último quadro ou deixar preto.",
                            options=["Congelar o último quadro", "Deixar preto", *options],
                        ))  # fmt: skip
            sound_end = measure.end_us if measure and measure.status == "som_ate" else None
            declared = valid.get("not_speech_after")
            if sound_end is not None and sound_end > used + TOLERANCE_US:
                if declared and declared.value_us is not None and declared.value_us <= length:
                    issues.append(TimelineIssue(
                        kind="sound_declared", severity="info", block_id=block.id, block_position=block.position,
                        message=f"{code}: som medido até {_s(sound_end)}, mas o som depois de {_s(declared.value_us)} "
                        f"foi declarado como não sendo fala (decisão de {declared.actor}: {declared.note}). "
                        f"O vídeo é cortado em {_s(used)}.",
                    ))  # fmt: skip
                else:
                    issues.append(TimelineIssue(
                        kind="speech_cut", severity="conflict", block_id=block.id, block_position=block.position,
                        message=f"{code}: há som (medido por energia; não reconhece fala) até {_s(sound_end)}, mas a "
                        f"cena usa só {_s(used)}: o fim seria cortado na montagem.",
                        options=[
                            f"Aumentar a cena para pelo menos {_s(sound_end)} no Roteiro autoral",
                            "Trocar o vídeo por um cujo som caiba na cena",
                            "Declarar “o som depois de X não é fala” (com nota), se for música ou ruído",
                        ],
                    ))  # fmt: skip
            elif trimmed:
                after = {
                    "som_ate": "sem som medido nesse trecho",
                    "continuo": "som contínuo: o corte pode interromper música ou ruído",
                    "muda": "trilha muda",
                    "sem_trilha": "sem áudio",
                }.get(sound_status or "", "som não medido")
                issues.append(TimelineIssue(
                    kind="trimmed", severity="info", block_id=block.id, block_position=block.position,
                    message=f"{code}: o vídeo tem {_s(clip_us)}; cortados {_s(trimmed)} no fim ({after}).",
                ))  # fmt: skip
        if speech:
            if sound_status in ("sem_trilha", "muda"):
                issues.append(TimelineIssue(
                    kind="no_audio", severity="conflict", block_id=block.id, block_position=block.position,
                    message=f"{code}: a cena tem {len(speech)} fala(s) planejada(s), mas "
                    + ("o vídeo não tem áudio." if sound_status == "sem_trilha" else "a trilha do vídeo está muda.")
                    + " O estúdio não põe outra voz.",
                    options=["Trocar o vídeo por um com a fala", "Tirar as falas da cena no Roteiro autoral"],
                ))  # fmt: skip
            elif sound_status in ("continuo", "nao_medido", None) and row["media_kind"] == "video":
                checked = valid.get("speech_checked") or (
                    valid.get("not_speech_after") if sound_status == "continuo" and not cut else None
                )
                if checked:
                    issues.append(TimelineIssue(
                        kind="sound_declared", severity="info", block_id=block.id, block_position=block.position,
                        message=f"{code}: som não separável da fala ({sound_label(measure)}); “{checked.label}” por "
                        f"{checked.actor}: {checked.note}.",
                    ))  # fmt: skip
                else:
                    options = ["Ouvir e marcar “conferido: a fala cabe” (com nota)"]
                    if sound_status == "continuo" and not cut:
                        options.append("Declarar “o som depois de X não é fala” (com nota)")
                    else:
                        options.append("Medir o áudio de novo")
                    options.append("Trocar o vídeo")
                    issues.append(TimelineIssue(
                        kind="speech_unmeasured", severity="warning", block_id=block.id, block_position=block.position,
                        message=f"{code}: {sound_label(measure)}. A cena tem fala planejada e a medição por energia "
                        "não diz se ela cabe: confira ouvindo.",
                        options=options,
                    ))  # fmt: skip
        generated = has_audio and policy == "preserve"
        clips.append(TimelineClip(
            **common, status=status, status_label=CLIP_STATUS_LABELS[status], result_id=row["id"],
            result_name=row["original_name"], result_sha256=row["sha256"], media_kind=row["media_kind"],
            clip_duration_us=row["duration_us"] if row["media_kind"] == "video" else None, source_in_us=source_in,
            source_out_us=used, fill_us=fill, trimmed_us=trimmed, has_generated_audio=generated,
            speech_end_us=measure.end_us if measure and measure.status == "som_ate" else None,
            sound_status=sound_status, sound_label=sound_label(measure) if row["media_kind"] == "video" else None,
            sound_end_us=measure.end_us if measure else None, fill_mode=fill_mode, review_mode=_review_mode(row),
            decisions=views,
        ))  # fmt: skip
        extra.append(
            [
                row["revision"],
                measure.sha256() if measure else None,
                sorted(v.id for v in valid.values()),
                *edit_extra,
            ]
        )

    # Sem corte, a duração é exatamente a planejada (como antes, mesmo com buraco de cobertura); cada corte a reduz.
    duration = planned_duration - (sum(c.planned_duration_us or 0 for c in clips) - montage_cursor)
    joins = apply_joins(conn, project_id, clips, issues)  # F2-34: emendas de continuação, sem clarão
    junctions = _junctions(clips, keys, decided_at, revisions)
    junctions += _cut_junctions(clips, keys, {j.key for j in junctions})
    for j in junctions:
        issues.append(TimelineIssue(
            kind="new_junction", severity="info", block_id=j.after_block_id, block_position=j.after_position,
            message=j.message,
        ))  # fmt: skip
    complete = bool(clips) and not any(i.severity in ("conflict", "warning") for i in issues)
    approved_speech = sum(1 for s in ws.segments if s.review.state == ReviewState.APPROVED)
    blockers = [i.message for i in issues if i.severity in ("conflict", "warning")]
    if approved_speech < len(ws.segments):
        blockers.append(
            f"Falas: {approved_speech} de {len(ws.segments)} aprovadas (a aprovação do roteiro autoral as decide)."
        )
    sha = _hash(duration, script.revision if script else None, clips, extra, joins)
    items, speech_sha = speech_items(clip_edits.montage_workspace(ws, clips))
    rows = conn.execute(
        "SELECT * FROM assembly_outputs WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
    ).fetchall()
    from .snapshot import assembly_snapshot  # noqa: PLC0415

    snapshot, _ = assembly_snapshot(
        conn, ws, clips=clips, duration_us=duration, origin_kind="autoral",
        script_revision=script.revision if script else None, junction_keys=[j.key for j in junctions],
        audio_mode="adaptation",
    )  # fmt: skip
    snapshots = {"adaptation": snapshot}
    outputs = [output_view(r, sha, speech_sha, snapshots, store) for r in rows]
    from .service import compatible_final  # noqa: PLC0415

    final = compatible_final(outputs)
    return TimelineView(
        snapshots=snapshots, default_audio_mode="adaptation",
        project_id=project_id, duration_us=duration, planned_duration_us=planned_duration,
        audio_source={"kind": "generated", "label": AUTHORED_AUDIO_LABEL, "duration_us": duration, "has_audio": None,
                      "policy": "áudio aprovado de cada clipe, sobre uma base de silêncio; nenhuma voz é trocada"},
        clips=clips, issues=issues, complete=complete, label="completa" if complete else INCOMPLETE_LABEL,
        speech={"total": len(ws.segments), "approved": approved_speech}, final_blockers=blockers,
        timeline_sha256=sha, speech_items=items, speech_sha256=speech_sha, outputs=outputs, final=final,
        origin_kind="autoral", script_revision=script.revision if script else None, new_junctions=junctions,
    )  # fmt: skip
