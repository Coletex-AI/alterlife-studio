"""Dúvidas da leitura × texto de geração (revisão dos bloqueios da rodada 2, D3).

O texto que vai ao Flow leva só instruções de direção. O que é da análise fica no Estúdio, na página História e no
pacote de análise:
- NOTA TÉCNICA (frames, cortes, origem, qualidade da análise): só para revisão, sem decisão;
- DÚVIDA ESSENCIAL (locutor, identidade, ação, ou dúvida livre da leitura): precisa ser resolvida no texto ou assumida
  explicitamente antes de aprovar o prompt. A decisão fica registrada com quem decidiu.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata

from pydantic import BaseModel, Field

from ..domain.narrative import BlockReading, NarrativeReadingDoc

TECHNICAL = re.compile(
    r"\b(frames?|quadros?|cortes?|plano d[aoe]s?|an[aá]lise|transcri\w*|legendas?|qualidade|nitidez|borrad\w*|"
    r"escur\w*|resolu[cç][aã]o|pacote|limite|timestamp)\b|\d+[,.]\d+\s?s\b",
    re.IGNORECASE,
)
ESSENTIAL = re.compile(r"quem (diz|fala|é)|locutor|identidade|não se sabe quem|não é claro quem", re.IGNORECASE)
# Marcas que o estúdio escrevia no texto de geração até 03/10/2026 (base de cada trecho, legenda, incertezas).
TECH_MARKERS = (
    (re.compile(r"\((visto|dito|inferido|proposto)( = nos frames|, certeza baixa)?[);]"), "marcas visto/dito/inferido"),
    (re.compile(r"Incertezas da leitura"), "incertezas da leitura"),
    (re.compile(r" — locutor (não identificado|inferido, certeza baixa)"), "nota de locutor"),
)
# Composição antiga do modelo (até 03/10/2026): citava o tempo e o bloco do frame do original (nota de origem).
ORIGIN_IN_COMPOSITION = re.compile(
    r"Guia de enquadramento: frame observado no vídeo original em [0-9.,]+ s \(bloco \d+\); use só como referência "
    r"de composição, não como imagem da adaptação\."
)
NEUTRAL_GUIDE = (
    "Guia de enquadramento: use a imagem de enquadramento anexada só como referência de composição, não como imagem "
    "da adaptação."
)


def composition_without_origin(composition: str) -> str | None:
    """Composição sem a nota de origem do frame (tempo e bloco do original), ou None se não houver a nota."""
    if not ORIGIN_IN_COMPOSITION.search(composition or ""):
        return None
    return ORIGIN_IN_COMPOSITION.sub(NEUTRAL_GUIDE, composition)


KIND_LABELS = {"locutor": "Locutor", "identidade": "Identidade", "acao": "Ação", "leitura": "Dúvida da leitura"}


class ReadingDoubt(BaseModel):
    key: str
    kind: str = Field(description="locutor, identidade, acao ou leitura")
    label: str
    text: str
    decision: dict | None = Field(default=None, description="resolvida/assumida, nota, quem decidiu e quando.")


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(plain.casefold().split())


def _h(text: str) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:8]


def is_technical(note: str) -> bool:
    return bool(TECHNICAL.search(note)) and not ESSENTIAL.search(note)


def technical_markers(*texts: str) -> list[str]:
    found: list[str] = []
    for pattern, label in TECH_MARKERS:
        if any(pattern.search(t or "") for t in texts) and label not in found:
            found.append(label)
    return found


def doubts_of(reading: BlockReading, reading_id: str, segments: dict, names: dict[str, str]) -> tuple[list[ReadingDoubt], list[str]]:
    """Dúvidas essenciais (para decidir) e notas técnicas (só revisão) de uma leitura de bloco."""
    tag = reading_id[:8]
    doubts: list[ReadingDoubt] = []

    def who(name: str | None) -> str:
        return names.get(f"character:{_norm(name)}", name) if name else "?"

    def add(kind: str, target: str, text: str) -> None:
        doubts.append(ReadingDoubt(key=f"{kind}:{target}@{tag}", kind=kind, label=KIND_LABELS[kind], text=text))

    for link in reading.dialogue:
        seg = segments.get(link.segment_id)
        quote = f"“{seg['text']}”" if seg is not None else "esta fala"
        if not link.speaker:
            add("locutor", link.segment_id, f"Quem diz {quote}? A leitura não identificou o locutor.")
        elif link.confidence == "baixa":
            add("locutor", link.segment_id, f"{quote}: locutor “{who(link.speaker)}” com certeza baixa.")
    for person in reading.characters:
        if person.appearance is not None and person.appearance.confidence == "baixa":
            add("identidade", _norm(person.name),
                f"{who(person.name)}: quem é / como aparece com certeza baixa ({person.appearance.text}).")  # fmt: skip
    for field, label in (("action", "o que acontece"), ("initial_state", "o começo"), ("final_state", "o fim")):
        claim = getattr(reading, field)
        if claim is not None and claim.confidence == "baixa":
            add("acao", field, f"A leitura descreve {label} com certeza baixa: {claim.text}")
    notes: list[str] = []
    # Fala já com dúvida de locutor: a dúvida livre que a cita é a mesma dúvida (não pede decisão duas vezes).
    flagged = [segments[link.segment_id]["text"] for link in reading.dialogue
               if link.segment_id in segments and (not link.speaker or link.confidence == "baixa")]  # fmt: skip
    for u in reading.uncertainties:
        if any(text and text in u for text in flagged) or is_technical(u):
            notes.append(u)
        else:
            add("leitura", _h(u), u)
    return doubts, notes


def prompt_reading_source(conn: sqlite3.Connection, prompt_id: str) -> tuple[str, str] | None:
    """(leitura, bloco) de onde veio o texto atual de Ação/Falas: a última proposta pela leitura ACEITA com esses campos."""
    for row in conn.execute(
        "SELECT r.reading_proposal_id, r.block_id, p.resolved_fields_json FROM reading_prompt_proposals r "
        "JOIN prompt_proposals p ON p.id = r.prompt_proposal_id WHERE r.prompt_id = ? AND p.status = 'accepted' "
        "ORDER BY p.resolved_at DESC, p.rowid DESC",
        (prompt_id,),
    ):
        fields = json.loads(row["resolved_fields_json"] or "[]")
        if {"action", "dialogue"} & set(fields) and row["reading_proposal_id"]:
            return row["reading_proposal_id"], row["block_id"]
    return None


def prompt_doubts(conn: sqlite3.Connection, prompt_id: str, project_id: str) -> tuple[list[ReadingDoubt], list[str]]:
    from .prompt_proposals import _names  # noqa: PLC0415 - evita ciclo

    source = prompt_reading_source(conn, prompt_id)
    if source is None:
        return [], []
    reading_id, block_id = source
    row = conn.execute("SELECT document_json FROM narrative_proposals WHERE id = ?", (reading_id,)).fetchone()
    if row is None:
        return [], []
    doc = NarrativeReadingDoc.model_validate_json(row["document_json"])
    reading = next((b for b in doc.blocks if b.block_id == block_id), None)
    if reading is None:
        return [], []
    segments = {
        r["id"]: r
        for r in conn.execute(
            "SELECT id, text FROM transcript_segments WHERE project_id = ? AND deleted = 0", (project_id,)
        )
    }
    doubts, notes = doubts_of(reading, reading_id, segments, _names(conn, project_id))
    decided: dict[str, sqlite3.Row] = {}
    for d in conn.execute(
        "SELECT * FROM prompt_doubt_decisions WHERE prompt_id = ? ORDER BY id", (prompt_id,)
    ):
        decided[d["doubt_key"]] = d
    for doubt in doubts:
        d = decided.get(doubt.key)
        if d is not None:
            doubt.decision = {
                "decision": d["decision"], "note": d["note"], "actor": d["actor"], "actor_kind": d["actor_kind"],
                "at": d["created_at"], "prompt_revision": d["prompt_revision"],
            }  # fmt: skip
    return doubts, notes
