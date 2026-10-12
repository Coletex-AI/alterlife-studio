"""Fila sequencial de imagens no Flow pela extensão adaptada (complemento da etapa 5).

Fluxo: a pessoa escolhe cenas com prompt aprovado → confere as referências de cada uma (miniaturas, nomes e
problemas) → cria a fila (uma exportação de imagem da etapa 5 por baixo) → **inicia** → a extensão pede a próxima
tarefa, anexa as referências, confirma o que anexou, avisa antes de clicar em Criar, espera a geração e manda ao
estúdio só o que comprovadamente veio daquele envio. Os arquivos entram como resultados "a revisar".

Garantias:
- Antes de cada envio o item é conferido de novo (prompt na mesma revisão e aprovado, referências presentes e com o
  mesmo conteúdo). Se mudou, o item fica bloqueado; o pedido não é adaptado em silêncio.
- O que ainda não foi enviado (``claimed``/``attaching``/``ready_to_send``) é separado do que foi ou pode ter sido
  (a partir de ``sending``). Depois de ``sending`` nada é reenviado sozinho: se a extensão reinicia, ela recebe
  ``verify`` (procurar o resultado) e, se não achar, a tentativa fica ``uncertain`` e a fila pausa para a pessoa
  decidir.
- Resultado só é ligado ao item quando a associação é comprovada: mídia nova (fora da linha de base), do mesmo texto,
  criada depois do envio e de um único pedido do Flow. Senão vira "escolha o item" (etapa 5).
- Falha de recuperação ou de importação não vira sucesso: a tentativa fica ``error`` com a etapa em que parou.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Any

from ..config import Settings
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.flow_capabilities import capability, split_for
from ..domain.flow_queue import (
    ATTEMPT_LABELS,
    CLAIM_STALE_SECONDS,
    FINAL,
    IN_FLIGHT,
    PRE_SEND,
    ROLE_LABELS,
    RUN_LABELS,
    TRANSPORT_LABELS,
    AttemptEvent,
    AttemptView,
    BridgeReference,
    BridgeTask,
    CandidateDecision,
    CandidateReport,
    DeliveredFile,
    EventAnswer,
    FlowCandidate,
    ItemAction,
    NextAction,
    PreflightItem,
    QueueReference,
    RunAction,
    RunCreate,
    RunItemView,
    RunView,
)
from ..domain.models import ReviewState
from ..domain.production import ExportedReference, FlowExportCreate
from ..domain.prompts import PromptDependencies, PromptFields
from ..library.images import inspect_image
from ..projects.service import resolve_file
from ..prompts.flow_refs import chosen_pairs, essential_lines, support_lines
from ..prompts.service import prompt_view_in, prompts_board
from ..prompts.template import assemble_for
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath
from . import bridge, flow

ACTIVE_RUN = ("ready", "running", "paused")
# Mídia criada até este tanto antes do envio ainda conta: o horário do envio vem do relógio do computador e o da
# mídia, do Flow. A proteção principal é a linha de base (mídias que já existiam antes do clique não contam).
CLOCK_SKEW = timedelta(minutes=2)


def prompt_key(text: str) -> str:
    """Hash do texto com os espaços normalizados: o editor do Flow pode juntar linhas ou espaços."""
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


def _parse(moment: str | None) -> datetime | None:
    if not moment:
        return None
    try:
        return datetime.fromisoformat(moment.replace("Z", "+00:00"))
    except ValueError:
        return None


# ------------------------------------------------------------------ referências e conferência


def _assets(conn: sqlite3.Connection, project_id: str) -> tuple[dict[str, sqlite3.Row], dict[str, str]]:
    roots = {
        r["id"]: r["package_root"]
        for r in conn.execute("SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,))
    }
    assets = {r["id"]: r for r in conn.execute("SELECT * FROM assets WHERE project_id = ?", (project_id,))}
    return assets, roots


def _asset_bytes(
    store: MediaStore, assets: dict[str, sqlite3.Row], roots: dict[str, str], asset_id: str
) -> bytes | None:
    row = assets.get(asset_id)
    if row is None:
        return None
    try:
        path = resolve_file(store, row, roots)
    except UnsafePath:
        return None
    return path.read_bytes() if path.is_file() else None


def _references(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, prompt: Any
) -> tuple[list[QueueReference], list[str], list[str]]:
    """Referências aprovadas do prompt (na revisão dele), com o arquivo conferido. Devolve (refs, problemas, avisos)."""
    assets, roots = _assets(conn, project_id)
    refs: list[QueueReference] = []
    problems: list[str] = []
    warnings: list[str] = []
    chosen, _ = chosen_pairs(prompt.dependencies)  # só as imagens escolhidas para o Flow (até 3)
    for cast in prompt.dependencies.cast:
        kind = str(cast.entity_kind.value if hasattr(cast.entity_kind, "value") else cast.entity_kind)
        mine = [ref for c, ref in chosen if c.entity_id == cast.entity_id and c.variant_id == cast.variant_id]
        label = ROLE_LABELS.get(kind, kind)
        variant = f" ({cast.variant_name})" if cast.variant_name else ""
        if not cast.references:
            if kind == "character":
                problems.append(
                    f"O personagem “{cast.entity_name}”{variant} não tem imagem de referência aprovada. Adicione e "
                    "aprove uma imagem na Biblioteca e aprove o prompt de novo."
                )
            else:
                warnings.append(
                    f"O {label} “{cast.entity_name}”{variant} vai só pela descrição (sem imagem)."
                )
        elif not mine:
            warnings.append(
                f"O {label} “{cast.entity_name}”{variant} vai só pela descrição nesta geração: as imagens dele ficam "
                "na Biblioteca (não estão entre as 3 escolhidas)."
            )
        for ref in mine:
            data = _asset_bytes(store, assets, roots, ref.asset_id)
            problem = None
            if data is None:
                problem = (
                    f"O arquivo da imagem de “{cast.entity_name}” sumiu da pasta do projeto. Envie a imagem de novo "
                    "na Biblioteca e aprove."
                )
            elif hashlib.sha256(data).hexdigest() != ref.sha256:
                problem = (
                    f"O arquivo da imagem de “{cast.entity_name}” mudou depois da aprovação. Confira e aprove de novo "
                    "na Biblioteca."
                )
            if problem:
                problems.append(problem)
            refs.append(
                QueueReference(
                    index=len(refs), reference_id=ref.reference_id, reference_revision=ref.reference_revision,
                    entity_id=cast.entity_id, entity_name=cast.entity_name, role=kind, role_label=label,
                    variant_name=cast.variant_name, caption=ref.caption, asset_id=ref.asset_id, sha256=ref.sha256,
                    file_ok=problem is None, problem=problem,
                )
            )  # fmt: skip
    # A fila envia IMAGENS: vale a capacidade de imagem do Flow; o resto da escolha é dito, não cortado em silêncio.
    image_cap = capability("image")
    sent, notes = split_for(image_cap, len(refs))
    if sent < len(refs):
        left_out = [r for r in refs[sent:]]
        warnings.extend(notes[:1])
        warnings.append("Ficaram fora deste pedido de imagem: " + "; ".join(f"{r.role_label} “{r.entity_name}”" for r in left_out) + ".")
        refs = refs[:sent]
    return refs, problems, warnings


def _preflight_entry(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, block: Any, prompt: Any
) -> PreflightItem:
    problems: list[str] = []
    warnings: list[str] = []
    refs: list[QueueReference] = []
    if prompt is None:
        problems.append("Sem prompt. Crie e aprove o prompt na página Prompts.")
    elif prompt.review.state == ReviewState.STALE:
        problems.append(
            "A aprovação do prompt ficou desatualizada (algo mudou depois). Revise e aprove de novo."
        )
    elif prompt.review.state != ReviewState.APPROVED:
        problems.append("O prompt ainda não foi aprovado. Aprove na página Prompts.")
    if prompt is not None:
        refs, ref_problems, warnings = _references(conn, store, project_id, prompt)
        problems += ref_problems
        if prompt.dependencies.composition_frame_id:
            warnings.append(
                "O frame do vídeo original é só guia de enquadramento: não vai ao Flow como identidade."
            )
    return PreflightItem(
        block_id=block.id, block_position=block.position, block_title=block.title,
        prompt_id=prompt.id if prompt else None, prompt_revision=prompt.revision if prompt else None,
        text=prompt.text if prompt else None, references=refs,
        composition_frame_asset_id=prompt.dependencies.composition_frame_id if prompt else None,
        ok=not problems, problems=problems, warnings=warnings,
    )  # fmt: skip


def preflight(db: Database, store: MediaStore, project_id: str, block_ids: list[str]) -> list[PreflightItem]:
    """O que cada cena vai enviar e o que impede. Não grava nada."""
    from ..projects.service import get_workspace

    ws = get_workspace(db, store, project_id)
    blocks = {b.id: b for b in ws.blocks}
    if unknown := set(block_ids) - set(blocks):
        raise InvalidOperation(
            "Bloco inexistente neste projeto.", code="unknown_block", blocks=sorted(unknown)
        )
    board = prompts_board(db, project_id)
    prompts = {e.block_id: e.prompt for e in board.entries}
    with db.read() as conn:
        return [
            _preflight_entry(conn, store, project_id, blocks[b], prompts.get(b))
            for b in sorted(set(block_ids), key=lambda b: blocks[b].position)
        ]


# ------------------------------------------------------------------ visão da fila


def _run_row(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM flow_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise NotFound("Fila não encontrada.", run_id=run_id)
    return row


def _export_code(conn: sqlite3.Connection, export_id: str) -> str:
    return conn.execute("SELECT code FROM flow_exports WHERE id = ?", (export_id,)).fetchone()[0]


def _stem(conn: sqlite3.Connection, export_id: str, item_code: str, number: int) -> str:
    return f"AL-{_export_code(conn, export_id)}-{item_code}_tentativa{number}"


def _attempt_view(conn: sqlite3.Connection, item: sqlite3.Row, row: sqlite3.Row) -> AttemptView:
    results = [
        r["result_id"]
        for r in conn.execute(
            "SELECT result_id FROM flow_attempt_media WHERE attempt_id = ? AND result_id IS NOT NULL ORDER BY ordinal",
            (row["id"],),
        )
    ]
    return AttemptView(
        id=row["id"], number=row["number"], file_stem=_stem(conn, item["export_id"], item["item_code"], row["number"]),
        state=row["state"], state_label=ATTEMPT_LABELS[row["state"]], may_have_spent=bool(row["may_have_spent"]),
        message=row["message"], stage=row["stage"], attached=json.loads(row["attached_json"] or "[]"),
        result_ids=results, updated_at=row["updated_at"],
    )  # fmt: skip


def _item_label(item: sqlite3.Row, last: AttemptView | None) -> str:
    if item["state"] == "skipped":
        return "pulado"
    if item["state"] == "blocked":
        return "bloqueado"
    if item["state"] == "retry":
        return "nova tentativa pedida"
    if last is None or last.state == "abandoned" and item["state"] == "waiting":
        return "na fila (nada enviado)"
    return last.state_label


def _actions(item: sqlite3.Row, last: AttemptView | None, attempts: int, max_attempts: int) -> list[str]:
    actions: list[str] = []
    if item["state"] in ("skipped", "blocked"):
        return actions
    if last is not None and (
        last.state == "uncertain" or last.state == "error" and last.may_have_spent or last.state in IN_FLIGHT
    ):
        # Pode ter gerado: procurar de novo no Flow, sem reenviar. Num envio em andamento, é a recuperação explícita
        # quando quem enviou sumiu (outra extensão ou o CDP passa a procurar; o antigo não consegue mais relatar).
        actions.append("verify")
    if (
        item["state"] == "finished"
        and last is not None
        and last.state in ("failed", "uncertain", "error", "needs_choice", "done")
        and attempts < max_attempts
    ):
        actions.append("retry")
    if last is None or last.state not in IN_FLIGHT:
        actions.append("skip")
    return actions


def _item_references(row: sqlite3.Row) -> list[QueueReference]:
    return [QueueReference(**r) for r in json.loads(row["references_json"])]


def _run_view(conn: sqlite3.Connection, run: sqlite3.Row) -> RunView:
    positions = flow._positions(conn, run["project_id"])
    items: list[RunItemView] = []
    for item in conn.execute(
        "SELECT * FROM flow_run_items WHERE run_id = ? ORDER BY position", (run["id"],)
    ).fetchall():
        export_item = flow._item(conn, item["export_id"], item["item_code"])
        block = conn.execute(
            "SELECT title FROM storyboard_blocks WHERE id = ?", (export_item["block_id"],)
        ).fetchone()
        attempt_rows = conn.execute(
            "SELECT * FROM flow_attempts WHERE run_item_id = ? ORDER BY number", (item["id"],)
        ).fetchall()
        attempts = [_attempt_view(conn, item, a) for a in attempt_rows]
        last = attempts[-1] if attempts else None
        counted = sum(1 for a in attempts if a.state != "abandoned")
        refs = (
            _item_references(attempt_rows[-1])
            if attempt_rows
            else [QueueReference(**r) for r in json.loads(item["references_json"] or "[]")]
        )
        items.append(
            RunItemView(
                id=item["id"], item_code=item["item_code"],
                file_prefix=f"AL-{_export_code(conn, item['export_id'])}-{item['item_code']}",
                block_id=export_item["block_id"], block_position=positions.get(export_item["block_id"]),
                block_title=block["title"] if block else "(bloco removido)", prompt_id=export_item["prompt_id"],
                prompt_revision=export_item["prompt_revision"], state=item["state"], label=_item_label(item, last),
                blocked_reason=item["blocked_reason"], references=refs, attempts=attempts,
                actions=_actions(item, last, counted, run["max_attempts"]),
            )
        )  # fmt: skip
    return RunView(
        id=run["id"], project_id=run["project_id"], export_id=run["export_id"],
        export_code=_export_code(conn, run["export_id"]), status=run["status"], status_label=RUN_LABELS[run["status"]],
        pause_reason=run["pause_reason"], max_attempts=run["max_attempts"], revision=run["revision"],
        transport=run["transport"], flow_project=run["flow_project"], items=items,
        created_at=run["created_at"], updated_at=run["updated_at"],
    )  # fmt: skip


def get_run(db: Database, run_id: str) -> RunView:
    with db.read() as conn:
        return _run_view(conn, _run_row(conn, run_id))


def current_run(db: Database, project_id: str) -> RunView | None:
    with db.read() as conn:
        flow._check_project(conn, project_id)
        row = conn.execute(
            "SELECT * FROM flow_runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        return _run_view(conn, row) if row else None


# ------------------------------------------------------------------ ações da pessoa


def create_run(db: Database, store: MediaStore, project_id: str, data: RunCreate, actor: str) -> RunView:
    """Confere tudo, cria a exportação de imagens (etapa 5) e a fila — pronta, sem enviar nada."""
    with db.read() as conn:
        active = conn.execute(
            "SELECT id FROM flow_runs WHERE status IN ('ready', 'running', 'paused') LIMIT 1"
        ).fetchone()
    if active:
        raise InvalidOperation(
            "Já existe uma fila aberta. Termine ou pare a fila atual antes de criar outra.", code="run_active"
        )
    checked = preflight(db, store, project_id, data.block_ids)
    blocked = [c for c in checked if not c.ok]
    if blocked:
        raise InvalidOperation(
            "Há cenas que não podem ir para o Flow: "
            + " ".join(f"Bloco {c.block_position:02d}: {' '.join(c.problems)}" for c in blocked),
            code="items_blocked",
            blocks=[c.block_id for c in blocked],
        )
    export = flow.create_flow_export(
        db, store, project_id, FlowExportCreate(media_kind="image", block_ids=data.block_ids), actor
    )
    refs = {c.block_id: c.references for c in checked}
    run_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO flow_runs (id, project_id, export_id, status, max_attempts, actor, created_at, updated_at) "
            "VALUES (?, ?, ?, 'ready', ?, ?, ?, ?)",
            (run_id, project_id, export.id, data.max_attempts, actor, now, now),
        )
        for position, item in enumerate(sorted(export.items, key=lambda i: i.block_position), start=1):
            conn.execute(
                "INSERT INTO flow_run_items (id, run_id, export_id, item_code, position, state, references_json) "
                "VALUES (?, ?, ?, ?, ?, 'waiting', ?)",
                (str(uuid.uuid4()), run_id, export.id, item.code, position,
                 dumps([r.model_dump(mode="json") for r in refs.get(item.block_id, [])])),
            )  # fmt: skip
        record_history(
            conn, project_id, "flow_run_created",
            f"Fila de imagens no Flow criada ({len(export.items)} cena(s), pacote {export.code}). Nada foi enviado; "
            "a fila só anda quando você iniciar.",
            actor, subject_type="flow_run", subject_id=run_id,
            details={"export_id": export.id, "max_attempts": data.max_attempts}, now=now,
        )  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


def _set_run(conn: sqlite3.Connection, run: sqlite3.Row, status: str, reason: str | None, now: str) -> None:
    conn.execute(
        "UPDATE flow_runs SET status = ?, pause_reason = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
        (status, reason, now, run["id"]),
    )


def run_action(db: Database, run_id: str, data: RunAction, actor: str) -> RunView:
    now = utc_now()
    with db.transaction() as conn:
        run = _run_row(conn, run_id)
        if run["revision"] != data.expected_revision:
            raise RevisionConflict(
                "A fila mudou desde que você a viu. Confira de novo.", current_revision=run["revision"]
            )
        status = run["status"]
        if data.action == "start":
            if status not in ("ready", "paused"):
                raise InvalidOperation(
                    f"A fila está {RUN_LABELS[status]}; não dá para iniciar.", code="run_state"
                )
            if not data.confirm_spend:
                raise InvalidOperation(
                    "Confirme que a fila pode gastar créditos do Flow antes de iniciar.", code="confirm_spend"
                )
            if data.transport is None or not data.flow_project:
                raise InvalidOperation(
                    "Escolha quem envia (a extensão ou o Chrome por CDP) e o projeto do Flow antes de iniciar.",
                    code="transport_required",
                )
            conn.execute(
                "UPDATE flow_runs SET transport = ?, flow_project = ? WHERE id = ?",
                (data.transport, data.flow_project.strip(), run_id),
            )
            _set_run(conn, run, "running", None, now)
            text = (
                f"Fila iniciada: {TRANSPORT_LABELS[data.transport]} pode enviar ao projeto do Flow "
                f"{data.flow_project.strip()} (gasta créditos)."
            )
        elif data.action == "pause":
            if status != "running":
                raise InvalidOperation(f"A fila está {RUN_LABELS[status]}.", code="run_state")
            _set_run(conn, run, "paused", "Pausada por você. O que já foi enviado ainda é recuperado.", now)
            text = "Fila pausada."
        else:
            if status in ("stopped", "done"):
                raise InvalidOperation(f"A fila já está {RUN_LABELS[status]}.", code="run_state")
            _set_run(conn, run, "stopped", "Parada por você.", now)
            _abandon_pre_send(conn, run_id, "Fila parada antes do envio: nada foi gasto.", now)
            text = "Fila parada. O que já tinha sido enviado ainda pode ser recuperado."
        record_history(
            conn, run["project_id"], f"flow_run_{data.action}", text, actor, subject_type="flow_run",
            subject_id=run_id, now=now,
        )  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


def _abandon_pre_send(conn: sqlite3.Connection, run_id: str, message: str, now: str) -> None:
    conn.execute(
        "UPDATE flow_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE state IN "
        "('claimed', 'attaching', 'ready_to_send') AND run_item_id IN (SELECT id FROM flow_run_items WHERE run_id = ?)",
        (message, now, run_id),
    )


def item_action(db: Database, run_id: str, item_id: str, data: ItemAction, actor: str) -> RunView:
    now = utc_now()
    with db.transaction() as conn:
        run = _run_row(conn, run_id)
        if run["revision"] != data.expected_revision:
            raise RevisionConflict(
                "A fila mudou desde que você a viu. Confira de novo.", current_revision=run["revision"]
            )
        item = conn.execute(
            "SELECT * FROM flow_run_items WHERE id = ? AND run_id = ?", (item_id, run_id)
        ).fetchone()
        if item is None:
            raise NotFound("Item não encontrado nesta fila.", item_id=item_id)
        view = next(i for i in _run_view(conn, run).items if i.id == item_id)
        if data.action not in view.actions:
            raise InvalidOperation(
                "Esta ação não vale para o item agora.", code="item_action", actions=view.actions
            )
        last = view.attempts[-1] if view.attempts else None
        if data.action == "retry":
            conn.execute("UPDATE flow_run_items SET state = 'retry' WHERE id = ?", (item_id,))
            if run["status"] == "done":
                _set_run(conn, run, "paused", "Nova tentativa pedida. Inicie a fila para enviar.", now)
            else:
                conn.execute(
                    "UPDATE flow_runs SET revision = revision + 1, updated_at = ? WHERE id = ?", (now, run_id)
                )
            text = f"Item {item['item_code']}: nova tentativa pedida (gasta créditos quando a fila andar)."
        elif data.action == "verify":
            assert last is not None
            conn.execute(
                "UPDATE flow_attempts SET state = 'sent', link_id = NULL, message = ?, updated_at = ? WHERE id = ?",
                ("Procurando de novo o resultado no Flow (não envia de novo).", now, last.id),
            )
            conn.execute("UPDATE flow_run_items SET state = 'waiting' WHERE id = ?", (item_id,))
            conn.execute(
                "UPDATE flow_runs SET revision = revision + 1, updated_at = ? WHERE id = ?", (now, run_id)
            )
            text = f"Item {item['item_code']}: procurar o resultado de novo no Flow (sem novo envio)."
        else:
            conn.execute("UPDATE flow_run_items SET state = 'skipped' WHERE id = ?", (item_id,))
            if last is not None and last.state in PRE_SEND:
                conn.execute(
                    "UPDATE flow_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE id = ?",
                    ("Item pulado antes do envio: nada foi gasto.", now, last.id),
                )
            conn.execute(
                "UPDATE flow_runs SET revision = revision + 1, updated_at = ? WHERE id = ?", (now, run_id)
            )
            text = f"Item {item['item_code']}: pulado."
        record_history(
            conn, run["project_id"], f"flow_run_item_{data.action}", text, actor, subject_type="flow_run",
            subject_id=run_id, details={"item_code": item["item_code"]}, now=now,
        )  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


# ------------------------------------------------------------------ protocolo da extensão


def _revalidate(
    conn: sqlite3.Connection, store: MediaStore, item: sqlite3.Row
) -> tuple[str | None, list[QueueReference]]:
    """Confere de novo, logo antes do envio. Devolve (motivo do bloqueio, referências atuais)."""
    run = _run_row(conn, item["run_id"])
    export_item = flow._item(conn, item["export_id"], item["item_code"])
    stale = flow._stale(conn, export_item, flow._positions(conn, run["project_id"]))
    if stale:
        return f"{stale} O pedido antigo não é adaptado: crie uma fila nova com o prompt aprovado.", []
    prompt = prompt_view_in(conn, export_item["prompt_id"])
    # A fila é de imagens: o texto exportado (e enviado) é o texto para imagem do prompt, como o pacote o escreve (linha
    # INPUTS pela ordem dos anexos, F2-25).
    text = _package_text(prompt.image_text, prompt.dependencies, export_item)
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != export_item["prompt_text_sha256"]:
        return "O texto do prompt mudou depois da exportação. Crie uma fila nova com o prompt aprovado.", []
    refs, problems, _ = _references(conn, store, run["project_id"], prompt)
    exported = [(r["reference_id"], r["reference_revision"], r["sha256"]) for r in
                json.loads(export_item["reference_versions_json"])]  # fmt: skip
    if [(r.reference_id, r.reference_revision, r.sha256) for r in refs] != exported:
        problems.append("As referências do prompt mudaram depois da exportação. Crie uma fila nova.")
    return (" ".join(problems) or None), refs


def _package_text(image_text: str, deps: PromptDependencies, export_item: sqlite3.Row) -> str:
    refs = [ExportedReference(**r) for r in json.loads(export_item["reference_versions_json"])]
    return flow.item_text(image_text, deps, [], refs, video_mode=None, frame=None, still=True)[0]


def _task(conn: sqlite3.Connection, attempt: sqlite3.Row) -> BridgeTask:
    item = conn.execute("SELECT * FROM flow_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    run = _run_row(conn, item["run_id"])
    export_item = flow._item(conn, item["export_id"], item["item_code"])
    prompt_text = conn.execute(
        "SELECT snapshot_json FROM prompt_revisions WHERE prompt_id = ? AND revision = ?",
        (export_item["prompt_id"], export_item["prompt_revision"]),
    ).fetchone()
    snapshot = json.loads(prompt_text["snapshot_json"])
    fields, deps = PromptFields(**snapshot["fields"]), PromptDependencies(**snapshot["dependencies"])
    # Mesmo texto da exportação de imagem (sem câmera nem falas), na revisão exata do pedido.
    text = _package_text(
        assemble_for(fields, deps, mode="image", essentials=essential_lines(deps, fields), notes=support_lines(deps)),
        deps,
        export_item,
    )
    refs = [QueueReference(**r) for r in json.loads(attempt["references_json"])]
    return BridgeTask(
        attempt_id=attempt["id"], run_id=run["id"], project_id=run["project_id"], export_id=item["export_id"],
        export_code=_export_code(conn, item["export_id"]), item_code=item["item_code"],
        block_id=export_item["block_id"], prompt_id=export_item["prompt_id"],
        prompt_revision=export_item["prompt_revision"], attempt_number=attempt["number"],
        file_stem=_stem(conn, item["export_id"], item["item_code"], attempt["number"]), text=text,
        references=[
            BridgeReference(
                index=r.index, entity_name=r.entity_name, role=r.role, variant_name=r.variant_name, sha256=r.sha256,
                url=f"/api/ponte/tentativas/{attempt['id']}/referencias/{r.index}",
            )
            for r in refs
        ],
        submitted_at=attempt["submitted_at"], flow_project=attempt["flow_project"],
        required_flow_project=run["flow_project"], baseline=json.loads(attempt["baseline_json"] or "[]"),
    )  # fmt: skip


def _pause(conn: sqlite3.Connection, run_id: str, reason: str, now: str) -> None:
    run = _run_row(conn, run_id)
    if run["status"] == "running":
        _set_run(conn, run, "paused", reason, now)


def link_transport(origin: str) -> str:
    """O consumidor do vínculo: o worker CDP interno ou uma extensão."""
    return "cdp" if origin.startswith("playwright-cdp://") else "extension"


def _consumer(conn: sqlite3.Connection, link_id: str) -> tuple[str, str | None]:
    """Transporte do vínculo e o projeto do Flow que ele tem aberto agora (último batimento)."""
    row = conn.execute("SELECT origin, status_json FROM bridge_links WHERE id = ?", (link_id,)).fetchone()
    if row is None:
        raise NotFound("Vínculo não encontrado.", link_id=link_id)
    state = json.loads(row["status_json"] or "{}")
    project = state.get("flow_project") if state.get("flow_open") else None
    return link_transport(row["origin"]), project


def _stale(moment: str | None, now: str) -> bool:
    before, current = _parse(moment), _parse(now)
    return before is None or current is None or (current - before).total_seconds() > CLAIM_STALE_SECONDS


def target_project(db: Database, link_id: str) -> str | None:
    """O projeto do Flow que este consumidor deve ter aberto agora, ou None se não há nada para ele.

    Um envio sem resultado que é dele (ou liberado por "Procurar de novo" numa fila do transporte dele) vem antes;
    depois, a fila em andamento do transporte dele. Nunca é "a primeira aba aberta".
    """
    with db.read() as conn:
        kind, _ = _consumer(conn, link_id)
        flying = conn.execute(
            "SELECT a.flow_project, a.link_id, r.transport FROM flow_attempts a JOIN flow_run_items i ON i.id = "
            "a.run_item_id JOIN flow_runs r ON r.id = i.run_id WHERE a.state IN ('sending', 'sent', 'generating', "
            "'retrieving', 'importing') ORDER BY a.created_at LIMIT 1"
        ).fetchone()
        if flying is not None:
            mine = (
                flying["link_id"] == link_id
                or flying["link_id"] is None
                and flying["transport"] in (None, kind)
            )
            return flying["flow_project"] if mine else None
        run = conn.execute(
            "SELECT transport, flow_project FROM flow_runs WHERE status = 'running' ORDER BY created_at LIMIT 1"
        ).fetchone()
    if run is None or run["transport"] != kind:
        return None
    return run["flow_project"]


def next_action(db: Database, store: MediaStore, link_id: str) -> NextAction:
    """A próxima coisa que este consumidor deve fazer. Nunca devolve um reenvio do que pode ter sido enviado.

    Só recebe envios o consumidor do transporte escolhido ao iniciar a fila, com o projeto do Flow escolhido aberto.
    Uma tentativa já enviada fica com quem a enviou; outro consumidor só procura por ela depois de a pessoa pedir
    "Procurar de novo" no estúdio (recuperação explícita).
    """
    now = utc_now()
    with db.transaction() as conn:
        refusal = bridge.role_refusal(conn, link_id, "flow")
        if refusal is not None:
            return NextAction(action="wait", reason=refusal)
        kind, seen_project = _consumer(conn, link_id)
        flying = conn.execute(
            "SELECT a.* FROM flow_attempts a JOIN flow_run_items i ON i.id = a.run_item_id "
            "JOIN flow_runs r ON r.id = i.run_id WHERE a.state IN ('sending', 'sent', 'generating', 'retrieving', "
            "'importing') ORDER BY a.created_at LIMIT 1"
        ).fetchone()
        if flying is not None:
            owner = flying["link_id"]
            if owner is None:
                # A pessoa pediu "Procurar de novo": quem pode procurar é o transporte da fila, no projeto do envio.
                flying_run = _run_row(conn, _item_of(conn, flying)["run_id"])
                if flying_run["transport"] not in (None, kind):
                    return NextAction(
                        action="wait",
                        reason=f"Há um envio para procurar por {TRANSPORT_LABELS[flying_run['transport']]}.",
                    )
                if flying["flow_project"] and flying["flow_project"] != seen_project:
                    return NextAction(
                        action="wait",
                        reason=f"Abra o projeto do Flow {flying['flow_project']} para procurar o envio sem resultado.",
                    )
                conn.execute("UPDATE flow_attempts SET link_id = ? WHERE id = ?", (link_id, flying["id"]))
            elif owner != link_id:
                return NextAction(
                    action="wait",
                    reason="Há um envio em andamento com outro consumidor. Ele continua procurando o resultado; "
                    "para procurar por aqui, use Procurar de novo no estúdio.",
                )
            return NextAction(
                action="verify",
                reason="Há um envio sem resultado confirmado: procure no Flow antes de qualquer outro envio.",
                task=_task(
                    conn, conn.execute("SELECT * FROM flow_attempts WHERE id = ?", (flying["id"],)).fetchone()
                ),
            )
        run = conn.execute(
            "SELECT * FROM flow_runs WHERE status IN ('ready', 'running', 'paused') ORDER BY created_at LIMIT 1"
        ).fetchone()
        if run is None:
            return NextAction(action="wait", reason="Nenhuma fila aberta no estúdio.")
        pending = conn.execute(
            "SELECT a.* FROM flow_attempts a JOIN flow_run_items i ON i.id = a.run_item_id WHERE i.run_id = ? AND "
            "a.state IN ('claimed', 'attaching', 'ready_to_send')",
            (run["id"],),
        ).fetchone()
        if run["status"] != "running":
            if pending is not None:
                _abandon_pre_send(conn, run["id"], "A fila não está em andamento; nada foi enviado.", now)
            return NextAction(action="wait", reason=f"Fila {RUN_LABELS[run['status']]}.")
        if run["transport"] is None or not run["flow_project"]:
            return NextAction(
                action="wait",
                reason="A fila não tem transporte e projeto do Flow escolhidos. Inicie de novo.",
            )
        if run["transport"] != kind:
            return NextAction(
                action="wait", reason=f"Esta fila foi iniciada para {TRANSPORT_LABELS[run['transport']]}."
            )
        if seen_project != run["flow_project"]:
            return NextAction(
                action="wait",
                reason=f"Abra o projeto do Flow {run['flow_project']} (escolhido ao iniciar a fila). Nada foi enviado.",
            )
        if pending is not None:
            if pending["link_id"] != link_id and not _stale(pending["updated_at"], now):
                return NextAction(
                    action="wait",
                    reason="Outro consumidor está preparando um envio (nada foi enviado ainda).",
                )
            # Nada foi enviado ainda (o consumidor avisa antes de clicar): recomeça a mesma tentativa, conferindo tudo.
            item = conn.execute(
                "SELECT * FROM flow_run_items WHERE id = ?", (pending["run_item_id"],)
            ).fetchone()
            reason, refs = _revalidate(conn, store, item)
            if reason:
                _block(conn, item, pending["id"], reason, now)
                return NextAction(action="wait", reason=f"Item {item['item_code']} bloqueado: {reason}")
            conn.execute(
                "UPDATE flow_attempts SET state = 'claimed', link_id = ?, attached_json = NULL, updated_at = ? "
                "WHERE id = ?",
                (link_id, now, pending["id"]),
            )
            return NextAction(action="send", task=_task(conn, pending))
        for item in conn.execute(
            "SELECT * FROM flow_run_items WHERE run_id = ? AND state IN ('waiting', 'retry') ORDER BY position",
            (run["id"],),
        ).fetchall():
            used = conn.execute(
                "SELECT COUNT(*) FROM flow_attempts WHERE run_item_id = ? AND state <> 'abandoned'",
                (item["id"],),
            ).fetchone()[0]
            if used >= run["max_attempts"]:
                conn.execute("UPDATE flow_run_items SET state = 'finished' WHERE id = ?", (item["id"],))
                continue
            reason, refs = _revalidate(conn, store, item)
            if reason:
                _block(conn, item, None, reason, now)
                continue
            number = conn.execute(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM flow_attempts WHERE run_item_id = ?", (item["id"],)
            ).fetchone()[0]
            export_item = flow._item(conn, item["export_id"], item["item_code"])
            prompt = prompt_view_in(conn, export_item["prompt_id"])
            text = _package_text(prompt.image_text, prompt.dependencies, export_item)
            attempt_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO flow_attempts (id, run_item_id, number, state, prompt_text_sha256, prompt_key, "
                "references_json, link_id, created_at, updated_at) VALUES (?, ?, ?, 'claimed', ?, ?, ?, ?, ?, ?)",
                (attempt_id, item["id"], number, hashlib.sha256(text.encode("utf-8")).hexdigest(), prompt_key(text),
                 dumps([r.model_dump(mode="json") for r in refs]), link_id, now, now),
            )  # fmt: skip
            conn.execute("UPDATE flow_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
            attempt = conn.execute("SELECT * FROM flow_attempts WHERE id = ?", (attempt_id,)).fetchone()
            return NextAction(action="send", task=_task(conn, attempt))
        open_items = conn.execute(
            "SELECT COUNT(*) FROM flow_run_items WHERE run_id = ? AND state IN ('waiting', 'retry')",
            (run["id"],),
        ).fetchone()[0]
        if not open_items:
            _set_run(conn, run, "done", None, now)
            record_history(
                conn, run["project_id"], "flow_run_done", "Fila do Flow concluída. Revise os resultados.",
                "extensão AlterLife Flow", subject_type="flow_run", subject_id=run["id"], now=now,
            )  # fmt: skip
        return NextAction(action="wait", reason="Nada mais para enviar.")


def _block(
    conn: sqlite3.Connection, item: sqlite3.Row, attempt_id: str | None, reason: str, now: str
) -> None:
    conn.execute(
        "UPDATE flow_run_items SET state = 'blocked', blocked_reason = ? WHERE id = ?", (reason, item["id"])
    )
    if attempt_id:
        conn.execute(
            "UPDATE flow_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE id = ?",
            (f"Não enviado: {reason}", now, attempt_id),
        )
    run = _run_row(conn, item["run_id"])
    record_history(
        conn, run["project_id"], "flow_run_item_blocked", f"Item {item['item_code']} bloqueado antes do envio: {reason}",
        "extensão AlterLife Flow", subject_type="flow_run", subject_id=run["id"], now=now,
    )  # fmt: skip


def _attempt(conn: sqlite3.Connection, attempt_id: str, link_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM flow_attempts WHERE id = ?", (attempt_id,)).fetchone()
    if row is None:
        raise NotFound("Tentativa não encontrada.", attempt_id=attempt_id)
    if row["link_id"] != link_id:
        raise InvalidOperation(
            "Esta tentativa está com outra extensão vinculada.",
            code="attempt_other_link",
            attempt_id=attempt_id,
        )
    return row


def _item_of(conn: sqlite3.Connection, attempt: sqlite3.Row) -> sqlite3.Row:
    return conn.execute("SELECT * FROM flow_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()


def reference_file(
    db: Database, store: MediaStore, link_id: str, attempt_id: str, index: int
) -> tuple[bytes, str]:
    """Bytes de uma referência DESTA tentativa (e só antes do envio). Confere o hash aprovado."""
    with db.read() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] not in PRE_SEND:
            raise InvalidOperation("As referências só são entregues antes do envio.", code="attempt_state")
        refs = [QueueReference(**r) for r in json.loads(attempt["references_json"])]
        ref = next((r for r in refs if r.index == index), None)
        if ref is None:
            raise NotFound("Referência não encontrada nesta tentativa.", index=index)
        run = _run_row(conn, _item_of(conn, attempt)["run_id"])
        assets, roots = _assets(conn, run["project_id"])
        data = _asset_bytes(store, assets, roots, ref.asset_id)
    if data is None or hashlib.sha256(data).hexdigest() != ref.sha256:
        raise InvalidOperation(
            f"A imagem de “{ref.entity_name}” sumiu ou mudou depois da aprovação.", code="reference_changed"
        )
    return data, inspect_image(data).mime_type


ORDER = ["claimed", "attaching", "ready_to_send", "sending", "sent", "generating", "retrieving", "importing"]
ALLOWED_FROM: dict[str, set[str]] = {
    "attaching": {"claimed", "attaching"},
    "ready_to_send": {"claimed", "attaching"},
    "sending": {"ready_to_send"},
    "sent": {"sending"},
    "generating": {"sending", "sent"},
    "failed": {"sending", "sent", "generating"},
    "uncertain": {"sending", "sent", "generating", "retrieving"},
    "error": set(ORDER),
}


def _finish(conn: sqlite3.Connection, attempt: sqlite3.Row, state: str, message: str | None, now: str, *,
            stage: str | None = None, pause: str | None = None) -> None:  # fmt: skip
    conn.execute(
        "UPDATE flow_attempts SET state = ?, message = ?, stage = COALESCE(?, stage), updated_at = ? WHERE id = ?",
        (state, message, stage, now, attempt["id"]),
    )
    item = _item_of(conn, attempt)
    conn.execute(
        "UPDATE flow_run_items SET state = 'finished' WHERE id = ? AND state <> 'skipped'", (item["id"],)
    )
    if pause:
        _pause(conn, item["run_id"], pause, now)


def record_event(
    db: Database, store: MediaStore, link_id: str, attempt_id: str, event: AttemptEvent
) -> EventAnswer:
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        item = _item_of(conn, attempt)
        if state == event.state:
            return EventAnswer(ok=True, state=state)
        if state in FINAL or state not in ALLOWED_FROM[event.state]:
            return EventAnswer(
                ok=False, state=state, abort=True,
                message=f"A tentativa está “{ATTEMPT_LABELS[state]}”; “{ATTEMPT_LABELS.get(event.state, event.state)}” "
                "não vale agora. Não envie.",
            )  # fmt: skip
        if event.state == "attaching":
            conn.execute(
                "UPDATE flow_attempts SET state = 'attaching', updated_at = ? WHERE id = ?", (now, attempt_id)
            )
            return EventAnswer(ok=True, state="attaching")
        if event.state == "ready_to_send":
            expected = [QueueReference(**r) for r in json.loads(attempt["references_json"])]
            attached = event.attached or []
            seen = sorted((int(a.get("index", -1) or 0), str(a.get("sha256") or "")) for a in attached)
            wanted = sorted((r.index, r.sha256) for r in expected)
            if seen != wanted:
                message = (
                    f"As referências anexadas no Flow não conferem: esperadas {len(wanted)}, confirmadas "
                    f"{len(seen)}. Nada foi enviado; confira o Flow (anexos da cena anterior?) e tente de novo."
                )
                _finish(conn, attempt, "error", message, now, stage="anexos",
                        pause="Referências não confirmadas no Flow. Nada foi enviado.")  # fmt: skip
                return EventAnswer(ok=False, state="error", abort=True, message=message)
            reason, _ = _revalidate(conn, store, item)
            if reason:
                _block(conn, item, attempt_id, reason, now)
                return EventAnswer(ok=False, state="abandoned", abort=True, message=reason)
            conn.execute(
                "UPDATE flow_attempts SET state = 'ready_to_send', attached_json = ?, updated_at = ? WHERE id = ?",
                (dumps(attached), now, attempt_id),
            )
            return EventAnswer(ok=True, state="ready_to_send")
        if event.state == "sending":
            if not event.flow_project or event.baseline is None:
                return EventAnswer(
                    ok=False, state=state, abort=True,
                    message="Falta o projeto do Flow ou a lista de mídias de antes do envio. Não envie.",
                )  # fmt: skip
            run = _run_row(conn, item["run_id"])
            if run["flow_project"] and event.flow_project != run["flow_project"]:
                message = (
                    f"O envio seria no projeto do Flow {event.flow_project}, mas a fila é do projeto "
                    f"{run['flow_project']}. Nada foi enviado."
                )
                _finish(conn, attempt, "abandoned", message, now)
                conn.execute("UPDATE flow_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                _pause(conn, run["id"], "Projeto do Flow diferente do escolhido. Nada foi enviado.", now)
                return EventAnswer(ok=False, state="abandoned", abort=True, message=message)
            if run["status"] != "running":
                _finish(conn, attempt, "abandoned", "A fila foi pausada antes do envio: nada foi gasto.", now)
                conn.execute("UPDATE flow_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return EventAnswer(
                    ok=False, state="abandoned", abort=True, message="A fila não está em andamento."
                )
            conn.execute(
                "UPDATE flow_attempts SET state = 'sending', may_have_spent = 1, flow_project = ?, baseline_json = ?, "
                "submitted_at = ?, updated_at = ? WHERE id = ?",
                (event.flow_project, dumps(sorted(set(event.baseline))), now, now, attempt_id),
            )
            return EventAnswer(ok=True, state="sending")
        if event.state in ("sent", "generating"):
            conn.execute(
                "UPDATE flow_attempts SET state = ?, message = ?, updated_at = ? WHERE id = ?",
                (event.state, event.message, now, attempt_id),
            )
            return EventAnswer(ok=True, state=event.state)
        if event.state == "failed":
            message = f"O Flow recusou ou falhou: {event.message or 'sem motivo informado'}."
            _finish(conn, attempt, "failed", message, now, pause="O Flow recusou um pedido. Veja o item.")
            return EventAnswer(ok=True, state="failed", message=message)
        if event.state == "uncertain":
            message = (
                f"{event.message or 'Sem confirmação do resultado.'} Pode ter gerado (e gasto crédito). Nada foi "
                "reenviado: procure de novo ou peça outra tentativa."
            )
            _finish(
                conn, attempt, "uncertain", message, now, pause="Um envio ficou sem resultado confirmado."
            )
            return EventAnswer(ok=True, state="uncertain", message=message)
        # error
        spent = state not in PRE_SEND
        message = (event.message or "Erro na extensão.") + ("" if spent else " Nada foi enviado ao Flow.")
        _finish(conn, attempt, "error", message, now, stage=state, pause="Erro na extensão. Veja o item.")
        return EventAnswer(ok=True, state="error", message=message)


def classify_candidates(
    *,
    prompt_key_sent: str,
    submitted_at: str | None,
    baseline: set[str],
    taken: set[str],
    candidates: list[FlowCandidate],
) -> tuple[str, list[FlowCandidate], str]:
    """("proven" | "ambiguous" | "none", mídias, explicação). Função pura, sem banco."""
    sent = _parse(submitted_at)
    fresh = [c for c in candidates if c.kind == "image" and c.name not in baseline and c.name not in taken]
    mine: list[FlowCandidate] = []
    for c in fresh:
        if prompt_key(c.prompt) != prompt_key_sent:
            continue
        created = _parse(c.create_time)
        if sent is not None and created is not None and created < sent - CLOCK_SKEW:
            continue
        mine.append(c)
    others = len(fresh) - len(mine)
    note = f" {others} mídia(s) nova(s) de outro pedido foram ignoradas." if others else ""
    if not mine:
        return "none", [], "Nenhuma mídia nova deste pedido ainda." + note
    workflows = {c.workflow_id for c in mine}
    if None in workflows or "" in workflows or len(workflows) != 1:
        return (
            "ambiguous",
            mine,
            f"{len(mine)} mídia(s) nova(s) com o mesmo texto, de mais de um pedido do Flow (ou sem identificação do "
            "pedido): não dá para provar qual é desta tentativa. Elas entram como “escolha o item”." + note,
        )
    return "proven", mine, f"{len(mine)} mídia(s) do mesmo pedido do Flow, criadas depois do envio." + note


def report_candidates(
    db: Database, link_id: str, attempt_id: str, report: CandidateReport
) -> CandidateDecision:
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        assigned = conn.execute(
            "SELECT * FROM flow_attempt_media WHERE attempt_id = ? ORDER BY ordinal", (attempt_id,)
        ).fetchall()
        if assigned:
            # Entrega repetida (extensão reiniciou no meio da recuperação): devolve o que já foi decidido.
            pending = [r["flow_media_name"] for r in assigned if r["result_id"] is None]
            proven = all(r["proven"] for r in assigned)
            if pending and state in IN_FLIGHT and state not in ("retrieving", "importing"):
                # Depois de "procurar de novo": volta a aceitar os arquivos que faltaram.
                conn.execute(
                    "UPDATE flow_attempts SET state = 'retrieving', updated_at = ? WHERE id = ?",
                    (now, attempt_id),
                )
                state = "retrieving"
            return CandidateDecision(
                decision="download" if proven else "ambiguous", names=pending, state=state,
                message="Mídias já decididas para esta tentativa." + ("" if pending else " Todas já chegaram."),
            )  # fmt: skip
        if state not in ("sending", "sent", "generating"):
            raise InvalidOperation(
                f"A tentativa está “{ATTEMPT_LABELS[state]}”: não aceita resultados agora.",
                code="attempt_state",
            )
        taken = {r[0] for r in conn.execute("SELECT flow_media_name FROM flow_attempt_media")}
        verdict, chosen, message = classify_candidates(
            prompt_key_sent=attempt["prompt_key"], submitted_at=attempt["submitted_at"],
            baseline=set(json.loads(attempt["baseline_json"] or "[]")), taken=taken, candidates=report.candidates,
        )  # fmt: skip
        if verdict == "none":
            if report.final:
                _finish(
                    conn, attempt, "uncertain",
                    f"{message} O tempo de espera acabou. Pode ter gerado (e gasto crédito); nada foi reenviado.",
                    now, pause="Um envio ficou sem resultado confirmado.",
                )  # fmt: skip
                return CandidateDecision(decision="uncertain", state="uncertain", message=message)
            conn.execute(
                "UPDATE flow_attempts SET state = 'generating', message = ?, updated_at = ? WHERE id = ?",
                (message, now, attempt_id),
            )
            return CandidateDecision(decision="wait", state="generating", message=message)
        for ordinal, candidate in enumerate(chosen, start=1):
            conn.execute(
                "INSERT INTO flow_attempt_media (attempt_id, flow_media_name, ordinal, proven, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (attempt_id, candidate.name, ordinal, int(verdict == "proven"), now),
            )
        conn.execute(
            "UPDATE flow_attempts SET state = 'retrieving', message = ?, updated_at = ? WHERE id = ?",
            (message, now, attempt_id),
        )
        return CandidateDecision(
            decision="download" if verdict == "proven" else "ambiguous", names=[c.name for c in chosen],
            state="retrieving", message=message,
        )  # fmt: skip


def deliver_file(
    db: Database,
    store: MediaStore,
    settings: Settings,
    link_id: str,
    attempt_id: str,
    media_name: str,
    raw: bytes,
) -> DeliveredFile:
    """Recebe a imagem recuperada do Flow e importa pelos serviços da etapa 5. Repetir a entrega não duplica."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        media = conn.execute(
            "SELECT * FROM flow_attempt_media WHERE attempt_id = ? AND flow_media_name = ?",
            (attempt_id, media_name),
        ).fetchone()
        if media is None:
            raise InvalidOperation(
                "Esta mídia do Flow não foi atribuída a esta tentativa.", code="media_not_assigned"
            )
        total = conn.execute(
            "SELECT COUNT(*) FROM flow_attempt_media WHERE attempt_id = ?", (attempt_id,)
        ).fetchone()[0]
        item = _item_of(conn, attempt)
        stem = _stem(conn, item["export_id"], item["item_code"], attempt["number"])
        run = _run_row(conn, item["run_id"])
        if media["result_id"] is not None:
            remaining = conn.execute(
                "SELECT COUNT(*) FROM flow_attempt_media WHERE attempt_id = ? AND result_id IS NULL",
                (attempt_id,),
            ).fetchone()[0]
            name = conn.execute(
                "SELECT original_name FROM generation_results WHERE id = ?", (media["result_id"],)
            ).fetchone()[0]
            return DeliveredFile(
                result_id=media["result_id"], created=False, file_name=name, remaining=remaining
            )
        if attempt["state"] not in ("retrieving", "importing"):
            raise InvalidOperation(
                f"A tentativa está “{ATTEMPT_LABELS[attempt['state']]}”: não recebe arquivos agora.",
                code="attempt_state",
            )
        conn.execute(
            "UPDATE flow_attempts SET state = 'importing', updated_at = ? WHERE id = ?", (now, attempt_id)
        )
    try:
        if flow._video_type(raw) is not None:
            raise InvalidOperation("A fila pede imagem e chegou um vídeo.", code="unexpected_video")
        info = inspect_image(raw)
        suffix = "" if total == 1 else f"_{media['ordinal']}"
        if media["proven"]:
            name = f"{stem}{suffix}{info.extension}"
            note = f"Recuperado pela extensão (tentativa {attempt['number']}, mídia do Flow {media_name})."
        else:
            name = f"flow-{stem.replace('AL-', '')}-incerto{suffix}{info.extension}".replace(
                "_tentativa", "-t"
            )
            note = (
                f"Veio do Flow pela fila (tentativa {attempt['number']} do item {item['item_code']}), mas não deu para "
                "comprovar de qual pedido: escolha o item."
            )
        imported = flow.import_result(
            db, store, settings, run["project_id"], raw, name, "extensão AlterLife Flow", extra_note=note,
            expected_kind="image",
        )  # fmt: skip
    except InvalidOperation as exc:
        with db.transaction() as conn:
            attempt = conn.execute("SELECT * FROM flow_attempts WHERE id = ?", (attempt_id,)).fetchone()
            _finish(
                conn, attempt, "error", f"A importação recusou o arquivo do Flow: {exc.message}", utc_now(),
                stage="importing", pause="A importação de um resultado falhou. Veja o item.",
            )  # fmt: skip
        raise
    with db.transaction() as conn:
        conn.execute(
            "UPDATE flow_attempt_media SET result_id = ?, sha256 = ? WHERE attempt_id = ? AND flow_media_name = ?",
            (imported.result.id, imported.result.sha256, attempt_id, media_name),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM flow_attempt_media WHERE attempt_id = ? AND result_id IS NULL",
            (attempt_id,),
        ).fetchone()[0]
    return DeliveredFile(
        result_id=imported.result.id, created=imported.created, file_name=imported.result.original_name or name,
        remaining=remaining,
    )  # fmt: skip


def finish_attempt(db: Database, link_id: str, attempt_id: str) -> EventAnswer:
    """A extensão diz que terminou. Só vira concluído se TODAS as mídias atribuídas chegaram e foram importadas."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] in FINAL:
            return EventAnswer(ok=attempt["state"] in ("done", "needs_choice"), state=attempt["state"])
        rows = conn.execute("SELECT * FROM flow_attempt_media WHERE attempt_id = ?", (attempt_id,)).fetchall()
        missing = [r for r in rows if r["result_id"] is None]
        if not rows or missing:
            message = (
                f"Recuperação incompleta: {len(missing)} de {len(rows)} imagem(ns) não chegaram ao estúdio."
                if rows
                else "Nenhuma imagem foi atribuída a esta tentativa."
            )
            _finish(conn, attempt, "error", message, now, stage="retrieving",
                    pause="A recuperação de um resultado ficou incompleta. Veja o item.")  # fmt: skip
            return EventAnswer(ok=False, state="error", message=message)
        if all(r["proven"] for r in rows):
            _finish(
                conn, attempt, "done", f"{len(rows)} imagem(ns) importada(s): revise na página Produção.", now
            )
            return EventAnswer(ok=True, state="done")
        _finish(
            conn, attempt, "needs_choice",
            f"{len(rows)} imagem(ns) importada(s) sem associação comprovada: escolha o item de cada uma.", now,
            pause="Chegaram imagens sem associação comprovada. Escolha o item antes de continuar.",
        )  # fmt: skip
        return EventAnswer(ok=True, state="needs_choice")
