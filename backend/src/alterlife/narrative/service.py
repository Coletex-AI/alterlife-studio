"""Leitura narrativa: receber a proposta do agente (MCP ou arquivo), validar evidências, aceitar em grupo e mostrar.

Regras:
- A proposta não muda storyboard, Biblioteca nem prompts (isso é a próxima entrega, a partir da leitura aceita).
- Bloco, frame ou fala de outro projeto (ou inexistente) é recusado; nada é gravado pela metade.
- "observado" precisa de frame como evidência e "dito" precisa de fala; pelo MCP, o frame precisa ter sido recebido
  por get_frame na mesma sessão.
- O mesmo documento reenviado não duplica.
- Aceitar registra quem decidiu e se foi usuário ou agente; a autoria da leitura (o agente) fica separada.
- Contexto da história: aceito POR MUDANÇA (``context_merge``). O que a leitura não informa fica; substituir ou
  remover só com a mudança escolhida explicitamente. Uma leitura de poucas cenas não estreita o contexto sozinha.
- Resposta a um pacote de análise: a versão é conferida também no aceite; cena que mudou depois do pacote só é
  aceita com confirmação explícita.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from collections.abc import Mapping

from pydantic import ValidationError

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.narrative import (
    BlockReading,
    BlockReadingEntry,
    Claim,
    ContextPlan,
    NarrativeAccept,
    NarrativeImportResult,
    NarrativeProposalView,
    NarrativeReadingDoc,
    NarrativeView,
    OtherShotEvidence,
    StoryContext,
)
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.queries import project_row
from . import context_merge

ACTOR_KINDS = ("human", "agent")


def context_version_of(acc: sqlite3.Row) -> str:
    """Versão do contexto aceito por uma linha de aceite do contexto (antes da 0018: o id da leitura)."""
    if acc["context_json"] is not None:
        return f"{acc['proposal_id']}#{acc['id']}"
    return acc["proposal_id"]


def current_context(conn: sqlite3.Connection, project_id: str) -> tuple[StoryContext | None, str | None]:
    """O contexto aceito agora e a sua versão (o aceite de contexto mais recente)."""
    acc = conn.execute(
        "SELECT * FROM narrative_acceptances WHERE project_id = ? AND block_id IS NULL ORDER BY id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    if acc is None:
        return None, None
    if acc["context_json"] is not None:
        return StoryContext.model_validate_json(acc["context_json"]), context_version_of(acc)
    doc = conn.execute("SELECT document_json FROM narrative_proposals WHERE id = ?", (acc["proposal_id"],)).fetchone()
    ctx = NarrativeReadingDoc.model_validate_json(doc["document_json"]).context if doc else None
    return ctx, context_version_of(acc)


def parse_document(raw: bytes) -> NarrativeReadingDoc:
    """Arquivo JSON devolvido pelo agente (caminho sem MCP)."""
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidOperation(f"O arquivo não é um JSON válido: {exc}", code="invalid_json") from exc
    try:
        return NarrativeReadingDoc.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ()))
        raise InvalidOperation(
            f"O arquivo não segue o formato da leitura narrativa ({where}: {first.get('msg')}).",
            code="invalid_document",
        ) from exc


def _blocks(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, title, source_start_us, source_end_us FROM storyboard_blocks "
        "WHERE project_id = ? AND deleted = 0 ORDER BY source_start_us, id",
        (project_id,),
    ).fetchall()


def _claims(reading: BlockReading) -> list[tuple[str, Claim]]:
    """Todas as afirmações de um bloco, com um rótulo legível para mensagens de erro."""
    out: list[tuple[str, Claim]] = []
    for name in (
        "setting",
        "action",
        "initial_state",
        "final_state",
        "narrative_function",
        "atmosphere",
        "audience_effect",
    ):
        claim = getattr(reading, name)
        if claim is not None:
            out.append((name, claim))
    out += [(f"objects[{i}]", c) for i, c in enumerate(reading.objects)]
    for i, character in enumerate(reading.characters):
        for name in ("appearance", "emotion", "intention", "change"):
            claim = getattr(character, name)
            if claim is not None:
                out.append((f"characters[{i}:{character.name}].{name}", claim))
        out += [
            (f"characters[{i}:{character.name}].behavior[{j}]", c) for j, c in enumerate(character.behavior)
        ]
    return out


CLAIM_LABELS = {
    "setting": "Onde",
    "action": "O que acontece",
    "initial_state": "Começa",
    "final_state": "Termina",
    "narrative_function": "Função na história",
    "atmosphere": "Atmosfera",
    "audience_effect": "Efeito no público",
}
PERSON_LABELS = {
    "appearance": "Aparência",
    "emotion": "Emoção",
    "intention": "Intenção",
    "behavior": "Comportamento",
    "change": "Mudança",
}


def _labeled_claims(reading: BlockReading) -> list[tuple[str, Claim]]:
    """As afirmações de um bloco com o rótulo que a página História mostra (na mesma ordem da tela)."""
    out: list[tuple[str, Claim]] = []
    for name in ("setting", "action", "initial_state", "final_state"):
        claim = getattr(reading, name)
        if claim is not None:
            out.append((CLAIM_LABELS[name], claim))
    out += [(f"Objeto “{o.name}”" if o.name else "Objeto", o) for o in reading.objects]
    for name in ("narrative_function", "atmosphere", "audience_effect"):
        claim = getattr(reading, name)
        if claim is not None:
            out.append((CLAIM_LABELS[name], claim))
    for person in reading.characters:
        for name in ("appearance", "emotion", "intention"):
            claim = getattr(person, name)
            if claim is not None:
                out.append((f"{person.name} · {PERSON_LABELS[name]}", claim))
        out += [(f"{person.name} · {PERSON_LABELS['behavior']}", b) for b in person.behavior]
        if person.change is not None:
            out.append((f"{person.name} · {PERSON_LABELS['change']}", person.change))
    return out


def shot_marks(conn: sqlite3.Connection, project_id: str, snapshot: dict | None = None,
               current: dict[str, dict] | None = None) -> dict[str, dict]:  # fmt: skip
    """Frames provavelmente do outro lado do corte de imagem: {frame_id: {block_id, position, time, mark}}.

    A referência é o corte visual atual (vale para leituras pelo MCP, por arquivo e aceitas). Numa resposta a pacote,
    a marca que o pacote entregou também vale (foi o que quem leu recebeu), mesmo que o limite tenha mudado depois.
    """
    from .analysis_package import current_shot_marks

    marks = dict(current if current is not None else current_shot_marks(conn, project_id))
    for f in (snapshot or {}).get("frames", []):
        if f.get("outro_plano"):
            marks.setdefault(f["frame_id"], {"block_id": f["block_id"], "position": f["position"], "time": f["time"], "mark": f["outro_plano"]})
    return marks


def _reading_other_shot(reading: BlockReading, marks: dict[str, dict]) -> list[OtherShotEvidence]:
    out: list[OtherShotEvidence] = []
    for label, claim in _labeled_claims(reading):
        for fid in claim.evidence.frame_ids:
            frame = marks.get(fid)
            if frame is None or frame["block_id"] != reading.block_id:
                continue
            out.append(
                OtherShotEvidence(
                    block_id=reading.block_id, position=frame["position"], field=label, basis=claim.basis,
                    text=claim.text, frame_id=fid, time=frame["time"], mark=frame["mark"],
                )
            )  # fmt: skip
    return out


def other_shot_evidence(doc: NarrativeReadingDoc, marks: dict[str, dict]) -> list[OtherShotEvidence]:
    """Afirmações que usam como evidência um frame provavelmente do plano vizinho.

    A marca é provável (o corte de imagem não coincide com o limite da cena): a afirmação pode estar certa, por
    exemplo ao descrever a transição. Por isso é aviso na revisão, nunca recusa.
    """
    if not marks:
        return []
    return [x for reading in doc.blocks for x in _reading_other_shot(reading, marks)]


def _validate(
    conn: sqlite3.Connection,
    project_id: str,
    doc: NarrativeReadingDoc,
    received_frames: Mapping[str, object] | None,
    package: dict | None = None,
) -> list[str]:
    """Recusa evidência alheia ou sem base; devolve avisos (o que não impede, mas o usuário deve ver).

    Com ``package`` (foto do pacote de análise), só vale o que estava no pacote: cenas, frames e falas.
    """
    if doc.project_id != project_id:
        raise InvalidOperation("A leitura é de outro projeto: nada foi gravado.", code="other_project")
    if doc.context is None and not doc.blocks:
        raise InvalidOperation("A leitura está vazia (sem contexto e sem blocos).", code="empty_reading")
    if doc.base_proposal_id is not None:
        base = conn.execute(
            "SELECT status FROM narrative_proposals WHERE id = ? AND project_id = ?",
            (doc.base_proposal_id, project_id),
        ).fetchone()
        if base is None or base["status"] not in ("accepted", "partial"):
            raise InvalidOperation(
                "A leitura que esta diz corrigir não é uma leitura aceita deste projeto.", code="unknown_base"
            )
    blocks = {row["id"]: row for row in _blocks(conn, project_id)}
    in_package = {c["block_id"] for c in package["chosen"]} if package else None
    seen: set[str] = set()
    for reading in doc.blocks:
        if reading.block_id not in blocks:
            raise InvalidOperation(
                f"Bloco {reading.block_id} não existe neste projeto: nada foi gravado.", code="unknown_block"
            )
        if in_package is not None and reading.block_id not in in_package:
            raise InvalidOperation(
                f"O bloco {reading.block_id} não estava no pacote {package['code']}: nada foi gravado.",
                code="block_not_in_package",
            )
        if reading.block_id in seen:
            raise InvalidOperation(f"O bloco {reading.block_id} aparece duas vezes.", code="duplicate_block")
        seen.add(reading.block_id)
    for skipped in doc.skipped_blocks:
        if skipped.block_id not in blocks or (in_package is not None and skipped.block_id not in in_package):
            raise InvalidOperation(
                f"Bloco pulado {skipped.block_id} não é deste projeto ou não estava no pacote: nada foi gravado.",
                code="unknown_block",
            )
        if skipped.block_id in seen:
            raise InvalidOperation(
                f"O bloco {skipped.block_id} foi lido e também marcado como pulado.", code="duplicate_block"
            )
    if package is not None:
        received_frames = {f["frame_id"]: f for f in package["frames"]}
    package_segments = {s["segment_id"] for s in package["segments"]} if package else None
    frames_source = f"não estava no pacote {package['code']}" if package else "não foi recebido por get_frame nesta sessão"
    frames = {
        row["id"]: row["source_time_us"]
        for row in conn.execute(
            "SELECT id, source_time_us FROM assets WHERE project_id = ? AND kind = 'observed_frame'",
            (project_id,),
        )
    }
    segments = {
        row["id"]: (row["start_us"], row["end_us"])
        for row in conn.execute(
            "SELECT id, start_us, end_us FROM transcript_segments WHERE project_id = ? AND deleted = 0",
            (project_id,),
        )
    }
    problems: list[str] = []
    warnings: list[str] = []

    def check(where: str, claim: Claim, block: sqlite3.Row | None) -> None:
        for fid in claim.evidence.frame_ids:
            if fid not in frames:
                problems.append(f"{where}: frame {fid} não é deste projeto")
            elif received_frames is not None and fid not in received_frames:
                problems.append(f"{where}: frame {fid} {frames_source}")
            elif block is not None and not (block["source_start_us"] <= frames[fid] < block["source_end_us"]):
                warnings.append(f"{where}: o frame {fid} é de fora deste bloco")
        for sid in claim.evidence.segment_ids:
            if sid not in segments:
                problems.append(f"{where}: fala {sid} não é deste projeto")
            elif package_segments is not None and sid not in package_segments:
                problems.append(f"{where}: fala {sid} não estava no pacote {package['code']}")
        if claim.basis == "observado" and not claim.evidence.frame_ids:
            problems.append(f"{where}: “observado” precisa de frame como evidência (ou use “inferido”)")
        if claim.basis == "dito" and not claim.evidence.segment_ids:
            problems.append(f"{where}: “dito” precisa da fala como evidência")

    if doc.context is not None:
        for i, claim in enumerate(doc.context.main_events):
            check(f"contexto.main_events[{i}]", claim, None)
    for reading in doc.blocks:
        block = blocks[reading.block_id]
        label = f"bloco {reading.block_id[:8]}"
        for where, claim in _claims(reading):
            check(f"{label}.{where}", claim, block)
        for link in reading.dialogue:
            if link.segment_id not in segments:
                problems.append(f"{label}.dialogue: fala {link.segment_id} não é deste projeto")
                continue
            if package_segments is not None and link.segment_id not in package_segments:
                problems.append(f"{label}.dialogue: fala {link.segment_id} não estava no pacote {package['code']}")
                continue
            start, end = segments[link.segment_id]
            if end <= block["source_start_us"] or start >= block["source_end_us"]:
                warnings.append(f"{label}.dialogue: a fala {link.segment_id} é de fora deste bloco")
            if link.basis == "observado":
                problems.append(
                    f"{label}.dialogue: o locutor não é “observado” num frame; use “inferido” ou “dito”"
                )
    if problems:
        shown = "; ".join(problems[:8]) + (f"; e mais {len(problems) - 8}" if len(problems) > 8 else "")
        raise InvalidOperation(
            f"Leitura recusada, nada foi gravado: {shown}.", code="invalid_evidence", problems=problems
        )
    covered = len(seen)
    if package is not None:
        chosen = package["chosen"]
        skipped = {s.block_id for s in doc.skipped_blocks}
        missing = [c["position"] for c in chosen if c["block_id"] not in seen and c["block_id"] not in skipped]
        warnings.append(
            f"Cobertura do pacote {package['code']}: {covered} de {len(chosen)} cena(s) lida(s)"
            + (f", {len(skipped)} pulada(s) com motivo" if skipped else "")
            + (f", sem resposta: {', '.join(f'{p:02d}' for p in missing)}" if missing else "")
            + f". O projeto tem {len(blocks)} cenas; as outras não estavam no pacote."
        )
    elif covered < len(blocks):
        warnings.append(f"Cobertura parcial: {covered} de {len(blocks)} blocos lidos.")
    return warnings


def _row(conn: sqlite3.Connection, proposal_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM narrative_proposals WHERE id = ?", (proposal_id,)).fetchone()
    if row is None:
        raise NotFound("Proposta de leitura não encontrada.", proposal_id=proposal_id)
    return row


def _proposal_view(
    conn: sqlite3.Connection, row: sqlite3.Row, current_marks: dict[str, dict] | None = None
) -> NarrativeProposalView:
    from .analysis_package import coverage

    doc = NarrativeReadingDoc.model_validate_json(row["document_json"])
    keys = row.keys()
    package = None
    if "package_id" in keys and row["package_id"]:
        package = conn.execute(
            "SELECT code, snapshot_json FROM analysis_packages WHERE id = ?", (row["package_id"],)
        ).fetchone()
    accepted = conn.execute(
        "SELECT block_id FROM narrative_acceptances WHERE proposal_id = ?", (row["id"],)
    ).fetchall()
    decision = json.loads(row["context_decision_json"]) if row["context_decision_json"] else None
    context_accepted = decision is not None or any(r["block_id"] is None for r in accepted)
    plan = None
    if doc.context is not None and not context_accepted and row["status"] in ("pending", "partial"):
        plan = _context_plan(conn, row["project_id"], doc, package)
    accepted_ids = [r["block_id"] for r in accepted if r["block_id"] is not None]
    changes_now: list[str] = []
    old_blocks: list[str] = []
    if package is not None and row["status"] in ("pending", "partial"):
        from .analysis_package import version_changes

        snapshot = json.loads(package["snapshot_json"])
        found = version_changes(conn, row["project_id"], snapshot, own_proposal_id=row["id"])
        changes_now = [text for _b, text in found]
        touched = set().union(*(b for b, _t in found)) if found else set()
        stored = json.loads(row["version_warnings_json"]) if "version_warnings_json" in keys else []
        if any(w.startswith("a Biblioteca") for w in stored):
            touched |= {b.block_id for b in doc.blocks}
        old_blocks = [b.block_id for b in doc.blocks if b.block_id in touched and b.block_id not in accepted_ids]
    return NarrativeProposalView(
        id=row["id"],
        project_id=row["project_id"],
        agent=row["agent"],
        via=row["via"],
        status=row["status"],
        created_at=row["created_at"],
        has_context=doc.context is not None,
        block_ids=[b.block_id for b in doc.blocks],
        accepted_block_ids=accepted_ids,
        context_accepted=context_accepted,
        resolved_by=row["resolved_by"],
        resolved_actor_kind=row["resolved_actor_kind"],
        resolved_at=row["resolved_at"],
        warnings=json.loads(row["warnings_json"]),
        package_id=row["package_id"] if package else None,
        package_code=package["code"] if package else None,
        version_warnings=json.loads(row["version_warnings_json"]) if "version_warnings_json" in keys else [],
        package_coverage=coverage(json.loads(package["snapshot_json"]), doc) if package else None,
        version_changes_now=changes_now,
        old_version_blocks=old_blocks,
        context_plan=plan,
        context_decision=decision,
        other_shot_evidence=other_shot_evidence(
            doc,
            shot_marks(
                conn, row["project_id"], json.loads(package["snapshot_json"]) if package else None, current_marks
            ),
        ),
        resolution_note=row["resolution_note"] if "resolution_note" in keys else None,
        document=doc,
    )


def _context_plan(
    conn: sqlite3.Connection, project_id: str, doc: NarrativeReadingDoc, package: sqlite3.Row | None
) -> ContextPlan:
    current, version = current_context(conn, project_id)
    changes, kept = context_merge.plan_changes(current, doc.context)
    total = len(_blocks(conn, project_id))
    read = len(doc.blocks)
    partial = read < total
    notes: list[str] = []
    if partial:
        source = f"o pacote {package['code']}" if package is not None else "esta leitura"
        notes.append(
            f"Leitura parcial: {source} cobre {read} de {total} cenas. O contexto aceito vale para a história "
            "inteira: substituições e remoções começam desmarcadas."
        )
    if current is not None and kept:
        notes.append("Não informado pela leitura (fica como está): " + ", ".join(kept) + ".")
    if not changes:
        notes.append("A leitura não muda nada no contexto aceito.")
    return ContextPlan(
        base_version=version, changes=changes, kept=kept, partial=partial, blocks_read=read,
        blocks_in_project=total, notes=notes,
    )  # fmt: skip


def import_reading(
    db: Database,
    project_id: str,
    doc: NarrativeReadingDoc,
    via: str,
    actor: str,
    received_frames: Mapping[str, object] | None = None,
    store: MediaStore | None = None,
) -> NarrativeImportResult:
    from .analysis_package import check_response, version_warnings

    if doc.context is not None and not doc.context.informed():
        doc = doc.model_copy(update={"context": None})  # contexto todo vazio = não informado
    # Campos novos só entram na impressão quando usados: documentos anteriores continuam com a mesma impressão.
    exclude: dict = {k: True for k in ("package_id", "skipped_blocks") if not getattr(doc, k)}
    if doc.context is not None:
        quiet = {k for k in ("remove", "remove_characters") if not getattr(doc.context, k)}
        if doc.context.synopsis is None:
            quiet.add("synopsis")
        if quiet:
            exclude["context"] = quiet
    canonical = doc.model_dump_json(exclude=exclude)
    fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    old_versions: list[str] = []
    if doc.package_id is not None and doc.project_id == project_id:
        with db.read() as conn:
            found = check_response(conn, project_id, doc)
        if found is not None and store is not None:
            old_versions = version_warnings(db, store, project_id, found[1])
    with db.transaction() as conn:
        project_row(conn, project_id)
        existing = conn.execute(
            "SELECT * FROM narrative_proposals WHERE project_id = ? AND fingerprint = ?",
            (project_id, fingerprint),
        ).fetchone()
        if existing is not None:
            return NarrativeImportResult(proposal=_proposal_view(conn, existing), created=False)
        if doc.project_id != project_id:
            raise InvalidOperation("A leitura é de outro projeto: nada foi gravado.", code="other_project")
        found = check_response(conn, project_id, doc)
        package = found[1] if found else None
        warnings = _validate(conn, project_id, doc, received_frames, package)
        proposal_id = str(uuid.uuid4())
        now = utc_now()
        conn.execute(
            "INSERT INTO narrative_proposals (id, project_id, fingerprint, agent, via, document_json, warnings_json, "
            "status, created_at, created_by, package_id, version_warnings_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)",
            (proposal_id, project_id, fingerprint, doc.agent, via, canonical, dumps(warnings), now, actor,
             doc.package_id if package else None, dumps(old_versions)),
        )  # fmt: skip
        what = ("contexto e " if doc.context else "") + f"{len(doc.blocks)} bloco(s)" + (
            f", pelo pacote {package['code']}" if package else ""
        )
        record_history(
            conn,
            project_id,
            "narrative_proposal_received",
            f"Leitura narrativa proposta por {doc.agent} ({what}). Nada foi aplicado: aguarda decisão.",
            actor,
            subject_type="narrative_proposal",
            subject_id=proposal_id,
            details={
                "via": via,
                "blocks": [b.block_id for b in doc.blocks],
                "context": doc.context is not None,
                "package_id": doc.package_id if package else None,
                "skipped": [s.block_id for s in doc.skipped_blocks],
                "version_warnings": old_versions,
            },
            now=now,
        )
        row = conn.execute("SELECT * FROM narrative_proposals WHERE id = ?", (proposal_id,)).fetchone()
        return NarrativeImportResult(proposal=_proposal_view(conn, row), created=True)


def accept_reading(
    db: Database, proposal_id: str, data: NarrativeAccept, actor: str, actor_kind: str
) -> NarrativeProposalView:
    """Aceite em grupo: blocos escolhidos e, para o contexto, só as mudanças escolhidas. Registra o tipo de ator.

    Contexto: sem ``context_changes`` entram só os acréscimos (nada é substituído nem apagado sem a chave da mudança).
    Com ``context_base`` diferente do contexto atual, nada é aplicado (409). Cena que mudou depois do pacote de
    análise exige ``confirm_old_version``.
    """
    if actor_kind not in ACTOR_KINDS:
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    with db.transaction() as conn:
        row = _row(conn, proposal_id)
        if row["status"] == "discarded":
            raise InvalidOperation("Esta proposta foi descartada.", code="proposal_discarded")
        view = _proposal_view(conn, row)
        wanted = list(dict.fromkeys(data.block_ids)) if data.block_ids is not None else view.block_ids
        unknown = [b for b in wanted if b not in view.block_ids]
        if unknown:
            raise InvalidOperation(
                "Bloco que não está nesta proposta.", code="block_not_in_proposal", blocks=unknown
            )
        alive = {r["id"] for r in _blocks(conn, row["project_id"])}
        gone = [b for b in wanted if b not in alive]
        if gone:
            raise InvalidOperation(
                "Um bloco desta proposta não existe mais (foi unido a outro): escolha os outros ou peça nova leitura.",
                code="block_removed",
                blocks=gone,
            )
        todo = [b for b in wanted if b not in view.accepted_block_ids]
        old = [b for b in todo if b in view.old_version_blocks]
        if old and not data.confirm_old_version:
            raise InvalidOperation(
                f"Baseada em versão antiga: depois do pacote {view.package_code}, "
                + "; ".join(view.version_changes_now or view.version_warnings)
                + ". Confira a cena atual e confirme para aceitar mesmo assim.",
                code="old_version_confirmation_required",
                blocks=old,
            )
        plan = view.context_plan
        context = data.include_context and plan is not None
        applied: list[str] = []
        declined: list[str] = []
        merged = None
        if context:
            current, version = current_context(conn, row["project_id"])
            if data.context_base is not None and data.context_base != (version or ""):
                raise RevisionConflict(
                    "O contexto aceito da história mudou depois que esta leitura foi aberta: nada foi aplicado. "
                    "Recarregue e reveja as mudanças do contexto.",
                    code="context_changed",
                )
            keys = {c.key for c in plan.changes}
            chosen = (
                set(data.context_changes)
                if data.context_changes is not None
                else {c.key for c in plan.changes if c.kind == "add"}
            )
            strange = sorted(chosen - keys)
            if strange:
                raise InvalidOperation(
                    "Mudança de contexto que esta leitura não propõe (ou que já não se aplica): recarregue.",
                    code="unknown_context_change",
                    changes=strange,
                )
            applied = [c.key for c in plan.changes if c.key in chosen]
            declined = [c.key for c in plan.changes if c.key not in chosen]
            if applied:
                merged = context_merge.apply_changes(current, view.document.context, set(applied))
        if not todo and not context:
            raise InvalidOperation("Nada novo para aceitar nesta proposta.", code="nothing_to_accept")
        now = utc_now()
        labels = {c.key: f"{c.label} ({_KIND_PT[c.kind]})" for c in (plan.changes if plan else [])}
        if merged is not None:
            conn.execute(
                "INSERT INTO narrative_acceptances (proposal_id, project_id, block_id, accepted_at, accepted_by, "
                "actor_kind, note, context_json, context_changes_json) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?)",
                (proposal_id, row["project_id"], now, actor, actor_kind, data.note,
                 merged.model_dump_json(), dumps({"applied": applied, "declined": declined})),
            )  # fmt: skip
        if context:
            conn.execute(
                "UPDATE narrative_proposals SET context_decision_json = ? WHERE id = ?",
                (dumps({"applied": [labels[k] for k in applied], "declined": [labels[k] for k in declined],
                        "by": actor, "actor_kind": actor_kind, "at": now}), proposal_id),
            )  # fmt: skip
        for block_id in todo:
            conn.execute(
                "INSERT INTO narrative_acceptances (proposal_id, project_id, block_id, accepted_at, accepted_by, "
                "actor_kind, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (proposal_id, row["project_id"], block_id, now, actor, actor_kind, data.note),
            )
        done = set(view.accepted_block_ids) | set(todo)
        complete = done == set(view.block_ids) and (not view.has_context or view.context_accepted or context)
        conn.execute(
            "UPDATE narrative_proposals SET status = ?, resolved_at = ?, resolved_by = ?, resolved_actor_kind = ? "
            "WHERE id = ?",
            ("accepted" if complete else "partial", now, actor, actor_kind, proposal_id),
        )
        who = "agente" if actor_kind == "agent" else "usuário"
        what_ctx = ""
        if context:
            what_ctx = (
                f"contexto: {len(applied)} mudança(s) aplicada(s), {len(declined)} recusada(s); "
                if plan.changes
                else "contexto sem mudanças; "
            )
        record_history(
            conn,
            row["project_id"],
            "narrative_accepted",
            f"Leitura de {row['agent']} aceita por {actor} ({who}): {what_ctx}{len(todo)} bloco(s)."
            + (" Cena(s) que mudaram depois do pacote aceitas com confirmação." if old else ""),
            actor,
            subject_type="narrative_proposal",
            subject_id=proposal_id,
            details={
                "blocks": todo,
                "context": context,
                "context_applied": [labels[k] for k in applied],
                "context_declined": [labels[k] for k in declined],
                "old_version_confirmed": old,
                "actor_kind": actor_kind,
                "author": row["agent"],
            },
            now=now,
        )
        return _proposal_view(conn, _row(conn, proposal_id))


_KIND_PT = {"add": "acréscimo", "replace": "substituição", "remove": "remoção"}


def discard_reading(
    db: Database, proposal_id: str, actor: str, actor_kind: str, reason: str | None = None
) -> NarrativeProposalView:
    reason = (reason or "").strip() or None
    if actor_kind not in ACTOR_KINDS:
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    with db.transaction() as conn:
        row = _row(conn, proposal_id)
        if row["status"] != "pending":
            raise InvalidOperation(
                "Só proposta ainda não aceita pode ser descartada (o que foi aceito fica no histórico).",
                code="proposal_not_pending",
            )
        now = utc_now()
        conn.execute(
            "UPDATE narrative_proposals SET status = 'discarded', resolved_at = ?, resolved_by = ?, "
            "resolved_actor_kind = ?, resolution_note = ? WHERE id = ?",
            (now, actor, actor_kind, reason, proposal_id),
        )
        record_history(
            conn,
            row["project_id"],
            "narrative_discarded",
            f"Leitura de {row['agent']} descartada por {actor}." + (f" Motivo: {reason}" if reason else ""),
            actor,
            subject_type="narrative_proposal",
            subject_id=proposal_id,
            details={"actor_kind": actor_kind, "reason": reason},
            now=now,
        )
        return _proposal_view(conn, _row(conn, proposal_id))


def narrative_view(db: Database, project_id: str) -> NarrativeView:
    with db.read() as conn:
        project_row(conn, project_id)
        blocks = _blocks(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM narrative_proposals WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
        from .analysis_package import current_shot_marks

        marks = current_shot_marks(conn, project_id)  # uma vez por vista: vale para todas as leituras
        proposals = [_proposal_view(conn, r, marks) for r in rows]
        by_id = {p.id: p for p in proposals}
        latest: dict[str | None, sqlite3.Row] = {}
        history: dict[str | None, list[sqlite3.Row]] = {}
        for acc in conn.execute(
            "SELECT * FROM narrative_acceptances WHERE project_id = ? ORDER BY id", (project_id,)
        ):
            latest[acc["block_id"]] = acc
            history.setdefault(acc["block_id"], []).append(acc)
    pending = [p for p in proposals if p.status in ("pending", "partial")]
    # Proposta pendente que ficou para trás: um bloco dela já tem leitura aceita (de outra proposta) mais nova.
    for p in pending:
        p.stale_blocks = [
            b
            for b in p.block_ids
            if b not in p.accepted_block_ids
            and b in latest
            and latest[b]["proposal_id"] != p.id
            and latest[b]["accepted_at"] > p.created_at
        ]
    entries: list[BlockReadingEntry] = []
    for position, block in enumerate(blocks, start=1):
        acc = latest.get(block["id"])
        reading = None
        if acc is not None:
            doc = by_id[acc["proposal_id"]].document
            reading = next((b for b in doc.blocks if b.block_id == block["id"]), None)
        entries.append(
            BlockReadingEntry(
                block_id=block["id"],
                position=position,
                current_title=block["title"],
                start_us=block["source_start_us"],
                end_us=block["source_end_us"],
                reading=reading,
                proposal_id=acc["proposal_id"] if acc else None,
                agent=by_id[acc["proposal_id"]].agent if acc else None,
                accepted_by=acc["accepted_by"] if acc else None,
                accepted_actor_kind=acc["actor_kind"] if acc else None,
                pending_proposals=sum(
                    1
                    for p in pending
                    if block["id"] in p.block_ids and block["id"] not in p.accepted_block_ids
                ),
                versions=len(history.get(block["id"], [])),
                previous_proposal_id=(
                    history[block["id"]][-2]["proposal_id"] if len(history.get(block["id"], [])) > 1 else None
                ),
                other_shot_evidence=_reading_other_shot(reading, marks) if reading is not None else [],
            )
        )
    context: StoryContext | None = None
    ctx = latest.get(None)
    if ctx is not None:
        if ctx["context_json"] is not None:
            context = StoryContext.model_validate_json(ctx["context_json"])
        else:
            context = by_id[ctx["proposal_id"]].document.context
    sources = []
    for acc in history.get(None, []):
        changes = json.loads(acc["context_changes_json"]) if acc["context_changes_json"] else None
        sources.append({
            "proposal_id": acc["proposal_id"], "agent": by_id[acc["proposal_id"]].agent,
            "accepted_by": acc["accepted_by"], "actor_kind": acc["actor_kind"], "accepted_at": acc["accepted_at"],
            "mode": "mudanças escolhidas" if changes is not None else "contexto inteiro (antes da revisão por mudança)",
            "applied": len(changes["applied"]) if changes else None,
        })  # fmt: skip
    with_reading = sum(1 for e in entries if e.reading is not None)
    pending_blocks = sum(1 for e in entries if e.reading is None and e.pending_proposals)
    return NarrativeView(
        project_id=project_id,
        context=context,
        context_proposal_id=ctx["proposal_id"] if ctx else None,
        context_version=context_version_of(ctx) if ctx else None,
        context_sources=sources,
        context_agent=by_id[ctx["proposal_id"]].agent if ctx else None,
        context_accepted_by=ctx["accepted_by"] if ctx else None,
        blocks=entries,
        coverage={
            "blocos": len(entries),
            "com_leitura": with_reading,
            "pendentes": pending_blocks,
            "sem_leitura": len(entries) - with_reading - pending_blocks,
            # Leituras esperando decisão, inclusive de cenas que já têm leitura aceita (nova revisão).
            "leituras_aguardando": len(pending),
            "blocos_aguardando": sum(1 for e in entries if e.pending_proposals),
        },
        proposals=proposals,
    )
