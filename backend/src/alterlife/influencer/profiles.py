"""Ficha do influencer: ler (com as opções da Biblioteca de agora e o que mudou), gravar uma revisão nova em
rascunho (conferindo o que a tela leu) e decidir (aprovar exige fontes nas revisões gravadas, todas aprovadas, e os
campos essenciais). Só grava em ``influencer_profiles`` e no histórico: a Biblioteca não muda."""

from __future__ import annotations

import json
import sqlite3

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.influencer import (
    STATE_LABELS,
    STATUS_LABELS,
    VIEW_LABELS,
    InfluencerFields,
    InfluencerLook,
    InfluencerProfileView,
    ProfileChange,
    ProfileDecision,
    ProfileOptions,
    ProfileRevision,
    ProfileSave,
    ProfileSource,
    ReferenceOption,
    VariantOption,
)
from ..domain.models import ReviewInfo
from ..library.queries import LibraryData, image_asset, load_library
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore

KIND_ORDER = {"identidade": 0, "aparencia": 1, "imagem": 2}
# Estados sem decisão em vigor: se a fonte sai de um deles para “aprovada” na MESMA revisão, a ficha apontava
# exatamente o conteúdo que acabou de ser aprovado e continua valendo (T42).
UNDECIDED = frozenset({"draft", "needs_review", "stale"})


def character_row(conn: sqlite3.Connection, entity_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM library_entities WHERE id = ? AND deleted = 0", (entity_id,)).fetchone()
    if row is None:
        raise NotFound("Personagem não encontrado na Biblioteca.", entity_id=entity_id)
    if row["kind"] != "character":
        raise InvalidOperation(
            "Só personagens podem ser influencers (este item é cenário ou objeto).", code="not_a_character"
        )
    return row


def _source(kind: str, ref_id: str, revision: int, label: str, review: ReviewInfo) -> ProfileSource:
    state = review.state.value
    return ProfileSource(
        kind=kind, ref_id=ref_id, revision=revision, label=label, state=state,
        state_label=STATE_LABELS.get(state, state),
        decision_id=review.last_decision.id if review.last_decision is not None else None,
    )  # fmt: skip


def _reference_label(row: sqlite3.Row) -> str:
    return f"Imagem “{row['caption']}”" if row["caption"] else f"Imagem {row['id'][:8]}"


def available_sources(lib: LibraryData, entity: sqlite3.Row) -> dict[tuple[str, str], ProfileSource]:
    """Tudo o que a ficha pode apontar agora: cadastro, aparências e imagens do personagem, com estado e decisão."""
    entity_id = entity["id"]
    out = {
        ("identidade", entity_id): _source(
            "identidade",
            entity_id,
            entity["revision"],
            f"Cadastro “{entity['name']}”",
            lib.entity_review(entity_id),
        )
    }
    for v in lib.variants.values():
        if v["entity_id"] == entity_id:
            out[("aparencia", v["id"])] = _source(
                "aparencia", v["id"], v["revision"], f"Aparência “{v['name']}”", lib.variant_review(v["id"])
            )
    for r in lib.references.values():
        if r["entity_id"] == entity_id:
            out[("imagem", r["id"])] = _source(
                "imagem", r["id"], r["revision"], _reference_label(r), lib.reference_review(r["id"])
            )
    return out


def look_keys(entity_id: str, look: InfluencerLook) -> list[tuple[str, str]]:
    keys = [("identidade", entity_id)]
    if look.variant_id:
        keys.append(("aparencia", look.variant_id))
    refs = ([look.master_reference_id] if look.master_reference_id else []) + [
        v.reference_id for v in look.views
    ]
    for ref in dict.fromkeys(refs):
        keys.append(("imagem", ref))
    return keys


def _state_text(source: ProfileSource) -> str:
    return STATE_LABELS.get(source.state, source.state) if source.state else "estado não registrado"


def approved_in_place(old: ProfileSource, new: ProfileSource) -> bool:
    """A fonte só passou de pendente para aprovada, sem mudar de revisão: não invalida a ficha."""
    return new.revision == old.revision and new.state == "approved" and old.state in UNDECIDED


def changes_since(
    recorded: list[ProfileSource], available: dict[tuple[str, str], ProfileSource]
) -> list[ProfileChange]:
    """Fontes gravadas que mudaram: outra revisão, outro estado, decisão refeita, ou retirada da Biblioteca. Uma fonte
    pendente que foi aprovada na mesma revisão não conta (``approved_in_place``); recusa, retirada de aprovação e nova
    decisão sobre fonte já decidida contam."""
    out: list[tuple[tuple[int, str], ProfileChange]] = []
    for old in recorded:
        new = available.get((old.kind, old.ref_id))
        label = (new or old).label
        order = (KIND_ORDER[old.kind], label)
        base = {
            "source_kind": old.kind,
            "ref_id": old.ref_id,
            "label": label,
            "recorded_revision": old.revision,
        }
        if new is None:
            out.append((order, ProfileChange(
                kind="retirado", current_revision=None, **base,
                message=f"{label}: foi removida da Biblioteca ou não é mais deste personagem.",
            )))  # fmt: skip
        elif new.revision != old.revision:
            out.append((order, ProfileChange(
                kind="revisao", current_revision=new.revision, **base,
                message=f"{label}: na revisão {new.revision} (a ficha usou a {old.revision}).",
            )))  # fmt: skip
        elif approved_in_place(old, new):
            continue
        elif new.state != old.state:
            out.append((order, ProfileChange(
                kind="estado", current_revision=new.revision, **base,
                message=f"{label}: era {_state_text(old)} e agora está {_state_text(new)} (mesma revisão).",
            )))  # fmt: skip
        elif new.decision_id != old.decision_id:
            out.append((order, ProfileChange(
                kind="estado", current_revision=new.revision, **base,
                message=f"{label}: a decisão foi refeita na mesma revisão {new.revision} ({_state_text(new)}).",
            )))  # fmt: skip
    return [c for _, c in sorted(out, key=lambda pair: pair[0])]


def _revision(row: sqlite3.Row) -> ProfileRevision:
    return ProfileRevision(
        revision=row["revision"], fields=InfluencerFields(**json.loads(row["fields_json"])),
        look=InfluencerLook(**json.loads(row["look_json"])),
        sources=[ProfileSource(**s) for s in json.loads(row["sources_json"])],
        author=row["author"], author_kind=row["author_kind"], note=row["note"], created_at=row["created_at"],
        status=row["status"], status_label=STATUS_LABELS[row["status"]], decided_by=row["decided_by"],
        decided_kind=row["decided_kind"], decided_at=row["decided_at"], decision_note=row["decision_note"],
    )  # fmt: skip


def _rows(conn: sqlite3.Connection, entity_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM influencer_profiles WHERE entity_id = ? ORDER BY revision DESC", (entity_id,)
    ).fetchall()


def content_blockers(revision: ProfileRevision) -> list[str]:
    """O que falta na própria revisão (campos essenciais, voz, imagem-mestra): só se resolve gravando outra."""
    f, look = revision.fields, revision.look
    out: list[str] = []
    required = (
        (f.adult_age, "Declare a faixa adulta (o influencer é uma pessoa adulta)."),
        (f.persona, "Escreva quem é o influencer (persona)."),
        (f.niche, "Diga o nicho."),
        (f.face, "Descreva o rosto."),
        (f.hair, "Descreva o cabelo."),
        (f.skin, "Descreva a pele."),
        (f.body, "Descreva o corpo."),
        (f.signature_trait, "Diga o traço absurdo-marca (reconhecível em meio segundo)."),
        (f.disclosure, "Escreva a indicação de personagem virtual criado com IA."),
    )
    out += [message for value, message in required if not value]
    if len(f.catchphrases) < 3:
        out.append(f"Escreva os 3 bordões (há {len(f.catchphrases)}).")
    if f.voice and not f.voice_rights:
        out.append(
            "A voz precisa da origem e do consentimento (ou deixe a voz em branco: post sem fala vale)."
        )
    if not look.master_reference_id:
        out.append("Escolha a imagem-mestra.")
    return out


def approval_blockers(
    revision: ProfileRevision, changes: list[ProfileChange], available: dict[tuple[str, str], ProfileSource]
) -> list[str]:
    """O que impede aprovar esta revisão: o que falta nela e as fontes (sem mudança desde a gravação e todas
    aprovadas AGORA: a gravada pode ter sido aprovada depois, na mesma revisão)."""
    out = content_blockers(revision)
    if changes:
        out.append(
            "As fontes mudaram depois desta revisão: grave uma revisão nova com as fontes atuais. "
            + " ".join(c.message for c in changes[:4])
        )
        return out
    for recorded in revision.sources:
        source = available.get((recorded.kind, recorded.ref_id), recorded)
        if source.state != "approved":
            out.append(
                f"{source.label}: sem aprovação na Biblioteca (rev. {source.revision}: {_state_text(source)})."
            )
    return out


def _options(lib: LibraryData, store: MediaStore, entity: sqlite3.Row) -> ProfileOptions:
    available = available_sources(lib, entity)
    identity = available[("identidade", entity["id"])]
    variants = [
        VariantOption(
            id=v["id"], name=v["name"], revision=v["revision"], state=available[("aparencia", v["id"])].state or "",
            state_label=available[("aparencia", v["id"])].state_label or "",
            decision_id=available[("aparencia", v["id"])].decision_id,
        )
        for v in lib.variants.values() if v["entity_id"] == entity["id"]
    ]  # fmt: skip
    references = []
    for r in lib.references.values():
        if r["entity_id"] != entity["id"]:
            continue
        src = available[("imagem", r["id"])]
        references.append(ReferenceOption(
            id=r["id"], variant_id=r["variant_id"] if r["variant_id"] in lib.variants else None,
            caption=r["caption"], asset=image_asset(store, lib.assets[r["asset_id"]]), revision=r["revision"],
            state=src.state or "", state_label=src.state_label or "", decision_id=src.decision_id,
        ))  # fmt: skip
    return ProfileOptions(
        entity_revision=entity["revision"], entity_state=identity.state or "",
        entity_state_label=identity.state_label or "", entity_decision_id=identity.decision_id,
        identity_spec=entity["identity_spec"], variants=variants, references=references,
    )  # fmt: skip


def view_in(
    conn: sqlite3.Connection, store: MediaStore, entity: sqlite3.Row, lib: LibraryData | None = None
) -> InfluencerProfileView:
    lib = lib or load_library(conn, entity["project_id"])
    available = available_sources(lib, entity)
    revisions = [_revision(r) for r in _rows(conn, entity["id"])]
    current = revisions[0] if revisions else None
    approved = next((r for r in revisions if r.status == "approved"), None)
    # Como a ficha dramática: vale a mais nova; se ela foi recusada, a aprovada anterior.
    shown = approved if current is not None and current.status == "rejected" else current
    changes = changes_since(current.sources, available) if current else []
    shown_changes = (
        changes if shown is current else (changes_since(shown.sources, available) if shown else [])
    )
    blockers = approval_blockers(current, changes, available) if current and current.status == "draft" else []
    return InfluencerProfileView(
        project_id=entity["project_id"], entity_id=entity["id"], entity_name=entity["name"], current=current,
        approved=approved, shown=shown, changes=changes, needs_review=bool(changes), shown_changes=shown_changes,
        shown_needs_review=bool(shown_changes), approval_blockers=blockers, options=_options(lib, store, entity),
        revisions=revisions,
    )  # fmt: skip


def profile_view(db: Database, store: MediaStore, entity_id: str) -> InfluencerProfileView:
    with db.read() as conn:
        return view_in(conn, store, character_row(conn, entity_id))


def _check_look(lib: LibraryData, entity_id: str, look: InfluencerLook) -> None:
    if look.variant_id is not None:
        variant = lib.variants.get(look.variant_id)
        if variant is None or variant["entity_id"] != entity_id:
            raise InvalidOperation("A aparência escolhida não é deste personagem.", code="look_invalid")
    seen: set[str] = set()
    picked = ([look.master_reference_id] if look.master_reference_id else []) + [
        v.reference_id for v in look.views
    ]
    for i, ref_id in enumerate(picked):
        ref = lib.references.get(ref_id)
        if ref is None or ref["entity_id"] != entity_id:
            raise InvalidOperation("Uma imagem escolhida não é deste personagem.", code="look_invalid")
        variant = ref["variant_id"] if ref["variant_id"] in lib.variants else None
        if variant != look.variant_id:
            raise InvalidOperation(
                "Mestra e vistas precisam ser da aparência escolhida (troque a aparência ou as imagens).",
                code="look_invalid",
            )
        # As vistas não se repetem (a mestra pode ser também uma das vistas).
        if i > 0 or not look.master_reference_id:
            if ref_id in seen:
                raise InvalidOperation("Uma imagem foi escolhida em duas vistas.", code="look_invalid")
            seen.add(ref_id)


def _sources_changed(changes: list[ProfileChange], what: str) -> InvalidOperation:
    return InvalidOperation(
        f"{what} " + " ".join(c.message for c in changes[:6]),
        code="profile_sources_changed",
        changes=[c.model_dump() for c in changes],
    )


def save_profile(
    db: Database, store: MediaStore, entity_id: str, data: ProfileSave, actor: str, actor_kind: str
) -> InfluencerProfileView:
    """Grava uma revisão nova em rascunho. A tela envia o que leu (sources_read): se o cadastro, a aparência ou uma
    imagem escolhida mudou desde então, nada é gravado."""
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        entity = character_row(conn, entity_id)
        rows = _rows(conn, entity_id)
        latest = rows[0]["revision"] if rows else 0
        if data.expected_revision != latest:
            raise RevisionConflict(
                f"A ficha de influencer de “{entity['name']}” está na revisão {latest} (o pedido esperava a "
                f"{data.expected_revision}). Nada foi gravado.",
                current_revision=latest,
            )
        lib = load_library(conn, entity["project_id"])
        _check_look(lib, entity_id, data.look)
        available = available_sources(lib, entity)
        sources = [available[key] for key in look_keys(entity_id, data.look)]
        read = {(s.kind, s.ref_id): s for s in data.sources_read}
        unread = [s for s in sources if (s.kind, s.ref_id) not in read]
        if unread:
            raise InvalidOperation(
                "A tela não enviou a leitura de: " + ", ".join(s.label for s in unread) + ". Releia e grave de novo. "
                "Nada foi gravado.",
                code="profile_sources_changed", changes=[],
            )  # fmt: skip
        recorded = [
            ProfileSource(kind=s.kind, ref_id=s.ref_id, revision=read[(s.kind, s.ref_id)].revision, label=s.label,
                          state=read[(s.kind, s.ref_id)].state, decision_id=read[(s.kind, s.ref_id)].decision_id)
            for s in sources
        ]  # fmt: skip
        changes = changes_since(recorded, available)
        if changes:
            raise _sources_changed(
                changes, "A Biblioteca mudou depois da leitura em que a ficha se baseou: releia e grave de novo. "
                "Nada foi gravado.",
            )  # fmt: skip
        revision = latest + 1
        conn.execute(
            "INSERT INTO influencer_profiles (entity_id, revision, project_id, fields_json, look_json, sources_json, "
            "author, author_kind, note, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft')",
            (entity_id, revision, entity["project_id"], dumps(data.fields.model_dump()),
             dumps(data.look.model_dump()), dumps([s.model_dump() for s in sources]), actor, kind,
             (data.note or "").strip() or None, now),
        )  # fmt: skip
        record_history(
            conn, entity["project_id"], "influencer_profile_saved",
            f"Ficha de influencer de “{entity['name']}”: revisão {revision} gravada em rascunho "
            f"({len(sources)} fontes da Biblioteca conferidas).",
            actor, subject_type="influencer_profile", subject_id=entity_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return view_in(conn, store, entity, lib)


def decide_profile(
    db: Database, store: MediaStore, entity_id: str, data: ProfileDecision, actor: str, actor_kind: str
) -> InfluencerProfileView:
    now = utc_now()
    kind = "agent" if actor_kind == "agent" else "human"
    with db.transaction() as conn:
        entity = character_row(conn, entity_id)
        rows = _rows(conn, entity_id)
        if not rows:
            raise NotFound(f"“{entity['name']}” ainda não tem ficha de influencer.", entity_id=entity_id)
        latest = _revision(rows[0])
        if data.expected_revision != latest.revision:
            raise RevisionConflict(
                f"A ficha está na revisão {latest.revision} (o pedido esperava a {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=latest.revision,
            )
        if latest.status != "draft":
            raise InvalidOperation(
                f"A revisão {latest.revision} já foi {latest.status_label}: grave uma revisão nova.",
                code="profile_decided",
            )
        lib = load_library(conn, entity["project_id"])
        if data.decision == "approved":
            available = available_sources(lib, entity)
            changes = changes_since(latest.sources, available)
            if changes:
                raise _sources_changed(
                    changes, "As fontes mudaram depois desta revisão: grave uma revisão nova com as fontes atuais "
                    "antes de aprovar.",
                )  # fmt: skip
            blockers = approval_blockers(latest, changes, available)
            if blockers:
                raise InvalidOperation(
                    "A ficha ainda não pode ser aprovada: " + " ".join(blockers),
                    code="profile_not_ready", blockers=blockers,
                )  # fmt: skip
        conn.execute(
            "UPDATE influencer_profiles SET status = ?, decided_by = ?, decided_kind = ?, decided_at = ?, "
            "decision_note = ? WHERE entity_id = ? AND revision = ?",
            (data.decision, actor, kind, now, (data.note or "").strip() or None, entity_id, latest.revision),
        )
        record_history(
            conn, entity["project_id"], "influencer_profile_decided",
            f"Ficha de influencer de “{entity['name']}”: revisão {latest.revision} {STATUS_LABELS[data.decision]}"
            + (f" ({data.note.strip()})" if data.note and data.note.strip() else "") + ".",
            actor, subject_type="influencer_profile", subject_id=entity_id, subject_revision=latest.revision,
            now=now,
        )  # fmt: skip
        return view_in(conn, store, entity, lib)


def view_label(view: str) -> str:
    return VIEW_LABELS.get(view, view)
