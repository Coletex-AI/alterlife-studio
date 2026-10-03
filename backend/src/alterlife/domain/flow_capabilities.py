"""Quantas imagens de referência cada operação/modelo do Flow aceita — o CONFIRMADO e o que ainda não se sabe.

Fonte: os testes reais de Coletex (02/10/2026). Imagem: 3 referências no máximo (limite observado). Vídeo: Omni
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


CAPABILITIES: tuple[FlowCapability, ...] = (
    FlowCapability("imagem", "image", "Imagem (Flow)", 3, 3,
                   "Limite observado por Coletex na geração de imagem (02/10/2026)."),
    FlowCapability("video-omni", "video", "Vídeo — Omni", None, 4,
                   "Funcionou com 4 referências (02/10/2026); acima disso ainda não confirmado.",
                   8_000_000, None, "gerações reais de 02/10/2026"),
    FlowCapability("video-veo-fast", "video", "Vídeo — Veo Fast", None, 3,
                   "Usado com 3 referências (02/10/2026); mais que isso ainda não confirmado.",
                   8_000_000, None, "geração real de 02/10/2026"),
    FlowCapability("video-veo-lite", "video", "Vídeo — Veo Lite", None, 3,
                   "Usado com 3 referências (02/10/2026); mais que isso ainda não confirmado.",
                   8_000_000, None, "geração real de 02/10/2026"),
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
