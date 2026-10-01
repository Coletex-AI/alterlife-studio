"""3C — pontos que merecem atenção, com a razão e o intervalo, para a revisão humana ir direto ao trecho.

Categorias qualitativas: "atenção" (provável correção) e "informação" (limitação a conhecer). Nenhuma confiança
numérica é inventada: a dúvida sobre uma fala só aparece quando a própria ferramenta informou uma medida.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .audio import Span
from .boundaries import BlockPlan
from .frames import FrameSelection

LOW_LOGPROB = -1.0
HIGH_NO_SPEECH = 0.6
HIGH_COMPRESSION = 2.4


@dataclass
class Point:
    kind: str
    level: str  # attention | info
    start_us: int
    end_us: int
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def _s(us: int) -> str:
    return f"{us / 1_000_000:.2f}".replace(".", ",")


def _n(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def _block_of(plan: BlockPlan, t: int) -> int:
    for position, (start, end) in enumerate(plan.blocks, start=1):
        if start <= t < end:
            return position
    return len(plan.blocks)


def attention_points(
    duration_us: int,
    plan: BlockPlan,
    frames: FrameSelection,
    speech: list[dict[str, Any]],
    *,
    sounds: list[Span],
    transcription: dict[str, Any],
) -> list[Point]:
    found: list[Point] = []
    for boundary in plan.boundaries:
        left = _block_of(plan, boundary.time_us - 1)
        where = f"entre os blocos {left:02d} e {left + 1:02d}"
        for evidence in boundary.evidence:
            if evidence.get("kind") == "crosses_speech":
                a, b = evidence["speech_us"]
                found.append(
                    Point(
                        "speech_crosses_boundary",
                        "attention",
                        a,
                        b,
                        f"Fala atravessa o limite {where} ({_s(boundary.time_us)} s): ela continua uma fala só; "
                        "confira se o limite está no lugar certo.",
                        {"boundary_us": boundary.time_us},
                    )
                )
            if evidence.get("kind") == "visual_change" and evidence.get("transition") == "gradual":
                a, b = evidence["window_us"]
                found.append(
                    Point(
                        "ambiguous_transition",
                        "attention",
                        a,
                        b,
                        f"Transição gradual de {_s(a)} a {_s(b)} s {where}: o limite ficou em {_s(boundary.time_us)} s; "
                        "o instante exato é uma escolha.",
                        {"boundary_us": boundary.time_us},
                    )
                )
        if boundary.method == "regular_split":
            found.append(
                Point(
                    "no_visual_cue",
                    "info",
                    boundary.time_us,
                    boundary.time_us,
                    f"Limite {where} em {_s(boundary.time_us)} s sem pista visual nem pausa: divisão regular para o "
                    "bloco não ficar longo demais.",
                )
            )
    for position in frames.weak_blocks:
        start, end = plan.blocks[position - 1]
        rep = next((c for c in frames.candidates if c.block_position == position), None)
        problems = []
        if rep is not None:
            problems += [w for w, flag in (("escuro", rep.measures.get("dark")),
                                           ("em transição", rep.measures.get("in_transition")),
                                           ("pouco nítido", rep.measures.get("blurry"))) if flag]  # fmt: skip
        found.append(
            Point(
                "low_frame_quality",
                "attention",
                start,
                end,
                f"Nenhum frame nítido, bem exposto e fora de transição no bloco {position:02d}; o escolhido está "
                f"{', '.join(problems) or 'abaixo do resto do vídeo'} (nitidez medida em relação ao resto do vídeo: "
                "pode ser desfoque ou só uma cena lisa). Escolha outro no Estúdio, se houver.",
                {"block_position": position},
            )
        )
    if not transcription.get("available"):
        reason = transcription.get("reason") or "A transcrição não rodou."
        found.append(
            Point(
                "transcription_unavailable",
                "info",
                0,
                duration_us,
                f"Sem falas desta análise: {reason} Blocos e frames foram sugeridos só pelas imagens e pelo áudio.",
            )
        )
    else:
        for span in sounds:
            found.append(
                Point(
                    "sound_without_speech",
                    "attention",
                    span.start_us,
                    span.end_us,
                    f"Som alto sem fala transcrita de {_s(span.start_us)} a {_s(span.end_us)} s: pode ser riso, "
                    "música ou fala não reconhecida. Confira ouvindo; nada foi acrescentado à transcrição.",
                    {"mean_db": span.mean_db},
                )
            )
        for item in speech:
            quality = item.get("quality") or {}
            reasons = []
            if quality.get("avg_logprob") is not None and quality["avg_logprob"] < LOW_LOGPROB:
                reasons.append(f"probabilidade média baixa ({_n(quality['avg_logprob'])})")
            if quality.get("no_speech_prob") is not None and quality["no_speech_prob"] > HIGH_NO_SPEECH:
                reasons.append(f"chance alta de não ser fala ({_n(quality['no_speech_prob'])})")
            if (
                quality.get("compression_ratio") is not None
                and quality["compression_ratio"] > HIGH_COMPRESSION
            ):
                reasons.append(f"texto repetitivo (compressão {_n(quality['compression_ratio'])})")
            if reasons:
                found.append(
                    Point(
                        "doubtful_speech",
                        "attention",
                        item["start_us"],
                        item["end_us"],
                        f"A ferramenta de transcrição indicou dúvida nesta fala: {'; '.join(reasons)}. "
                        "Confira ouvindo.",
                        {"quality": quality, "text": item.get("text")},
                    )
                )
        if speech and transcription.get("words_unavailable_reason"):
            found.append(
                Point(
                    "words_unaligned",
                    "info",
                    0,
                    duration_us,
                    f"Tempos por palavra indisponíveis: {transcription['words_unavailable_reason']}.",
                )
            )
        elif transcription.get("words_requested") and speech:
            with_words = [s for s in speech if s.get("words")]
            if not with_words:
                found.append(
                    Point(
                        "words_unaligned",
                        "info",
                        0,
                        duration_us,
                        "Alinhamento por palavra indisponível: a ferramenta devolveu só o tempo de cada fala.",
                    )
                )
            else:
                for item in speech:
                    if not item.get("words"):
                        found.append(
                            Point(
                                "words_unaligned",
                                "info",
                                item["start_us"],
                                item["end_us"],
                                "Palavras sem tempo nesta fala: a ferramenta não as alinhou (fica o tempo da fala).",
                                {"text": item.get("text")},
                            )
                        )
    return sorted(found, key=lambda p: (p.start_us, p.kind))
