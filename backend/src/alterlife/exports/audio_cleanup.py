"""P30: limpeza local apenas nos intervalos de fala de resultados VEO identificados pelo recibo.

Não inferir modelo pelo nome do arquivo ou pelo modelo sugerido no pacote. Tempos são os do roteiro,
relativos à montagem; não são reconhecimento de voz nem separação de fontes do áudio nativo.
"""
from __future__ import annotations

import re
import sqlite3

from ..domain.assembly import USABLE_STATUSES, TimelineView
from ..production.returns import load_receipt

CLEANUP_FILTER = "highpass=f=80,afftdn=nr=10:nf=-40:gs=5"


def cleanup_key(enabled: bool) -> str:
    return "veo-falas-v1" if enabled else "veo-sem-limpeza-v1"


def speech_cleanup_plan(
    conn: sqlite3.Connection, timeline: TimelineView, audio_mode: str, *, speech_offset_us: int = 0
) -> dict[str, list[list[int]]]:
    """Intervalos em µs relativos ao trecho USADO do clipe, antes do atraso na montagem."""
    plan: dict[str, list[list[int]]] = {}
    for clip in timeline.clips:
        wanted = audio_mode != "original" or clip.audio_policy in ("generated", "preserve")
        if not wanted or not clip.has_generated_audio or clip.status not in USABLE_STATUSES or not clip.result_id:
            continue
        row = conn.execute("SELECT receipt_json FROM generation_results WHERE id = ?", (clip.result_id,)).fetchone()
        receipt = load_receipt(row["receipt_json"]) if row else None
        if receipt is None or not re.search(r"\bveo(?:\b|\d|_)", receipt.model or "", re.IGNORECASE):
            continue
        if receipt.audio_origin != "modelo":
            continue
        used = clip.source_out_us - clip.source_in_us
        spans: list[list[int]] = []
        for speech in sorted(timeline.speech_items, key=lambda s: s.start_us):
            start = max(0, speech.start_us - speech_offset_us - clip.timeline_start_us)
            end = min(used, speech.end_us - speech_offset_us - clip.timeline_start_us)
            if start >= end:
                continue
            if spans and start <= spans[-1][1]:
                spans[-1][1] = max(end, spans[-1][1])
            else:
                spans.append([start, end])
        if spans:
            plan[clip.result_id] = spans
    return plan


def speech_cleanup_graph(label: str, spans: list[list[int]], duration_us: int, prefix: str) -> tuple[list[str], str]:
    """Recorta fala × resto e concatena: o resto não atravessa filtros com estado/buffer (afftdn)."""
    pieces: list[tuple[int, int, bool]] = []
    cursor = 0
    for start, end in spans:
        if start > cursor:
            pieces.append((cursor, start, False))
        pieces.append((start, end, True))
        cursor = end
    if cursor < duration_us:
        pieces.append((cursor, duration_us, False))
    inputs = [f"[{prefix}i{n}]" for n in range(len(pieces))]
    outputs = [f"[{prefix}o{n}]" for n in range(len(pieces))]
    chains = [f"{label}asplit={len(pieces)}{''.join(inputs)}"]
    for n, (start, end, speech) in enumerate(pieces):
        cleanup = f",{CLEANUP_FILTER}" if speech else ""
        chains.append(
            f"{inputs[n]}atrim=start={start / 1e6:.6f}:end={end / 1e6:.6f},"
            f"asetpts=PTS-STARTPTS{cleanup}{outputs[n]}"
        )
    result = f"[{prefix}out]"
    chains.append(f"{''.join(outputs)}concat=n={len(pieces)}:v=0:a=1{result}")
    return chains, result
