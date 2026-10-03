"""Entrega 2.4: propostas de prompt a partir da leitura narrativa ACEITA e das fichas atuais da Biblioteca.

Para cada bloco com leitura aceita (blocos sem leitura não recebem nada):
- Ação: onde, o que acontece, começo e fim, objetos e, por personagem (com o nome do item da Biblioteca), o que se
  vê, a emoção traduzida em atuação visível, a intenção e a mudança — cada trecho marcado (visto / dito / inferido /
  proposto). Incertezas ficam escritas como incertezas.
- Falas: cada fala com o personagem atribuído pela leitura (e a certeza, quando não é alta).
- Identidade e Estilo: refeitos pelo modelo do estúdio a partir das fichas atuais (aparência certa na cena).
- Câmera, Composição, Continuidade e duração NÃO entram: são decisões de direção. "Evitar" só muda se ainda for o
  texto padrão do modelo (que dizia "sem voz gerada"); escrito pela direção, fica, com aviso se conflitar.
A proposta passa pelo fluxo normal: mostra as diferenças; aceitar cria revisão em rascunho; aprovar é outra decisão.
"""

from __future__ import annotations

import json
from collections.abc import Iterable

from pydantic import BaseModel, Field

from ..adaptation.service import adapt_text, load_adaptation
from ..domain.errors import DomainError
from ..domain.narrative import BlockReading, Claim
from ..domain.prompts import PROPOSAL_FORMAT, CastVersionRef, PromptCreate
from ..domain.timecode import format_seconds_ptbr
from ..prompts import service as prompts
from ..prompts.proposals import import_prompt_proposal
from ..prompts.template import DEFAULT_NEGATIVES, draft_fields
from ..storage.database import Database, utc_now
from ..storyboard.speech import Span, crossing_note, overlap, speech_owner
from .library_plan import _norm
from .service import narrative_view

TAG = {"observado": "visto", "dito": "dito", "inferido": "inferido", "proposto": "proposto"}
NEGATIVES_WITH_SPEECH = (
    "Sem legendas, textos sobrepostos ou marcas d'água; falas só em português do Brasil; não mudar forma, cor nem o "
    "número dos personagens; não acrescentar personagens fora do elenco do bloco."
)
AGENT = "Estúdio — pela leitura narrativa"


class BlockPromptProposal(BaseModel):
    block_id: str
    position: int
    prompt_id: str | None = None
    prompt_created: bool = False
    proposal_id: str | None = None
    fields: list[str] = Field(default_factory=list)
    reading_proposal_id: str | None = None
    skipped: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ReadingPromptsRequest(BaseModel):
    block_ids: list[str] | None = Field(
        default=None, max_length=500, description="Vazio = todos os blocos com leitura."
    )


class ReadingPromptsResult(BaseModel):
    items: list[BlockPromptProposal]
    message: str


def _t(claim: Claim) -> str:
    """Só o texto: a base (visto/dito/inferido) e a certeza ficam na leitura, não no texto de geração."""
    return claim.text.rstrip(".")


def _names(conn, project_id: str) -> dict[str, str]:
    """Nome na leitura → nome do item da Biblioteca (mapa gravado na 2.2)."""
    rows = conn.execute(
        "SELECT m.item_key, e.name FROM narrative_library_map m JOIN library_entities e ON e.id = m.entity_id "
        "WHERE m.project_id = ? AND e.deleted = 0",
        (project_id,),
    )
    return {r["item_key"]: r["name"] for r in rows}


def _who(name: str | None, names: dict[str, str]) -> str:
    if not name:
        return "Locutor não identificado"
    return names.get(f"character:{_norm(name)}", name)


def action_text(reading: BlockReading, names: dict[str, str], adaptation=None) -> str:
    """Ação para o texto de geração: só direção (onde, o que acontece, atuação, objetos).

    Base de cada trecho, certeza e incertezas da leitura NÃO entram: ficam na página História, no Estúdio e no pacote
    de análise; as dúvidas essenciais viram decisão no prompt antes de aprovar.
    """
    lines = []
    if reading.setting:
        lines.append(f"Onde: {_t(reading.setting)}.")
    if reading.action:
        lines.append(f"O que acontece: {_t(reading.action)}.")
    if reading.initial_state:
        lines.append(f"Começa: {_t(reading.initial_state)}.")
    if reading.final_state:
        lines.append(f"Termina: {_t(reading.final_state)}.")
    if reading.characters:
        lines.append("Atuação:")
    for person in reading.characters:
        key = f"character:{_norm(person.name)}"
        if adaptation is not None and key in adaptation.omitted:
            continue  # papel tirado da cena na adaptação: a atuação dele não vai ao texto
        parts: list[str] = []
        seen = [_t(b) for b in person.behavior]
        if seen:
            parts.append("o que se vê: " + "; ".join(seen))
        if person.emotion:
            # Emoção vira atuação visível (rosto, olhar, postura), sem virar traço permanente do personagem.
            how = "pelo que se vê acima" if seen else "no rosto, no olhar e na postura, sem exagero"
            parts.append(f"emoção a transmitir {how}: {_t(person.emotion)}")
        if person.intention:
            parts.append(f"intenção: {_t(person.intention)}")
        if person.change:
            parts.append(f"muda: {_t(person.change)}")
        if parts:
            look = person.appearance_label
            if adaptation is not None and (key, look or "") in adaptation.labels:
                look = adaptation.labels[(key, look or "")]  # aparência mapeada na adaptação (None = principal)
            label = f" [{look}]" if look else ""
            lines.append(f"• {_who(person.name, names)}{label}: " + " · ".join(parts) + ".")
    objects = [_t(o) for o in reading.objects]
    if objects:
        lines.append("Objetos: " + "; ".join(objects) + ".")
    text = "\n".join(lines)
    return adapt_text(text, adaptation.glossary) if adaptation is not None else text


def dialogue_text(
    reading: BlockReading, names: dict[str, str], segments: dict, block: Span, blocks: list[Span], adaptation=None
) -> str:
    """Falas da cena com o texto completo e os tempos na cena.

    Fala que atravessa um limite: vai inteira para o bloco dono (o que tem a maior parte), com o intervalo original
    dito em direção ("a voz entra 0,22 s antes…"); o outro bloco recebe só a instrução de não gerá-la. Assim ela
    não se perde nem sai duas vezes na montagem.
    """
    lines = []
    listed = set()
    for link in reading.dialogue:
        seg = segments.get(link.segment_id)
        if seg is None:
            continue
        listed.add(link.segment_id)
        owner = speech_owner(seg["start_us"], seg["end_us"], blocks)
        if owner is not None and owner.id != block.id:
            lines.append(_not_here(seg, block, owner))
            continue
        start = format_seconds_ptbr(max(0, seg["start_us"] - block.start_us))
        end = format_seconds_ptbr(min(seg["end_us"], block.end_us) - block.start_us)
        crossing = crossing_note(seg["start_us"], seg["end_us"], block, blocks)
        lines.append(
            f"{_who(link.speaker, names)}: “{seg['text']}” ({start}–{end} s nesta cena"
            + (f"; {crossing}" if crossing else "")
            + ")"
        )
    # Fala de outro bloco que entra neste (não está na leitura desta cena): só a instrução de não gerá-la aqui.
    for seg_id, seg in segments.items():
        if seg_id in listed or not (seg["start_us"] < block.end_us and seg["end_us"] > block.start_us):
            continue
        owner = speech_owner(seg["start_us"], seg["end_us"], blocks)
        if owner is not None and owner.id != block.id:
            lines.append(_not_here(seg, block, owner))
    if any(not line.startswith("Sem fala gerada") for line in lines):
        lines.append("Falas em português do Brasil.")
    text = "\n".join(lines)
    # Adaptação: a fala pode citar o que no original sustenta a história (ex.: “rosa imperial”): vai o equivalente.
    return adapt_text(text, adaptation.glossary) if adaptation is not None else text


def _not_here(seg, block: Span, owner: Span) -> str:
    inside = overlap(seg["start_us"], seg["end_us"], block.start_us, block.end_us)
    where = "no fim" if seg["start_us"] >= block.start_us else "no começo"
    return (
        f"Sem fala gerada {where} desta cena ({format_seconds_ptbr(inside)} s): “{seg['text']}” é gerada na cena "
        f"{owner.position:02d}, onde fica a maior parte dela."
    )


def propose_from_reading(
    db: Database, project_id: str, actor: str, block_ids: Iterable[str] | None = None
) -> ReadingPromptsResult:
    view = narrative_view(db, project_id)
    wanted = set(block_ids) if block_ids else None
    board = {e.block_id: e for e in prompts.prompts_board(db, project_id).entries}
    with db.read() as conn:
        names = _names(conn, project_id)
        adaptation = load_adaptation(conn, project_id)
        if adaptation is not None:
            names = {**names, **adaptation.names}
        segments = {
            r["id"]: r
            for r in conn.execute(
                "SELECT id, text, start_us, end_us FROM transcript_segments WHERE project_id = ? AND deleted = 0 "
                "ORDER BY start_us",
                (project_id,),
            )
        }
    spans = {e.block_id: Span(e.block_id, e.position, e.start_us, e.end_us) for e in view.blocks}
    items: list[BlockPromptProposal] = []
    for entry in view.blocks:
        if wanted is not None and entry.block_id not in wanted:
            continue
        item = BlockPromptProposal(
            block_id=entry.block_id, position=entry.position, reading_proposal_id=entry.proposal_id
        )
        if entry.reading is None:
            item.skipped = "sem leitura aceita: nada é proposto (o estúdio não inventa a cena)"
            items.append(item)
            continue
        board_entry = board.get(entry.block_id)
        try:
            prompt = board_entry.prompt if board_entry else None
            if prompt is None:
                if board_entry is None:
                    raise DomainError("Bloco fora do quadro de prompts.")
                prompt = prompts.create_prompt(
                    db,
                    entry.block_id,
                    PromptCreate(
                        expected_block_revision=board_entry.revision,
                        entity_versions=[
                            CastVersionRef(entity_id=c.entity_id, entity_revision=c.entity_revision,
                                           variant_id=c.variant_id, variant_revision=c.variant_revision)
                            for c in board_entry.cast
                        ],
                    ),
                    actor,
                )  # fmt: skip
                item.prompt_created = True
            item.prompt_id = prompt.id
            with db.read() as conn:
                ctx = prompts._context(conn, project_id)
                block = ctx.block_by_id[entry.block_id]
                template = draft_fields(prompts._template_input(ctx, block))
            proposed = {
                "identity": template.identity,
                "style": template.style,
                "action": action_text(entry.reading, names, adaptation),
                "dialogue": dialogue_text(
                    entry.reading, names, segments, spans[entry.block_id], list(spans.values()), adaptation
                ),
            }
            current = prompt.fields
            if _template_owned(prompt.id, "continuity", db) and template.continuity != current.continuity:
                # Continuidade escrita pelo modelo e nunca editada: pode ser refeita (agora por aparência).
                proposed["continuity"] = template.continuity
            elif template.continuity != current.continuity:
                item.warnings.append(
                    "Continuidade foi editada pela direção: não é refeita; confira as aparências por cena."
                )
            if proposed["dialogue"]:
                if current.negatives == DEFAULT_NEGATIVES:
                    proposed["negatives"] = NEGATIVES_WITH_SPEECH
                elif "sem voz gerada" in (current.negatives or ""):
                    item.warnings.append(
                        "“Evitar” (da direção) diz “sem voz gerada”, mas a cena tem falas: revise o Evitar."
                    )
            if not template.style and not current.style:
                item.warnings.append(
                    "Estilo vazio: as fichas desta cena não têm aparência principal. Preencha o Estilo na página Prompts "
                    "(decisão de direção) antes de aprovar."
                )
            if current.style and current.style != template.style:
                item.warnings.append(
                    "Estilo atual difere do das fichas: compare antes de aceitar (pode ser decisão de direção)."
                )
            changed = {k: v for k, v in proposed.items() if v and v != getattr(current, k)}
            if not changed:
                item.skipped = "o texto atual já corresponde à leitura e às fichas"
                items.append(item)
                continue
            doc = {
                "format": PROPOSAL_FORMAT,
                "project_id": project_id,
                "agent": AGENT,
                "notes": "Gerada pelo estúdio a partir da leitura narrativa aceita e das fichas atuais da Biblioteca.",
                "proposals": [
                    {
                        "prompt_id": prompt.id,
                        "base_revision": prompt.revision,
                        "fields": changed,
                        "rationale": (
                            f"Pela leitura {entry.proposal_id[:8] if entry.proposal_id else '?'} (de {entry.agent}) e pelas "
                            "fichas atuais. Ação e Falas vêm da leitura, só como direção: a base de cada trecho, as "
                            "incertezas e as notas técnicas ficam na página História. Dúvidas de locutor, identidade "
                            "ou ação viram decisão no prompt antes de aprovar. Identidade e Estilo, das fichas. Câmera, "
                            "Composição e duração ficam como estão (direção)."
                        ),
                    }
                ],
            }
            raw = json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8")
            result = import_prompt_proposal(db, project_id, raw, file_name="leitura-narrativa", actor=actor)
            proposal = result.proposals[0]
            item.proposal_id = proposal.id
            item.fields = sorted(changed)
            with db.transaction() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO reading_prompt_proposals (prompt_proposal_id, prompt_id, block_id, "
                    "reading_proposal_id, created_at) VALUES (?, ?, ?, ?, ?)",
                    (proposal.id, prompt.id, entry.block_id, entry.proposal_id or "", utc_now()),
                )
            if not result.created:
                item.warnings.append("A mesma proposta já tinha sido gerada; nada novo foi gravado.")
        except DomainError as exc:
            item.skipped = f"não foi possível propor: {exc}"
        items.append(item)
    made = [i for i in items if i.proposal_id]
    return ReadingPromptsResult(
        items=items,
        message=(
            f"{len(made)} proposta(s) de prompt pela leitura"
            + (
                f" ({sum(1 for i in items if i.prompt_created)} prompt(s) novo(s))"
                if any(i.prompt_created for i in items)
                else ""
            )
            + f"; {sum(1 for i in items if i.skipped)} bloco(s) sem proposta. Nada foi aceito nem aprovado."
        ),
    )


def _template_owned(prompt_id: str, field: str, db: Database) -> bool:
    """O campo só foi escrito pelo modelo do estúdio: gerado, ou trocado por uma proposta PELA LEITURA (que escreve
    esse campo com o próprio modelo). Edição humana, proposta de agente ou atualização contam como direção."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT change_kind, changed_fields_json, provenance_json FROM prompt_revisions WHERE prompt_id = ?",
            (prompt_id,),
        ).fetchall()

    def by_model(row) -> bool:
        if row["change_kind"] in ("generated", "regenerated"):
            return True
        provenance = json.loads(row["provenance_json"] or "{}")
        return row["change_kind"] == "proposal_accepted" and provenance.get("agent") == AGENT

    return not any(field in json.loads(r["changed_fields_json"] or "[]") for r in rows if not by_model(r))


def reading_notice(conn, prompt_id: str, block_id: str) -> str | None:
    """Se o texto do prompt veio de uma leitura que já não é a atual da cena, diz isso."""
    row = conn.execute(
        "SELECT r.reading_proposal_id FROM reading_prompt_proposals r JOIN prompt_proposals p "
        "ON p.id = r.prompt_proposal_id WHERE r.prompt_id = ? AND p.status = 'accepted' "
        "ORDER BY p.resolved_at DESC LIMIT 1",
        (prompt_id,),
    ).fetchone()
    if row is None:
        return None
    current = conn.execute(
        "SELECT proposal_id FROM narrative_acceptances WHERE block_id = ? ORDER BY id DESC LIMIT 1",
        (block_id,),
    ).fetchone()
    if current is None or current["proposal_id"] == row["reading_proposal_id"]:
        return None
    pending = conn.execute(
        "SELECT 1 FROM reading_prompt_proposals r JOIN prompt_proposals p ON p.id = r.prompt_proposal_id "
        "WHERE r.prompt_id = ? AND r.reading_proposal_id = ? AND p.status = 'pending' "
        "AND p.superseded_by IS NULL LIMIT 1",
        (prompt_id, current["proposal_id"]),
    ).fetchone()
    then = (
        "A proposta pela leitura nova já está aqui, aguardando decisão (abaixo)."
        if pending
        else "Proponha de novo pela leitura na página História."
    )
    return (
        f"O texto veio da leitura {row['reading_proposal_id'][:8]}; a leitura desta cena mudou "
        f"({current['proposal_id'][:8]}). {then}"
    )
