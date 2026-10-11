"""Roteiro autoral: ler (com as fontes de agora e o que mudou), propor (nova revisão, conferindo as versões que quem
escreveu leu) e decidir (aprovar exige as fontes gravadas ainda atuais e materializa na mesma transação).

Padrão da sinopse e da ficha dramática (FD1/FD2). As fontes são o cadastro e as aparências de cada item da Biblioteca
que a revisão cita (personagens, cenários e objetos). Ver ``domain/authored.py``."""

from __future__ import annotations

import json
import sqlite3

from ..domain.authored import (
    LINE_KEY,
    MAX_TOTAL_US,
    SCENE_KEY,
    STATUS_LABELS,
    AuthoredScriptDecision,
    AuthoredScriptPropose,
    AuthoredScriptRevision,
    AuthoredScriptView,
    AuthoredSource,
    AuthoredSourceChange,
    AuthoredStory,
    ItemRef,
    PlannedScene,
)
from ..domain.dramatic_profile import STATE_LABELS
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.models import ReviewInfo
from ..domain.speech_budget import speech_budget
from ..library.queries import LibraryData, load_library
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storyboard.queries import project_row
from .origin import project_origin

KIND_WORDS = {"character": "personagem", "setting": "cenário", "prop": "objeto"}


# ------------------------------------------------------------------ fontes


def _source(kind: str, ref_id: str, revision: int, label: str, review: ReviewInfo) -> AuthoredSource:
    state = review.state.value
    return AuthoredSource(
        kind=kind, ref_id=ref_id, revision=revision, label=label, state=state,
        state_label=STATE_LABELS.get(state, state),
        decision_id=review.last_decision.id if review.last_decision is not None else None,
    )  # fmt: skip


def library_sources(
    lib: LibraryData, entity_ids: set[str] | None = None, variant_ids: set[str] | None = None
):
    """Cadastro e aparências com versão, estado e decisão de agora (de todos os itens ativos, ou só dos citados)."""
    out: list[AuthoredSource] = []
    for entity_id, row in lib.entities.items():
        if entity_ids is not None and entity_id not in entity_ids:
            continue
        word = KIND_WORDS.get(row["kind"], "item")
        out.append(_source("identidade", entity_id, row["revision"], f"Cadastro do {word} “{row['name']}”",
                           lib.entity_review(entity_id)))  # fmt: skip
        for variant_id, variant in lib.variants.items():
            if variant["entity_id"] != entity_id or (
                variant_ids is not None and variant_id not in variant_ids
            ):
                continue
            out.append(_source("aparencia", variant_id, variant["revision"],
                               f"Aparência “{variant['name']}” de “{row['name']}”", lib.variant_review(variant_id)))  # fmt: skip
    return sorted(out, key=lambda s: (s.label.casefold(), s.kind))


def cited_items(story: AuthoredStory, scenes: list[PlannedScene]) -> tuple[set[str], set[str]]:
    refs: list[ItemRef] = list(story.cast)
    for scene in scenes:
        refs += scene.cast + scene.props + ([scene.setting] if scene.setting else [])
    return {r.entity_id for r in refs}, {r.variant_id for r in refs if r.variant_id}


def source_changes(
    recorded: list[AuthoredSource], current: list[AuthoredSource]
) -> list[AuthoredSourceChange]:
    """Fontes que mudaram desde a leitura: outra revisão; mesma revisão com outro estado ou outra decisão (FD1/FD2);
    fonte que deixou de existir. Fonte citada e não lida aparece como “não lida”."""
    now = {(s.kind, s.ref_id): s for s in current}
    then = {(s.kind, s.ref_id): s for s in recorded}
    out: list[AuthoredSourceChange] = []
    for key, new in now.items():
        old = then.get(key)
        if old is None:
            out.append(AuthoredSourceChange(
                kind="nao_lido", source_kind=new.kind, ref_id=new.ref_id, label=new.label, recorded_revision=None,
                current_revision=new.revision, message=f"{new.label}: citado, mas não está entre as fontes lidas.",
            ))  # fmt: skip
        elif old.revision != new.revision:
            out.append(AuthoredSourceChange(
                kind="revisao", source_kind=new.kind, ref_id=new.ref_id, label=new.label,
                recorded_revision=old.revision, current_revision=new.revision,
                message=f"{new.label}: na revisão {new.revision} (a leitura usou a {old.revision}).",
            ))  # fmt: skip
        elif old.state is None or old.state != new.state or old.decision_id != new.decision_id:
            was = STATE_LABELS.get(old.state or "", old.state or "estado não registrado")
            out.append(AuthoredSourceChange(
                kind="estado", source_kind=new.kind, ref_id=new.ref_id, label=new.label,
                recorded_revision=old.revision, current_revision=new.revision,
                message=f"{new.label}: era {was} e agora está {new.state_label} (mesma revisão {new.revision}).",
            ))  # fmt: skip
    return sorted(out, key=lambda c: c.label.casefold())


def split_changes(
    changes: list[AuthoredSourceChange], current: list[AuthoredSource]
) -> tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]:
    """EA1: separa “fonte alterada” de “aprovação atualizada”.

    Aprovação atualizada = mesma revisão, só o estado ou a decisão mudou, e o item está aprovado agora (pendente que
    foi aprovado, ou aprovado de novo depois de retirado). Vale só para o roteiro autoral: fichas dramáticas, sinopse e
    autorização da fila continuam tratando toda mudança de estado como mudança (FD1/FD2). Todo o resto é fonte
    alterada: outra revisão, item ou aparência retirados, aprovação retirada ou recusada."""
    now = {(s.kind, s.ref_id): s for s in current}
    altered: list[AuthoredSourceChange] = []
    updated: list[AuthoredSourceChange] = []
    for change in changes:
        source = now.get((change.source_kind, change.ref_id))
        if change.kind == "estado" and source is not None and source.state == "approved":
            updated.append(change)
        else:
            altered.append(change)
    return altered, updated


def _recorded_changes(
    conn: sqlite3.Connection, project_id: str, sources: list[AuthoredSource]
) -> tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]:
    """Para uma revisão gravada: as fontes que ela gravou comparadas com as de agora dos mesmos itens, separadas em
    (alteradas, aprovações atualizadas). Item que sumiu da Biblioteca aparece como retirado (alterada)."""
    lib = load_library(conn, project_id)
    entity_ids = {s.ref_id for s in sources if s.kind == "identidade"}
    variant_ids = {s.ref_id for s in sources if s.kind == "aparencia"}
    current = library_sources(lib, entity_ids, variant_ids)
    changes = source_changes(sources, current)
    have = {(s.kind, s.ref_id) for s in current}
    for gone in sources:
        if (gone.kind, gone.ref_id) not in have:
            changes.append(AuthoredSourceChange(
                kind="retirado", source_kind=gone.kind, ref_id=gone.ref_id, label=gone.label,
                recorded_revision=gone.revision, current_revision=None,
                message=f"{gone.label}: não está mais ativo na Biblioteca.",
            ))  # fmt: skip
    return split_changes(changes, current)


# ------------------------------------------------------------------ leitura


def _revision(row: sqlite3.Row) -> AuthoredScriptRevision:
    scenes = [PlannedScene(**s) for s in json.loads(row["scenes_json"])]
    return AuthoredScriptRevision(
        revision=row["revision"], story=AuthoredStory(**json.loads(row["story_json"])), scenes=scenes,
        total_us=sum(s.planned_duration_us for s in scenes),
        sources=[AuthoredSource(**s) for s in json.loads(row["sources_json"])],
        author=row["author"], author_kind=row["author_kind"], note=row["note"], created_at=row["created_at"],
        status=row["status"], status_label=STATUS_LABELS[row["status"]], decided_by=row["decided_by"],
        decided_kind=row["decided_kind"], decided_at=row["decided_at"], decision_note=row["decision_note"],
        materialized_at=row["materialized_at"],
    )  # fmt: skip


def script_rows(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM authored_scripts WHERE project_id = ? ORDER BY revision DESC", (project_id,)
    ).fetchall()


def script_view_in(conn: sqlite3.Connection, project_id: str) -> AuthoredScriptView:
    project = project_row(conn, project_id)
    revisions = [_revision(r) for r in script_rows(conn, project_id)]
    current = revisions[0] if revisions else None
    approved = next((r for r in revisions if r.status == "approved"), None)
    shown = approved if current is not None and current.status == "rejected" else current
    found: dict[int, tuple[list[AuthoredSourceChange], list[AuthoredSourceChange]]] = {}

    def check(rev: AuthoredScriptRevision | None):
        if rev is None:
            return [], []
        if rev.revision not in found:
            found[rev.revision] = _recorded_changes(conn, project_id, rev.sources)
        return found[rev.revision]

    changes, updates = check(current)
    shown_changes, shown_updates = check(shown)
    approved_changes, approved_updates = check(approved)
    return AuthoredScriptView(
        project_revision=project["revision"], speech_rate=project["speech_rate"],
        speech_budgets=[speech_budget((line.text for line in scene.lines), scene.planned_duration_us,
                                     project["speech_rate"], index)
                        for index, scene in enumerate(shown.scenes, 1)] if shown else [],
        project_id=project_id, origin_kind=project_origin(conn, project_id), current=current, approved=approved,
        shown=shown, changes=changes, needs_review=bool(changes), approval_updates=updates,
        shown_changes=shown_changes, shown_needs_review=bool(shown_changes), shown_approval_updates=shown_updates,
        approved_changes=approved_changes, approved_needs_review=bool(approved_changes),
        approved_approval_updates=approved_updates,
        current_sources=library_sources(load_library(conn, project_id)), revisions=revisions,
    )  # fmt: skip


def approved_revisions(conn: sqlite3.Connection, project_id: str) -> list[AuthoredScriptRevision]:
    """Revisões aprovadas do roteiro autoral, a mais nova primeiro (leitura leve, sem conferir fontes): a montagem
    usa a ordem das cenas e o conteúdo delas (Fase 2)."""
    return [_revision(r) for r in script_rows(conn, project_id) if r["status"] == "approved"]


def script_view(db: Database, project_id: str) -> AuthoredScriptView:
    with db.read() as conn:
        return script_view_in(conn, project_id)


# ------------------------------------------------------------------ validação


def _fail(message: str, code: str, **details) -> InvalidOperation:
    return InvalidOperation(message + " Nada foi gravado.", code=code, **details)


def _check_item(lib: LibraryData, ref: ItemRef, kind: str, where: str) -> None:
    row = lib.entities.get(ref.entity_id)
    if row is None:
        raise _fail(
            f"{where}: item {ref.entity_id} não existe, não está ativo ou é de outro projeto.", "unknown_item"
        )
    if row["kind"] != kind:
        raise _fail(
            f"{where}: “{row['name']}” é {KIND_WORDS[row['kind']]}, não {KIND_WORDS[kind]}.", "wrong_kind"
        )
    if ref.variant_id is not None:
        variant = lib.variants.get(ref.variant_id)
        if variant is None or variant["entity_id"] != ref.entity_id:
            raise _fail(
                f"{where}: a aparência {ref.variant_id} não é de “{row['name']}”.", "variant_mismatch"
            )


def _used_keys(conn: sqlite3.Connection, project_id: str) -> tuple[set[str], set[str]]:
    """Todas as chaves de cena e de fala que o projeto já usou, em qualquer revisão (nunca reaproveitadas)."""
    scenes: set[str] = set()
    lines: set[str] = set()
    for row in conn.execute("SELECT scenes_json FROM authored_scripts WHERE project_id = ?", (project_id,)):
        for scene in json.loads(row["scenes_json"]):
            scenes.add(scene["key"])
            lines.update(line["key"] for line in scene.get("lines", []))
    return scenes, lines


def _next_key(prefix: str, used: set[str], width: int) -> str:
    numbers = [int(k[1:]) for k in used if k[1:].isdigit()]
    number = max(numbers, default=0) + 1
    key = f"{prefix}{number:0{width}d}"
    used.add(key)
    return key


def validate_and_key(
    conn: sqlite3.Connection,
    project_id: str,
    data: AuthoredScriptPropose,
    bases: list[AuthoredScriptRevision],
) -> list[PlannedScene]:
    """Confere a proposta e devolve as cenas com as chaves definitivas (novas para cena e fala com key null).

    ``bases``: a revisão mais nova e a aprovada mais nova (se diferentes). Uma chave vale se está numa delas: assim uma
    revisão recusada que tirou uma cena não impede de mantê-la; chave que saiu de uma revisão aprovada não volta."""
    lib = load_library(conn, project_id)
    for i, ref in enumerate(data.story.cast):
        _check_item(lib, ref, "character", f"Elenco da história, item {i + 1}")
    total = sum(s.planned_duration_us for s in data.scenes)
    if total > MAX_TOTAL_US:
        raise _fail(
            f"A obra soma {total / 1e6:.1f} s; o máximo desta fase é {MAX_TOTAL_US / 1e6:.0f} s.",
            "total_too_long",
        )
    used_scenes, used_lines = _used_keys(conn, project_id)
    base_scenes = {s.key for b in bases for s in b.scenes}
    base_lines = {line.key for b in bases for s in b.scenes for line in s.lines}
    base_label = "/".join(str(b.revision) for b in bases) or "0"
    seen_scenes: set[str] = set()
    seen_lines: set[str] = set()
    keyed: list[PlannedScene] = []
    for number, scene in enumerate(data.scenes, start=1):
        where = f"Cena {number} (“{scene.title}”)"
        if scene.key is not None:
            if not SCENE_KEY.match(scene.key):
                raise _fail(
                    f"{where}: chave “{scene.key}” inválida (use a que o estúdio deu, ou null).",
                    "scene_key_invalid",
                )
            if scene.key in seen_scenes:
                raise _fail(f"{where}: a chave {scene.key} aparece em duas cenas.", "scene_key_invalid")
            if scene.key not in base_scenes:
                code = "key_reused" if scene.key in used_scenes else "scene_key_invalid"
                raise _fail(
                    f"{where}: a chave {scene.key} não está na revisão {base_label} "
                    "(chave de cena retirada não volta; cena nova vai com key null).",
                    code,
                )
            seen_scenes.add(scene.key)
        for origin in scene.derived_from:
            if origin not in base_scenes:
                raise _fail(
                    f"{where}: derived_from cita {origin}, que não está na revisão anterior.",
                    "unknown_origin",
                )
        cast_ids = [r.entity_id for r in scene.cast]
        for i, ref in enumerate(scene.cast):
            _check_item(lib, ref, "character", f"{where}, elenco {i + 1}")
        if scene.setting is not None:
            _check_item(lib, scene.setting, "setting", f"{where}, cenário")
        for i, ref in enumerate(scene.props):
            _check_item(lib, ref, "prop", f"{where}, objeto {i + 1}")
        items = (
            cast_ids
            + [r.entity_id for r in scene.props]
            + ([scene.setting.entity_id] if scene.setting else [])
        )
        if len(items) != len(set(items)):
            raise _fail(f"{where}: o mesmo item aparece duas vezes na cena.", "duplicate_item")
        for note in scene.acting:
            if note.entity_id not in cast_ids:
                raise _fail(
                    f"{where}: a atuação cita quem não está no elenco da cena.", "acting_outside_cast"
                )
        duration = scene.planned_duration_us
        by_speaker: dict[str, list[tuple[int, int]]] = {}
        for j, line in enumerate(scene.lines, start=1):
            if not (0 <= line.start_us < line.end_us <= duration):
                raise _fail(
                    f"{where}, fala {j}: {line.start_us / 1e6:.2f}–{line.end_us / 1e6:.2f} s fica fora da cena "
                    f"(0–{duration / 1e6:.2f} s).",
                    "line_outside_scene",
                )
            if line.speaker_entity_id is not None and line.speaker_entity_id not in cast_ids:
                raise _fail(
                    f"{where}, fala {j}: o locutor precisa ser um personagem do elenco da cena.",
                    "speaker_outside_cast",
                )
            who = line.speaker_entity_id or f"rótulo:{line.speaker_label.casefold()}"
            for start, end in by_speaker.get(who, []):
                if line.start_us < end and line.end_us > start:
                    raise _fail(
                        f"{where}, fala {j}: o mesmo locutor fala duas vezes ao mesmo tempo.", "line_overlap"
                    )
            by_speaker.setdefault(who, []).append((line.start_us, line.end_us))
            if line.key is not None:
                if not LINE_KEY.match(line.key) or line.key in seen_lines or line.key not in base_lines:
                    raise _fail(
                        f"{where}, fala {j}: chave “{line.key}” repetida, desconhecida ou de fala retirada "
                        "(fala nova vai com key null).",
                        "line_key_invalid",
                    )
                seen_lines.add(line.key)
        keyed.append(scene)
    # Chaves novas só depois de conferir todas as dadas (nenhuma é reaproveitada).
    out: list[PlannedScene] = []
    for scene in keyed:
        lines = [
            line if line.key is not None else line.model_copy(update={"key": _next_key("f", used_lines, 2)})
            for line in scene.lines
        ]
        key = scene.key if scene.key is not None else _next_key("c", used_scenes, 2)
        out.append(scene.model_copy(update={"key": key, "lines": lines}))
    return out


# ------------------------------------------------------------------ propor e decidir


def propose_script(
    db: Database, project_id: str, data: AuthoredScriptPropose, actor: str, actor_kind: str
) -> AuthoredScriptView:
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        project_row(conn, project_id)
        if project_origin(conn, project_id) == "video":
            raise _fail(
                "Este projeto tem vídeo de origem: o roteiro autoral é só para projetos sem vídeo.",
                "project_has_media",
            )
        rows = script_rows(conn, project_id)
        latest = rows[0]["revision"] if rows else 0
        if data.expected_revision != latest:
            raise RevisionConflict(
                f"O roteiro autoral está na revisão {latest} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=latest,
            )
        revisions = [_revision(r) for r in rows]
        bases = revisions[:1]
        approved = next((r for r in revisions if r.status == "approved"), None)
        if approved is not None and approved not in bases:
            bases.append(approved)
        scenes = validate_and_key(conn, project_id, data, bases)
        entity_ids, variant_ids = cited_items(data.story, scenes)
        sources = library_sources(load_library(conn, project_id), entity_ids, variant_ids)
        read = [
            AuthoredSource(kind=s.kind, ref_id=s.ref_id, revision=s.revision, label="", state=s.state,
                           decision_id=s.decision_id)
            for s in data.sources_read
        ]  # fmt: skip
        changes = source_changes(read, sources)
        if changes:
            raise _fail(
                "As fontes mudaram depois da leitura (ou não foram lidas): releia o roteiro autoral e proponha de novo. "
                + " ".join(c.message for c in changes[:6]),
                "authored_sources_changed",
                changes=[c.model_dump() for c in changes],
            )
        revision = latest + 1
        conn.execute(
            "INSERT INTO authored_scripts (project_id, revision, story_json, scenes_json, sources_json, author, "
            "author_kind, note, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'proposed')",
            (project_id, revision, dumps(data.story.model_dump()), dumps([s.model_dump() for s in scenes]),
             dumps([s.model_dump() for s in sources]), actor, kind, data.note, now),
        )  # fmt: skip
        total = sum(s.planned_duration_us for s in scenes)
        record_history(
            conn, project_id, "authored_script_proposed",
            f"Roteiro autoral: revisão {revision} proposta ({len(scenes)} cenas, {total / 1e6:.1f} s; "
            f"{len(sources)} fontes conferidas).",
            actor, subject_type="authored_script", subject_id=project_id, subject_revision=revision,
            details={"author_kind": kind}, now=now,
        )  # fmt: skip
        return script_view_in(conn, project_id)


def decide_script(
    db: Database, project_id: str, data: AuthoredScriptDecision, actor: str, actor_kind: str
) -> AuthoredScriptView:
    from .materialize import materialize  # noqa: PLC0415 - materialize importa prompts (evita ciclo)

    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        project_row(conn, project_id)
        rows = script_rows(conn, project_id)
        if not rows:
            raise NotFound("O projeto ainda não tem roteiro autoral.", project_id=project_id)
        latest = _revision(rows[0])
        if data.expected_revision != latest.revision:
            raise RevisionConflict(
                f"O roteiro autoral está na revisão {latest.revision} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=latest.revision,
            )
        if latest.status != "proposed":
            raise InvalidOperation(
                f"A revisão {latest.revision} já foi {latest.status_label}: proponha uma revisão nova.",
                code="authored_script_decided",
            )
        updates: list[AuthoredSourceChange] = []
        if data.decision == "approved":
            if project_origin(conn, project_id) == "video":
                raise _fail("Este projeto tem vídeo de origem.", "project_has_media")
            changes, updates = _recorded_changes(conn, project_id, latest.sources)
            if changes:
                raise _fail(
                    "As fontes mudaram depois desta revisão: proponha uma revisão nova com as fontes atuais antes de "
                    "aprovar. " + " ".join(c.message for c in changes[:6]),
                    "authored_sources_changed",
                    changes=[c.model_dump() for c in changes],
                )
        conn.execute(
            "UPDATE authored_scripts SET status = ?, decided_by = ?, decided_kind = ?, decided_at = ?, "
            "decision_note = ? WHERE project_id = ? AND revision = ?",
            (data.decision, actor, kind, now, data.note, project_id, latest.revision),
        )
        record_history(
            conn, project_id, "authored_script_decided",
            f"Roteiro autoral: revisão {latest.revision} {STATUS_LABELS[data.decision]}"
            + (f" ({data.note})" if data.note else "")
            + (f"; aprovação atualizada desde a leitura: {', '.join(c.label for c in updates)}" if updates else "")
            + ".",
            actor, subject_type="authored_script", subject_id=project_id, subject_revision=latest.revision,
            details={"decided_kind": kind, "approval_updates": [c.model_dump() for c in updates]}, now=now,
        )  # fmt: skip
        if data.decision == "approved":
            previous = next((_revision(r) for r in rows[1:] if r["materialized_at"]), None)
            materialize(conn, project_id, latest, previous, actor=actor, actor_kind=kind, now=now)
            conn.execute(
                "UPDATE authored_scripts SET materialized_at = ? WHERE project_id = ? AND revision = ?",
                (now, project_id, latest.revision),
            )
        return script_view_in(conn, project_id)


def insert_scene_after(
    conn: sqlite3.Connection, project_id: str, after_key: str, scene: PlannedScene, *, actor: str, actor_kind: str,
    note: str, now: str,
) -> str:
    """F2-34 (“continuar deste vídeo”): revisão nova do roteiro autoral = a aprovada mais nova com ``scene`` logo
    depois de ``after_key``, proposta e decidida pelo mesmo pedido de quem pediu a cena (autor e decisor registrados,
    com a nota), e materializada na mesma transação de quem chama. Nenhuma outra cena muda de conteúdo (as seguintes só
    andam no tempo). Recusa se há revisão proposta esperando decisão (ela não é aprovada junto). Devolve a chave nova."""
    from .materialize import materialize  # noqa: PLC0415 - materialize importa prompts (evita ciclo)

    kind = "agent" if actor_kind == "agent" else "human"
    if project_origin(conn, project_id) != "autoral":
        raise _fail("Só a obra autoral cria cenas pelo roteiro autoral.", "project_not_authored")
    rows = script_rows(conn, project_id)
    revisions = [_revision(r) for r in rows]
    latest = revisions[0] if revisions else None
    if latest is not None and latest.status == "proposed":
        raise _fail(
            f"A revisão {latest.revision} do roteiro autoral está esperando decisão: decida-a antes (ela não é aprovada "
            "junto com a cena de continuação).",
            "authored_script_pending",
        )
    approved = next((r for r in revisions if r.status == "approved"), None)
    if latest is None or approved is None:
        raise _fail("O projeto ainda não tem roteiro autoral aprovado.", "authored_script_missing")
    keys = [s.key for s in approved.scenes]
    if after_key not in keys:
        raise _fail(f"A cena {after_key} não está no roteiro autoral aprovado.", "scene_key_invalid")
    at = keys.index(after_key) + 1
    data = AuthoredScriptPropose(
        expected_revision=latest.revision, story=approved.story,
        scenes=[*approved.scenes[:at], scene, *approved.scenes[at:]], note=note,
    )  # fmt: skip
    bases = [latest] if latest.revision == approved.revision else [latest, approved]
    scenes = validate_and_key(conn, project_id, data, bases)
    entity_ids, variant_ids = cited_items(data.story, scenes)
    sources = library_sources(load_library(conn, project_id), entity_ids, variant_ids)
    revision = latest.revision + 1
    conn.execute(
        "INSERT INTO authored_scripts (project_id, revision, story_json, scenes_json, sources_json, author, "
        "author_kind, note, created_at, status, decided_by, decided_kind, decided_at, decision_note) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?, ?, ?, ?)",
        (project_id, revision, dumps(data.story.model_dump()), dumps([s.model_dump() for s in scenes]),
         dumps([s.model_dump() for s in sources]), actor, kind, note, now, actor, kind, now, note),
    )  # fmt: skip
    new_key = scenes[at].key or ""
    total = sum(s.planned_duration_us for s in scenes)
    for event, text in (
        ("authored_script_proposed", f"Roteiro autoral: revisão {revision} proposta ({len(scenes)} cenas, "
                                     f"{total / 1e6:.1f} s): cena {new_key} de continuação depois da {after_key}."),
        ("authored_script_decided", f"Roteiro autoral: revisão {revision} aprovada ({note})."),
    ):  # fmt: skip
        record_history(
            conn, project_id, event, text, actor, subject_type="authored_script", subject_id=project_id,
            subject_revision=revision, details={"author_kind": kind, "continuation_of": after_key}, now=now,
        )  # fmt: skip
    previous = next((_revision(r) for r in rows if r["materialized_at"]), None)
    current = _revision(
        conn.execute(
            "SELECT * FROM authored_scripts WHERE project_id = ? AND revision = ?", (project_id, revision)
        ).fetchone()
    )
    materialize(conn, project_id, current, previous, actor=actor, actor_kind=kind, now=now)
    conn.execute(
        "UPDATE authored_scripts SET materialized_at = ? WHERE project_id = ? AND revision = ?",
        (now, project_id, revision),
    )
    return new_key
