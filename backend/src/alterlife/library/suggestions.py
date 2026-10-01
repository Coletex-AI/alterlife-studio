"""Sugestões opcionais para o piloto 7647297738756967710: 6 verde, 7 dourado, cartaz, frascos e copo.

Só aparecem em projeto importado desse piloto e só entram na biblioteca quando o usuário escolhe. Entram como
rascunho ("precisa revisar"), editáveis, com a origem marcada. As descrições vêm dos frames observados e das
falas automáticas do piloto (storyboard_grid.jpg e storyboard.json); nomes e aparência podem ser adaptados.
Os vínculos sugeridos usam o rótulo original dos blocos (01–12).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.library import EntityKind

PILOT_SOURCE_ID = "7647297738756967710"
ORIGIN_NOTE = (
    "Sugestão do piloto: descrição a partir dos frames observados e das falas automáticas; confira no vídeo "
    "e adapte à vontade. "
)
# "Entenda este exemplo": frames observados do piloto (não são imagens da adaptação nem resultado gerado).
EXAMPLE_ENTITY_KEY = "6-verde"
EXAMPLE_FRAMES: tuple[tuple[str, int, str], ...] = (
    ("Antes, na história original", 40_000_000, "frame_021_040.000.jpg"),
    ("Depois, na história original", 52_000_000, "frame_027_052.000.jpg"),
)
ORIGINAL_STYLE = (
    "No original (frames observados): render 3D realista, texturas envelhecidas, luz quente e dramática. "
    "Defina o estilo da adaptação."
)


@dataclass(frozen=True)
class VariantSuggestion:
    key: str
    name: str
    variant_spec: str
    notes: str = ""


@dataclass(frozen=True)
class EntitySuggestion:
    key: str
    kind: EntityKind
    name: str
    identity_spec: str
    style_spec: str
    notes: str
    variants: tuple[VariantSuggestion, ...] = ()
    # (rótulo original do bloco, chave da variante ou None)
    blocks: tuple[tuple[str, str | None], ...] = ()


SUGGESTIONS: tuple[EntitySuggestion, ...] = (
    EntitySuggestion(
        key="6-verde",
        kind=EntityKind.CHARACTER,
        name="6 verde",
        identity_spec=(
            "Personagem verde em forma do número 6: a cabeça termina na curva do algarismo, rosto redondo com "
            "olhos grandes, pele verde lisa. É a mesma personagem do começo ao fim; a transformação muda a "
            "silhueta e a roupa, não a identidade."
        ),
        style_spec=ORIGINAL_STYLE,
        notes=ORIGIN_NOTE + "“6 verde” é um nome de trabalho; o vídeo não diz o nome dela.",
        variants=(
            VariantSuggestion(
                key="antes",
                name="Antes da transformação",
                variant_spec="Corpo baixo e arredondado; vestido marrom gasto, rasgado, com avental (blocos 01–09).",
                notes="Nas falas ela diz que “ficou maior”.",
            ),
            VariantSuggestion(
                key="depois",
                name="Depois da transformação",
                variant_spec="Silhueta esguia e alongada; vestido preto longo e brilhante; parecida com a figura "
                "do cartaz (blocos 10–11).",
            ),
        ),
        blocks=(
            ("01", "antes"),
            ("03", "antes"),
            ("04", "antes"),
            ("05", "antes"),
            ("08", "antes"),
            ("09", "antes"),
            ("10", "depois"),
            ("11", "depois"),
        ),
    ),
    EntitySuggestion(
        key="7-dourado",
        kind=EntityKind.CHARACTER,
        name="7 dourado",
        identity_spec=(
            "Personagem dourado, metálico, com o número 7 formando o alto da cabeça; rosto humano dourado com "
            "rugas e expressões exageradas; mãos douradas."
        ),
        style_spec=ORIGINAL_STYLE,
        notes=ORIGIN_NOTE + "A intenção de enriquecer com a recompensa vem das falas (leitura narrativa).",
        variants=(
            VariantSuggestion(
                key="rustico",
                name="Roupas rústicas",
                variant_spec="Camisa e colete marrons gastos, aparência de trabalho rural (blocos 01–09).",
            ),
            VariantSuggestion(
                key="smoking",
                name="De smoking",
                variant_spec="Smoking preto, camisa branca e gravata-borboleta (blocos 11–12).",
            ),
        ),
        blocks=(
            ("01", "rustico"),
            ("02", "rustico"),
            ("03", "rustico"),
            ("04", "rustico"),
            ("05", "rustico"),
            ("06", "rustico"),
            ("07", "rustico"),
            ("08", "rustico"),
            ("09", "rustico"),
            ("11", "smoking"),
            ("12", "smoking"),
        ),
    ),
    EntitySuggestion(
        key="cartaz",
        kind=EntityKind.PROP,
        name="Cartaz WANTED",
        identity_spec=(
            "Cartaz de procurado em papel velho: “WANTED”, “SLIM 6 / PERFECT 6”, a figura de uma 6 verde esguia "
            "de vestido preto e “REWARD: $6.7 MILLION”."
        ),
        style_spec="",
        notes=ORIGIN_NOTE
        + "Os textos menores exigem leitura ampliada; não há prova de que a figura seja a 6 verde.",
        blocks=(("01", None), ("02", None), ("10", None)),
    ),
    EntitySuggestion(
        key="frascos",
        kind=EntityKind.PROP,
        name="Frascos WEIGHT LOSS",
        identity_spec=(
            "Frascos escuros de um produto fictício com rótulo “WEIGHT LOSS / FAT BURNER”, comprados em grande "
            "quantidade."
        ),
        style_spec="",
        notes=ORIGIN_NOTE + "Produto fictício: não tratar como tratamento real.",
        blocks=(("03", None), ("04", None), ("05", None), ("06", None), ("08", None)),
    ),
    EntitySuggestion(
        key="copo",
        kind=EntityKind.PROP,
        name="Copo da bebida",
        identity_spec="Copo de vidro com líquido escuro e borbulhante, preparado pelo 7 com o conteúdo dos frascos.",
        style_spec="",
        notes=ORIGIN_NOTE + "Dose e ingredientes não podem ser determinados.",
        blocks=(("06", None), ("07", None), ("08", None), ("09", None)),
    ),
)

BY_KEY = {suggestion.key: suggestion for suggestion in SUGGESTIONS}
