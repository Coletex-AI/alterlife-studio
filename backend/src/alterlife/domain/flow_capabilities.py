"""Quantas imagens de referência cada operação/modelo do Flow aceita — o CONFIRMADO e o que ainda não se sabe.

Fonte: os testes reais de Coletex (02/10/2026) e o menu de vídeo do Flow informado por ele (03/10/2026: 720p sempre;
Omni 1.1 Flash 4/6/8/10 s = 7/10/12/15 créditos; Veo 3.1 só 8 s: Lite 10, Fast 20, Quality 100). Imagem: funcionou
com 6 referências (03/10/2026; o “3 no máximo” de 02/10 não se confirmou), máximo não conhecido. Vídeo: Omni
funcionou com 4 (“omni com 4 referencias.mp4”); Veo Fast e Veo Lite foram usados com 3. O máximo do vídeo não é
conhecido: o estúdio não corta a seleção em silêncio; avisa quando passa do confirmado. Atualize esta tabela quando
um novo teste real confirmar outro número — não troque um número global.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Operation = Literal["image", "video"]

# Teto da seleção guardada no prompt (só para não aceitar listas absurdas; não é limite do Flow).
SELECTION_CEILING = 8


@dataclass(frozen=True)
class FlowCapability:
    key: str
    operation: Operation
    label: str
    max_references: int | None  # limite conhecido; None = máximo ainda não conhecido
    confirmed_references: int  # quantas já funcionaram num teste real
    note: str
    # Duração de clipe que já funcionou num teste real (None = nenhuma confirmada). NÃO é o máximo do modelo.
    confirmed_clip_us: int | None = None
    max_clip_us: int | None = None  # máximo conhecido do modelo; None = não conhecido
    clip_note: str = ""
    # Vídeo pela fila do Flow (modo direto, 720p, x1): o nome do modelo no menu do Flow, as durações oferecidas e o
    # custo em créditos de cada uma (informado pelo usuário em 03/10/2026; a fila confere com o rótulo do Flow).
    flow_label: str = ""
    durations_s: tuple[int, ...] = ()
    costs_720p: tuple[tuple[int, int], ...] = ()


CAPABILITIES: tuple[FlowCapability, ...] = (
    FlowCapability("imagem", "image", "Imagem (Flow)", None, 6,
                   "Funcionou com 6 referências (Coletex, 03/10/2026; o limite de 3 de 02/10 não se confirmou); "
                   "acima disso ainda não confirmado."),
    FlowCapability("video-omni", "video", "Vídeo — Omni 1.1 Flash", None, 4,
                   "Funcionou com 4 referências (02/10/2026); acima disso ainda não confirmado.",
                   8_000_000, 10_000_000,
                   "gerações reais de 02/10/2026; o menu do Flow oferece 4, 6, 8 e 10 s (03/10/2026)",
                   "Omni 1.1 Flash", (4, 6, 8, 10), ((4, 7), (6, 10), (8, 12), (10, 15))),
    FlowCapability("video-veo-fast", "video", "Vídeo — Veo 3.1 Fast", None, 3,
                   "Usado com 3 referências (02/10/2026); mais que isso ainda não confirmado.",
                   8_000_000, 8_000_000, "Veo 3.1 só tem 8 s (03/10/2026)",
                   "Veo 3.1 Fast", (8,), ((8, 20),)),
    FlowCapability("video-veo-lite", "video", "Vídeo — Veo 3.1 Lite", None, 3,
                   "Usado com 3 referências (02/10/2026); mais que isso ainda não confirmado.",
                   8_000_000, 8_000_000, "Veo 3.1 só tem 8 s (03/10/2026)",
                   "Veo 3.1 Lite", (8,), ((8, 10),)),
    FlowCapability("video-veo-quality", "video", "Vídeo — Veo 3.1 Quality", None, 0,
                   "Ainda não usado com referências.",
                   None, 8_000_000, "Veo 3.1 só tem 8 s (03/10/2026); nenhuma geração real ainda",
                   "Veo 3.1 Quality", (8,), ((8, 100),)),
    FlowCapability("video-nao-informado", "video", "Vídeo — modelo não informado", None, 3,
                   "Modelo não informado: vale o menor número confirmado em vídeo.",
                   None, None, "Duração do clipe não confirmada para modelo não informado: escolha o modelo."),
)  # fmt: skip
_BY_KEY = {c.key: c for c in CAPABILITIES}
DEFAULT_MODEL: dict[str, str] = {"image": "imagem", "video": "video-nao-informado"}


def capability(operation: str, model: str | None = None) -> FlowCapability:
    """A capacidade da operação; modelo desconhecido ou de outra operação cai no padrão da operação."""
    found = _BY_KEY.get(model or "")
    if found is not None and found.operation == operation:
        return found
    return _BY_KEY[DEFAULT_MODEL[operation]]


def video_cost(flow_label: str, duration_s: int) -> int | None:
    """Créditos de UM vídeo a 720p, x1, pelo nome do modelo no Flow e a duração (None = combinação desconhecida)."""
    key = "".join(ch for ch in flow_label.casefold() if ch.isalnum())
    for cap in CAPABILITIES:
        if cap.flow_label and "".join(ch for ch in cap.flow_label.casefold() if ch.isalnum()) == key:
            return dict(cap.costs_720p).get(duration_s)
    return None


def video_model(flow_label: str) -> FlowCapability | None:
    key = "".join(ch for ch in flow_label.casefold() if ch.isalnum())
    return next(
        (
            c
            for c in CAPABILITIES
            if c.flow_label and "".join(ch for ch in c.flow_label.casefold() if ch.isalnum()) == key
        ),
        None,
    )


def models_for(operation: str) -> list[FlowCapability]:
    return [c for c in CAPABILITIES if c.operation == operation]


def split_for(cap: FlowCapability, count: int) -> tuple[int, list[str]]:
    """(quantas imagens vão, avisos). Nunca corta sem dizer; avisa acima do confirmado."""
    warnings: list[str] = []
    sent = count if cap.max_references is None else min(count, cap.max_references)
    if sent < count:
        warnings.append(
            f"{cap.label} aceita no máximo {cap.max_references} imagens: {count - sent} da escolha ficaram de fora "
            "desta operação (listadas abaixo, na ordem da escolha)."
        )
    if sent > cap.confirmed_references:
        warnings.append(
            f"{sent} imagens é mais do que o confirmado para {cap.label} ({cap.confirmed_references}). Confira no Flow "
            "se todas foram anexadas."
        )
    return sent, warnings
