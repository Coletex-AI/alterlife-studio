"""Papéis da adaptação: para cada personagem, cenário ou objeto da leitura, uma decisão que vale para todas as cenas.

- Decisões: ``keep`` (traz a ficha do projeto de origem), ``project`` (item deste projeto), ``other_project`` (cópia de
  outro projeto, com origem e versão), ``new`` (ficha nova) e ``omit`` (tira da cena; a atuação dele sai do texto).
- Aparências: cada rótulo da leitura (ex.: “Menina”, “Moça”) aponta para uma aparência do item escolhido (ou para a
  principal); uma aparência nova pode ser criada na hora.
- Traços essenciais: o que sustenta a história no original e o equivalente na adaptação (ex.: “rosa imperial branca,
  rara e valorizada” → “lichia, a fruta imperial”). Ficam registrados e alimentam o glossário.
- Glossário: termo do original → equivalente, aplicado ao texto que vem da leitura (ação, objetos, falas); termo com
  equivalente vazio só é vigiado. O que sobrar do original no texto de geração vira dúvida no prompt (resolver ou
  assumir antes de aprovar e exportar).
- Aplicar ao trecho: o elenco das cenas passa a ser o da adaptação (com a aparência mapeada) e o mapa “nome na leitura →
  item” faz quem age e quem fala no texto ter o nome novo. A leitura não muda.
"""

from __future__ import annotations

import functools
import json
import re
import sqlite3
import unicodedata
import uuid
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation
from ..domain.library import EntityBlockLink, EntityBlocksUpdate, EntityCreate, EntityPatch, VariantCreate
from ..library.service import (
    add_entity_variant,
    create_entity,
    get_entity,
    library_view,
    set_entity_blocks,
    update_entity,
)
from ..narrative.service import narrative_view
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from .copy import CopyRequest, copy_entity

Decision = Literal["keep", "project", "other_project", "new", "omit"]
DECISION_LABELS = {
    "keep": "manter (ficha do projeto de origem)",
    "project": "usar item deste projeto",
    "other_project": "trazer de outro projeto (cópia com origem)",
    "new": "criar ficha nova",
    "omit": "tirar da cena",
}
KIND_LABELS = {"character": "personagem", "setting": "cenário", "prop": "objeto"}


def norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().casefold()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def role_key(kind: str, name: str) -> str:
    return f"{kind}:{norm(name)}"


# ------------------------------------------------------------------------------------------------------------- modelos


class NewVariant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    variant_spec: str = Field(default="", max_length=4000)


class AppearanceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_label: str = Field(default="", max_length=120)
    variant_id: str | None = None
    new_variant: NewVariant | None = None


class TraitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original: str = Field(min_length=1, max_length=500)
    equivalent: str = Field(min_length=1, max_length=500)


class NewEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    identity_spec: str = Field(default="", max_length=10000)
    style_spec: str = Field(default="", max_length=10000)


class RoleDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_key: str = Field(min_length=3, max_length=300)
    decision: Decision
    entity_id: str | None = Field(default=None, description="decision=project: item deste projeto.")
    source_entity_id: str | None = Field(default=None, description="decision=other_project: item a copiar.")
    name: str | None = Field(
        default=None, max_length=120, description="Nome da cópia neste projeto (keep/other_project)."
    )
    new: NewEntity | None = Field(default=None, description="decision=new: a ficha nova.")
    appearances: list[AppearanceIn] = Field(default_factory=list, max_length=40)
    traits: list[TraitIn] = Field(default_factory=list, max_length=20)
    rationale: str = Field(default="", max_length=4000)


class GlossaryEntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original: str = Field(min_length=1, max_length=200)
    replacement: str = Field(
        default="", max_length=200, description="Vazio = só vigiar (o termo vira dúvida)."
    )
    note: str = Field(default="", max_length=500)


class GlossaryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entries: list[GlossaryEntryIn] = Field(max_length=200)


class ApplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=200)


class RoleAppearance(BaseModel):
    original_label: str
    scenes: list[int]
    variant_id: str | None = None
    variant_name: str | None = None


class RoleView(BaseModel):
    role_key: str
    kind: str
    original_name: str
    scenes: list[int]
    block_ids: list[str]
    what_reading_says: list[str] = Field(
        description="Como a leitura descreve o papel (aparência, ação), por cena."
    )
    context: str | None = Field(default=None, description="O papel na história, pelo contexto aceito.")
    appearances: list[RoleAppearance]
    decision: Decision | None = None
    decision_label: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None
    entity_state: str | None = None
    entity_variants: list[dict] = Field(default_factory=list)
    origin: dict | None = None
    traits: list[dict] = Field(default_factory=list)
    rationale: str = ""
    revision: int = 0
    actor: str | None = None
    actor_kind: str | None = None
    updated_at: str | None = None


class AdaptationView(BaseModel):
    project_id: str
    derived_from: dict | None
    roles: list[RoleView]
    glossary: list[dict]
    decided: int
    undecided: int


class ApplyResult(BaseModel):
    message: str
    links: list[str]
    unlinked: list[str]


# ------------------------------------------------------------------------------------------------------- texto e mapa


@dataclass
class Adaptation:
    """O que a adaptação muda no texto que vem da leitura (carregado por projeto)."""

    names: dict[str, str] = field(default_factory=dict)  # papel → nome do item
    labels: dict[tuple[str, str], str | None] = field(
        default_factory=dict
    )  # (papel, rótulo) → aparência (None = principal)
    omitted: set[str] = field(default_factory=set)
    glossary: list[tuple[str, str]] = field(
        default_factory=list
    )  # (original, equivalente); equivalente "" = vigiar
    watch: list[tuple[str, str]] = field(default_factory=list)  # (termo do original, como a adaptação chama)


def _pattern(term: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)


def adapt_text(text: str, glossary: list[tuple[str, str]]) -> str:
    """Troca os termos do original pelos equivalentes (do mais longo ao mais curto; mantém a maiúscula inicial)."""
    # Função pura do texto e do glossário, chamada milhares de vezes por abertura da Cena (P64): memorizada.
    return _adapt_text(text, tuple((g[0], g[1]) for g in glossary))


@functools.lru_cache(maxsize=4096)
def _adapt_text(text: str, glossary: tuple[tuple[str, str], ...]) -> str:
    for original, replacement in sorted(glossary, key=lambda g: -len(g[0])):
        if not replacement:
            continue

        def sub(m: re.Match, replacement: str = replacement) -> str:
            first = m.group(0)[:1]
            return replacement[:1].upper() + replacement[1:] if first.isupper() else replacement

        text = _pattern(original).sub(sub, text)
    return text


def load_adaptation(conn: sqlite3.Connection, project_id: str) -> Adaptation | None:
    roles = conn.execute("SELECT * FROM adaptation_roles WHERE project_id = ?", (project_id,)).fetchall()
    glossary = conn.execute(
        "SELECT original, replacement FROM adaptation_glossary WHERE project_id = ?", (project_id,)
    ).fetchall()
    if not roles and not glossary:
        return None
    out = Adaptation(glossary=[(g["original"], g["replacement"]) for g in glossary])
    for r in roles:
        if r["decision"] == "omit":
            out.omitted.add(r["role_key"])
            continue
        if not r["entity_id"]:
            continue
        entity = conn.execute("SELECT name FROM library_entities WHERE id = ?", (r["entity_id"],)).fetchone()
        if entity is None:
            continue
        out.names[r["role_key"]] = entity["name"]
        if norm(r["original_name"]) not in norm(
            entity["name"]
        ):  # “vassoura” → “vassoura de palha” não é resto
            out.watch.append((r["original_name"], entity["name"]))
        for a in conn.execute(
            "SELECT a.original_label, v.name FROM adaptation_appearances a LEFT JOIN library_variants v ON v.id = a.variant_id "
            "WHERE a.role_id = ?",
            (r["id"],),
        ):
            out.labels[(r["role_key"], a["original_label"])] = a["name"]
    out.watch += [(g[0], g[1]) for g in out.glossary]
    return out


def production_titles(conn: sqlite3.Connection, project_id: str, titles: dict[str, str]) -> dict[str, str]:
    """Título de produção de cada cena (bloco → título): o da leitura pelo glossário da adaptação. É o que vai no texto
    de geração e no pacote; a leitura e o título da cena não mudam. Sem adaptação, é o próprio título."""
    adaptation = load_adaptation(conn, project_id)
    if adaptation is None:
        return dict(titles)
    return {block_id: adapt_text(title, adaptation.glossary) for block_id, title in titles.items()}


def original_traces(text: str, adaptation: Adaptation) -> list[tuple[str, str]]:
    """Termos do original que ainda aparecem no texto (termo, como a adaptação chama)."""
    # Função pura do texto e da adaptação: a abertura da Cena a chama várias vezes por cena com os mesmos dados
    # (P64), então o resultado é memorizado pela chave completa (texto, nomes, termos vigiados).
    return list(
        _original_traces(text, tuple(sorted(adaptation.names.values())), tuple(adaptation.watch))
    )


@functools.lru_cache(maxsize=1024)
def _original_traces(
    text: str, names: tuple[str, ...], watch: tuple[tuple[str, str], ...]
) -> tuple[tuple[str, str], ...]:
    # O que já é da adaptação (nomes novos e equivalentes) não conta como resto do original: “vassoura de palha” não
    # acusa “vassoura”. Do termo mais longo ao mais curto, cada trecho achado sai antes de procurar o próximo.
    for own in sorted({*names, *(r for _t, r in watch if r)}, key=len, reverse=True):
        text = _pattern(own).sub(" ", text)
    found: dict[str, tuple[str, str]] = {}
    for term, replacement in sorted(watch, key=lambda w: -len(w[0])):
        if term and norm(term) not in found and _pattern(term).search(text):
            found[norm(term)] = (term, replacement)
            text = _pattern(term).sub(" ", text)
    return tuple(found.values())


# --------------------------------------------------------------------------------------------------------------- papéis


def _roles_from_readings(view) -> dict[str, dict]:
    roles: dict[str, dict] = {}

    def add(kind: str, name: str, entry, label: str | None, said: str | None) -> None:
        key = role_key(kind, name)
        role = roles.setdefault(key, {"kind": kind, "name": name, "blocks": {}, "labels": {}, "said": []})
        role["blocks"][entry.block_id] = entry.position
        role["labels"].setdefault(label or "", set()).add(entry.position)
        if said:
            role["said"].append(f"Cena {entry.position:02d}: {said}")

    for entry in view.blocks:
        r = entry.reading
        if r is None:
            continue
        for c in r.characters:
            add("character", c.name, entry, c.appearance_label, c.appearance.text if c.appearance else None)
        if r.setting_name:
            add(
                "setting",
                r.setting_name,
                entry,
                r.setting_appearance_label,
                r.setting.text if r.setting else None,
            )
        for o in r.objects:
            if o.name:
                add("prop", o.name, entry, None, o.text)
    return roles


def adaptation_view(db: Database, store: MediaStore, project_id: str) -> AdaptationView:
    view = narrative_view(db, project_id)
    found = _roles_from_readings(view)
    context = {norm(c.name): c.description for c in (view.context.characters if view.context else [])}
    library = {e.id: e for e in library_view(db, store, project_id).entities}
    with db.read() as conn:
        project = conn.execute(
            "SELECT derived_from_project_id, derived_json FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        rows = {
            r["role_key"]: r
            for r in conn.execute("SELECT * FROM adaptation_roles WHERE project_id = ?", (project_id,))
        }
        maps = {}
        for r in rows.values():
            maps[r["role_key"]] = {
                a["original_label"]: a["variant_id"]
                for a in conn.execute("SELECT * FROM adaptation_appearances WHERE role_id = ?", (r["id"],))
            }
        glossary = [dict(g) for g in conn.execute(
            "SELECT original, replacement, note, actor, actor_kind, created_at FROM adaptation_glossary WHERE project_id = ? "
            "ORDER BY original", (project_id,))]  # fmt: skip
        from .copy import _origin_view  # noqa: PLC0415

        origins = {
            r["entity_id"]: _origin_view(conn, r["entity_id"]) for r in rows.values() if r["entity_id"]
        }
    roles: list[RoleView] = []
    for key, f in found.items():
        row = rows.get(key)
        entity = library.get(row["entity_id"]) if row is not None and row["entity_id"] else None
        variants = {v.id: v.name for v in entity.variants} if entity else {}
        mapping = maps.get(key, {})
        roles.append(
            RoleView(
                role_key=key, kind=f["kind"], original_name=f["name"], scenes=sorted(f["blocks"].values()),
                block_ids=list(f["blocks"]), what_reading_says=f["said"][:8],
                context=context.get(norm(f["name"])),
                appearances=[
                    RoleAppearance(original_label=label, scenes=sorted(pos), variant_id=mapping.get(label),
                                   variant_name=variants.get(mapping.get(label) or ""))
                    for label, pos in f["labels"].items()
                ],
                decision=row["decision"] if row else None,
                decision_label=DECISION_LABELS[row["decision"]] if row else None,
                entity_id=entity.id if entity else None, entity_name=entity.name if entity else None,
                entity_state=entity.review.state.value if entity else None,
                entity_variants=[{"id": v.id, "name": v.name, "state": v.review.state.value} for v in entity.variants] if entity else [],
                origin=origins[entity.id].model_dump() if entity and origins.get(entity.id) else None,
                traits=json.loads(row["traits_json"]) if row else [], rationale=row["rationale"] if row else "",
                revision=row["revision"] if row else 0, actor=row["actor"] if row else None,
                actor_kind=row["actor_kind"] if row else None, updated_at=row["updated_at"] if row else None,
            )
        )  # fmt: skip
    roles.sort(key=lambda r: (["character", "setting", "prop"].index(r.kind), min(r.scenes), r.original_name))
    derived = None
    if project and project["derived_from_project_id"]:
        info = json.loads(project["derived_json"] or "{}")
        derived = {"project_id": project["derived_from_project_id"], "name": info.get("source_name"), **info}
    decided = sum(1 for r in roles if r.decision)
    return AdaptationView(project_id=project_id, derived_from=derived, roles=roles, glossary=glossary,
                          decided=decided, undecided=len(roles) - decided)  # fmt: skip


def _origin_entity(db: Database, store: MediaStore, project_id: str, key: str, name: str, kind: str) -> str:
    """Item do projeto de origem que representa o papel (mapa da leitura, ou nome igual)."""
    with db.read() as conn:
        row = conn.execute(
            "SELECT derived_from_project_id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        source = row["derived_from_project_id"] if row else None
        if not source:
            raise InvalidOperation(
                "“Manter” só vale em projeto derivado (traz a ficha do projeto de origem).",
                code="not_derived",
            )
        found = conn.execute(
            "SELECT m.entity_id FROM narrative_library_map m JOIN library_entities e ON e.id = m.entity_id "
            "WHERE m.project_id = ? AND m.item_key = ? AND e.deleted = 0",
            (source, key),
        ).fetchone()
    if found:
        return found["entity_id"]
    for e in library_view(db, store, source).entities:
        if e.kind.value == kind and norm(e.name) == norm(name):
            return e.id
    raise InvalidOperation(
        f"O projeto de origem não tem ficha para “{name}”: escolha outro item ou crie uma ficha nova.",
        code="no_origin_entity",
    )


def decide_role(
    db: Database, store: MediaStore, project_id: str, data: RoleDecisionIn, actor: str, actor_kind: str
) -> RoleView:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    current = adaptation_view(db, store, project_id)
    role = next((r for r in current.roles if r.role_key == data.role_key), None)
    if role is None:
        raise InvalidOperation("Papel que não está nas leituras aceitas deste projeto.", code="unknown_role")
    entity_id: str | None = None
    if data.decision == "keep":
        source_id = _origin_entity(db, store, project_id, role.role_key, role.original_name, role.kind)
        entity_id = copy_entity(
            db, store, project_id, CopyRequest(source_entity_id=source_id, name=data.name), actor, actor_kind
        ).entity.id
    elif data.decision == "other_project":
        if not data.source_entity_id:
            raise InvalidOperation("Escolha o item do outro projeto.", code="missing_source")
        entity_id = copy_entity(
            db,
            store,
            project_id,
            CopyRequest(source_entity_id=data.source_entity_id, name=data.name),
            actor,
            actor_kind,
        ).entity.id
    elif data.decision == "project":
        if not data.entity_id:
            raise InvalidOperation("Escolha o item deste projeto.", code="missing_entity")
        entity = get_entity(db, store, data.entity_id)
        if entity.project_id != project_id:
            raise InvalidOperation(
                "O item é de outro projeto: use “trazer de outro projeto”.", code="other_project_entity"
            )
        entity_id = entity.id
    elif data.decision == "new":
        if data.new is None:
            raise InvalidOperation("Descreva a ficha nova (nome e identidade).", code="missing_new")
        with db.read() as conn:
            old_row = conn.execute(
                "SELECT r.entity_id FROM adaptation_roles r JOIN library_entities e ON e.id = r.entity_id "
                "WHERE r.project_id = ? AND r.role_key = ? AND r.decision = 'new' AND e.deleted = 0",
                (project_id, data.role_key),
            ).fetchone()
        if old_row is not None:
            # Rever uma ficha nova não cria outra: a mesma ficha recebe o texto revisto (nova revisão, com histórico).
            current_entity = get_entity(db, store, old_row["entity_id"])
            patch = {k: v for k, v in (("name", data.new.name), ("identity_spec", data.new.identity_spec),
                                       ("style_spec", data.new.style_spec)) if getattr(current_entity, k) != v}  # fmt: skip
            if patch:
                update_entity(
                    db, store, current_entity.id, current_entity.revision, EntityPatch(**patch), actor
                )
            entity_id = current_entity.id
        note = f"Criada para a adaptação no papel de “{role.original_name}”." + (
            f" {data.rationale}" if data.rationale else ""
        )
        entity_id = entity_id or create_entity(
            db, store, project_id,
            EntityCreate(kind=role.kind, name=data.new.name, identity_spec=data.new.identity_spec,
                         style_spec=data.new.style_spec, notes=note[:10000]),
            actor,
        ).id  # fmt: skip
    if entity_id is not None:
        entity = get_entity(db, store, entity_id)
        if entity.kind.value != role.kind:
            raise InvalidOperation(
                f"O papel é de {KIND_LABELS[role.kind]}; o item escolhido não.", code="wrong_kind"
            )
    mapping: dict[str, str | None] = {}
    for a in data.appearances:
        if entity_id is None:
            break
        if a.new_variant is not None:
            entity = get_entity(db, store, entity_id)
            existing = next((v for v in entity.variants if norm(v.name) == norm(a.new_variant.name)), None)
            variant_id = existing.id if existing else add_entity_variant(
                db, store, entity_id, VariantCreate(name=a.new_variant.name, variant_spec=a.new_variant.variant_spec,
                                                    notes=f"Aparência da adaptação para “{a.original_label or 'sem rótulo'}” de “{role.original_name}”."),
                actor,
            ).id  # fmt: skip
        else:
            variant_id = a.variant_id
            if variant_id and variant_id not in {v.id for v in get_entity(db, store, entity_id).variants}:
                raise InvalidOperation("Aparência que não é do item escolhido.", code="unknown_variant")
        mapping[a.original_label] = variant_id
    now = utc_now()
    with db.transaction() as conn:
        old = conn.execute(
            "SELECT * FROM adaptation_roles WHERE project_id = ? AND role_key = ?",
            (project_id, data.role_key),
        ).fetchone()
        traits = dumps([t.model_dump() for t in data.traits])
        if old is None:
            role_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO adaptation_roles (id, project_id, role_key, kind, original_name, decision, entity_id, traits_json, "
                "rationale, revision, actor, actor_kind, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
                (role_id, project_id, data.role_key, role.kind, role.original_name, data.decision, entity_id, traits,
                 data.rationale, actor, actor_kind, now, now),
            )  # fmt: skip
        else:
            role_id = old["id"]
            conn.execute(
                "UPDATE adaptation_roles SET decision = ?, entity_id = ?, traits_json = ?, rationale = ?, revision = revision + 1, "
                "actor = ?, actor_kind = ?, updated_at = ? WHERE id = ?",
                (data.decision, entity_id, traits, data.rationale, actor, actor_kind, now, role_id),
            )
            conn.execute("DELETE FROM adaptation_appearances WHERE role_id = ?", (role_id,))
        for label, variant_id in mapping.items():
            conn.execute(
                "INSERT INTO adaptation_appearances (role_id, original_label, variant_id) VALUES (?, ?, ?)",
                (role_id, label, variant_id),
            )
        name = get_entity(db, store, entity_id).name if entity_id else None
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, project_id, "adaptation_role_decided",
            f"Papel “{role.original_name}” ({KIND_LABELS[role.kind]}): {DECISION_LABELS[data.decision]}"
            + (f" → “{name}”" if name else "") + f", por {actor} ({who}).",
            actor, subject_type="adaptation_role", subject_id=role_id,
            details={"actor_kind": actor_kind, "decision": data.decision, "entity_id": entity_id,
                     "appearances": mapping, "traits": [t.model_dump() for t in data.traits], "rationale": data.rationale,
                     "previous": dict(old) if old else None},
            now=now,
        )  # fmt: skip
    return next(r for r in adaptation_view(db, store, project_id).roles if r.role_key == data.role_key)


def set_glossary(
    db: Database, project_id: str, data: GlossaryUpdate, actor: str, actor_kind: str
) -> list[dict]:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    seen = [norm(e.original) for e in data.entries]
    if len(seen) != len(set(seen)):
        raise InvalidOperation("Termo do original repetido no glossário.", code="duplicate_term")
    now = utc_now()
    with db.transaction() as conn:
        before = [dict(r) for r in conn.execute(
            "SELECT original, replacement, note FROM adaptation_glossary WHERE project_id = ?", (project_id,))]  # fmt: skip
        conn.execute("DELETE FROM adaptation_glossary WHERE project_id = ?", (project_id,))
        for e in data.entries:
            conn.execute(
                "INSERT INTO adaptation_glossary (id, project_id, original, replacement, note, actor, actor_kind, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    project_id,
                    e.original.strip(),
                    e.replacement.strip(),
                    e.note.strip(),
                    actor,
                    actor_kind,
                    now,
                ),
            )
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, project_id, "adaptation_glossary_set",
            f"Glossário da adaptação gravado por {actor} ({who}): {len(data.entries)} termo(s).", actor,
            subject_type="project", subject_id=project_id,
            details={"actor_kind": actor_kind, "before": before, "after": [e.model_dump() for e in data.entries]}, now=now,
        )  # fmt: skip
        return [dict(r) for r in conn.execute(
            "SELECT original, replacement, note, actor, actor_kind, created_at FROM adaptation_glossary WHERE project_id = ? "
            "ORDER BY original", (project_id,))]  # fmt: skip


def desired_cast(view: AdaptationView, reading, block_id: str) -> tuple[dict[str, str | None], list[str]]:
    """Elenco da cena pela adaptação: {item: aparência} e os papéis da cena ainda sem decisão."""
    by_key = {r.role_key: r for r in view.roles}
    wanted: dict[str, str | None] = {}
    missing: list[str] = []

    def take(kind: str, name: str, label: str | None) -> None:
        role = by_key.get(role_key(kind, name))
        if role is None or role.decision is None:
            missing.append(name)
            return
        if role.decision == "omit" or not role.entity_id:
            return
        mapped = next((a for a in role.appearances if a.original_label == (label or "")), None)
        wanted[role.entity_id] = mapped.variant_id if mapped else None

    for c in reading.characters:
        take("character", c.name, c.appearance_label)
    if reading.setting_name:
        take("setting", reading.setting_name, reading.setting_appearance_label)
    for o in reading.objects:
        if o.name:
            take("prop", o.name, None)
    return wanted, missing


def apply_adaptation(
    db: Database, store: MediaStore, project_id: str, data: ApplyIn, actor: str, actor_kind: str
) -> ApplyResult:
    """Leva as decisões às cenas: elenco com a aparência mapeada e o mapa de nomes (a leitura não muda)."""
    view = adaptation_view(db, store, project_id)
    narrative = {e.block_id: e for e in narrative_view(db, project_id).blocks}
    wanted: dict[str, dict[str, str | None]] = {}
    for block_id in data.block_ids:
        entry = narrative.get(block_id)
        if entry is None or entry.reading is None:
            raise InvalidOperation("Cena sem leitura aceita: nada a adaptar.", code="no_reading")
        cast, missing = desired_cast(view, entry.reading, block_id)
        if missing:
            raise InvalidOperation(
                f"Cena {entry.position:02d}: decida antes os papéis "
                + ", ".join(f"“{m}”" for m in missing)
                + ".",
                code="role_undecided",
            )
        wanted[block_id] = cast
    links: list[str] = []
    unlinked: list[str] = []
    selected = set(data.block_ids)
    positions = {k: v.position for k, v in narrative.items()}
    for entity in library_view(db, store, project_id).entities:
        current = {b.block_id: b.variant_id for b in entity.blocks}
        target = {b: v for b, v in current.items() if b not in selected}
        for block_id, cast in wanted.items():
            if entity.id in cast:
                target[block_id] = cast[entity.id]
        if target != current:
            set_entity_blocks(
                db, store, entity.id,
                EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=b, variant_id=v) for b, v in target.items()]),
                actor,
            )  # fmt: skip
            for b in sorted(set(target) - set(current), key=lambda x: positions.get(x, 0)):
                links.append(f"Cena {positions.get(b, 0):02d}: “{entity.name}”")
            for b in sorted(set(current) - set(target), key=lambda x: positions.get(x, 0)):
                unlinked.append(f"Cena {positions.get(b, 0):02d}: “{entity.name}” saiu")
    now = utc_now()
    with db.transaction() as conn:
        application_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO narrative_library_applications (id, project_id, reading_version, choices_json, result_json, actor, "
            "actor_kind, created_at) VALUES (?, ?, 'adaptacao', ?, ?, ?, ?, ?)",
            (application_id, project_id, dumps({"blocks": data.block_ids}), dumps({"links": links, "unlinked": unlinked}),
             actor, actor_kind, now),
        )  # fmt: skip
        for role in view.roles:
            if not role.entity_id or role.decision == "omit":
                conn.execute(
                    "DELETE FROM narrative_library_map WHERE project_id = ? AND item_key = ?",
                    (project_id, role.role_key),
                )
                continue
            conn.execute(
                "INSERT INTO narrative_library_map (project_id, item_key, entity_id, sources_json, application_id, updated_at) "
                "VALUES (?, ?, ?, '{}', ?, ?) ON CONFLICT (project_id, item_key) DO UPDATE SET entity_id = excluded.entity_id, "
                "application_id = excluded.application_id, updated_at = excluded.updated_at",
                (project_id, role.role_key, role.entity_id, application_id, now),
            )
        who = "agente" if actor_kind == "agent" else "usuário"
        message = (
            f"Adaptação aplicada às cenas {', '.join(f'{positions.get(b, 0):02d}' for b in data.block_ids)} por {actor} ({who}): "
            f"{len(links)} vínculo(s) novo(s), {len(unlinked)} retirado(s). A leitura não muda."
        )
        record_history(conn, project_id, "adaptation_applied", message, actor, subject_type="project", subject_id=project_id,
                       details={"actor_kind": actor_kind, "links": links, "unlinked": unlinked}, now=now)  # fmt: skip
    return ApplyResult(message=message, links=links, unlinked=unlinked)


def scene_adaptation(
    view: AdaptationView, reading, block_id: str, cast_now: dict[str, str | None]
) -> tuple[list[str], bool]:
    """(papéis sem decisão, precisa aplicar) para a esteira."""
    wanted, missing = desired_cast(view, reading, block_id)
    return missing, (not missing and wanted != cast_now)


def original_doubts(conn: sqlite3.Connection, prompt_id: str, project_id: str, text: str) -> list:
    """Traços do original que sobraram no texto de geração de um projeto adaptado: viram dúvida do prompt (resolver no
    texto ou assumir), como as dúvidas da leitura — e bloqueiam aprovação e exportação enquanto estiverem abertas."""
    from ..narrative.reading_doubts import ReadingDoubt  # noqa: PLC0415 - evita ciclo

    adaptation = load_adaptation(conn, project_id)
    if adaptation is None:
        return []
    decided = {
        r["doubt_key"]: r
        for r in conn.execute(
            "SELECT * FROM prompt_doubt_decisions WHERE prompt_id = ? ORDER BY id", (prompt_id,)
        )
    }
    out = []
    for term, replacement in original_traces(text, adaptation):
        key = f"original:{norm(term)}"
        d = decided.get(key)
        out.append(
            ReadingDoubt(
                key=key, kind="original", label="Traço do original",
                text=f"O texto de geração ainda cita “{term}”, do original"
                + (f" (na adaptação: “{replacement}”)" if replacement else "")
                + ". Troque no texto e marque resolvida, ou assuma se fizer sentido na adaptação.",
                decision={"decision": d["decision"], "note": d["note"], "actor": d["actor"], "actor_kind": d["actor_kind"],
                          "at": d["created_at"], "prompt_revision": d["prompt_revision"]} if d else None,
            )
        )  # fmt: skip
    return out


def is_adaptation(db: Database, project_id: str) -> bool:
    with db.read() as conn:
        row = conn.execute(
            "SELECT derived_from_project_id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        has_roles = conn.execute(
            "SELECT 1 FROM adaptation_roles WHERE project_id = ? LIMIT 1", (project_id,)
        ).fetchone()
    return bool((row and row["derived_from_project_id"]) or has_roles)
