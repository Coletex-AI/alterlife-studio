"""Propostas de um agente para os prompts: importar, comparar, aceitar campo a campo ou descartar.

O arquivo é só dados: nada nele é executado, nenhum comando é iniciado, nada é aprovado. Um arquivo inválido
(formato, projeto, prompt inexistente, campo desconhecido, revisão impossível) é recusado por inteiro, sem
gravar nada. Uma proposta válida fica pendente até o usuário aceitar os campos que quiser — isso cria uma
nova revisão do prompt em rascunho, com a proveniência da proposta — ou descartá-la.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from typing import Any

from pydantic import ValidationError

from ..domain.errors import InvalidOperation, NotFound
from ..domain.prompts import (
    ALL_FIELDS,
    FIELD_LABELS,
    PROPOSAL_FORMAT,
    PromptFields,
    PromptView,
    ProposalAccept,
    ProposalFileIn,
    ProposalImportResult,
    ProposalView,
)
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storyboard.queries import project_row
from .service import prompt_view_in, write_proposal_revision

MAX_PROPOSAL_BYTES = 2 * 1024 * 1024

_MESSAGES = {
    "extra_forbidden": "campo não permitido",
    "missing": "campo obrigatório ausente",
    "string_type": "deve ser texto",
    "int_type": "deve ser número inteiro",
    "int_parsing": "deve ser número inteiro",
    "int_from_float": "deve ser número inteiro (sem casas decimais)",
    "list_type": "deve ser uma lista",
    "model_type": "deve ser um objeto",
    "dict_type": "deve ser um objeto",
    "literal_error": f"formato não reconhecido (esperado: {PROPOSAL_FORMAT})",
}


def _where(loc: tuple) -> str:
    text = ""
    for part in loc:
        text += f"[{part}]" if isinstance(part, int) else (f".{part}" if text else str(part))
    return text or "arquivo"


def _describe(error: dict[str, Any]) -> str:
    kind = error.get("type", "")
    context = error.get("ctx") or {}
    if kind in _MESSAGES:
        message = _MESSAGES[kind]
    elif kind == "string_too_long":
        message = f"texto longo demais (máximo {context.get('max_length')} caracteres)"
    elif kind in ("too_short", "too_long"):
        message = "quantidade de itens fora do permitido"
    elif kind in ("greater_than_equal", "less_than_equal"):
        message = "valor fora do intervalo permitido"
    else:
        message = str(error.get("msg", "valor inválido")).removeprefix("Value error, ")
    return f"{_where(tuple(error.get('loc', ())))}: {message}"


def _reject(errors: list[str]) -> InvalidOperation:
    plural = "problemas" if len(errors) > 1 else "problema"
    return InvalidOperation(
        f"Proposta recusada ({len(errors)} {plural}); nada foi importado. Primeiro: {errors[0]}",
        code="invalid_proposal",
        errors=errors,
    )


def parse_proposal(raw: bytes) -> tuple[ProposalFileIn, str]:
    if len(raw) > MAX_PROPOSAL_BYTES:
        raise _reject([f"arquivo: maior que {MAX_PROPOSAL_BYTES // (1024 * 1024)} MB"])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _reject(["arquivo: não está em UTF-8"]) from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _reject([f"arquivo: não é um JSON válido (linha {exc.lineno}, coluna {exc.colno})"]) from None
    if not isinstance(data, dict):
        raise _reject(["arquivo: deve ser um objeto JSON"])
    try:
        return ProposalFileIn.model_validate(data), text
    except ValidationError as exc:
        raise _reject([_describe(error) for error in exc.errors()]) from None


SUPERSEDE_SQL = """
UPDATE prompt_proposals SET superseded_by = (
    SELECT n.id FROM prompt_proposals AS n
    WHERE n.prompt_id = prompt_proposals.prompt_id AND n.id != prompt_proposals.id
      AND n.status IN ('pending', 'accepted')
      AND (n.created_at > prompt_proposals.created_at
           OR (n.created_at = prompt_proposals.created_at AND n.rowid > prompt_proposals.rowid))
      AND NOT EXISTS (
          SELECT 1 FROM json_each(prompt_proposals.fields_json) AS k
          WHERE k.key NOT IN (SELECT j.key FROM json_each(n.fields_json) AS j)
      )
    ORDER BY n.created_at, n.rowid LIMIT 1
), superseded_at = ?
WHERE prompt_id = ? AND status = 'pending' AND superseded_by IS NULL
"""


def refresh_superseded(conn: sqlite3.Connection, prompt_id: str, now: str) -> list[str]:
    """Marca como superadas as propostas pendentes cujos campos todos uma proposta mais nova (pendente ou aceita)
    também propõe. Nada é apagado nem aplicado. Devolve as que acabaram de ser marcadas."""
    before = {
        r["id"]
        for r in conn.execute(
            "SELECT id FROM prompt_proposals WHERE prompt_id = ? AND superseded_by IS NOT NULL", (prompt_id,)
        )
    }
    conn.execute(SUPERSEDE_SQL, (now, prompt_id))
    conn.execute(
        "UPDATE prompt_proposals SET superseded_at = NULL WHERE prompt_id = ? AND superseded_by IS NULL",
        (prompt_id,),
    )
    return [
        r["id"]
        for r in conn.execute(
            "SELECT id FROM prompt_proposals WHERE prompt_id = ? AND superseded_by IS NOT NULL", (prompt_id,)
        )
        if r["id"] not in before
    ]


# ------------------------------------------------------------------ vistas


def _proposal_view(
    conn: sqlite3.Connection, row: sqlite3.Row, imports: dict[str, sqlite3.Row]
) -> ProposalView:
    prompt = conn.execute("SELECT * FROM prompts WHERE id = ?", (row["prompt_id"],)).fetchone()
    current = conn.execute(
        "SELECT snapshot_json FROM prompt_revisions WHERE prompt_id = ? AND revision = ?",
        (prompt["id"], prompt["revision"]),
    ).fetchone()
    current_fields = PromptFields(**json.loads(current["snapshot_json"])["fields"]).model_dump()
    proposed = json.loads(row["fields_json"])
    source = imports[row["import_id"]]
    return ProposalView(
        id=row["id"],
        import_id=row["import_id"],
        prompt_id=row["prompt_id"],
        block_id=prompt["block_id"],
        base_revision=row["base_revision"],
        current_revision=prompt["revision"],
        based_on_old_revision=row["base_revision"] != prompt["revision"],
        fields=proposed,
        differences=[
            name for name in ALL_FIELDS if name in proposed and proposed[name] != current_fields[name]
        ],
        rationale=row["rationale"],
        status=row["status"],
        resolved_revision=row["resolved_revision"],
        resolved_fields=json.loads(row["resolved_fields_json"]) if row["resolved_fields_json"] else None,
        resolved_by=row["resolved_by"],
        resolved_at=row["resolved_at"],
        superseded_by=row["superseded_by"],
        superseded_at=row["superseded_at"],
        agent=source["agent"],
        file_name=source["file_name"],
        imported_at=source["created_at"],
    )


def _imports(conn: sqlite3.Connection, project_id: str) -> dict[str, sqlite3.Row]:
    rows = conn.execute("SELECT * FROM prompt_proposal_imports WHERE project_id = ?", (project_id,))
    return {row["id"]: row for row in rows}


def list_proposals(db: Database, project_id: str, status: str | None = None) -> list[ProposalView]:
    with db.read() as conn:
        project_row(conn, project_id)
        imports = _imports(conn, project_id)
        query = "SELECT * FROM prompt_proposals WHERE project_id = ?"
        params: tuple = (project_id,)
        if status == "superseded":
            query += " AND status = 'pending' AND superseded_by IS NOT NULL"
        elif status == "pending":
            # Pendente = a proposta ATUAL de cada prompt; as superadas ficam no histórico (status "superseded").
            query += " AND status = 'pending' AND superseded_by IS NULL"
        elif status:
            query += " AND status = ?"
            params += (status,)
        rows = conn.execute(query + " ORDER BY created_at DESC, id", params).fetchall()
        return [_proposal_view(conn, row, imports) for row in rows]


# ------------------------------------------------------------------ importar


def import_prompt_proposal(
    db: Database, project_id: str, raw: bytes, file_name: str | None = None, actor: str = "revisor local"
) -> ProposalImportResult:
    """import_prompt_proposal do plano: guarda as propostas em rascunho, sem aplicar nem aprovar nada."""
    proposal, text = parse_proposal(raw)
    digest = hashlib.sha256(raw).hexdigest()
    with db.transaction() as conn:
        project = project_row(conn, project_id)
        errors: list[str] = []
        if proposal.project_id != project_id:
            errors.append(f"project_id: a proposta é de outro projeto ({proposal.project_id})")
        for index, item in enumerate(proposal.proposals):
            prompt = conn.execute(
                "SELECT * FROM prompts WHERE id = ? AND project_id = ?", (item.prompt_id, project_id)
            ).fetchone()
            if prompt is None:
                errors.append(
                    f"proposals[{index}].prompt_id: prompt inexistente neste projeto ({item.prompt_id})"
                )
            elif item.base_revision > prompt["revision"]:
                errors.append(
                    f"proposals[{index}].base_revision: o prompt só tem até a revisão {prompt['revision']} "
                    f"(a proposta diz {item.base_revision})"
                )
        if errors:
            raise _reject(errors)
        existing = conn.execute(
            "SELECT id FROM prompt_proposal_imports WHERE project_id = ? AND sha256 = ?", (project_id, digest)
        ).fetchone()
        if existing is not None:
            imports = _imports(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM prompt_proposals WHERE import_id = ? ORDER BY rowid", (existing["id"],)
            ).fetchall()
            return ProposalImportResult(
                import_id=existing["id"],
                created=False,
                agent=imports[existing["id"]]["agent"],
                proposals=[_proposal_view(conn, row, imports) for row in rows],
            )
        import_id = str(uuid.uuid4())
        now = utc_now()
        agent = (proposal.agent or "").strip() or None
        conn.execute(
            "INSERT INTO prompt_proposal_imports (id, project_id, file_name, sha256, agent, notes, content_json, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (import_id, project_id, file_name, digest, agent, proposal.notes, text, actor, now),
        )
        for item in proposal.proposals:
            conn.execute(
                "INSERT INTO prompt_proposals (id, import_id, project_id, prompt_id, base_revision, fields_json, "
                "rationale, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
                (
                    str(uuid.uuid4()),
                    import_id,
                    project_id,
                    item.prompt_id,
                    item.base_revision,
                    dumps(item.fields.changed_fields()),
                    item.rationale,
                    now,
                ),
            )
        who = f" de {agent}" if agent else ""
        superseded: list[str] = []
        for prompt_id in dict.fromkeys(item.prompt_id for item in proposal.proposals):
            superseded += refresh_superseded(conn, prompt_id, now)
        record_history(
            conn,
            project_id,
            "prompt_proposals_imported",
            f"Proposta{who} importada para {len(proposal.proposals)} prompt(s): fica pendente; nada foi aplicado "
            "nem aprovado."
            + (
                f" {len(superseded)} proposta(s) anterior(es) ficaram superadas por ela (continuam no histórico)."
                if superseded
                else ""
            ),
            actor,
            details={"import_id": import_id, "file_name": file_name, "sha256": digest, "superseded": superseded},
            now=now,
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project["id"]))
        imports = _imports(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM prompt_proposals WHERE import_id = ? ORDER BY rowid", (import_id,)
        ).fetchall()
        return ProposalImportResult(
            import_id=import_id,
            created=True,
            agent=agent,
            proposals=[_proposal_view(conn, row, imports) for row in rows],
        )


# ------------------------------------------------------------------ aceitar ou descartar


def _pending(conn: sqlite3.Connection, proposal_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM prompt_proposals WHERE id = ?", (proposal_id,)).fetchone()
    if row is None:
        raise NotFound("Proposta não encontrada.", proposal_id=proposal_id)
    if row["status"] != "pending":
        word = "aceita" if row["status"] == "accepted" else "descartada"
        raise InvalidOperation(f"Esta proposta já foi {word}.", code="proposal_resolved")
    return row


def _current(conn: sqlite3.Connection, proposal_id: str) -> sqlite3.Row:
    """Pendente e não superada: só a proposta atual pode ser aceita."""
    row = _pending(conn, proposal_id)
    if row["superseded_by"]:
        raise InvalidOperation(
            f"Esta proposta foi superada pela {row['superseded_by'][:8]}, mais nova, que propõe os mesmos campos. "
            "Ela continua no histórico; decida a proposta atual.",
            code="proposal_superseded",
            superseded_by=row["superseded_by"],
        )
    return row


def accept_proposal(
    db: Database, proposal_id: str, data: ProposalAccept, actor: str = "revisor local"
) -> PromptView:
    """Aceita os campos escolhidos: nova revisão do prompt em rascunho (nunca aprovada)."""
    with db.transaction() as conn:
        row = _current(conn, proposal_id)
        proposed = json.loads(row["fields_json"])
        not_proposed = [name for name in data.fields if name not in proposed]
        if not_proposed:
            raise InvalidOperation(
                "A proposta não traz: "
                + ", ".join(FIELD_LABELS[name].lower() for name in not_proposed)
                + ".",
                code="field_not_proposed",
            )
        source = conn.execute(
            "SELECT * FROM prompt_proposal_imports WHERE id = ?", (row["import_id"],)
        ).fetchone()
        agent = source["agent"] or "agente"
        revision, changed = write_proposal_revision(
            conn,
            row["prompt_id"],
            data.expected_prompt_revision,
            {name: proposed[name] for name in data.fields},
            provenance={
                "method": "agent_proposal",
                "proposal_id": proposal_id,
                "import_id": row["import_id"],
                "agent": source["agent"],
                "file_name": source["file_name"],
                "base_revision": row["base_revision"],
                "accepted_fields": data.fields,
            },
            actor=actor,
            note=f"proposta de {agent} aceita por {actor}",
        )
        now = utc_now()
        conn.execute(
            "UPDATE prompt_proposals SET status = 'accepted', resolved_revision = ?, resolved_fields_json = ?, "
            "resolved_by = ?, resolved_at = ? WHERE id = ?",
            (revision, dumps(data.fields), actor, now, proposal_id),
        )
        refresh_superseded(conn, row["prompt_id"], now)
        view = prompt_view_in(conn, row["prompt_id"])
        position = view.dependencies.block_position
        if changed:
            summary = (
                f"Proposta de {agent} aceita no prompt do bloco {position:02d} ("
                + ", ".join(FIELD_LABELS[name].lower() for name in changed)
                + f"): revisão {revision} em rascunho, sem aprovação."
            )
        else:
            summary = (
                f"Proposta de {agent} aceita no prompt do bloco {position:02d} sem diferenças: nada mudou."
            )
        record_history(
            conn,
            view.project_id,
            "prompt_proposal_accepted",
            summary,
            actor,
            subject_type="prompt",
            subject_id=row["prompt_id"],
            subject_revision=revision,
            details={"proposal_id": proposal_id, "fields": data.fields, "changed": changed},
            now=now,
        )
        return view


def discard_proposal(db: Database, proposal_id: str, actor: str = "revisor local") -> ProposalView:
    with db.transaction() as conn:
        row = _pending(conn, proposal_id)
        now = utc_now()
        conn.execute(
            "UPDATE prompt_proposals SET status = 'discarded', resolved_by = ?, resolved_at = ? WHERE id = ?",
            (actor, now, proposal_id),
        )
        view = prompt_view_in(conn, row["prompt_id"])
        record_history(
            conn,
            view.project_id,
            "prompt_proposal_discarded",
            f"Proposta para o prompt do bloco {view.dependencies.block_position:02d} descartada (fica no histórico).",
            actor,
            subject_type="prompt",
            subject_id=row["prompt_id"],
            details={"proposal_id": proposal_id},
            now=now,
        )
        imports = _imports(conn, view.project_id)
        return _proposal_view(
            conn,
            conn.execute("SELECT * FROM prompt_proposals WHERE id = ?", (proposal_id,)).fetchone(),
            imports,
        )
