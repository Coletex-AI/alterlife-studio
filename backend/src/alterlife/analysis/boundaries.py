"""3C — blocos editoriais candidatos, com método e evidência em cada limite.

Pistas, da mais forte para a mais fraca: mudança visual (corte ou dissolução), intervalo entre falas, pausa no
áudio. Um limite que cai **dentro** de uma fala vai para o intervalo/pausa mais perto (até ``MAX_SHIFT_US``); sem
saída, fica onde está e a fala é marcada como atravessando o limite — a fala nunca é cortada nem movida. A escolha
final maximiza as pistas usadas com blocos entre a duração mínima e a máxima (programação dinâmica); trecho longo
sem pista recebe divisão regular, dita como tal. A cobertura é sempre contínua de 0 à duração.

Corte visual e bloco narrativo não são a mesma coisa: sem análise semântica validada, os blocos são candidatos
editoriais aproximados.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .audio import Span
from .visual import VisualChange

MAX_SHIFT_US = 800_000
SPEECH_EDGE_US = 80_000
MIN_GAP_US = 300_000
MERGE_US = 300_000
GRID_US = 500_000
LENGTH_WEIGHT = 0.3
REWARD_GAP = 0.25
REWARD_LONG_GAP = 0.1
REWARD_PAUSE = 0.2
REWARD_REGULAR = -0.6
PENALTY_CROSSING = 0.25


@dataclass(frozen=True)
class Boundary:
    time_us: int
    method: str  # visual_change | speech_gap | pause | regular_split
    reward: float
    crosses_speech: bool
    evidence: tuple[dict[str, Any], ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {
            "time_us": self.time_us,
            "method": self.method,
            "reward": round(self.reward, 4),
            "crosses_speech": self.crosses_speech,
            "evidence": list(self.evidence),
        }


@dataclass
class BlockPlan:
    blocks: list[tuple[int, int]]
    boundaries: list[Boundary]
    params: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "blocks": [list(b) for b in self.blocks],
            "boundaries": [b.to_json() for b in self.boundaries],
            "params": self.params,
            "limitations": self.limitations,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> BlockPlan:
        return cls(
            blocks=[(a, b) for a, b in data["blocks"]],
            boundaries=[
                Boundary(
                    time_us=b["time_us"],
                    method=b["method"],
                    reward=b["reward"],
                    crosses_speech=b["crosses_speech"],
                    evidence=tuple(b["evidence"]),
                )
                for b in data["boundaries"]
            ],
            params=data.get("params", {}),
            limitations=list(data.get("limitations", [])),
        )


def _inside_speech(t: int, speech: list[tuple[int, int]]) -> int | None:
    for index, (start, end) in enumerate(speech):
        if start + SPEECH_EDGE_US < t < end - SPEECH_EDGE_US:
            return index
    return None


def _free_points(
    speech: list[tuple[int, int]], pauses: list[Span], duration_us: int
) -> list[tuple[int, str]]:
    """Instantes fora de qualquer fala: meio dos intervalos entre falas e das pausas fora de fala."""
    found: list[tuple[int, str]] = []
    ordered = sorted(speech)
    for (_, end), (start, _) in zip(ordered, ordered[1:], strict=False):
        if start > end:
            found.append(((end + start) // 2, "intervalo entre falas"))
        elif start == end:
            found.append((end, "encontro de duas falas"))  # falas encostadas: o limite não corta nenhuma
    if ordered:
        found.append((ordered[0][0], "antes da primeira fala"))
        found.append((ordered[-1][1], "depois da última fala"))
    for pause in pauses:
        middle = (pause.start_us + pause.end_us) // 2
        if 0 < middle < duration_us and _inside_speech(middle, speech) is None:
            found.append((middle, "pausa no áudio"))
    return sorted(found)


def _candidate(
    t: int,
    method: str,
    reward: float,
    evidence: dict[str, Any],
    speech: list[tuple[int, int]],
    free: list[tuple[int, str]],
) -> Boundary:
    inside = _inside_speech(t, speech)
    if inside is None:
        return Boundary(t, method, reward, False, (evidence,))
    nearby = [(abs(p - t), p, why) for p, why in free if abs(p - t) <= MAX_SHIFT_US]
    if nearby:
        _, point, why = min(nearby)
        moved = {"kind": "moved_out_of_speech", "from_us": t, "shift_us": point - t, "to": why}
        return Boundary(point, method, reward * 0.9, False, (evidence, moved))
    start, end = speech[inside]
    crossing = {"kind": "crosses_speech", "speech_index": inside, "speech_us": [start, end]}
    return Boundary(t, method, reward - PENALTY_CROSSING, True, (evidence, crossing))


def suggest_blocks(
    duration_us: int,
    changes: list[VisualChange],
    speech: list[tuple[int, int]],
    pauses: list[Span],
    *,
    min_us: int,
    target_us: int,
    max_us: int,
) -> BlockPlan:
    params = {
        "min_block_us": min_us,
        "target_block_us": target_us,
        "max_block_us": max_us,
        "max_shift_us": MAX_SHIFT_US,
        "rewards": {
            "visual_change": "0,5 + 0,5·min(1, força/12)",
            "speech_gap": REWARD_GAP,
            "long_speech_gap_bonus": REWARD_LONG_GAP,
            "pause": REWARD_PAUSE,
            "regular_split": REWARD_REGULAR,
            "crossing_penalty": PENALTY_CROSSING,
        },
        "length_cost": f"{LENGTH_WEIGHT}·((duração − alvo)/alvo)²",
    }
    if duration_us < 2 * min_us:
        return BlockPlan(blocks=[(0, duration_us)], boundaries=[], params=params)
    speech = sorted((a, b) for a, b in speech if b > a)
    free = _free_points(speech, pauses, duration_us)

    candidates: list[Boundary] = []
    for c in changes:
        reward = 0.5 + 0.5 * min(1.0, max(0.0, c.strength) / 12)
        evidence = {
            "kind": "visual_change",
            "time_us": c.time_us,
            "transition": c.kind,
            "window_us": [c.window_start_us, c.window_end_us],
            "strength": c.strength,
            "score": c.score,
        }
        candidates.append(_candidate(c.time_us, "visual_change", reward, evidence, speech, free))
    for (_, end), (start, _) in zip(speech, speech[1:], strict=False):
        gap = start - end
        if gap >= MIN_GAP_US:
            reward = REWARD_GAP + (REWARD_LONG_GAP if gap >= 1_000_000 else 0)
            candidates.append(
                Boundary(
                    (end + start) // 2,
                    "speech_gap",
                    reward,
                    False,
                    ({"kind": "speech_gap", "gap_us": [end, start]},),
                )
            )
    for pause in pauses:
        middle = (pause.start_us + pause.end_us) // 2
        if pause.end_us - pause.start_us >= 400_000 and _inside_speech(middle, speech) is None:
            candidates.append(
                Boundary(
                    middle,
                    "pause",
                    REWARD_PAUSE,
                    False,
                    (
                        {
                            "kind": "pause",
                            "pause_us": [pause.start_us, pause.end_us],
                            "mean_db": pause.mean_db,
                        },
                    ),
                )
            )

    # Junta candidatos colados (fica o de maior recompensa, com as evidências de todos).
    merged: list[Boundary] = []
    for cand in sorted(candidates, key=lambda b: (-b.reward, b.time_us, b.method)):
        if not 0 < cand.time_us < duration_us:
            continue
        close = next(
            (i for i, kept in enumerate(merged) if abs(kept.time_us - cand.time_us) <= MERGE_US), None
        )
        if close is None:
            merged.append(cand)
        else:
            kept = merged[close]
            extra = tuple(e for e in cand.evidence if e not in kept.evidence)
            merged[close] = Boundary(
                kept.time_us, kept.method, kept.reward, kept.crosses_speech, kept.evidence + extra
            )
    grid = []
    for t in range(GRID_US, duration_us, GRID_US):
        if all(abs(t - m.time_us) > MERGE_US for m in merged):
            grid.append(
                _candidate(t, "regular_split", REWARD_REGULAR, {"kind": "regular_split"}, speech, free)
            )
    pool: dict[int, Boundary] = {}
    for b in sorted([*merged, *grid], key=lambda b: (b.reward, b.method)):
        pool[b.time_us] = b  # no mesmo instante, fica o de maior recompensa
    nodes = sorted(pool.values(), key=lambda b: b.time_us)

    times = [0, *(b.time_us for b in nodes), duration_us]
    rewards = [0.0, *(b.reward for b in nodes), 0.0]
    best: list[float | None] = [None] * len(times)
    back = [-1] * len(times)
    best[0] = 0.0
    for j in range(1, len(times)):
        for i in range(j - 1, -1, -1):
            length = times[j] - times[i]
            if length > max_us:
                break
            if length < min_us or best[i] is None:
                continue
            cost = LENGTH_WEIGHT * ((length - target_us) / target_us) ** 2
            score = best[i] + rewards[j] - cost  # type: ignore[operator]
            if best[j] is None or score > best[j] + 1e-12:  # type: ignore[operator]
                best[j], back[j] = score, i
    if best[-1] is None:
        # Restrições impossíveis (ex.: máximo menor que dois mínimos): um bloco só, dito como limitação.
        return BlockPlan(
            blocks=[(0, duration_us)],
            boundaries=[],
            params=params,
            limitations=[
                "Não foi possível dividir respeitando as durações mínima e máxima; ficou um bloco só."
            ],
        )
    path = []
    j = len(times) - 1
    while j > 0:
        path.append(j)
        j = back[j]
    path.reverse()
    chosen = [nodes[j - 1] for j in path[:-1]]
    cuts = [0, *(b.time_us for b in chosen), duration_us]
    limitations = []
    regular = [b for b in chosen if b.method == "regular_split"]
    if regular:
        limitations.append(
            f"{len(regular)} limite(s) sem pista visual nem pausa (divisão regular para nenhum bloco passar de "
            f"{max_us / 1_000_000:g} s). Ajuste assistindo."
        )
    if any(b.crosses_speech for b in chosen):
        limitations.append(
            "Algumas falas atravessam limites (continuam uma fala só; o limite pode ser ajustado)."
        )
    return BlockPlan(
        blocks=list(zip(cuts, cuts[1:], strict=False)),
        boundaries=chosen,
        params=params,
        limitations=limitations,
    )
