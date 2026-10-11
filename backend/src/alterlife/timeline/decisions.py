"""Decisões por bloco da montagem da obra autoral (Fase 2, D-F2-1 e D-F2-2, MF4).

- Cada decisão grava a impressão dos insumos (``DecisionInputs``): clipe, revisão, hash, revisão audiovisual,
  duração do bloco e do clipe, medição do som e conteúdo da cena. Na leitura, ela só vale se tudo for igual ao de
  agora; senão fica histórica, com o motivo, e o aviso ou conflito volta. Nada é apagado nem reaplicado sozinho.
- Deslocar a cena (mesmo clipe, mesma duração, mesmo conteúdo) não muda nenhum campo: a decisão continua valendo.
- Uma decisão nova supera a anterior da mesma família (preencher: congelar × preto; som: “não é fala” × “conferido”).
- Os limites também são conferidos na leitura: linha fora das regras aparece inválida, não vigente.
"""

from __future__ import annotations

import json
import sqlite3
import uuid

from ..domain.assembly import DECISION_LABELS, BlockDecisionView, DecisionInputs

FAMILIES: dict[str, str] = {
    "fill_freeze": "fill",
    "fill_black": "fill",
    "not_speech_after": "sound",
    "speech_checked": "sound",
}
NOTE_REQUIRED = frozenset({"not_speech_after", "speech_checked"})
REASONS: dict[str, str] = {
    "result_id": "o clipe aprovado mudou",
    "result_revision": "o resultado foi revisado ou decidido de novo",
    "result_sha256": "o arquivo do clipe mudou",
    "review_state": "a revisão audiovisual do clipe mudou",
    "block_duration_us": "a duração da cena mudou",
    "clip_duration_us": "a duração do clipe mudou",
    "measure_sha256": "a medição do som mudou",
    "content_sha256": "a cena ou uma fala mudou no roteiro",
    "cut_key": "o corte de montagem da cena mudou",
}


def load_decisions(conn: sqlite3.Connection, project_id: str) -> dict[str, list[dict]]:
    rows = conn.execute(
        "SELECT * FROM timeline_block_decisions WHERE project_id = ? ORDER BY created_at, rowid",
        (project_id,),
    ).fetchall()
    has_undos = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'agent_timeline_undos'").fetchone()
    undone = {r[0] for r in conn.execute(
        "SELECT u.decision_id FROM agent_timeline_undos u JOIN timeline_block_decisions d ON d.id = u.decision_id WHERE d.project_id = ?",
        (project_id,),
    )} if has_undos else set()
    out: dict[str, list[dict]] = {}
    latest: dict[tuple[str, str], dict] = {}
    for stored in rows:
        if stored["id"] in undone:
            continue
        row = dict(stored)
        if undone:
            # Só o efeito é retirado; não modifica o registro imutável nem seu superseded_at físico.
            family = (row["block_id"], FAMILIES[row["kind"]])
            if family in latest:
                latest[family]["superseded_at"] = row["created_at"]
            row["superseded_at"] = None
            latest[family] = row
        out.setdefault(row["block_id"], []).append(row)
    return out


def _inputs(row: sqlite3.Row) -> DecisionInputs:
    return DecisionInputs(
        result_id=row["result_id"], result_revision=row["result_revision"], result_sha256=row["result_sha256"],
        review_state=row["review_state"], block_duration_us=row["block_duration_us"],
        clip_duration_us=row["clip_duration_us"], measure_sha256=row["measure_sha256"],
        content_sha256=row["content_sha256"], cut_key=row["cut_key"],
    )  # fmt: skip


def limits_problem(
    kind: str, value_us: int | None, note: str | None, clip_duration_us: int | None
) -> str | None:
    """Mesmas regras na escrita e na leitura (MF4)."""
    if kind == "not_speech_after":
        if value_us is None:
            return "falta o X (onde o som deixa de ser fala)"
        if value_us < 0 or clip_duration_us is None or value_us > clip_duration_us:
            return "o X está fora do clipe (0 até a duração do clipe)"
    elif value_us is not None:
        return "este tipo de decisão não usa X"
    if kind in NOTE_REQUIRED and not (note or "").strip():
        return "a nota é obrigatória"
    if note is not None and len(note) > 500:
        return "a nota passa de 500 caracteres"
    return None


def view(row: sqlite3.Row, current: DecisionInputs | None, usable: bool = True) -> BlockDecisionView:
    """``current``: insumos de agora do clipe aprovado do bloco (mesmo desatualizado, para dizer o que mudou);
    ``usable``: o clipe ainda entra na montagem."""
    inputs = _inputs(row)
    reason = None
    if row["superseded_at"] is not None:
        reason = "superada por uma decisão mais nova"
    elif current is None:
        reason = "o bloco não tem mais clipe aprovado"
    else:
        changed = [REASONS[k] for k in REASONS if getattr(inputs, k) != getattr(current, k)]
        if not usable:
            changed.append("o vídeo aprovado ficou desatualizado ou inutilizável")
        if changed:
            reason = "; ".join(changed)
        else:
            problem = limits_problem(row["kind"], row["value_us"], row["note"], row["clip_duration_us"])
            if problem:
                reason = f"dado fora das regras: {problem}"
    return BlockDecisionView(
        id=row["id"], block_id=row["block_id"], kind=row["kind"], label=DECISION_LABELS[row["kind"]],
        value_us=row["value_us"], note=row["note"], actor=row["actor"], actor_kind=row["actor_kind"],
        created_at=row["created_at"], superseded_at=row["superseded_at"], valid=reason is None,
        invalid_reason=reason, inputs=inputs,
    )  # fmt: skip


def record_decision(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    block_id: str,
    kind: str,
    value_us: int | None,
    note: str | None,
    inputs: DecisionInputs,
    actor: str,
    actor_kind: str,
    now: str,
) -> str:
    """Grava a decisão nova e supera as vigentes da mesma família no bloco (nunca apaga)."""
    family = FAMILIES[kind]
    for row in conn.execute(
        "SELECT id, kind FROM timeline_block_decisions WHERE project_id = ? AND block_id = ? AND superseded_at IS NULL",
        (project_id, block_id),
    ).fetchall():
        if FAMILIES[row["kind"]] == family:
            conn.execute(
                "UPDATE timeline_block_decisions SET superseded_at = ? WHERE id = ?", (now, row["id"])
            )
    decision_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO timeline_block_decisions (id, project_id, block_id, kind, value_us, note, actor, actor_kind, "
        "created_at, superseded_at, result_id, result_revision, result_sha256, review_state, block_duration_us, "
        "clip_duration_us, measure_sha256, content_sha256, params_json, cut_key) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (decision_id, project_id, block_id, kind, value_us, (note or "").strip() or None, actor, actor_kind, now,
         inputs.result_id, inputs.result_revision, inputs.result_sha256, inputs.review_state,
         inputs.block_duration_us, inputs.clip_duration_us, inputs.measure_sha256, inputs.content_sha256,
         json.dumps({"kind": kind, "value_us": value_us}, sort_keys=True), inputs.cut_key),
    )  # fmt: skip
    return decision_id
