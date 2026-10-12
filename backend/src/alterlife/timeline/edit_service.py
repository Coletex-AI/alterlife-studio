"""Conferir e gravar o ajuste da montagem fina (Tarefa 5; Contratos 3–5, MF-P1, MF-P2 e MF-P4).

- ``check_clip_edit``: lê a linha do tempo, exige obra autoral e vídeo utilizável, confere o hash do arquivo aprovado,
  mede o trecho e devolve limites, teto do ganho, riscos, avisos e a impressão da proposta. **Não grava nada.**
- ``edit_clip`` tem dois caminhos:
  - ``set``: confere o arquivo e mede (fora da transação); na transação, refaz a linha do tempo e confere a linha do
    tempo vista, o ajuste-base, o resultado medido, a impressão da proposta (``proposal_mismatch``), o ganho e os
    riscos confirmados com nota; supera o vigente e grava;
  - ``restore`` (também “sem corte e 0 dB”): confere autoria, obra autoral, bloco, ajuste-base e concorrência; não lê o
    arquivo, não chama o FFmpeg e não exige resultado utilizável.
- ``inside`` (opcional) roda na mesma transação, logo antes de gravar: a autonomia confere a delegação ali, sem
  segurar o lock durante a medição.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Callable
from pathlib import Path

from ..authored.origin import project_origin
from ..config import Settings
from ..domain.assembly import ClipEditCheck, ClipEditIn, ClipEditProposal, IntervalMeasure, TimelineView
from ..domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict
from ..domain.timecode import format_seconds_ptbr
from ..media.probe import find_ffmpeg
from ..production.flow import result_file
from ..projects.service import get_workspace
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from . import edits
from .authored import BlockState, build_authored_timeline
from .edit_measure import measure_interval
from .service import get_timeline


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _block_guard(conn, project_id: str, block_id: str) -> None:
    if project_origin(conn, project_id) != "autoral":
        raise InvalidOperation(
            "Corte e volume por cena são da montagem da obra autoral.", code="not_authored"
        )
    row = conn.execute(
        "SELECT deleted FROM storyboard_blocks WHERE id = ? AND project_id = ?", (block_id, project_id)
    ).fetchone()
    if row is None:
        raise NotFound("Cena não encontrada neste projeto.", block_id=block_id)
    if row["deleted"]:
        raise InvalidOperation(
            "Esta cena foi retirada do roteiro: o histórico dela fica como está.", code="block_removed"
        )


def _read(db: Database, store: MediaStore, project_id: str, block_id: str) -> tuple[TimelineView, BlockState]:
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        _block_guard(conn, project_id, block_id)
        states: dict[str, BlockState] = {}
        timeline = build_authored_timeline(conn, ws, store, states)
    return timeline, states[block_id]


def _usable(state: BlockState) -> edits.EditInputs:
    if state.edit_inputs is None or not state.usable_video:
        raise InvalidOperation(
            "Esta cena não tem vídeo aprovado utilizável: não há trecho para cortar nem volume para ajustar.",
            code="edit_not_applicable",
        )
    return state.edit_inputs


def _file(db: Database, store: MediaStore, inputs: edits.EditInputs) -> Path:
    """F2-I1: o arquivo no disco tem de ser exatamente o aprovado (mesmo hash)."""
    try:
        path = result_file(db, store, inputs.result_id)[0]
    except DomainError as exc:
        raise InvalidOperation(
            "O arquivo aprovado desta cena não está na pasta do projeto.", code="file_missing"
        ) from exc
    if _sha256(path) != inputs.result_sha256:
        raise InvalidOperation(
            "O arquivo no disco não é o que foi aprovado (o conteúdo mudou depois da aprovação). Nada foi gravado.",
            code="input_changed",
        )
    return path


def _assess(
    state: BlockState, inputs: edits.EditInputs, proposal: ClipEditProposal, measure: IntervalMeasure | None,
    timeline_sha256: str,
):  # fmt: skip
    """(norma, problemas [(código, mensagem)], riscos, avisos, impressão) de uma proposta com os insumos de agora."""
    norm, invalid = edits.normalize(proposal, inputs.clip_duration_us, state.default_out_us)
    problems = [("edit_invalid", p) for p in invalid]
    if norm is None:
        return None, problems, [], [], None
    peak = measure.peak_dbfs if measure else None
    problems += edits.gain_problems(norm.gain_tenths_db, peak, has_audio=state.has_audio, policy=state.policy)
    if norm.audio_shift_us and (not state.has_audio or state.policy != "preserve"):
        problems.append(("sync_not_applicable", "Sincronia exige o áudio do vídeo preservado nesta cena."))
    failed = edits.sound_measure_problem(
        norm, clip_us=inputs.clip_duration_us, sound_status=state.sound_status, measure=measure
    )
    if failed:  # MF-I1: medição falha não vira “sem som retirado”
        problems.append(("measure_failed", failed))
    risks, notices = edits.edit_risks(
        norm,
        state.lines,
        default_out_us=state.default_out_us,
        sound_status=state.sound_status,
        measure=measure,
    )
    if state.has_audio:
        if peak is None:
            notices.append("Nível não medido: o estúdio não afirma nada sobre o volume deste trecho.")
        elif peak > edits.HEADROOM_DBFS:
            notices.append(
                f"A fonte já passa do limite pelo pico medido (pico de amostra {edits.format_db(peak)}); o corte não "
                "aumenta o volume e o estúdio não corrige: considere atenuar."
            )
    base = state.current_edit["id"] if state.current_edit is not None else None
    sha = edits.proposal_sha256(norm, inputs, timeline_sha256, base, measure)
    return norm, problems, risks, notices, sha


def _measure(
    settings: Settings, path: Path, state: BlockState, inputs: edits.EditInputs, norm
) -> IntervalMeasure:
    in_us = norm.in_us() if norm is not None else 0
    out_us = norm.out_us(state.default_out_us) if norm is not None else state.default_out_us
    return measure_interval(
        settings, path, file_sha256=inputs.result_sha256, in_us=in_us, out_us=out_us, has_audio=state.has_audio,
        threshold_db=state.measure.threshold_db if state.measure is not None else None,
    )  # fmt: skip


def check_clip_edit(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    block_id: str,
    proposal: ClipEditProposal,
) -> ClipEditCheck:
    timeline, state = _read(db, store, project_id, block_id)
    inputs = _usable(state)
    path = _file(db, store, inputs)
    norm, _ = edits.normalize(proposal, inputs.clip_duration_us, state.default_out_us)
    measure = _measure(settings, path, state, inputs, norm) if norm is not None else None
    norm, problems, risks, notices, sha = _assess(state, inputs, proposal, measure, timeline.timeline_sha256)
    if measure is not None and measure.reason == "ffmpeg_ausente":
        problems.append(("ffmpeg_missing", "O FFmpeg não foi encontrado: sem ele não há medição nem corte."))
    in_us = norm.in_us() if norm is not None else 0
    out_us = norm.out_us(state.default_out_us) if norm is not None else state.default_out_us
    montage = (out_us - in_us) if norm is not None and norm.cut else state.length_us
    peak = measure.peak_dbfs if measure else None
    ceiling = edits.gain_ceiling_tenths(peak)
    return ClipEditCheck(
        ok=not problems, proposal_sha256=sha if not problems else None, timeline_sha256=timeline.timeline_sha256,
        base_edit_id=state.current_edit["id"] if state.current_edit is not None else None,
        problems=[m for _, m in problems], codes=[c for c, _ in problems],
        in_frame=norm.in_frame if norm else None, out_frame=norm.out_frame if norm else None,
        source_in_us=in_us, source_out_us=out_us, planned_duration_us=state.length_us,
        source_duration_us=inputs.clip_duration_us, montage_duration_us=montage,
        removed_head_us=in_us if norm is not None and norm.cut else 0,
        removed_tail_us=(state.default_out_us - out_us) if norm is not None and norm.cut else 0,
        gain_tenths_db=norm.gain_tenths_db if norm else 0,
        gain_max_by_peak_db=ceiling / 10 if ceiling is not None else None, peak_dbfs=peak,
        source_above_ceiling=peak is not None and peak > edits.HEADROOM_DBFS, risks=risks, notices=notices,
        measure=measure,
    )  # fmt: skip


def _restore(db: Database, store: MediaStore, project_id: str, block_id: str, data: ClipEditIn, actor: str,
             kind: str, inside: Callable[[sqlite3.Connection], None] | None) -> TimelineView:  # fmt: skip
    ws = get_workspace(db, store, project_id)
    now = utc_now()
    with db.transaction() as conn:
        _block_guard(conn, project_id, block_id)
        states: dict[str, BlockState] = {}
        timeline = build_authored_timeline(conn, ws, store, states)
        if timeline.timeline_sha256 != data.expected_timeline_sha256:
            raise RevisionConflict("A montagem mudou desde que você a viu. Nada foi gravado; confira de novo.",
                                   current=timeline.timeline_sha256)  # fmt: skip
        state = states[block_id]
        current = state.current_edit
        if (current["id"] if current is not None else None) != data.base_edit_id:
            raise RevisionConflict("O ajuste desta cena mudou desde que você o viu. Nada foi gravado; confira de novo.",
                                   current=current["id"] if current is not None else None)  # fmt: skip
        if current is None or current["action"] != "set":
            raise InvalidOperation(
                "Esta cena já está no padrão: não há ajuste para desfazer.", code="no_change"
            )
        if inside is not None:
            inside(conn)
        edits.record_edit(
            conn, project_id=project_id, block_id=block_id, action="restore", norm=None, note=data.note,
            acknowledged=[], measure=None, actor=actor, actor_kind=kind, now=now, base_edit_id=current["id"],
            inputs=None, proposal=None,
        )  # fmt: skip
        record_history(
            conn, project_id, "timeline_clip_restored", f"Cena {state.position:02d}: corte e volume de volta ao padrão.",
            actor, subject_type="storyboard_block", subject_id=block_id,
            details={"actor_kind": kind, "superseded_edit_id": current["id"]}, now=now,
        )  # fmt: skip
    return get_timeline(db, store, project_id)


def edit_clip(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    block_id: str,
    data: ClipEditIn,
    actor: str,
    actor_kind: str,
    inside: Callable[[sqlite3.Connection], None] | None = None,
) -> TimelineView:
    if not actor.strip():
        raise InvalidOperation("Ajustes da montagem precisam identificar quem decidiu.")
    kind = "agent" if actor_kind == "agent" else "human"
    neutral = data.source_in_us is None and data.source_out_us is None and data.gain_db == 0 and data.audio_shift_us == 0
    if data.action == "restore" or neutral:
        return _restore(db, store, project_id, block_id, data, actor, kind, inside)

    # ---- set: fora da transação, o arquivo e a medição
    _, state = _read(db, store, project_id, block_id)
    inputs = _usable(state)
    norm, invalid = edits.normalize(data, inputs.clip_duration_us, state.default_out_us)
    if norm is None:
        raise InvalidOperation(
            "Ajuste recusado: " + "; ".join(invalid) + ".", code="edit_invalid", problems=invalid
        )
    if find_ffmpeg(settings) is None:
        raise InvalidOperation(
            "O FFmpeg não foi encontrado: sem ele não há medição nem corte.", code="ffmpeg_missing"
        )
    path = _file(db, store, inputs)
    measure = _measure(settings, path, state, inputs, norm)

    ws = get_workspace(db, store, project_id)
    now = utc_now()
    with db.transaction() as conn:
        _block_guard(conn, project_id, block_id)
        states: dict[str, BlockState] = {}
        timeline = build_authored_timeline(conn, ws, store, states)
        if timeline.timeline_sha256 != data.expected_timeline_sha256:
            raise RevisionConflict("A montagem mudou desde que você a viu. Nada foi gravado; confira de novo.",
                                   current=timeline.timeline_sha256)  # fmt: skip
        state = states[block_id]
        current = state.current_edit
        if (current["id"] if current is not None else None) != data.base_edit_id:
            raise RevisionConflict("O ajuste desta cena mudou desde que você o viu. Nada foi gravado; confira de novo.",
                                   current=current["id"] if current is not None else None)  # fmt: skip
        now_inputs = _usable(state)
        norm, problems, risks, _, sha = _assess(state, now_inputs, data, measure, timeline.timeline_sha256)
        if problems:
            code, message = problems[0]
            raise InvalidOperation(message, code=code, problems=[m for _, m in problems])
        if now_inputs != inputs or sha is None or sha != data.expected_proposal_sha256:
            raise InvalidOperation(
                "A proposta conferida não é esta (o corte, o volume, o vídeo ou a montagem mudaram depois da "
                "conferência). Confira de novo; as confirmações anteriores não valem para esta proposta.",
                code="proposal_mismatch", proposal_sha256=sha, risks=[r.model_dump() for r in risks],
            )  # fmt: skip
        keys = sorted(r.key for r in risks)
        if keys and (sorted(data.acknowledged_risks) != keys or not (data.note or "").strip()):
            raise InvalidOperation(
                "Confirme exatamente os riscos desta proposta, com uma nota sobre o que você conferiu: "
                + "; ".join(r.message for r in risks),
                code="risks_not_confirmed", risks=[r.model_dump() for r in risks],
            )  # fmt: skip
        if not keys and data.acknowledged_risks:
            raise InvalidOperation(
                "Esta proposta não tem riscos a confirmar.", code="risks_not_confirmed", risks=[]
            )
        if inside is not None:
            inside(conn)
        edits.record_edit(
            conn, project_id=project_id, block_id=block_id, action="set", norm=norm, note=data.note,
            acknowledged=keys, measure=measure, actor=actor, actor_kind=kind, now=now,
            base_edit_id=current["id"] if current is not None else None, inputs=now_inputs, proposal=sha,
        )  # fmt: skip
        what = (
            f"corte {format_seconds_ptbr(norm.in_us())}–{format_seconds_ptbr(norm.out_us(state.default_out_us))} s"
            if norm.cut else "sem corte"
        )  # fmt: skip
        record_history(
            conn, project_id, "timeline_clip_edited",
            f"Cena {state.position:02d}: {what}; ganho {norm.gain_tenths_db / 10:+.1f} dB".replace(".", ",") + ".",
            actor, subject_type="storyboard_block", subject_id=block_id,
            details={"actor_kind": kind, "in_frame": norm.in_frame, "out_frame": norm.out_frame,
                     "gain_tenths_db": norm.gain_tenths_db, "acknowledged_risks": keys, "proposal_sha256": sha,
                     "result_id": now_inputs.result_id, "result_sha256": now_inputs.result_sha256},
            now=now,
        )  # fmt: skip
    return get_timeline(db, store, project_id)
