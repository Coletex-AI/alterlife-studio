"""Contexto da história aceito por mudança (revisão integrada da rodada 2).

O contexto vale para a história inteira. Uma leitura de poucas cenas (pacote ou MCP) não pode apagar nem estreitar
esse contexto sem que a pessoa veja e escolha:
- campo ausente ou vazio na leitura = NÃO INFORMADO: o aceito fica como está;
- campo vazio hoje + valor na leitura = acréscimo (marcado por padrão);
- valor diferente do aceito = SUBSTITUIÇÃO (desmarcada por padrão; o atual e o proposto aparecem lado a lado);
- apagar só com pedido explícito da leitura (``remove`` / ``remove_characters``), também desmarcado por padrão;
- personagens se juntam pelo nome; acontecimentos e dúvidas novos são acrescentados ao fim da lista.
"""

from __future__ import annotations

import hashlib
import unicodedata

from ..domain.narrative import (
    CONTEXT_FIELD_LABELS,
    ContextChange,
    StoryCharacter,
    StoryContext,
)

SCALARS = ("synopsis", "premise", "conflict", "structure")
LISTS = ("characters", "main_events", "uncertainties")


def _norm(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(plain.casefold().split())


def _short(text: str) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:10]


def _character_text(c: StoryCharacter) -> str:
    return c.description + (f" — identidade: {c.identity}" if c.identity else "")


def informed_fields(ctx: StoryContext) -> list[str]:
    return [f for f in (*SCALARS, *LISTS) if getattr(ctx, f)]


def plan_changes(current: StoryContext | None, proposed: StoryContext) -> tuple[list[ContextChange], list[str]]:
    """Mudanças que a leitura propõe sobre o contexto aceito e os campos aceitos que ela não informa (mantidos)."""
    cur = current or StoryContext()
    changes: list[ContextChange] = []
    removing = set(proposed.remove)

    for field in SCALARS:
        label = CONTEXT_FIELD_LABELS[field]
        now, new = getattr(cur, field), getattr(proposed, field)
        if new is not None:
            if now is None:
                changes.append(ContextChange(key=field, field=field, label=label, kind="add", proposed=new, default=True))
            elif _norm(now) != _norm(new):
                changes.append(
                    ContextChange(key=field, field=field, label=label, kind="replace", current=now, proposed=new,
                                  default=False)
                )  # fmt: skip
        elif field in removing and now is not None:
            changes.append(
                ContextChange(key=f"remove:{field}", field=field, label=label, kind="remove", current=now,
                              default=False)
            )  # fmt: skip

    # Listas: "remove" apaga a lista aceita inteira (os itens novos entram depois, se escolhidos).
    for field in LISTS:
        existing = getattr(cur, field)
        if field in removing and existing:
            shown = (
                "; ".join(c.name for c in existing)
                if field == "characters"
                else "; ".join(e.text if hasattr(e, "text") else str(e) for e in existing)
            )
            changes.append(
                ContextChange(key=f"remove:{field}", field=field, label=CONTEXT_FIELD_LABELS[field], kind="remove",
                              current=shown, default=False)
            )  # fmt: skip

    by_name = {_norm(c.name): c for c in cur.characters}
    for person in proposed.characters:
        label = f"Personagem “{person.name}”"
        old = by_name.get(_norm(person.name))
        if old is None:
            changes.append(
                ContextChange(key=f"character:{_norm(person.name)}", field="characters", label=label, kind="add",
                              proposed=_character_text(person), default=True)
            )  # fmt: skip
        elif old.model_dump() != person.model_dump():
            changes.append(
                ContextChange(key=f"character:{_norm(person.name)}", field="characters", label=label,
                              kind="replace", current=_character_text(old), proposed=_character_text(person),
                              default=False)
            )  # fmt: skip
    for name in proposed.remove_characters:
        old = by_name.get(_norm(name))
        if old is not None and "characters" not in removing:
            changes.append(
                ContextChange(key=f"remove_character:{_norm(name)}", field="characters",
                              label=f"Personagem “{old.name}”", kind="remove", current=_character_text(old),
                              default=False)
            )  # fmt: skip

    known_events = {_norm(e.text) for e in cur.main_events}
    for event in proposed.main_events:
        if _norm(event.text) not in known_events:
            changes.append(
                ContextChange(key=f"event:{_short(event.text)}", field="main_events",
                              label="Acontecimento novo (vai para o fim da lista)", kind="add", proposed=event.text,
                              default=True)
            )  # fmt: skip
    known_doubts = {_norm(u) for u in cur.uncertainties}
    for doubt in proposed.uncertainties:
        if _norm(doubt) not in known_doubts:
            changes.append(
                ContextChange(key=f"doubt:{_short(doubt)}", field="uncertainties", label="Dúvida nova", kind="add",
                              proposed=doubt, default=True)
            )  # fmt: skip

    touched = {c.field for c in changes} | set(informed_fields(proposed))
    kept = [CONTEXT_FIELD_LABELS[f] for f in informed_fields(cur) if f not in touched]
    return changes, kept


def apply_changes(current: StoryContext | None, proposed: StoryContext, keys: set[str]) -> StoryContext:
    """O contexto aceito depois de aplicar só as mudanças escolhidas (as outras ficam como estão)."""
    data = (current or StoryContext()).model_dump()
    data["remove"], data["remove_characters"] = [], []
    for field in SCALARS:
        if field in keys:
            data[field] = getattr(proposed, field)
        elif f"remove:{field}" in keys:
            data[field] = None
    for field in LISTS:
        if f"remove:{field}" in keys:
            data[field] = []
    people = [StoryCharacter.model_validate(c) for c in data["characters"]]
    for name in proposed.remove_characters:
        if f"remove_character:{_norm(name)}" in keys:
            people = [c for c in people if _norm(c.name) != _norm(name)]
    for person in proposed.characters:
        if f"character:{_norm(person.name)}" not in keys:
            continue
        at = next((i for i, c in enumerate(people) if _norm(c.name) == _norm(person.name)), None)
        if at is None:
            people.append(person)
        else:
            people[at] = person
    data["characters"] = [c.model_dump() for c in people]
    for event in proposed.main_events:
        if f"event:{_short(event.text)}" in keys:
            data["main_events"].append(event.model_dump())
    for doubt in proposed.uncertainties:
        if f"doubt:{_short(doubt)}" in keys:
            data["uncertainties"].append(doubt)
    return StoryContext.model_validate(data)
