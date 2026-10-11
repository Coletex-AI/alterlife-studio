"""Final de um trecho (F2-20): marcação final, snapshot e MP4 em 720p de um intervalo contíguo de blocos de um projeto
com vídeo (adaptação). O final do projeto inteiro não muda: os tipos ``segment_final`` e ``segment_final_mp4`` são
outros e nenhuma consulta do final inteiro os vê.

- **Completude só do trecho, no modo de áudio montado:** os blocos do trecho sem conflito nem lacuna, e as falas
  OUVIDAS no trecho aprovadas. Fala fora do trecho não bloqueia. No modo ``adaptation`` (sem o original), bloco sem
  áudio aprovado da adaptação sairia em silêncio e bloqueia; o aviso de dupla voz (original somado ao clipe) não se
  aplica e não bloqueia — a mesma regra da prévia do trecho (``preview_segment``).
- **Fala que atravessa a borda (modo original):** o áudio original é cortado nas bordas do trecho. Fala que começa
  antes do trecho é bloqueio (sairia cortada no começo). Fala que continua depois do fim também, a não ser que a
  marcação silencie o original a partir de um instante do último bloco (``tail_silence_from_us``): a fala que começa
  ali fica **fora deste trecho**. Com essa marcação atual, o trecho imediatamente seguinte recupera as falas
  silenciadas em pré-rolo do original, com o primeiro quadro do primeiro bloco congelado, sem mudar a sincronização.
  Passar a borda por menos de 0,1 s é ajuste fino (``SMALL_CROSSING_US``): não bloqueia nenhum dos dois.
  O silêncio exige confirmar quais falas ficam fora e um motivo; quem marca, o motivo e o instante ficam na marcação
  (manifesto + histórico) e no snapshot do trecho, e o MP4 aplica o mesmo silêncio. É uma decisão do corte da parte,
  não do bloco: o final do projeto inteiro continua tocando a fala.
- **Snapshot do trecho:** o documento do projeto inteiro só com os blocos do trecho, as falas que tocam o trecho e os
  limites/silêncio. Mudança dentro do trecho o desatualiza; fora, não.
- **MP4:** a mesma tarefa ``render_final`` (cinco passos, insumos congelados, conferência por ffprobe, cópia
  conferida na entrega), com o trecho e o silêncio congelados no ``prepare``.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from ..domain.assembly import (
    AssemblyOutputView,
    Eligibility,
    PreviewStarted,
    SegmentFinalCheck,
    SegmentFinalCheckRequest,
    SegmentFinalExportRequest,
    SegmentFinalizeRequest,
    SpeechItem,
    TimelineClip,
    TimelineView,
    unheard_in_mode,
)
from ..domain.errors import InvalidOperation, RevisionConflict
from ..domain.models import ReviewState, Workspace
from ..domain.timecode import format_seconds_ptbr
from ..projects.service import get_workspace
from ..storage.database import Database
from ..storage.media import MediaStore
from ..storyboard.speech import overlap

SEGMENT_FINAL = "segment_final"
SEGMENT_FINAL_MP4 = "segment_final_mp4"
SEGMENT_KINDS = frozenset({SEGMENT_FINAL, SEGMENT_FINAL_MP4})


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def positions_label(positions: list[int]) -> str:
    if not positions:
        return ""
    first, last = positions[0], positions[-1]
    return f"bloco {first:02d}" if first == last else f"blocos {first:02d}–{last:02d}"


@dataclass
class SegmentPlan:
    """O trecho conferido agora: blocos (tempos do original), falas e bloqueios."""

    clips: list[TimelineClip]
    view: TimelineView  # o trecho com tempos a partir de zero (o que o FFmpeg monta)
    start_us: int
    end_us: int
    audio_mode: str
    tail_silence_from_us: int | None
    suggested_tail_silence_from_us: int | None
    audible: list[SpeechItem]
    approved: int
    silenced: list[SpeechItem]
    crossing_start: list[SpeechItem]
    crossing_end: list[SpeechItem]
    recovery: dict[str, Any] | None = None
    recovered: list[SpeechItem] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)

    @property
    def block_ids(self) -> list[str]:
        return [c.block_id for c in self.clips]

    @property
    def block_positions(self) -> list[int]:
        return [c.block_position for c in self.clips]

    @property
    def audio_start_us(self) -> int:
        return self.recovery["audio_start_us"] if self.recovery else self.start_us

    @property
    def pre_roll_us(self) -> int:
        return self.start_us - self.audio_start_us


def _previous_recovery(
    clips: list[TimelineClip], outputs: list[AssemblyOutputView], start: int, mode: str
) -> dict[str, Any] | None:
    """Só a marcação mais recente do vizinho imediato autoriza repetir o áudio antes da imagem."""
    if mode != "original":
        return None
    previous = next((c for c in clips if c.timeline_end_us == start), None)
    if previous is None:
        return None
    for output in outputs:  # mais recente primeiro; uma marcação desatualizada não revive a anterior
        segment = output.segment or {}
        ids = segment.get("block_ids") or []
        if output.kind != SEGMENT_FINAL or not ids or ids[-1] != previous.block_id:
            continue
        speech = segment.get("silenced_speech") or []
        if (
            not output.current or output.audio_mode != "original" or segment.get("end_us") != start
            or segment.get("tail_silence_from_us") is None or not speech
        ):
            return None
        audio_start = min(s["start_us"] for s in speech)
        if audio_start >= start:
            return None
        return {
            "previous_final_id": output.id,
            "audio_start_us": audio_start,
            "speech_ids": sorted(s["id"] for s in speech),
        }
    return None



def _require_video(timeline: TimelineView) -> None:
    if timeline.origin_kind == "autoral":
        raise InvalidOperation(
            "O final de um trecho é dos projetos com vídeo original (adaptação). Na obra autoral, use a prévia do "
            "trecho e o final da obra.",
            code="not_available",
        )


def _cut_by(items: list[SpeechItem], instant: int) -> list[SpeechItem]:
    return [s for s in items if s.start_us < instant < s.end_us]


def _heard_in(s: SpeechItem, start: int, end: int, small_us: int) -> bool:
    """A fala é deste trecho: está toda nele ou fica nele por ``small_us`` ou mais. Menos que isso, com o resto fora,
    é ajuste fino dos tempos: ela é do trecho vizinho, onde está quase toda."""
    inside = overlap(s.start_us, s.end_us, start, end)
    return inside > 0 and (inside >= small_us or inside == s.end_us - s.start_us)


def _suggest_tail(touching: list[SpeechItem], crossing: list[SpeechItem], last: TimelineClip) -> int | None:
    """Onde o silêncio deixa as falas que atravessam o fim inteiramente fora deste trecho, sem cortar outra."""
    if not crossing:
        return None
    candidate = min(s.start_us for s in crossing)
    while cut := _cut_by(touching, candidate):
        candidate = min(s.start_us for s in cut)
    return candidate if last.timeline_start_us <= candidate < last.timeline_end_us else None


def plan_segment(
    ws: Workspace,
    timeline: TimelineView,
    block_ids: list[str],
    audio_mode: str,
    tail_silence_from_us: int | None,
) -> SegmentPlan:
    """Confere o trecho (vizinhos, sem buraco), o silêncio pedido e o que bloqueia o final DESTE trecho."""
    from .outputs import preview_segment  # noqa: PLC0415 - outputs importa deste módulo
    from .service import SMALL_CROSSING_US  # noqa: PLC0415

    _require_video(timeline)
    view, segment, silent = preview_segment(timeline, block_ids, audio_mode)
    assert segment is not None
    wanted = set(segment["block_ids"])
    clips = sorted((c for c in timeline.clips if c.block_id in wanted), key=lambda c: c.timeline_start_us)
    start, end = segment["start_us"], segment["end_us"]
    last = clips[-1]
    recovery = _previous_recovery(timeline.clips, timeline.outputs, start, audio_mode)
    recovered_ids = set(recovery["speech_ids"]) if recovery else set()
    recovered = [s for s in timeline.speech_items if s.id in recovered_ids]
    audio_start = recovery["audio_start_us"] if recovery else start
    touching = [s for s in timeline.speech_items if _heard_in(s, audio_start, end, SMALL_CROSSING_US)]
    if recovery:
        pre_roll = start - audio_start
        view = view.model_copy(update={
            "duration_us": view.duration_us + pre_roll,
            "clips": [c.model_copy(update={
                "timeline_start_us": c.timeline_start_us + pre_roll,
                "timeline_end_us": c.timeline_end_us + pre_roll,
            }) for c in view.clips],
        })
    original = audio_mode == "original"
    tail = tail_silence_from_us
    if tail is not None:
        if not original:
            raise InvalidOperation(
                "O silêncio no fim do trecho é do áudio original: no modo adaptação não há original para silenciar.",
                code="tail_silence_invalid",
            )
        if not last.timeline_start_us <= tail < end:
            raise InvalidOperation(
                f"O silêncio tem de começar dentro do último bloco do trecho (bloco {last.block_position:02d}, "
                f"{_s(last.timeline_start_us)}–{_s(end)}).",
                code="tail_silence_invalid",
            )
        if cut := _cut_by(touching, tail):
            raise InvalidOperation(
                f"Silenciar a partir de {_s(tail)} cortaria a fala “{cut[0].text}” ({_s(cut[0].start_us)}–"
                f"{_s(cut[0].end_us)}) no meio: comece o silêncio no início dela.",
                code="tail_silence_invalid",
            )
    silenced = [s for s in touching if tail is not None and s.start_us >= tail]
    audible = [s for s in touching if s not in silenced]
    crossing_start = [s for s in audible if audio_start - s.start_us >= SMALL_CROSSING_US] if original else []
    crossing_end = [s for s in audible if s.end_us - end >= SMALL_CROSSING_US] if original else []
    suggested = (
        _suggest_tail(touching, [s for s in touching if s.end_us - end >= SMALL_CROSSING_US], last)
        if original
        else None
    )
    approved_ids = {s.id for s in ws.segments if s.review.state == ReviewState.APPROVED}
    approved = sum(1 for s in audible if s.id in approved_ids)

    blockers: list[str] = []
    codes: list[str] = []
    for issue in timeline.issues:
        # Mesma filtragem da prévia do trecho: sem o original (adaptação), não há dupla voz.
        if (
            issue.severity in ("conflict", "warning")
            and (issue.block_id is None or issue.block_id in wanted)
            and not (audio_mode == "adaptation" and issue.kind == "double_voice")
            and not unheard_in_mode(issue, timeline.clips, audio_mode)  # C12: fala gerada que não toca neste modo
        ):
            blockers.append(issue.message)
            codes.append(issue.kind)
    for position in silent:  # modo adaptação: o trecho sairia sem a voz deste bloco
        blockers.append(
            f"Bloco {position:02d}: sem áudio aprovado da adaptação; no modo adaptação (sem o original) o bloco "
            "sairia em silêncio. Aprove um vídeo com áudio ou use o áudio original."
        )
        codes.append("no_adaptation_audio")
    if approved < len(audible):
        blockers.append(
            f"Falas do trecho: {approved} de {len(audible)} aprovadas. Revise as do trecho na aba Transcrição do "
            "Estúdio (as de fora do trecho não contam)."
        )
        codes.append("speech_not_approved")
    for s in crossing_start:
        blockers.append(
            f"A fala “{s.text}” ({_s(s.start_us)}–{_s(s.end_us)}) começa {_s(audio_start - s.start_us)} antes do áudio: "
            "com o áudio original, sairia cortada no começo. Comece o trecho num bloco sem fala atravessando."
        )
        codes.append("speech_cut_start")
    for s in crossing_end:
        way = (
            f"silencie o original a partir de {_s(suggested)} (a marcação atual permite recuperar a fala em pré-rolo "
            "no trecho imediatamente seguinte, no modo original) ou "
            "escolha outro fim."
            if suggested is not None
            else "escolha outro fim (o começo dela não está no último bloco do trecho)."
        )
        blockers.append(
            f"A fala “{s.text}” ({_s(s.start_us)}–{_s(s.end_us)}) continua {_s(s.end_us - end)} depois do fim do "
            f"trecho: com o áudio original, sairia cortada no fim. Para não cortá-la, {way}"
        )
        codes.append("speech_cut_end")
    return SegmentPlan(
        clips=clips, view=view, start_us=start, end_us=end, audio_mode=audio_mode, tail_silence_from_us=tail,
        suggested_tail_silence_from_us=suggested, audible=audible, approved=approved, silenced=silenced,
        crossing_start=crossing_start, crossing_end=crossing_end, blockers=blockers, codes=codes,
        recovery=recovery, recovered=recovered,
    )  # fmt: skip


def plan_snapshot(conn: sqlite3.Connection, ws: Workspace, plan: SegmentPlan) -> tuple[str, dict[str, Any]]:
    from .snapshot import segment_snapshot  # noqa: PLC0415

    return segment_snapshot(
        conn, ws, clips=plan.clips, start_us=plan.start_us, end_us=plan.end_us, audio_mode=plan.audio_mode,
        tail_silence_from_us=plan.tail_silence_from_us, recovery=plan.recovery,
    )  # fmt: skip


def mark_params(manifest: dict[str, Any]) -> tuple[list[str], str, int | None]:
    segment = manifest.get("segment") or {}
    return (
        list(segment.get("block_ids") or []),
        manifest.get("audio_mode") or "original",
        segment.get("tail_silence_from_us"),
    )


def current_segment_snapshots(
    conn: sqlite3.Connection, ws: Workspace, clips: list[TimelineClip], rows: list[sqlite3.Row]
) -> dict[str, dict[str, str]]:
    """Snapshot de agora de cada saída de trecho (pelo id), no modo dela. Trecho que não existe mais (bloco unido,
    removido ou fora de ordem) não tem snapshot: a saída fica desatualizada."""
    from .service import output_view  # noqa: PLC0415
    from .snapshot import segment_snapshot  # noqa: PLC0415

    ordered = sorted(clips, key=lambda c: c.timeline_start_us)
    index = {c.block_id: n for n, c in enumerate(ordered)}
    cache: dict[tuple[Any, ...], str | None] = {}
    found: dict[str, dict[str, str]] = {}
    marks: dict[str, AssemblyOutputView] = {}
    rank = {row["id"]: n for n, row in enumerate(rows)}
    segment_rows = [row for row in rows if row["kind"] in SEGMENT_KINDS]
    # Os pais terminam antes do começo do filho: avaliar em ordem temporal evita recursão/ciclos.
    for row in sorted(segment_rows, key=lambda r: (json.loads(r["manifest_json"]).get("segment") or {}).get("start_us", 0)):
        block_ids, mode, tail = mark_params(json.loads(row["manifest_json"]))
        chosen_start = ordered[index[block_ids[0]]].timeline_start_us if block_ids and block_ids[0] in index else 0
        recovery = _previous_recovery(ordered, sorted(marks.values(), key=lambda o: rank[o.id]), chosen_start, mode)
        key = (tuple(block_ids), mode, tail, json.dumps(recovery, sort_keys=True))
        if key not in cache:
            picked = [index.get(b) for b in block_ids]
            chosen = [ordered[i] for i in picked if i is not None]
            valid = (
                bool(chosen)
                and len(chosen) == len(block_ids)
                and picked == list(range(picked[0], picked[0] + len(picked)))  # type: ignore[arg-type]
                and all(a.timeline_end_us == b.timeline_start_us for a, b in zip(chosen, chosen[1:], strict=False))
            )
            cache[key] = (
                segment_snapshot(
                    conn, ws, clips=chosen, start_us=chosen[0].timeline_start_us, end_us=chosen[-1].timeline_end_us,
                    audio_mode=mode, tail_silence_from_us=tail, recovery=recovery,
                )[0]
                if valid
                else None
            )  # fmt: skip
        found[row["id"]] = {mode: cache[key]} if cache[key] else {}
        if row["kind"] == SEGMENT_FINAL:
            marks[row["id"]] = output_view(row, "", current_snapshots=found[row["id"]])
    return found


def _speech_doc(items: list[SpeechItem]) -> list[dict[str, Any]]:
    return [{"id": s.id, "text": s.text, "start_us": s.start_us, "end_us": s.end_us} for s in items]


def segment_doc(plan: SegmentPlan, note: str | None = None) -> dict[str, Any]:
    """O trecho como fica na marcação e no MP4 (manifesto): blocos, tempos, silêncio e falas que ficam fora."""
    return {
        "block_ids": plan.block_ids,
        "block_positions": plan.block_positions,
        "start_us": plan.start_us,
        "end_us": plan.end_us,
        "audio_start_us": plan.audio_start_us,
        "pre_roll_us": plan.pre_roll_us,
        "recovery": plan.recovery,
        "recovered_speech": _speech_doc(plan.recovered),
        "tail_silence_from_us": plan.tail_silence_from_us,
        "silenced_speech": _speech_doc(plan.silenced),
        "note": note,
    }


def _same_segment(output: AssemblyOutputView, block_ids: list[str]) -> bool:
    return (output.segment or {}).get("block_ids") == block_ids


def check_segment_final(
    db: Database, store: MediaStore, project_id: str, request: SegmentFinalCheckRequest
) -> SegmentFinalCheck:
    """Confere o final de um trecho sem gravar nada."""
    from .service import build_timeline  # noqa: PLC0415

    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        plan = plan_segment(ws, timeline, request.block_ids, request.audio_mode, request.tail_silence_from_us)
        snapshot, _ = plan_snapshot(conn, ws, plan)
    marks = [o for o in timeline.outputs if o.kind == SEGMENT_FINAL and _same_segment(o, plan.block_ids)]
    final = next((o for o in marks if o.current and o.snapshot_sha256 == snapshot), marks[0] if marks else None)
    mp4 = next(
        (o for o in timeline.outputs if o.kind == SEGMENT_FINAL_MP4 and _same_segment(o, plan.block_ids)), None
    )
    return SegmentFinalCheck(
        ok=not plan.blockers, block_ids=plan.block_ids, block_positions=plan.block_positions,
        start_us=plan.start_us, end_us=plan.end_us, duration_us=plan.end_us - plan.audio_start_us,
        audio_start_us=plan.audio_start_us, pre_roll_us=plan.pre_roll_us, recovery=plan.recovery,
        recovered_speech=plan.recovered,
        audio_mode=plan.audio_mode, tail_silence_from_us=plan.tail_silence_from_us,
        suggested_tail_silence_from_us=plan.suggested_tail_silence_from_us,
        speech={"total": len(plan.audible), "approved": plan.approved}, silenced_speech=plan.silenced,
        crossing_start=plan.crossing_start, crossing_end=plan.crossing_end, blockers=plan.blockers,
        codes=plan.codes, snapshot_sha256=snapshot, timeline_sha256=timeline.timeline_sha256, final=final, mp4=mp4,
    )  # fmt: skip


def finalize_segment(
    db: Database,
    store: MediaStore,
    project_id: str,
    request: SegmentFinalizeRequest,
    actor: str,
    actor_kind: str = "human",
) -> AssemblyOutputView:
    """Marca o trecho como final: grava o snapshot do trecho, o modo de áudio e, se houver, o silêncio no fim com
    autor, motivo e as falas que ficam fora (confirmadas)."""
    from .outputs import save_output  # noqa: PLC0415
    from .service import build_timeline  # noqa: PLC0415
    from .snapshot import SNAPSHOT_VERSION, provisional_blocks  # noqa: PLC0415

    if not actor.strip():
        raise InvalidOperation("Decisões precisam identificar quem decidiu.")
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        if timeline.timeline_sha256 != request.expected_timeline_sha256:
            raise RevisionConflict(
                "A linha do tempo mudou desde que você a viu. Nada foi marcado; confira de novo.",
                current=timeline.timeline_sha256,
            )
        plan = plan_segment(ws, timeline, request.block_ids, request.audio_mode, request.tail_silence_from_us)
        if plan.blockers:
            raise InvalidOperation(
                f"Ainda não dá para marcar o trecho ({positions_label(plan.block_positions)}) como final: "
                + " ".join(plan.blockers),
                code="not_final",
                blockers=plan.blockers,
                codes=plan.codes,
            )
        silenced = sorted(s.id for s in plan.silenced)
        if sorted(request.acknowledged_silenced_speech) != silenced:
            listed = "; ".join(f"“{s.text}” ({_s(s.start_us)}–{_s(s.end_us)})" for s in plan.silenced)
            raise InvalidOperation(
                "Confirme as falas que ficam fora do trecho (silêncio no fim) antes de marcar como final: "
                + (listed or "nenhuma fala fica fora; a lista confirmada não é a atual."),
                code="silence_not_confirmed",
                speech=silenced,
            )
        note = (request.note or "").strip() or None
        if plan.tail_silence_from_us is not None and note is None:
            raise InvalidOperation(
                "Diga o motivo do silêncio no fim do trecho (fica registrado com quem marcou).", code="note_required"
            )
        snapshot, doc = plan_snapshot(conn, ws, plan)
    kind = "agent" if actor_kind == "agent" else "human"
    manifest = {
        "file_name": None,
        "clips": [
            {"block_id": c.block_id, "block_revision": c.block_revision, "result_id": c.result_id,
             "timeline_start_us": c.timeline_start_us, "timeline_end_us": c.timeline_end_us,
             "audio_policy": c.audio_policy, "fill_mode": c.fill_mode}
            for c in plan.clips
        ],
        "speech": {"total": len(plan.audible), "approved": plan.approved},
        "measured": {},
        "audio_mode": plan.audio_mode,
        "origin_kind": timeline.origin_kind,
        "actor_kind": kind,
        "snapshot_version": SNAPSHOT_VERSION,
        "snapshot": doc,
        "segment": segment_doc(plan, note),
        "provisional_blocks": provisional_blocks(doc),
    }  # fmt: skip
    return save_output(
        db, store, project_id=project_id, kind=SEGMENT_FINAL, timeline=timeline, file_path=None,
        manifest=manifest, actor=actor, complete=True, snapshot_sha256=snapshot,
    )  # fmt: skip


def segment_mark(db: Database, project_id: str, final_id: str) -> sqlite3.Row | None:
    with db.read() as conn:
        return conn.execute(
            "SELECT * FROM assembly_outputs WHERE id = ? AND project_id = ? AND kind = ?",
            (final_id, project_id, SEGMENT_FINAL),
        ).fetchone()


def current_plan(
    db: Database, store: MediaStore, project_id: str, block_ids: list[str], audio_mode: str, tail: int | None
) -> tuple[TimelineView, SegmentPlan, str, dict[str, Any]]:
    """Linha do tempo, trecho conferido e snapshot de agora (para o MP4)."""
    from .service import build_timeline  # noqa: PLC0415

    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        plan = plan_segment(ws, timeline, block_ids, audio_mode, tail)
        snapshot, doc = plan_snapshot(conn, ws, plan)
    return timeline, plan, snapshot, doc


def segment_export_eligibility(db: Database, store: MediaStore, project_id: str, final_id: str) -> Eligibility:
    """O MP4 do trecho só sai de uma marcação do trecho cujo snapshot é o de agora, sem bloqueios no trecho."""
    row = segment_mark(db, project_id, final_id)
    if row is None:
        return Eligibility(ok=False, code="not_final", message="Marque o trecho como final antes de exportar.")
    block_ids, mode, tail = mark_params(json.loads(row["manifest_json"]))
    try:
        _, plan, snapshot, _ = current_plan(db, store, project_id, block_ids, mode, tail)
    except InvalidOperation as exc:
        return Eligibility(
            ok=False, code="stale_snapshot", final_id=final_id,
            message=f"O trecho marcado não existe mais como estava: {exc.message} Marque o trecho de novo.",
        )  # fmt: skip
    if snapshot != row["snapshot_sha256"]:
        return Eligibility(
            ok=False, code="stale_snapshot", final_id=final_id,
            message="O trecho mudou depois da marcação de final (aprovação, vídeo, duração, áudio ou falas do "
            "trecho): confira e marque o trecho como final de novo.",
        )  # fmt: skip
    if plan.blockers:
        return Eligibility(
            ok=False, code="not_final", final_id=final_id, blockers=plan.blockers,
            message="Ainda há bloqueios no trecho: " + " ".join(plan.blockers),
        )  # fmt: skip
    return Eligibility(ok=True, final_id=final_id, message="Pode exportar o MP4 final do trecho.")


def start_segment_final_export(
    db: Database,
    store: MediaStore,
    project_id: str,
    actor: str,
    actor_kind: str,
    request: SegmentFinalExportRequest,
) -> PreviewStarted:
    """Põe o MP4 do trecho na fila (mesma tarefa ``render_final``). O mesmo pedido reaproveita a tarefa."""
    from ..exports.audio_cleanup import cleanup_key  # noqa: PLC0415
    from ..exports.ffmpeg import loudness_key  # noqa: PLC0415
    from ..jobs import service as jobs  # noqa: PLC0415
    from .final_export import KIND_RENDER_FINAL, PROFILE  # noqa: PLC0415

    if not actor.strip():
        raise InvalidOperation("Exportar precisa identificar quem pediu.")
    eligibility = segment_export_eligibility(db, store, project_id, request.final_id)
    if not eligibility.ok:
        raise InvalidOperation(eligibility.message, code=eligibility.code, blockers=eligibility.blockers)
    row = segment_mark(db, project_id, request.final_id)
    assert row is not None
    if row["snapshot_sha256"] != request.expected_snapshot_sha256:
        raise InvalidOperation(
            "O trecho mudou desde que você o viu: confira e marque o trecho como final de novo antes de exportar.",
            code="stale_snapshot",
        )
    mode = json.loads(row["manifest_json"]).get("audio_mode") or "original"
    snapshot = row["snapshot_sha256"]
    job, created = jobs.enqueue_job(
        db,
        kind=KIND_RENDER_FINAL,
        project_id=project_id,
        input_revision=None,
        idempotency_key=(
            f"final-trecho:{project_id}:{snapshot}:{PROFILE}:{mode}:{loudness_key(request.normalize_audio)}"
            f":{cleanup_key(request.clean_veo_audio)}"
        ),
        params={
            "project_id": project_id, "snapshot_sha256": snapshot, "audio_mode": mode, "profile": PROFILE,
            "final_id": request.final_id, "segment_final_id": request.final_id, "actor": actor,
            "actor_kind": "agent" if actor_kind == "agent" else "human", "normalize_audio": request.normalize_audio,
            "clean_veo_audio": request.clean_veo_audio,
        },
    )  # fmt: skip
    return PreviewStarted(job_id=job.id, reused=not created)
