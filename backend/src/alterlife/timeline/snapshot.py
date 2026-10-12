"""Snapshot de validade da montagem (Fase 2, Contrato 3): o documento canônico de tudo o que faz uma saída ser a
atual — ordem e duração dos blocos, entrada e saída, preenchimento, política de áudio e decisões vigentes; por
resultado, revisão, hash, status, decisão e revisão audiovisual; as falas e a decisão de aprovação de cada uma; o modo
de áudio; na obra autoral, a revisão do roteiro e as emendas novas.

Uma saída com ``snapshot_sha256`` só é atual se o snapshot de agora (no mesmo modo de áudio) for igual. As saídas
anteriores à 0034 (e as prévias e pacotes novos dos projetos com vídeo) seguem a regra antiga (D-F2-4).
``snapshot_version`` sobe quando um campo novo entra; snapshot de outra versão nunca é atual.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from ..domain.assembly import TimelineClip
from ..domain.models import Workspace

SNAPSHOT_VERSION = 1


def _result_rows(conn: sqlite3.Connection, ids: list[str]) -> dict[str, sqlite3.Row]:
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"SELECT id, revision, sha256, status, decided_at, decided_by, review_json, receipt_json FROM generation_results "  # noqa: S608
        f"WHERE id IN ({marks})",
        ids,
    ).fetchall()
    return {r["id"]: r for r in rows}


def _review_mode(row: sqlite3.Row | None) -> str | None:
    if row is None or not row["review_json"]:
        return None
    try:
        return json.loads(row["review_json"]).get("mode")
    except (TypeError, ValueError):
        return None


def assembly_snapshot(
    conn: sqlite3.Connection,
    ws: Workspace,
    *,
    clips: list[TimelineClip],
    duration_us: int,
    origin_kind: str,
    script_revision: int | None,
    junction_keys: list[str],
    audio_mode: str,
) -> tuple[str, dict[str, Any]]:
    ordered = sorted(clips, key=lambda c: c.block_position)
    results = _result_rows(conn, sorted({c.result_id for c in ordered if c.result_id}))
    doc: dict[str, Any] = {
        "snapshot_version": SNAPSHOT_VERSION,
        "origin_kind": origin_kind,
        "audio_mode": audio_mode,
        "duration_us": duration_us,
        "script_revision": script_revision,
        "junctions": sorted(junction_keys),
        "blocks": [],
        "speech": [],
    }
    for c in ordered:
        row = results.get(c.result_id or "")
        block = {
            "block_id": c.block_id, "position": c.block_position, "block_revision": c.block_revision,
            "start_us": c.timeline_start_us, "end_us": c.timeline_end_us, "status": c.status,
            "media_kind": c.media_kind, "source_out_us": c.source_out_us, "fill_us": c.fill_us,
            "fill_mode": c.fill_mode, "trimmed_us": c.trimmed_us, "audio_policy": c.audio_policy,
            "generated_audio": c.has_generated_audio, "sound_status": c.sound_status, "sound_end_us": c.sound_end_us,
            "decisions": sorted(d.id for d in c.decisions if d.valid),
            "result": None if row is None else {
                "id": row["id"], "revision": row["revision"], "sha256": row["sha256"], "status": row["status"],
                "decided_at": row["decided_at"], "decided_by": row["decided_by"], "review_mode": _review_mode(row),
            },
        }  # fmt: skip
        if row is not None and row["receipt_json"]:
            receipt = json.loads(row["receipt_json"])
            block["audio_cleanup_source"] = {
                "model": receipt.get("model"), "audio_origin": receipt.get("audio_origin")
            }
        if (
            c.edit is not None
        ):  # montagem fina (R-MF-6): só quando há ajuste aplicado; sem ajuste, o documento de antes
            block["edit"] = {
                "id": c.edit.id, "in_us": c.edit.source_in_us, "out_us": c.edit.source_out_us,
                "gain_tenths_db": round((c.edit.gain_db or 0) * 10), "gain_applied": c.gain_applied,
                "acknowledged_risks": sorted(c.edit.acknowledged_risks),
            }  # fmt: skip
            if c.edit.audio_shift_us:
                block["edit"]["audio_shift_us"] = c.edit.audio_shift_us
        if c.continues_from is not None:  # F2-34: só com continuação; sem ela, o documento de antes
            block["continues_from"] = {
                "id": c.continues_from.continuation_id, "from_block_id": c.continues_from.from_block_id,
                "mode": c.continues_from.mode, "frames": c.continues_from.frames, "exact": c.continues_from.exact,
            }  # fmt: skip
        doc["blocks"].append(block)
    for s in sorted(ws.segments, key=lambda s: (s.start_us, s.end_us, s.id)):
        decision = s.review.last_decision
        doc["speech"].append({
            "id": s.id, "revision": s.revision, "start_us": s.start_us, "end_us": s.end_us,
            "text_sha256": hashlib.sha256(s.text.encode("utf-8")).hexdigest(),
            "state": s.review.state.value if hasattr(s.review.state, "value") else str(s.review.state),
            "decision_id": decision.id if decision is not None else None,
        })  # fmt: skip
    return digest(doc), doc


def digest(doc: dict[str, Any]) -> str:
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def provisional_blocks(doc: dict[str, Any]) -> list[int]:
    """D-F2-3: blocos cujo resultado está em uso provisório (revisão audiovisual não concluída)."""
    return [
        b["position"]
        for b in doc.get("blocks", [])
        if (b.get("result") or {}).get("review_mode") == "provisorio"
    ]


def snapshot_of(
    conn: sqlite3.Connection, ws: Workspace, timeline, audio_mode: str
) -> tuple[str, dict[str, Any]]:
    """Snapshot de uma ``TimelineView`` pronta (mesmo cálculo da construção da linha do tempo)."""
    return assembly_snapshot(
        conn, ws, clips=timeline.clips, duration_us=timeline.duration_us, origin_kind=timeline.origin_kind,
        script_revision=timeline.script_revision, junction_keys=[j.key for j in timeline.new_junctions],
        audio_mode=audio_mode,
    )  # fmt: skip


def segment_snapshot(
    conn: sqlite3.Connection,
    ws: Workspace,
    *,
    clips: list[TimelineClip],
    start_us: int,
    end_us: int,
    audio_mode: str,
    tail_silence_from_us: int | None,
    recovery: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Snapshot do trecho: blocos no tempo original, falas ouvidas (incluindo o pré-rolo), limites e silêncio.
    A recuperação referencia a marcação anterior atual; sua perda desatualiza o filho. Sem pré-rolo, mantém o
    documento anterior. Mudanças fora do trecho e da autorização anterior não o desatualizam."""
    audio_start = recovery["audio_start_us"] if recovery else start_us
    _, doc = assembly_snapshot(
        conn, ws, clips=clips, duration_us=end_us - audio_start, origin_kind="video", script_revision=None,
        junction_keys=[], audio_mode=audio_mode,
    )  # fmt: skip
    doc["speech"] = [s for s in doc["speech"] if s["start_us"] < end_us and s["end_us"] > audio_start]
    doc["segment"] = {
        "block_ids": [c.block_id for c in sorted(clips, key=lambda c: c.timeline_start_us)],
        "start_us": start_us,
        "end_us": end_us,
        "tail_silence_from_us": tail_silence_from_us,
    }
    if recovery:
        doc["segment"]["recovery"] = recovery
        doc["segment"]["pre_roll_visual"] = "first_frame"
    return digest(doc), doc
