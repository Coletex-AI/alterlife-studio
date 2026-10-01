"""3B — escolha dos frames de referência: observações do vídeo, não imagens-âncora.

- **Amostragem regular sempre** (a cada 2 s em vídeos curtos; no máximo ``MAX_REGULAR`` amostras).
- **Antes e depois de cada mudança** visual, fora da janela de transição (evita frame de mistura).
- **Um representativo por bloco**: o mais nítido e bem exposto, fora de transição, com leve preferência pelo
  meio do bloco. Sem nenhum bom, fica o menos ruim e o bloco é avisado como "pouco representativo".
- Frames parecidos (assinatura 8×8 próxima, sem mudança entre eles) ficam no mesmo grupo: nada é descartado.

Escolher o frame nunca move o limite do bloco.
"""

from __future__ import annotations

import bisect
from dataclasses import asdict, dataclass, field
from typing import Any

from .boundaries import BlockPlan
from .visual import FrameMetrics, VisualScan

MAX_REGULAR = 60
MIN_INTERVAL_US = 2_000_000
EDGE_US = 250_000
AROUND_CHANGE_US = 250_000
MERGE_US = 100_000
GROUP_DIFF = 0.04


@dataclass
class FrameCandidate:
    time_us: int
    reasons: list[str]
    measures: dict[str, Any]
    group: int = 0
    block_position: int | None = None  # 1 = primeiro bloco; só no representativo

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FrameSelection:
    candidates: list[FrameCandidate]
    weak_blocks: list[int] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {
            "candidates": [c.to_json() for c in self.candidates],
            "weak_blocks": self.weak_blocks,
            "params": self.params,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> FrameSelection:
        return cls(
            candidates=[FrameCandidate(**c) for c in data["candidates"]],
            weak_blocks=list(data.get("weak_blocks", [])),
            params=dict(data.get("params", {})),
        )


LAST_FRAME_REASON = "último quadro do vídeo"


def auto_interval_us(duration_us: int) -> int:
    return max(MIN_INTERVAL_US, -(-duration_us // MAX_REGULAR))


def _seconds(us: int) -> str:
    return f"{us / 1_000_000:.2f}".replace(".", ",")


def _nearest(scan: VisualScan, t: int) -> int:
    i = bisect.bisect_left(scan.times_us, t)
    if i == 0:
        return 0
    if i >= len(scan.times_us):
        return len(scan.times_us) - 1
    return i if scan.times_us[i] - t < t - scan.times_us[i - 1] else i - 1


def _measures(scan: VisualScan, index: int, sharp_median: float) -> dict[str, Any]:
    m: FrameMetrics = scan.metrics[index]
    return {
        "exposure": m.exposure,
        "contrast": m.contrast,
        "sharpness": m.sharpness,
        "sharpness_relative": round(m.sharpness / sharp_median, 3) if sharp_median else None,
        "dark": m.dark,
        "blurry": m.blurry,
        "in_transition": m.in_transition,
        "scan_time_us": scan.times_us[index],
    }


def _quality(m: FrameMetrics, sharp_median: float) -> float:
    relative = min(1.5, m.sharpness / sharp_median) if sharp_median else 0.5
    penalty = (1.0 if m.dark else 0) + (1.0 if m.in_transition else 0) + (0.6 if m.blurry else 0)
    return relative - penalty


def _signature_diff(a: str, b: str) -> float:
    if not a or not b or len(a) != len(b):
        return 1.0
    x, y = bytes.fromhex(a), bytes.fromhex(b)
    return sum(abs(p - q) for p, q in zip(x, y, strict=True)) / (len(x) * 255)


def select_frames(
    scan: VisualScan,
    plan: BlockPlan,
    duration_us: int,
    *,
    interval_us: int | None = None,
    last_frame_us: int | None = None,
) -> FrameSelection:
    """``last_frame_us``: início do último quadro decodificável. Nenhum candidato passa dele (a duração é um fim
    exclusivo e pode incluir áudio depois da imagem). Sem ele, o limite é ``duration_us - 1``."""
    interval = interval_us or auto_interval_us(duration_us)
    limit = min(duration_us - 1, last_frame_us) if last_frame_us is not None else duration_us - 1
    sharp_values = sorted(m.sharpness for m in scan.metrics if not m.dark)
    sharp_median = sharp_values[len(sharp_values) // 2] if sharp_values else 0.0
    found: dict[int, FrameCandidate] = {}

    def add(t: int, reason: str, block: int | None = None) -> None:
        # Pedido depois do último quadro (ex.: logo após uma mudança no fim): vai para o último quadro, e isso é dito.
        reasons = [reason, LAST_FRAME_REASON] if t > limit else [reason]
        t = max(0, min(limit, t))
        close = next((k for k in found if abs(k - t) <= MERGE_US), None)
        if close is not None:
            item = found[close]
            item.reasons += [r for r in reasons if r not in item.reasons]
            if block is not None:
                item.block_position = block
            return
        found[t] = FrameCandidate(time_us=t, reasons=reasons, measures=_measures(scan, _nearest(scan, t), sharp_median),
                                  block_position=block)  # fmt: skip

    for count, t in enumerate(range(0, duration_us, interval)):
        if count >= MAX_REGULAR:
            break
        add(t, "amostra regular")
    for change in scan.changes:
        when = _seconds(change.time_us)
        add(change.window_start_us - AROUND_CHANGE_US, f"antes da mudança em {when} s")
        add(change.window_end_us + AROUND_CHANGE_US, f"depois da mudança em {when} s")

    weak: list[int] = []
    for position, (start, end) in enumerate(plan.blocks, start=1):
        inner = [
            i
            for i, t in enumerate(scan.times_us)
            if start + EDGE_US <= t <= end - EDGE_US or (end - start <= 2 * EDGE_US and start <= t < end)
        ]
        if not inner:
            inner = [_nearest(scan, (start + end) // 2)]
        middle = (start + end) / 2
        half = max(1.0, (end - start) / 2)

        def score(i: int, middle: float = middle, half: float = half) -> tuple[float, int]:
            centrality = 1 - min(1.0, abs(scan.times_us[i] - middle) / half)
            return (_quality(scan.metrics[i], sharp_median) + 0.3 * centrality, -i)

        best = max(inner, key=score)
        metric = scan.metrics[best]
        if metric.dark or metric.in_transition or metric.blurry:
            weak.append(position)
        add(scan.times_us[best], f"representativo do bloco {position:02d}", block=position)

    ordered = sorted(found.values(), key=lambda c: c.time_us)
    change_times = [c.time_us for c in scan.changes]
    group = 0
    previous_sig = None
    previous_t = None
    for item in ordered:
        sig = scan.metrics[_nearest(scan, item.time_us)].signature
        crossed = previous_t is not None and any(previous_t < t <= item.time_us for t in change_times)
        if previous_sig is None or crossed or _signature_diff(sig, previous_sig) > GROUP_DIFF:
            group += 1
        item.group = group
        previous_sig, previous_t = sig, item.time_us
    return FrameSelection(
        candidates=ordered,
        weak_blocks=weak,
        params={
            "interval_us": interval,
            "max_regular": MAX_REGULAR,
            "around_change_us": AROUND_CHANGE_US,
            "last_frame_us": limit,
            "group_signature_diff": GROUP_DIFF,
            "representative_rule": "nitidez relativa − (escuro 1 + transição 1 + pouco nítido 0,6) + 0,3·centralidade",
        },
    )
