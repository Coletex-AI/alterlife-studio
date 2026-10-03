"""Da leitura narrativa ACEITA para rascunhos na Biblioteca: prévia (o que será criado, reaproveitado e vinculado) e
aplicação em lote.

Regras:
- Identidade (traços permanentes) vem do contexto da leitura; cada APARÊNCIA vem do rótulo dado na cena (bebê,
  moça…). Emoção, intenção e comportamento NÃO entram na ficha: são da cena e ficam na leitura.
- Item existente é reaproveitado (sugestão por nome parecido, ou a ligação lembrada de uma aplicação anterior); o
  texto de uma ficha existente nunca é trocado. A diferença aparece na prévia.
- Itens novos entram em RASCUNHO, com papel na história, evidências, dúvidas e autoria nas notas.
- Repetir não duplica: o mapa “nome na leitura → item” e “rótulo → aparência” é gravado.
- Vínculo existente com outra aparência é mantido (e avisado), não trocado.
- A aplicação registra quem decidiu e se foi usuário ou agente, e de qual leitura veio cada cena; quando a leitura
  de uma cena muda depois, a prévia mostra o que dependia da versão anterior.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
import uuid

from ..domain.errors import DomainError, InvalidOperation
from ..domain.library import EntityBlockLink, EntityBlocksUpdate, EntityCreate, EntityView, VariantCreate
from ..domain.narrative import (
    BlockReadingEntry,
    LibraryApply,
    LibraryApplyResult,
    LibraryPlan,
    PlanItem,
    PlanLink,
    PlanOccurrence,
    PlanSuggestion,
    PlanVariant,
)
from ..library.service import add_entity_variant, create_entity, get_entity, library_view, set_entity_blocks
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from .service import narrative_view

STOPWORDS = {"a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "em", "na", "no", "um", "uma", "com"}
REUSE_SCORE = 0.5
SUGGEST_SCORE = 0.34
KIND_ORDER = {"character": 0, "setting": 1, "prop": 2}
RULES = [
    "Identidade vem do contexto da leitura; cada aparência vem do rótulo dado na cena.",
    "Emoção, intenção e comportamento ficam na leitura da cena: não entram na ficha.",
    "Ficha existente não é alterada; a diferença aparece aqui. Itens novos entram em rascunho.",
    "Vincular muda o elenco da cena: prompts dessas cenas ficam desatualizados.",
    "Vínculo já confirmado (ligação lembrada, ou item parecido já vinculado à mesma cena) é reaproveitado sem nova "
    "escolha. Nome igual sozinho não prova identidade: único candidato vem pré-selecionado para conferir; mais de um "
    "fica em “Escolha…”. Repetir não duplica: a escolha fica gravada.",
    "Grafias diferentes que apontam para a mesma ficha (vínculo confirmado) ficam numa linha só, com as aparências, "
    "cenas e evidências de cada uma.",
    "Ficha parecida que traz no nome algo que a leitura não cita (ex.: um balde que a cena não mostra) não é "
    "pré-selecionada: a diferença aparece para decidir.",
]


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().casefold()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def _tokens(text: str) -> set[str]:
    return {t for t in _norm(text).split() if t not in STOPWORDS}


def _score(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return round(len(ta & tb) / len(ta | tb), 2) if ta and tb else 0.0


def _stem(word: str) -> str:
    w = _norm(word)
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def _content_words(text: str) -> list[str]:
    """Palavras com conteúdo (na grafia original, sem repetir), para mostrar a diferença a quem decide."""
    seen: dict[str, str] = {}
    for word in re.findall(r"\w+", text or ""):
        stem = _stem(word)
        if len(stem) >= 3 and stem not in STOPWORDS and not stem.isdigit():
            seen.setdefault(stem, word.lower())
    return list(seen.values())


def _differences(d: _Draft, entity: EntityView) -> tuple[list[str], bool]:
    """O que a ficha sugerida traz e a leitura não cita. Devolve (textos, o nome difere).

    Só o NOME decide: a identidade de uma ficha costuma ser mais rica que a leitura de uma cena; ela aparece como
    informação, para quem decide ver o que entraria na cena junto com a ficha.
    """
    read = {
        _stem(w) for w in _content_words(" ".join([d.name, d.identity or "", *(a[2] for a in d.appearances)]))
    }
    in_name = [w for w in _content_words(entity.name) if _stem(w) not in read]
    if not in_name:
        return [], False
    skip = read | {_stem(w) for w in in_name}
    in_identity = [w for w in _content_words(entity.identity_spec) if _stem(w) not in skip][:8]
    scenes = sorted(e.position for e in d.blocks.values())
    where = ("da cena " if len(scenes) == 1 else "das cenas ") + ", ".join(f"{p:02d}" for p in scenes)
    out = [
        f"A ficha “{entity.name}” traz no nome {', '.join(f'“{w}”' for w in in_name)}, que a leitura {where} não "
        "cita. Usar esta ficha poria isso na cena; a ficha não é alterada."
    ]
    if in_identity:
        out.append(f"A identidade da ficha também descreve: {', '.join(in_identity)}.")
    return out, True


def _merge_same_entity(items: list[PlanItem]) -> list[PlanItem]:
    """Junta numa linha as grafias da leitura que apontam para a mesma ficha por vínculo confirmado.

    Só vínculo confirmado (ligação lembrada ou ficha já vinculada à cena) agrupa: o único candidato pré-selecionado
    e o “Escolha…” ficam em linha própria, para a dúvida não sumir dentro do grupo.
    """
    groups: dict[str, list[PlanItem]] = {}
    for item in items:
        if item.action == "reuse" and item.entity_id and item.link_reason in ("remembered", "linked_scenes"):
            groups.setdefault(item.entity_id, []).append(item)
    out: list[PlanItem] = []
    done: set[str] = set()
    for item in items:
        group = groups.get(item.entity_id or "", [])
        if len(group) < 2 or not any(g is item for g in group):
            out.append(item)
            continue
        if item.entity_id in done:
            continue
        done.add(item.entity_id or "")
        primary = next((i for i in group if _norm(i.name) == _norm(i.entity_name or "")), group[0])
        variants: dict[str, PlanVariant] = {}
        for i in group:
            for v in i.variants:
                k = _norm(v.label)
                if k not in variants:
                    variants[k] = v.model_copy(deep=True)
                    continue
                m = variants[k]
                m.blocks = sorted(set(m.blocks) | set(v.blocks))
                m.evidence = list(dict.fromkeys(m.evidence + v.evidence))[:8]
                m.spec = m.spec or v.spec
                if v.action == "reuse":
                    m.action, m.variant_id = "reuse", m.variant_id or v.variant_id
        links: dict[str, PlanLink] = {}
        for i in group:
            for link in i.links:
                links.setdefault(link.block_id, link)
        names = [i.name for i in group]
        warnings = [
            f"Grafias da leitura agrupadas nesta linha: {', '.join(f'“{n}”' for n in names)} — todas são "
            f"“{primary.entity_name}” (vínculo confirmado)."
        ]
        for i in group:
            warnings += [w for w in i.warnings if w not in warnings]
        remembered = all(i.remembered for i in group)
        out.append(
            primary.model_copy(
                update={
                    "remembered": remembered,
                    "link_reason": "remembered" if remembered else "linked_scenes",
                    "identity": primary.identity or next((i.identity for i in group if i.identity), None),
                    "identity_note": primary.identity_note
                    or next((i.identity_note for i in group if i.identity_note), None),
                    "variants": list(variants.values()),
                    "links": sorted(links.values(), key=lambda link: link.position),
                    "sources": {k: v for i in group for k, v in i.sources.items()},
                    "stale": [x for i in group for x in i.stale],
                    "warnings": warnings,
                    "aliases": names,
                    "occurrences": [
                        PlanOccurrence(
                            key=i.key,
                            name=i.name,
                            positions=sorted(link.position for link in i.links),
                            variants=i.variants,
                            sources=i.sources,
                            link_reason=i.link_reason,
                        )
                        for i in group
                    ],
                }
            )
        )
    return out


def _reading_version(view) -> str:
    sources = {
        "context": view.context_proposal_id,
        "blocks": {b.block_id: b.proposal_id for b in view.blocks if b.reading is not None},
    }
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()[:16]


class _Draft:
    def __init__(self, kind: str, name: str) -> None:
        self.kind = kind
        self.name = name
        self.identity: str | None = None
        self.identity_basis: str | None = None
        self.role: str | None = None
        self.appearances: list[
            tuple[BlockReadingEntry, str | None, str, list[str]]
        ] = []  # (bloco, rótulo, texto, frames)
        self.blocks: dict[str, BlockReadingEntry] = {}
        self.doubts: list[str] = []
        self.evidence: list[str] = []

    @property
    def key(self) -> str:
        return f"{self.kind}:{_norm(self.name)}"


def _collect(view) -> tuple[dict[str, _Draft], list[str]]:
    drafts: dict[str, _Draft] = {}
    left_out: list[str] = []

    def draft(kind: str, name: str) -> _Draft:
        d = _Draft(kind, name)
        return drafts.setdefault(d.key, d)

    if view.context is not None:
        for person in view.context.characters:
            d = draft("character", person.name)
            d.role = person.description
            if person.identity:
                d.identity, d.identity_basis = person.identity, person.basis
    for entry in view.blocks:
        reading = entry.reading
        if reading is None:
            continue
        for person in reading.characters:
            d = draft("character", person.name)
            d.blocks[entry.block_id] = entry
            if person.appearance is not None:
                d.appearances.append(
                    (
                        entry,
                        person.appearance_label,
                        person.appearance.text,
                        person.appearance.evidence.frame_ids,
                    )
                )
                d.evidence += person.appearance.evidence.frame_ids
            elif person.appearance_label:
                d.appearances.append((entry, person.appearance_label, "", []))
        if reading.setting is not None:
            if reading.setting_name:
                d = draft("setting", reading.setting_name)
                d.blocks[entry.block_id] = entry
                if reading.setting_appearance_label:
                    # O que muda no cenário nesta cena (hora, clima, luz) vira aparência; o cenário em si, identidade.
                    d.appearances.append(
                        (
                            entry,
                            reading.setting_appearance_label,
                            reading.setting.text,
                            reading.setting.evidence.frame_ids,
                        )
                    )
                elif d.identity is None:
                    d.identity, d.identity_basis = reading.setting.text, reading.setting.basis
                d.evidence += reading.setting.evidence.frame_ids
            else:
                left_out.append(
                    f"Cena {entry.position:02d}: cenário sem nome curto na leitura — não vira item."
                )
        for obj in reading.objects:
            if obj.name:
                d = draft("prop", obj.name)
                d.blocks[entry.block_id] = entry
                if d.identity is None:
                    d.identity, d.identity_basis = obj.text, obj.basis
                d.evidence += obj.evidence.frame_ids
            else:
                left_out.append(
                    f"Cena {entry.position:02d}: objeto sem nome (“{obj.text[:60]}”) — não vira item."
                )
        for doubt in reading.uncertainties:
            for d in drafts.values():
                if entry.block_id in d.blocks and doubt not in d.doubts:
                    d.doubts.append(f"Cena {entry.position:02d}: {doubt}")
    return drafts, left_out


def _notes(d: _Draft, agents: set[str]) -> str:
    lines = [
        f"Proposto pela leitura narrativa ({', '.join(sorted(agents)) or 'agente'}) — rascunho para revisão."
    ]
    if d.role:
        lines.append(f"Papel na história: {d.role}")
    if d.identity and d.identity_basis:
        lines.append(f"Base da identidade: {d.identity_basis}.")
    for entry, label, text, _frames in d.appearances:
        if text:
            lines.append(f"Cena {entry.position:02d}{f' ({label})' if label else ''}: {text}")
    if d.evidence:
        lines.append("Frames de evidência: " + ", ".join(dict.fromkeys(d.evidence)))
    if d.doubts:
        lines.append("Dúvidas: " + " | ".join(d.doubts))
    lines.append("Emoções e intenções ficam na leitura de cada cena (página História), não nesta ficha.")
    return "\n".join(lines)[:9000]


def _variant_plan(
    d: _Draft, entity: EntityView | None, vmap: dict[tuple[str, str], str]
) -> tuple[list[PlanVariant], list[str]]:
    groups: dict[str, list[tuple[BlockReadingEntry, str, list[str]]]] = {}
    labels: dict[str, str] = {}
    unlabeled: list[int] = []
    for entry, label, text, frames in d.appearances:
        if not label:
            unlabeled.append(entry.position)
            continue
        k = _norm(label)
        labels.setdefault(k, label)
        groups.setdefault(k, []).append((entry, text, frames))
    warnings = []
    if unlabeled:
        warnings.append(
            "Aparência sem rótulo nas cenas "
            + ", ".join(f"{p:02d}" for p in sorted(set(unlabeled)))
            + ": o vínculo fica na aparência principal."
        )
    out: list[PlanVariant] = []
    for k, rows in groups.items():
        existing = None
        if entity is not None:
            mapped = vmap.get((entity.id, k))
            existing = next((v for v in entity.variants if v.id == mapped), None) or next(
                (v for v in entity.variants if _norm(v.name) == k), None
            )
        first = next((r for r in rows if r[1]), rows[0])
        out.append(
            PlanVariant(
                label=labels[k],
                spec=first[1],
                action="reuse" if existing else "create",
                variant_id=existing.id if existing else None,
                blocks=sorted({r[0].position for r in rows}),
                evidence=list(dict.fromkeys(f for r in rows for f in r[2]))[:8],
            )
        )
    return out, warnings


def build_plan(db: Database, store: MediaStore, project_id: str) -> LibraryPlan:
    view = narrative_view(db, project_id)
    library = library_view(db, store, project_id)
    entities = {e.id: e for e in library.entities}
    with db.read() as conn:
        mapped = {
            r["item_key"]: (r["entity_id"], json.loads(r["sources_json"]))
            for r in conn.execute("SELECT * FROM narrative_library_map WHERE project_id = ?", (project_id,))
        }
        vmap = {
            (r["entity_id"], r["label_key"]): r["variant_id"]
            for r in conn.execute(
                "SELECT m.* FROM narrative_variant_map m JOIN library_entities e ON e.id = m.entity_id "
                "WHERE e.project_id = ?",
                (project_id,),
            )
        }
        last = conn.execute(
            "SELECT id, actor, actor_kind, created_at, result_json FROM narrative_library_applications "
            "WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    agents = {b.agent for b in view.blocks if b.agent} | (
        {view.context_agent} if view.context_agent else set()
    )
    drafts, left_out = _collect(view)
    items: list[PlanItem] = []
    for d in sorted(drafts.values(), key=lambda x: (KIND_ORDER[x.kind], x.name.casefold())):
        same_kind = [e for e in library.entities if e.kind == d.kind]
        suggestions = sorted(
            (
                PlanSuggestion(
                    entity_id=e.id, name=e.name, state=e.review.state.value, score=_score(d.name, e.name)
                )
                for e in same_kind
            ),
            key=lambda s: -s.score,
        )
        suggestions = [s for s in suggestions if s.score >= SUGGEST_SCORE][:4]
        remembered = d.key in mapped and mapped[d.key][0] in entities
        entity = entities[mapped[d.key][0]] if remembered else None
        link_reason = "remembered" if remembered else None
        warnings: list[str] = []
        if entity is None and d.blocks:
            # Vínculo já confirmado: um item parecido JÁ está vinculado a estas cenas (decisão anterior, na aplicação
            # ou no "Onde aparece"). Nome igual sozinho não basta; nome + vínculo confirmado, sim.
            linked = [
                s for s in suggestions
                if s.score >= REUSE_SCORE and set(d.blocks) & {b.block_id for b in entities[s.entity_id].blocks}
            ]  # fmt: skip
            if len(linked) == 1:
                entity, link_reason = entities[linked[0].entity_id], "linked_scenes"
        preselected = False
        differences: list[str] = []
        name_differs = False
        if entity is None and d.blocks and len(suggestions) == 1:
            # Único candidato do mesmo tipo: vem pré-selecionado na revisão em lote, com aviso (não comprova identidade).
            # Se a ficha traz no nome algo que a leitura não cita (vassoura × “Vassoura e balde”), pede decisão.
            candidate = entities[suggestions[0].entity_id]
            differences, name_differs = _differences(d, candidate)
            if name_differs:
                entity = candidate
            else:
                entity, link_reason, preselected = candidate, "single_candidate", True
        elif entity is None and d.blocks and suggestions and suggestions[0].score >= REUSE_SCORE:
            differences, _ = _differences(d, entities[suggestions[0].entity_id])
        if not d.blocks:
            action = "skip"
            warnings.append("Aparece só no contexto (nenhuma cena lida com ele): não vira item por padrão.")
        elif link_reason == "remembered":
            action = "reuse"  # ligação decidida numa aplicação anterior
        elif link_reason == "linked_scenes":
            action = "reuse"
            scenes = sorted(d.blocks[b.block_id].position for b in entity.blocks if b.block_id in d.blocks)
            warnings.append(
                f"Usa “{entity.name}”, já vinculado às cenas {', '.join(f'{p:02d}' for p in scenes)} "
                "(vínculo confirmado antes): nenhuma escolha nova."
            )
        elif preselected:
            action = "reuse"
            warnings.append(
                f"Pré-selecionado: “{entity.name}” é o único item parecido do mesmo tipo. Nome parecido não prova "
                "identidade: confira antes de aplicar (ou troque a escolha)."
            )
        elif name_differs and entity is not None:
            action = "decide"
            warnings.append(
                f"Nome parecido com “{entity.name}”, mas a ficha traz o que a leitura não cita (veja a diferença): "
                "escolha usar a ficha mesmo assim, criar um item novo ou ignorar."
            )
        elif suggestions and suggestions[0].score >= REUSE_SCORE:
            action = "decide"  # mais de um candidato: a ambiguidade fica explícita
            entity = entities[suggestions[0].entity_id]
            warnings.append(
                f"{len(suggestions)} itens parecidos ({', '.join(s.name for s in suggestions)}): escolha qual é, ou crie um novo."
            )
        else:
            action = "create"
            entity = None
        identity_note = None
        if entity is not None and d.identity and _norm(d.identity) != _norm(entity.identity_spec):
            identity_note = (
                f"Ficha {'aprovada' if entity.review.state.value == 'approved' else 'existente'} mantida; "
                "a identidade lida aparece aqui só para comparar."
            )
        variants, vwarn = _variant_plan(d, entity, vmap) if d.kind in ("character", "setting") else ([], [])
        warnings += vwarn
        label_of = {}
        for entry, label, _t, _f in d.appearances:
            if label:
                label_of[entry.block_id] = label
        current_links = {b.block_id: b.variant_id for b in (entity.blocks if entity else [])}
        variant_names = {v.id: v.name for v in (entity.variants if entity else [])}
        links: list[PlanLink] = []
        for block_id, entry in sorted(d.blocks.items(), key=lambda kv: kv[1].position):
            label = label_of.get(block_id)
            if block_id in current_links:
                links.append(
                    PlanLink(block_id=block_id, position=entry.position, variant_label=label, action="exists")
                )
                have = variant_names.get(current_links[block_id] or "")
                if label and (have or "").casefold() != label.casefold():
                    warnings.append(
                        f"Cena {entry.position:02d}: já vinculado com a aparência “{have or 'principal'}”; mantido "
                        f"(a leitura diz “{label}”)."
                    )
            else:
                links.append(
                    PlanLink(block_id=block_id, position=entry.position, variant_label=label, action="add")
                )
        sources = {block_id: entry.proposal_id or "" for block_id, entry in d.blocks.items()}
        stale: list[str] = []
        if remembered:
            before = mapped[d.key][1]
            for block_id, proposal in sources.items():
                if block_id in before and before[block_id] != proposal:
                    stale.append(
                        f"Cena {d.blocks[block_id].position:02d}: a leitura mudou depois da última aplicação "
                        f"(proposta {before[block_id][:8]} → {proposal[:8]}); confira aparência e vínculo."
                    )
        items.append(
            PlanItem(
                key=d.key,
                kind=d.kind,  # type: ignore[arg-type]
                name=d.name,
                action=action,  # type: ignore[arg-type]
                entity_id=entity.id if entity else None,
                entity_name=entity.name if entity else None,
                entity_state=entity.review.state.value if entity else None,
                remembered=remembered,
                link_reason=link_reason,
                preselected=preselected,
                suggestions=suggestions,
                identity=d.identity,
                identity_note=identity_note,
                notes=_notes(d, agents),
                variants=variants,
                links=links,
                sources=sources,
                stale=stale,
                warnings=warnings,
                differences=differences,
            )
        )
    return LibraryPlan(
        project_id=project_id,
        reading_version=_reading_version(view),
        items=_merge_same_entity(items),
        left_out=left_out,
        rules=RULES,
        last_application=(
            {
                "id": last["id"],
                "actor": last["actor"],
                "actor_kind": last["actor_kind"],
                "created_at": last["created_at"],
                **json.loads(last["result_json"]),
            }
            if last
            else None
        ),  # fmt: skip
    )


def restrict_to_blocks(items: list[PlanItem], block_ids: set[str]) -> list[PlanItem]:
    """Os itens da prévia só no que toca estas cenas: vínculos, aparências e origens delas (o resto fica para depois)."""
    positions = {link.position for i in items for link in i.links if link.block_id in block_ids}
    out: list[PlanItem] = []
    for item in items:
        links = [link for link in item.links if link.block_id in block_ids]
        if not links:
            continue
        out.append(
            item.model_copy(
                update={
                    "links": links,
                    "variants": [
                        v.model_copy(update={"blocks": [p for p in v.blocks if p in positions]})
                        for v in item.variants
                        if set(v.blocks) & positions
                    ],
                    "sources": {k: v for k, v in item.sources.items() if k in block_ids},
                    "occurrences": [
                        o.model_copy(
                            update={
                                "sources": {k: v for k, v in o.sources.items() if k in block_ids},
                                "positions": [p for p in o.positions if p in positions],
                            }
                        )
                        for o in item.occurrences
                        if set(o.sources) & block_ids
                    ],
                }
            )
        )
    return out


def apply_plan(
    db: Database, store: MediaStore, project_id: str, data: LibraryApply, actor: str, actor_kind: str
) -> LibraryApplyResult:
    plan = build_plan(db, store, project_id)
    if data.reading_version != plan.reading_version:
        raise InvalidOperation(
            "A leitura aceita mudou depois desta prévia: veja a prévia de novo antes de aplicar.",
            code="reading_changed",
        )
    by_key = {i.key: i for i in plan.items}
    unknown = [c.key for c in data.choices if c.key not in by_key]
    if unknown:
        raise InvalidOperation("Item que não está na prévia.", code="unknown_item", items=unknown)
    choices = {c.key: c for c in data.choices}
    scoped = data.block_ids is not None
    items = restrict_to_blocks(plan.items, set(data.block_ids)) if scoped else plan.items
    undecided = [
        i.name for i in items if (choices[i.key].action if i.key in choices else i.action) == "decide"
    ]
    if undecided:
        raise InvalidOperation(
            "Escolha o que fazer com: "
            + ", ".join(undecided)
            + " (usar o existente, criar novo ou ignorar).",
            code="choice_required",
            items=undecided,
        )
    application_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO narrative_library_applications (id, project_id, reading_version, choices_json, result_json, "
            "actor, actor_kind, created_at) VALUES (?, ?, ?, ?, '{}', ?, ?, ?)",
            (application_id, project_id, plan.reading_version, dumps([c.model_dump() for c in data.choices]), actor,
             actor_kind, now),
        )  # fmt: skip
    created: list[str] = []
    reused: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []
    variants_created = links_added = 0
    for item in items:
        choice = choices.get(item.key)
        action = choice.action if choice else item.action
        if action == "skip":
            skipped.append(item.name)
            continue
        try:
            if action == "create":
                entity = create_entity(
                    db, store, project_id,
                    EntityCreate(kind=item.kind, name=item.name[:120], identity_spec=(item.identity or "")[:10000],
                                 notes=item.notes),
                    actor,
                )  # fmt: skip
                created.append(item.name)
            else:
                entity_id = (choice.entity_id if choice and choice.entity_id else None) or item.entity_id
                if entity_id is None:
                    raise InvalidOperation(
                        f"“{item.name}”: escolha o item existente a usar.", code="missing_entity"
                    )
                entity = get_entity(db, store, entity_id)
                if entity.project_id != project_id or entity.kind != item.kind:
                    raise InvalidOperation(
                        f"“{item.name}”: item de outro tipo ou projeto.", code="wrong_entity"
                    )
                reused.append(f"{item.name} → {entity.name}")
            variant_ids: dict[str, str] = {}
            for variant in item.variants:
                k = _norm(variant.label)
                existing = next((v for v in entity.variants if _norm(v.name) == k), None)
                if (
                    existing is None
                    and variant.variant_id
                    and any(v.id == variant.variant_id for v in entity.variants)
                ):
                    existing = next(v for v in entity.variants if v.id == variant.variant_id)
                if existing is None:
                    note = (
                        f"Da leitura narrativa (cenas {', '.join(f'{p:02d}' for p in variant.blocks)})."
                        + (f" Frames: {', '.join(variant.evidence)}." if variant.evidence else "")
                    )
                    existing = add_entity_variant(
                        db,
                        store,
                        entity.id,
                        VariantCreate(name=variant.label[:120], variant_spec=variant.spec, notes=note),
                        actor,
                    )
                    variants_created += 1
                variant_ids[k] = existing.id
            entity = get_entity(db, store, entity.id)
            current = {b.block_id: b.variant_id for b in entity.blocks}
            wanted = dict(current)
            for link in item.links:
                if link.block_id not in current:
                    wanted[link.block_id] = (
                        variant_ids.get(_norm(link.variant_label)) if link.variant_label else None
                    )
            added = [b for b in wanted if b not in current]
            if added:
                set_entity_blocks(
                    db, store, entity.id,
                    EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=b, variant_id=v) for b, v in wanted.items()]),
                    actor,
                )  # fmt: skip
                links_added += len(added)
            with db.transaction() as conn:
                # Linha agrupada: cada grafia fica lembrada na mesma ficha (repetir não separa nem duplica).
                for key, sources in [(o.key, o.sources) for o in item.occurrences] or [
                    (item.key, item.sources)
                ]:
                    if scoped:  # por cena: as origens das outras cenas aplicadas antes continuam valendo
                        old = conn.execute(
                            "SELECT sources_json FROM narrative_library_map WHERE project_id = ? AND item_key = ?",
                            (project_id, key),
                        ).fetchone()
                        sources = {**(json.loads(old["sources_json"]) if old else {}), **sources}
                    conn.execute(
                        "INSERT INTO narrative_library_map (project_id, item_key, entity_id, sources_json, "
                        "application_id, updated_at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (project_id, item_key) "
                        "DO UPDATE SET entity_id = excluded.entity_id, sources_json = excluded.sources_json, "
                        "application_id = excluded.application_id, updated_at = excluded.updated_at",
                        (project_id, key, entity.id, dumps(sources), application_id, utc_now()),
                    )
                for k, vid in variant_ids.items():
                    conn.execute(
                        "INSERT INTO narrative_variant_map (entity_id, label_key, variant_id, application_id) "
                        "VALUES (?, ?, ?, ?) ON CONFLICT (entity_id, label_key) DO UPDATE SET "
                        "variant_id = excluded.variant_id, application_id = excluded.application_id",
                        (entity.id, k, vid, application_id),
                    )
        except DomainError as exc:
            errors.append(f"{item.name}: {exc}")
    result = LibraryApplyResult(
        application_id=application_id,
        created=created,
        reused=reused,
        skipped=skipped,
        variants_created=variants_created,
        links_added=links_added,
        links_changed=0,
        errors=errors,
        message=(
            f"{len(created)} item(ns) criado(s) em rascunho, {len(reused)} reaproveitado(s), {variants_created} "
            f"aparência(s) nova(s), {links_added} vínculo(s) com cenas."
            + (f" {len(errors)} com erro (o resto foi aplicado; repetir é seguro)." if errors else "")
        ),
    )
    who = "agente" if actor_kind == "agent" else "usuário"
    with db.transaction() as conn:
        conn.execute(
            "UPDATE narrative_library_applications SET result_json = ? WHERE id = ?",
            (dumps(result.model_dump(exclude={"application_id", "message"})), application_id),
        )
        record_history(
            conn,
            project_id,
            "narrative_library_applied",
            f"Leitura narrativa levada à Biblioteca por {actor} ({who}): {result.message}",
            actor,
            subject_type="narrative_library_application",
            subject_id=application_id,
            details={"actor_kind": actor_kind, "reading_version": plan.reading_version, "created": created,
                     "reused": reused, "errors": errors},
            now=utc_now(),
        )  # fmt: skip
    return result
