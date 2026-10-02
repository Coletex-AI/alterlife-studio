"""A cena cabe na duração de um clipe do modelo escolhido? Se não, opções explícitas — dividir em cortes nas pausas
entre falas ou adaptar o ritmo — sem truncar nem acelerar nada. A duração vem do perfil do modelo (confirmada ou não);
não existe um limite universal.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, Field

from ..domain.flow_capabilities import FlowCapability
from ..domain.timecode import format_seconds_ptbr


class DurationFit(BaseModel):
    model_label: str
    clip_us: int | None
    planned_us: int
    fits: bool | None = Field(description="None = duração do clipe não confirmada para este modelo.")
    message: str
    options: list[str] = Field(default_factory=list)


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def duration_fit(
    cap: FlowCapability, planned_us: int, block_start_us: int, lines: list[tuple[int, int, str]]
) -> DurationFit:
    """``lines``: falas (início, fim, texto) em µs absolutos do vídeo; só as que estão no bloco contam."""
    if cap.clip_us is None:
        return DurationFit(model_label=cap.label, clip_us=None, planned_us=planned_us, fits=None,
                           message=f"{cap.label}: duração do clipe não confirmada; a cena tem {_s(planned_us)}.")  # fmt: skip
    if planned_us <= cap.clip_us:
        return DurationFit(model_label=cap.label, clip_us=cap.clip_us, planned_us=planned_us, fits=True,
                           message=f"Cabe num clipe de {_s(cap.clip_us)} do {cap.label}.")  # fmt: skip
    rel = sorted((max(0, a - block_start_us), max(0, b - block_start_us), t) for a, b, t in lines)
    rel = [(a, min(b, planned_us), t) for a, b, t in rel if a < planned_us]
    options: list[str] = []
    # Dividir: cortes nas pausas entre falas, cada um cabendo num clipe, sem partir nenhuma fala.
    cuts: list[tuple[int, int]] = []
    start = 0
    ok = True
    while planned_us - start > cap.clip_us:
        limit = start + cap.clip_us
        candidates = [b for (_a, b, _t) in rel if start < b <= limit]
        boundaries = [b for b in candidates if not any(a < b < e for a, e, _t in rel)]
        if not boundaries:
            ok = False
            break
        cut = max(boundaries)
        cuts.append((start, cut))
        start = cut
    cuts.append((start, planned_us))
    if ok and all(e - s <= cap.clip_us for s, e in cuts):
        parts = []
        for n, (s, e) in enumerate(cuts, 1):
            said = [t for a, _b, t in rel if s <= a < e]
            parts.append(
                f"corte {n}: {_s(s)}–{_s(e)}"
                + (f" ({len(said)} fala(s), de “{said[0][:40]}”)" if said else "")
            )
        options.append(
            f"Dividir em {len(cuts)} cortes nas pausas entre falas (no Estúdio, “Dividir bloco”): "
            + "; ".join(parts)
            + "."
        )
    else:
        options.append(
            f"Dividir em pelo menos {math.ceil(planned_us / cap.clip_us)} cortes no Estúdio: não há pausa entre falas que "
            "permita cortes automáticos sem partir uma fala; escolha os pontos à mão."
        )
    spoken = sum(b - a for a, b, _t in rel)
    if spoken <= cap.clip_us:
        options.append(
            f"Adaptar o ritmo para caber em {_s(cap.clip_us)}: as falas somam {_s(spoken)}; encurtar pausas e ações na "
            "revisão do prompt (duração planejada e Ação), sem cortar falas."
        )
    else:
        options.append(
            f"Adaptar o ritmo NÃO preserva as falas: elas somam {_s(spoken)}, mais que {_s(cap.clip_us)}. Prefira dividir."
        )
    return DurationFit(
        model_label=cap.label, clip_us=cap.clip_us, planned_us=planned_us, fits=False,
        message=f"A cena tem {_s(planned_us)} e o clipe do {cap.label} tem {_s(cap.clip_us)}: não cabe. Nada é cortado nem acelerado sozinho.",
        options=options,
    )  # fmt: skip
