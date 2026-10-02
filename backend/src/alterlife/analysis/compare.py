"""Comparação de uma análise com a versão do projeto que serve de referência.

A referência é o que está no projeto agora. Se tudo foi aprovado por humano, é uma **referência humana**; se nada
foi aprovado (ex.: o piloto recém-importado), são **dados automáticos** e as diferenças **não são erros**. As medidas
são descritivas: desvio dos limites, frames bons por bloco, diferença de palavras e de tempos. Mais frames ou
blocos não é sinal de qualidade maior. No piloto, dois pontos de inspeção conhecidos são relatados como fatos.
"""

from __future__ import annotations

import re
import statistics
from typing import Any

PILOT_ID = "7647297738756967710"
WORD_RE = re.compile(r"[\w$']+", re.UNICODE)
LAUGH_RE = re.compile(r"\b(?:h[aeiu]){2,}h?\b|\brisos?\b|\blaugh", re.IGNORECASE)


# Mesmos rótulos da interface (METHOD_LABELS): o texto do relatório nunca mostra o nome interno do método.
METHOD_TEXT = {
    "visual_change": "mudança visual",
    "speech_gap": "intervalo entre falas",
    "pause": "pausa no áudio",
    "regular_split": "divisão regular, sem pista",
}


def _s(us: int) -> str:
    return f"{us / 1_000_000:.2f}".replace(".", ",")


def _words(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text or "")]


def edit_distance(a: list[str], b: list[str]) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        current = [i]
        for j, y in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def _midpoint(seg: dict[str, Any]) -> int:
    return (seg["start_us"] + seg["end_us"]) // 2


def verified_speech(approved: list[dict[str, Any]], analysis: list[dict[str, Any]]) -> dict[str, Any]:
    """Diferença de palavras **só nas falas aprovadas por humano** (a parte realmente conferida).

    Para cada fala aprovada, entram as falas da análise cujo meio cai dentro dela. Uma fala aprovada sem nenhuma
    fala da análise conta como omissão (todas as palavras faltando).
    """
    if not approved:
        return {
            "verified": False,
            "reason": "Nenhuma fala está aprovada na revisão atual: não há parte conferida por humano para medir "
            "precisão. O que existe é só concordância com o conteúdo atual do projeto.",
        }
    ordered = sorted(analysis, key=lambda s: s["start_us"])
    ref_words = new_words = edits = omitted = 0
    starts, ends = [], []
    for seg in sorted(approved, key=lambda s: s["start_us"]):
        inside = [n for n in ordered if seg["start_us"] <= _midpoint(n) < seg["end_us"]]
        a = _words(seg["text"])
        b = [w for n in inside for w in _words(n["text"])]
        ref_words += len(a)
        new_words += len(b)
        edits += edit_distance(a, b)
        if not inside:
            omitted += 1
            continue
        starts.append(abs(inside[0]["start_us"] - seg["start_us"]))
        ends.append(abs(inside[-1]["end_us"] - seg["end_us"]))
    return {
        "verified": True,
        "approved_segments": len(approved),
        "reference_words": ref_words,
        "analysis_words": new_words,
        "word_difference": edits,
        "word_difference_rate": round(edits / max(1, ref_words), 4),
        "segments_without_analysis": omitted,
        "median_start_delta_us": int(statistics.median(starts)) if starts else None,
        "median_end_delta_us": int(statistics.median(ends)) if ends else None,
        "measure": (
            "só as falas aprovadas na revisão atual; para cada uma, as falas da análise cujo meio cai dentro dela; "
            "distância de edição em palavras (minúsculas, sem pontuação); tempos: início da primeira e fim da última"
        ),
    }


def verified_boundaries(
    approved_blocks: list[dict[str, Any]], duration_us: int | None, proposed: list[dict[str, Any]]
) -> dict[str, Any]:
    """Distância dos limites sugeridos aos limites dos **blocos aprovados** (bordas internas, sem 0 e o fim)."""
    edges = sorted(
        {b["start_us"] for b in approved_blocks if b["start_us"] > 0}
        | {b["end_us"] for b in approved_blocks if duration_us is None or b["end_us"] < duration_us}
    )
    if not edges:
        return {
            "verified": False,
            "reason": "Nenhum bloco aprovado com limite interno na revisão atual: não há limite conferido por "
            "humano para medir.",
        }
    deltas = []
    for t in edges:
        nearest = min(proposed, key=lambda b: abs(b["time_us"] - t), default=None)
        if nearest is not None:
            deltas.append(abs(nearest["time_us"] - t))
    return {
        "verified": True,
        "approved_blocks": len(approved_blocks),
        "edges": len(edges),
        "within_500ms": sum(1 for d in deltas if d <= 500_000),
        "within_1s": sum(1 for d in deltas if d <= 1_000_000),
        "median_abs_delta_us": int(statistics.median(deltas)) if deltas else None,
        "max_abs_delta_us": max(deltas) if deltas else None,
        "measure": "bordas internas dos blocos aprovados × limite sugerido mais perto",
    }


def _reference_kind(blocks: list[dict], segments: list[dict]) -> dict[str, Any]:
    approved_blocks = sum(1 for b in blocks if b["state"] == "approved")
    approved_segments = sum(1 for s in segments if s["state"] == "approved")
    total = len(blocks) + len(segments)
    approved = approved_blocks + approved_segments
    if total and approved == total:
        kind = "human"
        label = f"Referência humana: os {len(blocks)} blocos e as {len(segments)} falas estão aprovados na revisão exata."
    elif approved:
        kind = "partial"
        label = (
            f"Referência parcial: {approved_blocks} de {len(blocks)} blocos e {approved_segments} de {len(segments)} "
            "falas aprovados; o resto ainda é automático ou rascunho."
        )
    else:
        kind = "automatic"
        label = (
            "Dados automáticos do projeto (nada aprovado): não é referência humana. As diferenças abaixo não são "
            "erros da análise nova nem da antiga."
        )
    return {
        "kind": kind,
        "label": label,
        "blocks": len(blocks),
        "approved_blocks": approved_blocks,
        "segments": len(segments),
        "approved_segments": approved_segments,
    }


def compare(
    *,
    reference_blocks: list[dict[str, Any]],
    reference_segments: list[dict[str, Any]],
    proposed_blocks: list[tuple[int, int]],
    proposed_boundaries: list[dict[str, Any]],
    frames: list[dict[str, Any]],
    speech: dict[str, Any],
    points: list[dict[str, Any]],
    source_url: str | None,
) -> dict[str, Any]:
    reference = _reference_kind(reference_blocks, reference_segments)
    ordered = sorted(reference_blocks, key=lambda b: b["start_us"])
    ref_cuts = [b["start_us"] for b in ordered[1:]]
    proposed = sorted(proposed_boundaries, key=lambda b: b["time_us"])
    matches = []
    for t in ref_cuts:
        nearest = min(proposed, key=lambda b: (abs(b["time_us"] - t), b["time_us"]), default=None)
        matches.append(
            {
                "time_us": t,
                "nearest_us": nearest["time_us"] if nearest else None,
                "delta_us": (nearest["time_us"] - t) if nearest else None,
                "nearest_method": nearest["method"] if nearest else None,
            }
        )
    deltas = [abs(m["delta_us"]) for m in matches if m["delta_us"] is not None]
    unmatched = [b["time_us"] for b in proposed if all(abs(b["time_us"] - t) > 1_000_000 for t in ref_cuts)]
    boundaries = {
        "reference": matches,
        "proposed_count": len(proposed),
        "reference_count": len(ref_cuts),
        "within_500ms": sum(1 for d in deltas if d <= 500_000),
        "within_1s": sum(1 for d in deltas if d <= 1_000_000),
        "median_abs_delta_us": int(statistics.median(deltas)) if deltas else None,
        "max_abs_delta_us": max(deltas) if deltas else None,
        "unmatched_proposed_us": unmatched,
    }

    def good(frame: dict[str, Any]) -> bool:
        m = frame["measures"]
        return not (m.get("dark") or m.get("blurry") or m.get("in_transition"))

    without = []
    for position, block in enumerate(ordered, start=1):
        inside = [f for f in frames if block["start_us"] <= f["time_us"] < block["end_us"]]
        if not any(good(f) for f in inside):
            without.append(position)
    groups = {f["group"] for f in frames}
    frames_report = {
        "reference_blocks": len(ordered),
        "blocks_with_good_frame": len(ordered) - len(without),
        "blocks_without_good_frame": without,
        "candidates": len(frames),
        "groups": len(groups),
        "similar_extra": len(frames) - len(groups),
        "dark": sum(1 for f in frames if f["measures"].get("dark")),
        "blurry": sum(1 for f in frames if f["measures"].get("blurry")),
        "in_transition": sum(1 for f in frames if f["measures"].get("in_transition")),
    }

    if not speech.get("available"):
        speech_report: dict[str, Any] = {
            "compared": False,
            "reason": speech.get("reason") or "A análise não transcreveu.",
        }
    elif speech.get("profile") == "keep":
        # As falas da análise são as do próprio projeto: compará-las com elas mesmas daria 0 de diferença.
        speech_report = {
            "compared": False,
            "reason": "Esta análise manteve as falas do projeto: não há transcrição nova para comparar. Para medir a "
            "transcrição, analise de novo com um perfil de transcrição disponível (veja Ambiente › Ferramentas "
            "locais).",
        }
    elif not reference_segments:
        speech_report = {"compared": False, "reason": "O projeto não tem falas para comparar."}
    else:
        ref_ordered = sorted(reference_segments, key=lambda s: s["start_us"])
        new_ordered = sorted(speech.get("segments", []), key=lambda s: s["start_us"])
        ref_words = [w for s in ref_ordered for w in _words(s["text"])]
        new_words = [w for s in new_ordered for w in _words(s["text"])]
        edits = edit_distance(ref_words, new_words)
        starts, ends = [], []
        for seg in ref_ordered:
            best = max(
                new_ordered,
                key=lambda n, seg=seg: min(seg["end_us"], n["end_us"]) - max(seg["start_us"], n["start_us"]),
                default=None,
            )
            if best is not None and min(seg["end_us"], best["end_us"]) > max(
                seg["start_us"], best["start_us"]
            ):
                starts.append(abs(best["start_us"] - seg["start_us"]))
                ends.append(abs(best["end_us"] - seg["end_us"]))
        speech_report = {
            "compared": True,
            "reference_segments": len(ref_ordered),
            "reference_human": reference["kind"] == "human",
            "reference_words": len(ref_words),
            "analysis_words": len(new_words),
            "word_difference": edits,
            "word_difference_rate": round(edits / max(1, len(ref_words)), 4),
            "matched_segments": len(starts),
            "median_start_delta_us": int(statistics.median(starts)) if starts else None,
            "median_end_delta_us": int(statistics.median(ends)) if ends else None,
            "measure": (
                "distância de edição em palavras (trocas, palavras a mais e a menos) sobre o texto inteiro, em "
                "minúsculas e sem pontuação; falas pareadas pela maior sobreposição de tempo"
            ),
            "note": (
                "Referência: as falas aprovadas por você. A medida não separa fala inteligível de ruído nem omissões "
                "de trocas; confira ouvindo antes de concluir."
                if reference["kind"] == "human"
                else "Concordância com as falas atuais do projeto, que não estão todas aprovadas: a diferença não é "
                "taxa de erro. A precisão conferida, quando há falas aprovadas, está à parte (só as aprovadas)."
            ),
            "method": speech.get("method", {}),
        }

    inspection = []
    if source_url and PILOT_ID in source_url:
        target = 16_500_000
        nearest = min(proposed, key=lambda b: abs(b["time_us"] - target), default=None)
        if nearest is None:
            finding = "Referência em 16,50 s; a análise não sugeriu nenhum limite."
        else:
            gradual = next(
                (
                    e
                    for e in nearest.get("evidence", [])
                    if e.get("kind") == "visual_change" and e.get("transition") == "gradual"
                ),
                None,
            )
            extra = (
                f", transição gradual de {_s(gradual['window_us'][0])} a {_s(gradual['window_us'][1])} s"
                if gradual
                else ""
            )
            finding = (
                f"Referência em 16,50 s; limite sugerido mais perto em {_s(nearest['time_us'])} s "
                f"({METHOD_TEXT.get(nearest['method'], nearest['method'])}{extra}), diferença de "
                f"{_s(abs(nearest['time_us'] - target))} s. Confirme "
                "assistindo: a análise não decide sozinha onde o bloco deve começar."
            )
        inspection.append(
            {
                "id": "limite_02_03",
                "title": "Limite aproximado entre os blocos 02 e 03 (16,50 s)",
                "finding": finding,
            }
        )
        near = [
            p
            for p in points
            if p["kind"] == "sound_without_speech" and p["start_us"] < 18_000_000 and p["end_us"] > 15_000_000
        ]
        laughs = [
            s
            for s in speech.get("segments", [])
            if s["start_us"] < 18_000_000 and s["end_us"] > 15_000_000 and LAUGH_RE.search(s["text"])
        ]
        if near:
            spans = "; ".join(f"{_s(p['start_us'])}–{_s(p['end_us'])} s" for p in near)
            finding = f"A análise marcou som sem fala transcrita em {spans}. Confirme ouvindo se é o riso."
        elif laughs:
            finding = (
                f"A transcrição desta análise traz “{laughs[0]['text']}” perto de 16 s. Confirme ouvindo."
            )
        else:
            finding = (
                "A análise não marcou nada perto de 16 s (o som de fundo é contínuo). O riso continua um ponto a "
                "conferir ouvindo; nada foi acrescentado à transcrição."
            )
        inspection.append(
            {"id": "riso_16s", "title": "Riso não transcrito (perto de 16 s)", "finding": finding}
        )

    approved_segments = [s for s in reference_segments if s.get("state") == "approved"]
    if speech_report.get("compared"):
        speech_report["verified"] = verified_speech(approved_segments, speech.get("segments", []))
    boundaries["verified"] = verified_boundaries(
        [b for b in ordered if b.get("state") == "approved"],
        max((b["end_us"] for b in ordered), default=None),
        proposed,
    )
    return {
        "reference": reference,
        "boundaries": boundaries,
        "frames": frames_report,
        "speech": speech_report,
        "inspection": inspection,
        "proposed_blocks": len(proposed_blocks),
        "notes": [
            "Mais frames ou mais blocos não é sinal de qualidade maior.",
            "Desvios de limite medem distância, não acerto: um limite pode estar certo nos dois lugares.",
        ],
    }
