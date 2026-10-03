"""A cena cabe na duração de um clipe do modelo escolhido? Se não, opções explícitas — dividir em cortes nas pausas
entre falas ou adaptar o ritmo — sem truncar nem acelerar nada.

Duas durações diferentes, sem limite universal:
- CONFIRMADA: a que já funcionou numa geração real (ex.: 8 s no Omni). Não prova que seja o máximo.
- MÁXIMA: o limite do modelo, quando conhecido. Sem ele, cena acima do confirmado fica "não confirmada", não
  "não cabe".
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from ..domain.flow_capabilities import FlowCapability
from ..domain.timecode import format_seconds_ptbr

FitStatus = Literal["cabe", "acima_do_confirmado", "nao_cabe", "nao_confirmada"]


class DurationFit(BaseModel):
    model_label: str
    confirmed_clip_us: int | None = Field(description="Duração que já funcionou numa geração real.")
    max_clip_us: int | None = Field(
        default=None, description="Máximo conhecido do modelo; None = não conhecido."
    )
    planned_us: int
    status: FitStatus
    fits: bool | None = Field(
        description="True cabe no confirmado (ou no máximo conhecido); False passa do máximo conhecido; "
        "None = não confirmado (acima do testado com máximo desconhecido, ou nada testado)."
    )
    message: str
    options: list[str] = Field(default_factory=list)


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def planned_vs_scene(planned_us: int, scene_us: int) -> str | None:
    """A duração do prompt é de direção e não muda sozinha quando o limite da cena muda: diz quando divergem."""
    if planned_us == scene_us:
        return None
    return (
        f"Atenção: {_s(planned_us)} é a duração planejada neste prompt; a cena no Estúdio tem agora {_s(scene_us)} "
        "(o limite mudou depois). Ajuste a duração do prompt se a cena nova for a certa."
    )


def duration_fit(
    cap: FlowCapability, planned_us: int, block_start_us: int, lines: list[tuple[int, int, str]]
) -> DurationFit:
    """``lines``: falas (início, fim, texto) em µs absolutos do vídeo; só as que estão no bloco contam."""
    base = {"model_label": cap.label, "confirmed_clip_us": cap.confirmed_clip_us, "max_clip_us": cap.max_clip_us,
            "planned_us": planned_us}  # fmt: skip
    confirmed = cap.confirmed_clip_us
    if confirmed is None:
        return DurationFit(**base, status="nao_confirmada", fits=None,
                           message=f"{cap.label}: nenhuma duração de clipe confirmada; a cena tem {_s(planned_us)}.")  # fmt: skip
    if planned_us <= confirmed:
        return DurationFit(**base, status="cabe", fits=True,
                           message=f"Cabe nos {_s(confirmed)} já confirmados ({cap.label}).")  # fmt: skip
    if cap.max_clip_us is not None and planned_us <= cap.max_clip_us:
        return DurationFit(**base, status="cabe", fits=True,
                           message=f"Cabe no máximo conhecido de {_s(cap.max_clip_us)} ({cap.label}), acima dos {_s(confirmed)} já testados.")  # fmt: skip
    over_max = cap.max_clip_us is not None
    limit = cap.max_clip_us if over_max else confirmed
    rel = sorted((max(0, a - block_start_us), max(0, b - block_start_us), t) for a, b, t in lines)
    rel = [(a, min(b, planned_us), t) for a, b, t in rel if a < planned_us]
    options: list[str] = []
    # Dividir: cortes nas pausas entre falas, cada um cabendo num clipe, sem partir nenhuma fala.
    cuts: list[tuple[int, int]] = []
    start = 0
    ok = True
    while planned_us - start > limit:
        reach = start + limit
        candidates = [b for (_a, b, _t) in rel if start < b <= reach]
        boundaries = [b for b in candidates if not any(a < b < e for a, e, _t in rel)]
        if not boundaries:
            ok = False
            break
        cut = max(boundaries)
        cuts.append((start, cut))
        start = cut
    cuts.append((start, planned_us))
    if ok and all(e - s <= limit for s, e in cuts):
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
            f"Dividir em pelo menos {math.ceil(planned_us / limit)} cortes no Estúdio: não há pausa entre falas que "
            "permita cortes automáticos sem partir uma fala; escolha os pontos à mão."
        )
    spoken = sum(b - a for a, b, _t in rel)
    if spoken <= limit:
        options.append(
            f"Adaptar o ritmo para caber em {_s(limit)}: as falas somam {_s(spoken)}; encurtar pausas e ações na "
            "revisão do prompt (duração planejada e Ação), sem cortar falas."
        )
    else:
        options.append(
            f"Adaptar o ritmo NÃO preserva as falas: elas somam {_s(spoken)}, mais que {_s(limit)}. Prefira dividir."
        )
    if over_max:
        status: FitStatus = "nao_cabe"
        message = (f"A cena tem {_s(planned_us)} e o máximo conhecido ({cap.label}) é {_s(limit)}: não cabe num clipe. "
                   "Nada é cortado nem acelerado sozinho.")  # fmt: skip
    else:
        status = "acima_do_confirmado"
        message = (
            f"A cena tem {_s(planned_us)}. {cap.label}: {_s(confirmed)} confirmados em gerações reais; o máximo não é "
            "conhecido, então não está confirmado que a cena caiba num clipe. Nada é cortado nem acelerado sozinho."
        )
        options.append(
            f"Manter a cena inteira e conferir no Flow se o modelo gera {_s(planned_us)} (não testado; gerar gasta créditos "
            "— decisão sua)."
        )
    return DurationFit(
        **base, status=status, fits=False if over_max else None, message=message, options=options
    )
