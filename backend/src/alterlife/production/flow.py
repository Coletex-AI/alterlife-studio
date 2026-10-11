"""Flow assistido (etapa 5): exportar prompts aprovados com manifesto e importar os resultados gerados fora.

O estúdio não fala com o Flow nem com a extensão: não há automação, chamada de rede ou gasto de crédito aqui.
O formato aceito pela extensão ELTON-FLOW ainda não foi inspecionado (depende do computador do usuário), então o
pacote é genérico: um texto por prompt, as imagens de referência e um manifesto JSON.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import secrets
import sqlite3
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__
from ..config import Settings
from ..domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict, ToolUnavailable
from ..domain.flow_capabilities import FlowCapability, capability, split_for
from ..domain.models import ReviewState
from ..domain.production import (
    FLOW_EXPORT_FORMAT,
    MEDIA_KIND_LABELS,
    RESULT_STATUS_LABELS,
    ExportedReference,
    FlowExportCreate,
    FlowExportItem,
    FlowExportView,
    GenerationResultView,
    PinnedFrame,
    ResultAssign,
    ResultDecision,
    ResultImported,
    ResultReviewProposal,
    SkippedBlock,
)
from ..domain.timecode import format_seconds_ptbr
from ..exports.storyboard import slugify
from ..library.appearance_refs import SHORT as APPEARANCE_SHORT
from ..library.images import clean_original_name, inspect_image
from ..media.probe import find_ffmpeg, probe_media
from ..projects.service import get_workspace, resolve_file
from ..prompts.flow_refs import (
    FRAME_LABELS,
    chosen_pairs,
    essential_ids,
    frame_text,
    missing_essentials,
    role_label,
    support_lines,
    video_selection,
)
from ..prompts.package_text import attachment_labels, scene_settings, with_inputs
from ..prompts.service import prompt_view_in, prompt_view_shared, prompts_board
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath
from .audio_measure import SoundMeasure, measure_sound
from .audio_measure import label as sound_label
from .duration import duration_fit, record_duration_decision
from .identity import characters_of, check_reapproval, describe_author, identity_record, rejection_author
from .returns import (
    ATTEMPT_RE,
    DIALOGUE_MARK,
    Check,
    ReceiptDocument,
    ReceiptIn,
    Received,
    Requested,
    RequestedReference,
    ResultStages,
    audio_check,
    criteria_keys,
    decide_review,
    duration_check,
    load_receipt,
    load_requirements,
    max_duration_check,
    receipt_record,
    review_view,
    shape_checks,
    summarize,
    unknown_fields,
)

MAX_RESULT_BYTES = 500 * 1024 * 1024
FILE_CODE_RE = re.compile(r"AL-([0-9a-z]{6})-(B\d{2,3})", re.IGNORECASE)
VIDEO_TYPES = {
    "mp4": ("video/mp4", ".mp4"),
    "mov": ("video/quicktime", ".mov"),
    "webm": ("video/webm", ".webm"),
}

README = """Pacote para gerar no Flow — {name}
Gerado pelo AlterLife Studio {version} em {when} (UTC). Código da exportação: {code}. Tipo: {kind}.

NADA FOI GERADO e nenhum crédito foi gasto. Este pacote só reúne os prompts APROVADOS e as referências.

Como usar
1. Gere cada item com a sua extensão (ELTON-FLOW) no Flow, do jeito que você já faz. O estúdio não automatiza
   o navegador nem a extensão.
2. Ao salvar cada arquivo gerado, comece o nome pelo prefixo do item (está em prompts.txt e em manifesto.json),
   por exemplo: {example}_tentativa1.mp4. Assim o estúdio liga o arquivo ao item certo ao importar.
3. Importe os arquivos na página Produção do projeto. Arquivo sem prefixo fica "sem item" até você escolher.
   Vários arquivos para o mesmo bloco ficam lado a lado para você escolher. Nada é aprovado sozinho.

Conteúdo
- prompts.txt: todos os itens, com prefixo, duração planejada e texto.
- prompts/<item>.txt: o texto de cada item, sozinho.
- referencias/<item>/: as imagens para anexar no Flow, no limite do modelo escolhido; a função de cada uma e o que
  ficou de fora desta operação estão em prompts.txt.
- enquadramento/<item>.*: frame do vídeo ORIGINAL usado como guia de enquadramento (só no modo reconstrução; o modo
  adaptação não leva nada do vídeo original).
- manifesto.json: formato {format}; liga cada item à revisão exata do prompt, do bloco e das referências.

Formato da extensão: ainda não inspecionado. Se ela aceitar um arquivo de lote próprio, o estúdio poderá
gerar esse formato depois de conferirmos a extensão no seu computador.
"""


ORIGINAL_CROP = "recorte-do-video-original-"
# Quadro final: a 1ª imagem anexada é o quadro inicial aprovado da cena (a fila o anexa antes do elenco).
FRAME_END_FROM_START = (
    "A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: é a mesma cena, alguns segundos depois. "
    "Mantenha dele o cenário, a luz, o enquadramento, as roupas e a aparência de cada personagem; mude só o que o "
    "“Quadro final” abaixo descreve. As outras imagens anexadas são apoio de identidade."
)


# Vídeo em Elementos: a 1ª imagem anexada é o quadro inicial aprovado (texto aprovado por Coletex em 04/10/2026).
ELEMENTS_FROM_START = (
    "A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição, "
    "cenário, luz, roupas e identidade dos personagens. O vídeo não precisa começar idêntico a ela; os personagens se "
    "movem com naturalidade, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade."
)

# F2-34: a cena continua do último quadro nítido do vídeo da cena anterior (Elementos e Frames). Substitui a abertura
# de Elementos, que diz o contrário (“não precisa começar idêntico”).
CONTINUATION_FROM_START = (
    "A primeira imagem anexada é o ÚLTIMO QUADRO do vídeo da cena anterior: este vídeo continua exatamente desta pose, "
    "sem corte — as mesmas posições, enquadramento, cenário, luz e roupas, e o movimento (dos personagens e da câmera) "
    "segue a partir daqui, conforme o roteiro abaixo. As outras imagens anexadas, se houver, são apoio de identidade."
)


def pin_frame(conn: sqlite3.Connection, block_id: str, which: str) -> PinnedFrame | None:
    """O quadro aprovado mais recente da cena, como versão fixada (com a tentativa da fila que o trouxe)."""
    from .queue_sources import approved_frame  # noqa: PLC0415 - evita ciclo

    row = approved_frame(conn, block_id, which)
    if row is None:
        return None
    option = conn.execute(
        "SELECT attempt_id FROM asset_attempt_options WHERE result_id = ? ORDER BY created_at LIMIT 1",
        (row["id"],),
    ).fetchone()
    review = json.loads(row["review_json"] or "{}").get("mode") if row["review_json"] else None
    return PinnedFrame(
        role=which, result_id=row["id"], sha256=row["sha256"], export_code=row["export_code"],
        item_code=row["item_code"], attempt_id=option["attempt_id"] if option else None,
        decided_at=row["decided_at"], decided_by=row["decided_by"], decision=row["status"], review=review,
        continuation=json.loads(row["continuation_json"]) if row["continuation_json"] else None,
    )  # fmt: skip


def elements_text(approved: str, deps, pairs, *, continuation: bool = False) -> tuple[str, list[str]]:
    """Texto do vídeo em Elementos a partir do texto APROVADO (D7): entra a abertura aprovada (na continuação, F2-34,
    a abertura de continuação); das declarações automáticas de apoio de identidade (“Imagem de apoio de X: a imagem
    anexada é…”) ficam só as das imagens que vão anexadas. Todo o resto (identidade, aparência, cenário, objetos, ação,
    falas, câmera, estilo) fica como aprovado. Devolve (texto, transformações registradas)."""
    changes = (
        ["Abertura de continuação (F2-34) depois do título: o quadro inicial é o último quadro do vídeo da cena "
         "anterior; o vídeo continua exatamente desta pose, sem corte."]
        if continuation
        else ["Abertura de Elementos (aprovada em 04/10/2026) depois do título: o quadro inicial aprovado é a "
              "referência principal."]
    )  # fmt: skip
    attached = support_lines(
        deps.model_copy(update={"flow_reference_ids": [r.reference_id for _, r in pairs]})
    )
    text = approved
    for line in support_lines(deps):
        if line not in attached and (line + "\n") in text:
            text = text.replace(line + "\n", "", 1)
            changes.append(f"Retirada (a imagem não vai anexada ao vídeo): “{line}”")
    missing = [line for line in attached if line not in text]
    for line in missing:
        changes.append(f"Acrescentada (a imagem vai anexada ao vídeo): “{line}”")
    title, _, rest = text.partition("\n")
    return "\n".join([title, CONTINUATION_FROM_START if continuation else ELEMENTS_FROM_START, *missing, rest]), changes


def continuation_text(text: str) -> tuple[str, list[str]]:
    """Frames (F2-34): a abertura de continuação logo depois do título; o resto como aprovado."""
    title, _, rest = text.partition("\n")
    return "\n".join([title, CONTINUATION_FROM_START, rest]), [
        "Abertura de continuação (F2-34) depois do título: o Início é o último quadro do vídeo da cena anterior; o "
        "vídeo continua exatamente desta pose, sem corte."
    ]


def elements_warnings(prompt, pairs) -> list[str]:
    """Avisos do vídeo em Elementos sobre as imagens do elenco: essencial que vai sem imagem própria e cena SEM escolha
    (vai só o Quadro A), com a escolha padrão disponível (regra do agente). Nada é anexado sozinho (F2-21)."""
    sent = {cast.entity_id for cast, _ in pairs}
    deps = prompt.dependencies
    warnings = [
        f"“{cast.entity_name}” é essencial nesta cena e vai sem imagem própria no vídeo (só o Quadro A e o texto)."
        for cast in (c for i in essential_ids(deps) for c in deps.cast if c.entity_id == i)
        if cast.entity_id not in sent
    ]
    if prompt.video_reference_choice is None:
        default = prompt.video_reference_default
        names = ", ".join(c.entity_name for c in default.candidates) if default else ""
        warnings.append(
            "Sem escolha das imagens do vídeo: vai só o Quadro A, sem as referências do elenco."
            + (
                f" Escolha padrão disponível (regra do agente): {names}. Aplique na tela da cena "
                f"(ou POST /api/prompts/{prompt.id}/video-references/default) e aprove de novo antes de montar outro "
                "pacote."
                if names
                else ""
            )
        )
    return warnings


PACKAGE_OPENINGS = (ELEMENTS_FROM_START, FRAME_END_FROM_START, CONTINUATION_FROM_START)


def item_text(
    text: str, deps, pin_roles, refs, *, video_mode: str | None, frame: str | None, still: bool,
    continuation: bool = False,
) -> tuple[str, list[str], list[str]]:
    """Texto do item no pacote (F2-25): a linha INPUTS pela ordem real dos anexos (quadros fixados, depois as imagens
    do elenco que vão), sem numeração de imagens escrita à mão, sem as orações de cenário vazio na Identidade dos
    cenários e, na imagem parada, sem texto de clipe. Devolve (texto, transformações, avisos). A fila antiga e a
    conferência usam a mesma função. ``continuation``: o quadro inicial fixado veio do vídeo da cena anterior (F2-34)."""
    labels = attachment_labels(deps, pin_roles, refs, video_mode=video_mode, frame=frame, continuation=continuation)
    return with_inputs(text, labels, keep=PACKAGE_OPENINGS, still=still, settings=scene_settings(deps))


def _choice_line(choice: dict | None) -> str:
    """Linha do prompts.txt: quem escolheu as imagens do vídeo (pessoa ou regra do agente), ou que não há escolha."""
    if choice is None:
        return "Imagens do vídeo: sem escolha (só o Quadro A)."
    if choice["origin"] == "regra_padrao":
        return (
            f"Imagens do vídeo: ESCOLHA PADRÃO (regra do agente, não escolha humana), pedida por "
            f"{choice.get('requested_by') or 'não registrado'} na revisão {choice.get('revision')} — "
            + "; ".join(choice.get("reasons") or [])
            + "."
        )
    return f"Imagens do vídeo: escolha de {choice['actor']}" + (
        f" (revisão {choice['revision']})." if choice.get("revision") else "."
    )


def _original_name(row: sqlite3.Row | None) -> str:
    """Nome do arquivo enviado (fica na proveniência do asset)."""
    if row is None:
        return ""
    return str(json.loads(row["provenance_json"] or "{}").get("original_name") or "")


def _check_project(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise NotFound("Projeto não encontrado.", project_id=project_id)
    return row


def _new_code(conn: sqlite3.Connection) -> str:
    while True:
        code = secrets.token_hex(3)
        if conn.execute("SELECT 1 FROM flow_exports WHERE code = ?", (code,)).fetchone() is None:
            return code


def _seconds(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


# ------------------------------------------------------------------ exportar


def _export_view(row: sqlite3.Row) -> FlowExportView:
    manifest = json.loads(row["manifest_json"])
    return FlowExportView(
        id=row["id"],
        project_id=row["project_id"],
        code=row["code"],
        media_kind=row["media_kind"],
        created_at=row["created_at"],
        actor=row["actor"],
        items=[FlowExportItem(**item) for item in manifest["items"]],
        skipped=[SkippedBlock(**item) for item in manifest["skipped"]],
        package_sha256=row["package_sha256"],
        mode=manifest.get("mode", "reconstruction"),
        flow_model=manifest.get("flow_model"),
        superseded_by=row["superseded_by"],
        superseded_at=row["superseded_at"],
        frame=row["frame"],
        video_mode=row["video_mode"],
        video_mode_origin=row["video_mode_origin"],
        continuation=manifest.get("continuation"),
    )


def _supersede_older(
    conn: sqlite3.Connection, project_id: str, new: FlowExportView, actor: str, now: str
) -> list[str]:
    """Pacote antigo cujos itens já não valem (prompt mudou) ou estão todos no pacote novo, na mesma revisão: fica
    marcado como substituído, para ninguém gerar a partir dele por engano. Nada é apagado."""
    current = {(i.block_id, i.prompt_revision) for i in new.items}
    marked: list[str] = []
    for row in conn.execute(
        "SELECT * FROM flow_exports WHERE project_id = ? AND id != ? AND superseded_by IS NULL AND media_kind = ? "
        "AND COALESCE(frame, '') = ?",  # quadro inicial, quadro final e resultado da cena: um não substitui o outro
        (project_id, new.id, new.media_kind, new.frame or ""),
    ).fetchall():
        old = _mark_stale(conn, _export_view(row))
        if old.items and all(i.stale_reason or (i.block_id, i.prompt_revision) in current for i in old.items):
            conn.execute(
                "UPDATE flow_exports SET superseded_by = ?, superseded_at = ? WHERE id = ?",
                (new.id, now, old.id),
            )
            marked.append(old.code)
    if marked:
        record_history(
            conn, project_id, "flow_export_superseded",
            f"Pacote(s) {', '.join(marked)} substituído(s) pelo pacote {new.code}: não use os antigos para gerar.",
            actor, subject_type="flow_export", subject_id=new.id, details={"superseded": marked}, now=now,
        )  # fmt: skip
    return marked


def create_flow_export(
    db: Database,
    store: MediaStore,
    project_id: str,
    data: FlowExportCreate,
    actor: str,
    actor_kind: str = "human",
) -> FlowExportView:
    """Monta o pacote só com prompts aprovados na revisão atual. Não gera nada."""
    workspace = get_workspace(db, store, project_id)
    board = prompts_board(db, project_id)
    wanted = set(data.block_ids) if data.block_ids else None
    known_blocks = {b.id for b in workspace.blocks}
    if wanted and (unknown := wanted - known_blocks):
        raise InvalidOperation(
            "Bloco inexistente neste projeto.", code="unknown_block", blocks=sorted(unknown)
        )
    blocks = {b.id: b for b in workspace.blocks}
    with db.read() as conn:
        roots = {
            r["id"]: r["package_root"]
            for r in conn.execute("SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,))
        }
        assets = {
            r["id"]: r for r in conn.execute("SELECT * FROM assets WHERE project_id = ?", (project_id,))
        }
        code = _new_code(conn)

    def file_of(asset_id: str | None) -> Path | None:
        row = assets.get(asset_id) if asset_id else None
        if row is None:
            return None
        try:
            path = resolve_file(store, row, roots)
        except UnsafePath:
            return None
        return path if path.is_file() else None

    cap = capability(data.media_kind, data.model)
    # Vídeo: o modo fica NO PACOTE (Elementos é o padrão desde 04/10/2026; Frames quando a pessoa escolhe).
    video_mode = (data.video_mode or "Elementos") if data.media_kind == "video" else None
    over: list[
        tuple[int, int, FlowCapability]
    ] = []  # Elementos acima do confirmado do modelo: a pessoa escolhe
    items: list[FlowExportItem] = []
    skipped: list[SkippedBlock] = []
    files: dict[str, Path] = {}
    undecided: list[dict] = []  # duração planejada ≠ cena sem estratégia: a exportação pede a decisão
    to_record: list[tuple] = []
    for entry in board.entries:
        if wanted is not None and entry.block_id not in wanted:
            continue
        block = blocks[entry.block_id]
        prompt = entry.prompt
        reason = None
        if prompt is None:
            reason = "sem prompt"
        elif prompt.review.state == ReviewState.STALE:
            reason = "aprovação desatualizada (algo mudou depois de aprovar)"
        elif prompt.review.state != ReviewState.APPROVED:
            reason = "prompt ainda não aprovado"
        elif prompt.technical_markers:
            reason = (
                "o texto de geração tem notas da análise ("
                + ", ".join(prompt.technical_markers)
                + "): proponha de novo pela leitura ou edite, e aprove de novo"
            )
        elif any(d["decision"] is None for d in prompt.reading_doubts):
            reason = (
                "dúvidas da leitura sem decisão (locutor, identidade ou ação): resolva ou assuma em Prompts"
            )
        elif any(b.kind == "appearance" for b in prompt.blockers):
            reason = (
                "imagem principal no lugar de outra aparência, sem decisão: decida na Esteira (usar como apoio de "
                "identidade, retirar ou preparar a imagem certa)"
            )
        elif waiting := [
            c for c in prompt.dependencies.cast if c.support and c.support.decision == "preparar"
        ]:
            reason = (
                "aguardando a imagem certa de "
                + ", ".join(f"“{c.entity_name}” na aparência “{c.variant_name}”" for c in waiting)
                + " (decisão: preparar a imagem certa); gere, importe e aprove a imagem, e atualize o prompt"
            )
        video_pairs: list = []
        if reason is None and video_mode == "Elementos":
            video_pairs, pending = video_selection(prompt.dependencies)
            if pending:  # C4: imagem escolhida que deixou de valer — nada é retirado nem trocado sozinho
                reason = (
                    "imagens escolhidas para o vídeo indisponíveis — revise a escolha na tela da cena: "
                    + " ".join(pending)
                )
        # Quadros fixados na versão exata: o vídeo (o inicial; em Frames, também o final) e o quadro final de imagem
        # (o inicial de partida). Uma aprovação posterior não troca o que o pacote fixou.
        pins: list[PinnedFrame] = []
        if reason is None and (video_mode or data.frame == "fim"):
            with db.read() as conn:
                for which in ("inicio", "fim") if video_mode == "Frames" else ("inicio",):
                    pin = pin_frame(conn, block.id, which)
                    if pin is None:
                        if data.frame == "fim":
                            break  # quadro final sem inicial aprovado: segue como antes (com o aviso), sem fixar
                        if which == "fim" and pins and pins[0].continuation:
                            break  # F2-34: na continuação, o Fim é opcional (vem de um quadro final aprovado)
                        reason = (
                            f"Sem quadro {'inicial' if which == 'inicio' else 'final'} aprovado: gere e aprove na tela "
                            "da cena antes do pacote de vídeo"
                            + (" (Frames precisa de Início e Fim)" if video_mode == "Frames" else "")
                        )
                        pins = []
                        break
                    pins.append(pin)
        if reason or prompt is None:
            skipped.append(
                SkippedBlock(
                    block_id=block.id,
                    block_position=block.position,
                    block_title=prompt.dependencies.block_title if prompt else block.title,
                    reason=reason or "",
                )
            )
            continue
        item_code = f"B{block.position:02d}"
        refs: list[ExportedReference] = []
        excluded: list[ExportedReference] = []
        if video_mode == "Elementos":
            pairs = video_pairs  # as escolhidas na cena para ir junto do quadro inicial (vazio = só o quadro)
            if data.model and 1 + len(pairs) > cap.confirmed_references:
                over.append((block.position, len(pairs), cap))
                continue
        elif video_mode == "Frames":
            pairs = []  # Frames: só Início e Fim (os quadros fixados)
        else:
            pairs = chosen_pairs(prompt.dependencies)[0]
        essentials = set(essential_ids(prompt.dependencies))
        if data.mode == "adaptation":
            from_original = [
                cast.entity_name for cast, ref in pairs
                if _original_name(assets.get(ref.asset_id)).startswith(ORIGINAL_CROP)
            ]  # fmt: skip
            if from_original:
                raise InvalidOperation(
                    f"Bloco {block.position:02d}: no modo adaptação o pacote não leva recortes do vídeo original como "
                    f"identidade ({', '.join(from_original)}). Troque por imagens próprias na página Prompts.",
                    code="adaptation_original_crop",
                )
        sent_count, warnings = split_for(cap, len(pairs))
        if video_mode == "Elementos":
            warnings += elements_warnings(prompt, pairs)
        else:
            for cast in missing_essentials(prompt.dependencies):
                warnings.append(f"“{cast.entity_name}” é essencial nesta cena e vai sem imagem (só pelo texto).")
        # As imagens escolhidas no prompt, na ordem; o limite do modelo vale aqui e o que sobra é listado.
        for order, (cast, ref) in enumerate(pairs, start=1):
            path = file_of(ref.asset_id)
            label = role_label(cast, cast.entity_id in essentials, ref)
            # Nome legível: ordem de anexo + função, para casar com a lista de prompts.txt ao anexar no Flow.
            name = f"referencias/{item_code}/{order}-{slugify(label)}{path.suffix}" if path else None
            if order > sent_count:
                name = None
                if cast.entity_id in essentials:
                    warnings.append(
                        f"“{cast.entity_name}” é essencial e ficou fora pelo limite de {cap.label}."
                    )
            if path and name:
                files[name] = path
            (refs if order <= sent_count else excluded).append(
                ExportedReference(
                    reference_id=ref.reference_id,
                    reference_revision=ref.reference_revision,
                    entity_id=cast.entity_id,
                    entity_name=cast.entity_name,
                    entity_revision=cast.entity_revision,
                    variant_name=cast.variant_name,
                    asset_id=ref.asset_id,
                    sha256=ref.sha256,
                    caption=ref.caption,
                    role_label=label,
                    use="apoio_identidade" if ref.scope == "principal" else "aparencia",
                    appearance_of="principal"
                    if ref.scope == "principal"
                    else (cast.variant_name or "principal"),
                    file=name,
                )
            )
        # Referências de identidade: personagem do elenco sem imagem DA APARÊNCIA vai só pelo texto, ou com a imagem
        # principal só como apoio de identidade — dito claramente, com a decisão registrada.
        excluded_entities = {r.entity_id for r in excluded}
        gaps: list[str] = []
        people = [c for c in prompt.dependencies.cast if c.entity_kind == "character"]
        exact = 0
        for person in people:
            sent = [r for r in refs if r.entity_id == person.entity_id]
            look = f" — aparência “{person.variant_name}”" if person.variant_name else ""
            who = (
                f" (decisão de {person.support.actor}: {APPEARANCE_SHORT[person.support.decision]})"
                if person.support
                else ""
            )
            if any(r.use == "aparencia" for r in sent):
                exact += 1
                continue
            if sent:
                gaps.append(
                    f"{person.entity_name}{look}: sem imagem própria desta aparência; vai a imagem da aparência "
                    f"principal só como apoio de identidade{who}; idade, roupa e proporções pelo texto."
                )
                continue
            if person.entity_id in excluded_entities:
                why = "a imagem ficou fora desta operação (limite do modelo)"
            elif person.support and person.support.decision == "remover":
                why = f"imagem principal retirada{who}"
            else:
                why = "sem imagem aprovada desta aparência"
            gaps.append(f"{person.entity_name}{look}: {why}; vai só pelo texto.")
        sent_people = {r.entity_id for r in refs} & {p.entity_id for p in people}
        mode = (
            "sem_personagens" if not people
            else "texto" if not sent_people
            else "completo" if exact == len(people)
            else "parcial"
        )  # fmt: skip
        appearance_refs = [
            {
                "entity_id": c.entity_id, "entity_name": c.entity_name, "variant_id": c.variant_id,
                "variant_name": c.variant_name,
                "images": [r.reference_id for r in c.references if r.scope == "principal"],
                "decision": c.support.decision if c.support else None,
                "decision_label": APPEARANCE_SHORT[c.support.decision] if c.support else None,
                "actor": c.support.actor if c.support else None,
                "actor_kind": c.support.actor_kind if c.support else None,
                "at": c.support.at if c.support else None, "note": c.support.note if c.support else "",
            }
            for c in prompt.dependencies.cast
            if c.variant_id and any(r.scope == "principal" for r in c.references)
            and not any(r.scope != "principal" for r in c.references)
        ]  # fmt: skip
        fit = None
        if data.media_kind == "video":
            fit = duration_fit(
                cap,
                prompt.fields.planned_duration_us,
                block.source_start_us,
                [(s.start_us, s.end_us, s.text) for s in workspace.segments if block.id in s.block_ids],
            ).model_dump()
            div = prompt.duration_divergence
            if div is not None:
                strategy = data.duration_strategies.get(block.id)
                if div["decision"] is not None:
                    fit["message"] += " " + div["message"]
                    fit["strategy"] = div["decision"]["strategy"]
                elif strategy:
                    to_record.append((prompt, block, div, strategy))
                    fit["strategy"] = strategy
                    fit["message"] += (
                        f" Duração planejada {format_seconds_ptbr(div['planned_us'], 3)} s × cena "
                        f"{format_seconds_ptbr(div['scene_us'], 3)} s: "
                        f"estratégia confirmada nesta exportação por {actor}."
                    )
                else:
                    undecided.append({
                        "block_id": block.id, "block_position": block.position, "block_title": block.title,
                        "prompt_id": prompt.id, "planned_us": div["planned_us"], "scene_us": div["scene_us"],
                    })  # fmt: skip
        frame_value = None
        if (
            data.frame
        ):  # quadro inicial/final: o instante e o enquadramento do roteiro de produção (com avisos)
            frame_value, frame_warnings = frame_text(prompt, data.frame)
            warnings = [*warnings, *frame_warnings]
            if data.frame == "fim":
                # O final parte do inicial APROVADO (a fila o anexa como 1ª imagem): os dois combinam e o vídeo em
                # Frames só faz a passagem, sem inventar cenário, roupa ou rosto no meio.
                from .queue_sources import approved_frame  # noqa: PLC0415 - evita ciclo

                with db.read() as conn:
                    start = approved_frame(conn, block.id, "inicio")
                if start is not None:
                    title, _, rest = frame_value.partition("\n")
                    frame_value = f"{title}\n{FRAME_END_FROM_START}\n{rest}"
                else:
                    warnings.append(
                        "Sem quadro inicial aprovado: o quadro final sai só do texto e das imagens do elenco. Aprove o "
                        "inicial e monte este pacote de novo para os dois combinarem."
                    )
        frame_name = None
        # Adaptação: o vídeo original é evidência de análise, não vai no pacote (nem como guia de enquadramento).
        frame_path = None if data.mode == "adaptation" else file_of(prompt.dependencies.composition_frame_id)
        if frame_path:
            frame_name = f"enquadramento/{item_code}{frame_path.suffix}"
            files[frame_name] = frame_path
        # O quadro fixado vai NO PACOTE (quem gera à mão anexa o mesmo arquivo; a fila usa o resultado fixado).
        if video_mode:
            for n, pin in enumerate(pins):
                try:
                    pin_path, _ = result_file(db, store, pin.result_id)
                except NotFound:
                    warnings.append(
                        f"O arquivo do quadro fixado ({pin.result_id}) sumiu da pasta do projeto."
                    )
                    continue
                label = "quadro-inicial-aprovado" if pin.role == "inicio" else "quadro-final-aprovado"
                files[f"referencias/{item_code}/0{n}-{label}{pin_path.suffix}"] = pin_path
        text = (
            frame_value if data.frame else (prompt.text if data.media_kind == "video" else prompt.image_text)
        )
        text_changes: list[str] = []
        continued = bool(video_mode and pins and pins[0].role == "inicio" and pins[0].continuation)
        if video_mode == "Elementos":
            text, text_changes = elements_text(text, prompt.dependencies, pairs, continuation=continued)
        elif continued:
            text, text_changes = continuation_text(text)
        text, inputs_changes, inputs_warnings = item_text(
            text, prompt.dependencies, [p.role for p in pins], refs, video_mode=video_mode, frame=data.frame,
            still=data.media_kind == "image", continuation=continued,
        )  # fmt: skip
        text_changes += inputs_changes
        warnings = [*warnings, *inputs_warnings]
        items.append(
            FlowExportItem(
                code=item_code,
                file_prefix=f"AL-{code}-{item_code}",
                block_id=block.id,
                block_position=block.position,
                block_revision=block.revision,
                block_title=prompt.dependencies.block_title,  # o do texto aprovado (na adaptação, pelo glossário)
                prompt_id=prompt.id,
                prompt_revision=prompt.revision,
                planned_duration_us=prompt.fields.planned_duration_us,
                text=text,
                reference_versions=refs,
                excluded_references=excluded,
                reference_warnings=warnings,
                reference_mode=mode,
                identity_gaps=gaps,
                appearance_references=appearance_refs,
                duration_fit=fit,
                composition_frame=frame_name,
                pinned_frames=pins,
                text_changes=text_changes,
                video_reference_choice=(
                    prompt.video_reference_choice.model_dump()
                    if video_mode == "Elementos" and prompt.video_reference_choice
                    else None
                ),
            )
        )
    if over:
        scenes = "; ".join(
            f"cena {pos:02d}: quadro inicial + {n} = {n + 1} imagens; {c.label} tem {c.confirmed_references} confirmadas"
            for pos, n, c in over
        )
        raise InvalidOperation(
            f"Imagens demais para o vídeo ({scenes}). Escolha quais conservar na tela da cena (“Imagens que vão no "
            "vídeo”). Nada foi retirado nem exportado.",
            code="reference_choice_required",
            blocks=[pos for pos, _, _ in over],
        )
    if undecided:
        scenes = ", ".join(
            f"cena {u['block_position']:02d} (planejada {format_seconds_ptbr(u['planned_us'], 3)} s × cena "
            f"{format_seconds_ptbr(u['scene_us'], 3)} s)"
            for u in undecided
        )
        raise InvalidOperation(
            f"Duração planejada diferente da cena sem decisão: {scenes}. Resolva em Prompts (usar a duração da cena) "
            "ou confirme a estratégia (adaptar o ritmo ou dividir). Nada foi exportado; nenhuma fala é cortada.",
            code="duration_decision_required",
            blocks=undecided,
        )
    if not items:
        why = "; ".join(
            f"cena {s.block_position:02d}: {s.reason}" for s in skipped if s.reason != "sem prompt"
        )
        raise InvalidOperation(
            "Nenhum prompt aprovado para exportar. Aprove os prompts na página Prompts antes de gerar no Flow."
            + (f" Fora deste pacote — {why}." if why else ""),
            code="nothing_approved",
            skipped=len(skipped),
        )
    if to_record:
        with db.transaction() as conn:
            for prompt, block, div, strategy in to_record:
                record_duration_decision(
                    conn,
                    {"id": prompt.id, "project_id": project_id, "block_id": block.id, "revision": prompt.revision,
                     "planned_us": div["planned_us"], "scene_us": div["scene_us"], "position": block.position},
                    strategy, "confirmada na exportação", actor, actor_kind, utc_now(),
                )  # fmt: skip

    export_id = str(uuid.uuid4())
    now = utc_now()
    manifest: dict[str, Any] = {
        "format": FLOW_EXPORT_FORMAT,
        "export_id": export_id,
        "export_code": code,
        "project_id": project_id,
        "project_name": workspace.project.name,
        "aspect_ratio": workspace.project.aspect_ratio,
        "media_kind": data.media_kind,
        **({"frame": data.frame} if data.frame else {}),
        **({"video_mode": video_mode} if video_mode else {}),
        "mode": data.mode,
        **(
            {"requirements": data.requirements.model_dump()}
            if data.requirements and not data.requirements.empty()
            else {}
        ),
        "flow_model": {
            "key": cap.key,
            "label": cap.label,
            "operation": cap.operation,
            "max_references": cap.max_references,
            "confirmed_references": cap.confirmed_references,
            "note": cap.note,
        },
        "created_at": now,
        "studio_version": __version__,
        "generated": False,
        "note": "Nada foi gerado. Cada item liga a geração à revisão exata do prompt e das referências.",
        "items": [item.model_dump(mode="json") for item in items],
        "skipped": [s.model_dump(mode="json") for s in skipped],
    }
    kind_label = (
        FRAME_LABELS[data.frame] + " (imagem parada)" if data.frame else MEDIA_KIND_LABELS[data.media_kind]
    )
    lines = [f"Exportação {code} · {kind_label} · {workspace.project.name}", ""]
    for item in items:
        lines += [
            f"[{item.file_prefix}] Bloco {item.block_position:02d} — {item.block_title} · {_seconds(item.planned_duration_us)}",
            *(
                [
                    f"Exigências do arquivo nesta tarefa: {data.requirements.label()} (fora disso, o resultado é não conforme)."
                ]
                if data.requirements and not data.requirements.empty()
                else []
            ),
            *([f"Vídeo em {video_mode}."] if video_mode else []),
            *([_choice_line(item.video_reference_choice)] if video_mode == "Elementos" else []),
            *[
                f"Quadro {'inicial' if p.role == 'inicio' else 'final'} fixado: resultado {p.result_id} "
                f"(pacote {p.export_code}/{p.item_code}, sha256 {p.sha256[:12]}…, {p.review or p.decision})."
                + (
                    f" Continuação: último quadro nítido ({_seconds(p.continuation['frame_time_us'])}) do vídeo "
                    f"{p.continuation['source_result_id']} da cena {p.continuation['source_position']:02d}."
                    if p.continuation
                    else ""
                )
                for p in item.pinned_frames
            ],
            *(
                ["Transformações do texto aprovado para este pacote:"]
                + [f"  - {c}" for c in item.text_changes]
                if item.text_changes
                else []
            ),
            item.text,
            *(
                [
                    f"Imagens para anexar no Flow ({len(item.pinned_frames) + len(item.reference_versions)}; "
                    f"{cap.label}; nesta ordem):"
                ]
                + [
                    (
                        "  Início: " + ("último quadro do vídeo da cena anterior (continuação)" if p.continuation
                                        else "quadro inicial aprovado")
                        if video_mode == "Frames" and p.role == "inicio"
                        else "  Fim: quadro final aprovado"
                        if video_mode == "Frames"
                        else "  1. " + ("Último quadro do vídeo da cena anterior (continua desta pose, sem corte)"
                                        if p.continuation else "Quadro inicial aprovado (referência principal)")
                    )
                    + f" — referencias/{item.code}/0{n}-…"
                    for n, p in enumerate(item.pinned_frames)
                    if video_mode
                ]
                + [
                    f"  {n}. {r.role_label} — {r.file or 'arquivo ausente'}"
                    for n, r in enumerate(
                        item.reference_versions, 1 + (len(item.pinned_frames) if video_mode else 0)
                    )
                ]
                if item.reference_versions or (video_mode and item.pinned_frames)
                else ["Sem imagem de referência: vai só pelo texto."]
            ),
            *(
                [f"Fora desta operação (limite de {cap.label}):"]
                + [f"  - {r.role_label}" for r in item.excluded_references]
                if item.excluded_references
                else []
            ),
            *[f"Aviso: {w}" for w in item.reference_warnings],
            {
                "completo": "Referências de identidade: todos os personagens têm imagem neste pacote.",
                "parcial": "Referências de identidade: PARCIAL — alguns personagens vão só pelo texto.",
                "texto": "Referências de identidade: NENHUMA — pacote só de texto para os personagens.",
                "sem_personagens": "Referências de identidade: a cena não tem personagens no elenco.",
            }.get(item.reference_mode, ""),
            *[f"  - {g}" for g in item.identity_gaps],
            *(
                ["Aparências sem imagem própria (decisão registrada):"]
                + [
                    f"  - {a['entity_name']} — “{a['variant_name']}”: {a['decision_label'] or 'sem decisão'}"
                    + (f" (por {a['actor']}, {a['at']})" if a["actor"] else "")
                    for a in item.appearance_references
                ]
                if item.appearance_references
                else []
            ),
            *(
                [
                    "Consistência visual NÃO validada: sem a imagem da aparência, o modelo tira a aparência do texto "
                    "(e, com apoio de identidade, só o rosto, as cores e o acabamento da imagem)."
                ]
                if item.identity_gaps
                else []
            ),
            *(
                [f"Duração: {item.duration_fit['message']}"]
                + [f"  Opção: {o}" for o in item.duration_fit["options"]]
                if item.duration_fit and item.duration_fit.get("fits") is not True
                else []
            ),
            "",
        ]
    # Cenas com prompt, pedidas e fora deste pacote, com o motivo (ex.: esperando a imagem certa de uma aparência).
    # As que nem têm prompt ficam só no manifesto, para a lista não esconder o que importa.
    held = [s for s in skipped if s.reason != "sem prompt"]
    if held:
        lines.append("Fora deste pacote:")
        lines += [f"  - Bloco {s.block_position:02d} — {s.block_title}: {s.reason}" for s in held]
        lines.append("")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("prompts.txt", "\n".join(lines))
        for item in items:
            archive.writestr(f"prompts/{item.file_prefix}.txt", item.text + "\n")
        for name, path in sorted(files.items()):
            archive.write(path, name, compress_type=zipfile.ZIP_STORED)
        archive.writestr(
            "LEIA-ME.txt",
            README.format(
                name=workspace.project.name,
                version=__version__,
                when=now,
                code=code,
                kind=MEDIA_KIND_LABELS[data.media_kind],
                example=items[0].file_prefix,
                format=FLOW_EXPORT_FORMAT,
            ),
        )
    content = buffer.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    relative = f"flow/exportacoes/{code}.zip"
    target = store.resolve(project_id=project_id, storage="project", relative_path=relative, linked_root=None)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    with db.transaction() as conn:
        _check_project(conn, project_id)
        conn.execute(
            "INSERT INTO flow_exports (id, project_id, code, media_kind, manifest_json, package_relative_path, "
            "package_sha256, actor, created_at, frame, video_mode, video_mode_origin) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                export_id,
                project_id,
                code,
                data.media_kind,
                dumps(manifest),
                relative,
                digest,
                actor,
                now,
                data.frame,
                video_mode,
                "pacote" if video_mode else None,
            ),  # fmt: skip
        )
        for item in items:
            conn.execute(
                "INSERT INTO flow_export_items (export_id, item_code, block_id, block_revision, prompt_id, "
                "prompt_revision, planned_duration_us, reference_versions_json, prompt_text_sha256) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    export_id,
                    item.code,
                    item.block_id,
                    item.block_revision,
                    item.prompt_id,
                    item.prompt_revision,
                    item.planned_duration_us,
                    dumps([r.model_dump(mode="json") for r in item.reference_versions]),
                    hashlib.sha256(item.text.encode("utf-8")).hexdigest(),
                ),
            )
        record_history(
            conn,
            project_id,
            "flow_export_created",
            f"Pacote para o Flow {code}: {len(items)} prompt(s) aprovado(s), {len(skipped)} bloco(s) de fora. "
            "Nada foi gerado.",
            actor,
            subject_type="flow_export",
            subject_id=export_id,
            details={"code": code, "items": [i.code for i in items], "media_kind": data.media_kind},
            now=now,
        )
        view = _export_view(conn.execute("SELECT * FROM flow_exports WHERE id = ?", (export_id,)).fetchone())
        _supersede_older(conn, project_id, view, actor, now)
        return view


def _mark_stale(conn: sqlite3.Connection, view: FlowExportView, contexts: dict | None = None) -> FlowExportView:
    """Item cujo prompt mudou (outra revisão) ou não está mais aprovado desde a exportação, ou cujo quadro fixado
    deixou de ser o aprovado (o pacote guarda o que fixou; nada é trocado em silêncio)."""
    from .queue_sources import approved_frame  # noqa: PLC0415 - evita ciclo

    for item in view.items:
        for pin in item.pinned_frames:
            now_row = approved_frame(conn, item.block_id, pin.role)
            if now_row is None or now_row["id"] != pin.result_id:
                current = f"{now_row['sha256'][:10]}…" if now_row else "nenhum"
                item.stale_reason = (
                    f"o quadro {'inicial' if pin.role == 'inicio' else 'final'} aprovado mudou depois do pacote "
                    f"(fixado: {pin.sha256[:10]}…; agora: {current}): monte um pacote novo"
                )
                break
        if item.stale_reason or view.continuation:
            continue  # F2-34: o quadro de continuação vem do vídeo da cena anterior, não do texto do roteiro
        row = conn.execute("SELECT revision FROM prompts WHERE id = ?", (item.prompt_id,)).fetchone()
        if row is None:
            item.stale_reason = "o prompt não existe mais"
            continue
        approved = conn.execute(
            "SELECT decision, subject_revision FROM active_approvals WHERE subject_type = 'prompt' AND subject_id = ? "
            "ORDER BY seq DESC LIMIT 1",
            (item.prompt_id,),
        ).fetchone()
        if row["revision"] != item.prompt_revision:
            item.stale_reason = (
                f"o prompt mudou (revisão {item.prompt_revision} → {row['revision']}): exporte de novo"
            )
        elif (
            approved is None
            or approved["decision"] != "approved"
            or approved["subject_revision"] != item.prompt_revision
        ):
            item.stale_reason = "o prompt perdeu a aprovação depois da exportação"
        elif (
            prompt_view_in(conn, item.prompt_id)
            if contexts is None
            else prompt_view_shared(conn, item.prompt_id, contexts)
        ).review.state == ReviewState.STALE:
            item.stale_reason = (
                "o prompt ficou desatualizado depois da exportação (mudou a cena, uma ficha ou uma aparência de que "
                "ele depende): atualize, aprove e exporte de novo"
            )
    return view


def list_flow_exports(db: Database, project_id: str) -> list[FlowExportView]:
    with db.read() as conn:
        _check_project(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM flow_exports WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
        contexts: dict = {}  # um contexto de prompt por projeto para a listagem inteira (P64)
        views = [_mark_stale(conn, _export_view(row), contexts) for row in rows]
        codes = {v.id: v.code for v in views}
        for v in views:
            v.superseded_by_code = codes.get(v.superseded_by or "")
        return views


def flow_export_file(db: Database, store: MediaStore, export_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM flow_exports WHERE id = ?", (export_id,)).fetchone()
    if row is None:
        raise NotFound("Exportação não encontrada.", export_id=export_id)
    path = store.resolve(
        project_id=row["project_id"],
        storage="project",
        relative_path=row["package_relative_path"],
        linked_root=None,
    )
    if not path.is_file():
        raise NotFound("Arquivo do pacote ausente.", code="file_missing")
    return path, f"flow-{row['code']}.zip"


# ------------------------------------------------------------------ resultados


def _positions(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT id FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 ORDER BY source_start_us",
        (project_id,),
    )
    return {row["id"]: i + 1 for i, row in enumerate(rows)}


def _item(conn: sqlite3.Connection, export_id: str | None, item_code: str | None) -> sqlite3.Row | None:
    if not export_id or not item_code:
        return None
    return conn.execute(
        "SELECT i.*, e.code AS export_code, e.media_kind AS export_kind, e.frame AS export_frame, "
        "json_extract(e.manifest_json, '$.continuation') IS NOT NULL AS export_continuation "
        "FROM flow_export_items i JOIN flow_exports e ON e.id = i.export_id WHERE i.export_id = ? AND i.item_code = ?",
        (export_id, item_code),
    ).fetchone()


def _stale(
    conn: sqlite3.Connection, item: sqlite3.Row | None, positions: dict[str, int], contexts: dict | None = None
) -> str | None:
    if item is None:
        return None
    if item["block_id"] not in positions:
        return "O bloco deste item não existe mais (foi unido ou removido)."
    if "export_continuation" in item.keys() and item["export_continuation"]:  # noqa: SIM118 - sqlite3.Row
        return None  # F2-34: quadro extraído do vídeo da cena anterior; o roteiro desta cena não o desatualiza
    try:
        prompt = (
            prompt_view_in(conn, item["prompt_id"])
            if contexts is None
            else prompt_view_shared(conn, item["prompt_id"], contexts)
        )
    except DomainError:
        return "O prompt deste item não existe mais."
    if prompt.revision != item["prompt_revision"]:
        return f"O prompt mudou depois da exportação (revisão {item['prompt_revision']} → {prompt.revision})."
    if prompt.review.state != ReviewState.APPROVED:
        return "O prompt perdeu a aprovação depois da exportação (algo de que ele depende mudou)."
    return None


def _requested(
    conn: sqlite3.Connection, item: sqlite3.Row | None, positions: dict[str, int]
) -> Requested | None:
    """O que o pacote pediu para este item (sugestão; não é o que foi usado)."""
    if item is None:
        return None
    export = conn.execute(
        "SELECT code, manifest_json FROM flow_exports WHERE id = ?", (item["export_id"],)
    ).fetchone()
    manifest = json.loads(export["manifest_json"])
    entry = next((i for i in manifest.get("items", []) if i.get("code") == item["item_code"]), {})
    position = positions.get(item["block_id"])
    where = f"Bloco {position:02d}" if position else "Bloco removido"
    return Requested(
        package=export["code"],
        item=item["item_code"],
        target=f"{where} — {entry.get('block_title', '')}",
        revision=f"prompt revisão {item['prompt_revision']}",
        model_suggestion=(manifest.get("flow_model") or {}).get("label"),
        references=[
            RequestedReference(file=r.get("file"), role=r.get("role_label") or r.get("caption") or "")
            for r in entry.get("reference_versions", [])
        ],
        aspect_ratio=manifest.get("aspect_ratio"),
        duration_us=item["planned_duration_us"] if manifest.get("media_kind", "video") == "video" else None,
        has_dialogue=DIALOGUE_MARK in (entry.get("text") or ""),
        requirements=load_requirements(manifest.get("requirements")),
    )


REVIEW_STATUS = {
    "needs_review": "pendente",
    "approved": "aprovado",
    "rejected": "rejeitado",
    "superseded": "substituido",
}


def _stages(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    item: sqlite3.Row | None,
    stale: str | None,
    positions: dict[str, int],
) -> ResultStages:
    """Recebido, verificação técnica (contra o que este item pediu) e revisão audiovisual, separados."""
    requested = _requested(conn, item, positions)
    receipt = load_receipt(row["receipt_json"])
    kind = row["media_kind"]
    checks: list[Check] = []
    if row["media_check"] == "ok":
        checks.append(Check(key="arquivo", label="Arquivo", level="obrigatoria", status="ok",
                            detail=f"{MEDIA_KIND_LABELS[kind]} legível ({row['mime_type']})"))  # fmt: skip
    elif row["media_check"] == "invalid":
        checks.append(Check(key="arquivo", label="Arquivo", level="obrigatoria", status="falhou",
                            detail=row["media_problem"] or "arquivo inválido"))  # fmt: skip
    else:
        checks.append(Check(key="arquivo", label="Arquivo", level="obrigatoria", status="nao_conferida",
                            detail=(row["media_problem"] or "vídeo não conferido") + "; o estúdio confere de novo ao aprovar"))  # fmt: skip
    if requested is None:
        checks.append(Check(key="item", label="Ligação à tarefa", level="obrigatoria", status="falhou",
                            detail="o arquivo não está ligado a um item de pacote: escolha o bloco"))  # fmt: skip
    elif stale:
        checks.append(
            Check(key="item", label="Ligação à tarefa", level="obrigatoria", status="falhou", detail=stale)
        )
    else:
        checks.append(Check(key="item", label="Ligação à tarefa", level="obrigatoria", status="ok",
                            detail=f"{requested.package} {requested.item}, {requested.revision}, ainda vale"))  # fmt: skip
    required = requested.requirements if requested else None
    checks += shape_checks(
        row["width"], row["height"], requested.aspect_ratio if requested else None, required
    )
    has_audio = None if row["has_audio"] is None else bool(row["has_audio"])
    has_dialogue = bool(requested and requested.has_dialogue)
    if kind == "video":
        planned = requested.duration_us if requested else None
        checks.append(duration_check(row["duration_us"], planned))
        if (limit := max_duration_check(row["duration_us"], required)) is not None:
            checks.append(limit)
        checks.append(audio_check(has_audio, has_dialogue, row["speech_end_us"], planned, receipt))
    link = {"matched": "prefixo", "chosen": "manual"}.get(row["association"], "sem_item")
    attempt = ATTEMPT_RE.search(row["original_name"] or "")
    return ResultStages(
        received=Received(
            file_name=row["original_name"], sha256=row["sha256"], width=row["width"], height=row["height"],
            duration_us=row["duration_us"], has_audio=has_audio, link=link,  # type: ignore[arg-type]
            link_label={"prefixo": "ligado pelo prefixo do nome do arquivo",
                        "manual": row["association_note"] or "ligado à mão",
                        "sem_item": "sem item: escolha a qual bloco pertence"}[link],
            requested=requested, receipt=receipt, receipt_status="informado" if receipt else "nao_informado",
            unknown=unknown_fields(receipt, kind), name_attempt=int(attempt.group(1)) if attempt else None,
        ),
        technical=summarize(checks),
        review=review_view(
            REVIEW_STATUS[row["status"]], row["decided_by"], row["decided_kind"], row["decided_at"], row["decision_note"],
            json.loads(row["review_json"]) if row["review_json"] else None, kind, has_dialogue,
        ),
    )  # fmt: skip


def _result_view(
    conn: sqlite3.Connection, row: sqlite3.Row, positions: dict[str, int], contexts: dict | None = None
) -> GenerationResultView:
    item = _item(conn, row["export_id"], row["item_code"])
    block_id = item["block_id"] if item else None
    competing = 0
    if block_id:
        competing = conn.execute(
            "SELECT COUNT(*) FROM generation_results r JOIN flow_export_items i "
            "ON i.export_id = r.export_id AND i.item_code = r.item_code JOIN flow_exports e ON e.id = r.export_id "
            "WHERE i.block_id = ? AND r.id <> ? AND r.status IN ('needs_review', 'approved') "
            "AND COALESCE(e.frame, '') = ?",
            (block_id, row["id"], item["export_frame"] or ""),
        ).fetchone()[0]
    stale = _stale(conn, item, positions, contexts)
    planned = item["planned_duration_us"] if item else None
    delta = row["duration_us"] - planned if planned is not None and row["duration_us"] is not None else None
    return GenerationResultView(
        id=row["id"],
        project_id=row["project_id"],
        media_kind=row["media_kind"],
        original_name=row["original_name"],
        mime_type=row["mime_type"],
        sha256=row["sha256"],
        size_bytes=row["size_bytes"],
        duration_us=row["duration_us"],
        width=row["width"],
        height=row["height"],
        has_audio=None if row["has_audio"] is None else bool(row["has_audio"]),
        speech_end_us=row["speech_end_us"],
        media_check=row["media_check"],
        media_problem=row["media_problem"],
        export_id=row["export_id"],
        export_code=item["export_code"] if item else None,
        item_code=row["item_code"],
        block_id=block_id,
        block_position=positions.get(block_id) if block_id else None,
        prompt_id=item["prompt_id"] if item else None,
        prompt_revision=item["prompt_revision"] if item else None,
        planned_duration_us=planned,
        duration_delta_us=delta if row["media_kind"] == "video" else None,
        association=row["association"],
        association_note=row["association_note"],
        status=row["status"],
        status_label=RESULT_STATUS_LABELS[row["status"]],
        stale=stale is not None,
        stale_reason=stale,
        competing=competing,
        revision=row["revision"],
        decided_by=row["decided_by"],
        decided_at=row["decided_at"],
        decision_note=row["decision_note"],
        created_at=row["created_at"],
        decided_kind=row["decided_kind"],
        audio_default=row["audio_default"],
        frame=item["export_frame"] if item else None,
        stages=_stages(conn, row, item, stale, positions),
    )


def _row(conn: sqlite3.Connection, result_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM generation_results WHERE id = ?", (result_id,)).fetchone()
    if row is None:
        raise NotFound("Resultado não encontrado.", result_id=result_id)
    return row


def list_results(db: Database, project_id: str) -> list[GenerationResultView]:
    with db.read() as conn:
        _check_project(conn, project_id)
        positions = _positions(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM generation_results WHERE project_id = ? ORDER BY created_at, rowid", (project_id,)
        ).fetchall()
        contexts: dict = {}  # um contexto de prompt por projeto para a listagem inteira (P64)
        return [_result_view(conn, row, positions, contexts) for row in rows]


def get_result(db: Database, result_id: str) -> GenerationResultView:
    with db.read() as conn:
        row = _row(conn, result_id)
        return _result_view(conn, row, _positions(conn, row["project_id"]))


def _review_result(conn: sqlite3.Connection, result_id: str, source: str) -> dict[str, Any]:
    if source == "scene":
        return dict(_row(conn, result_id))
    if source == "assembly":
        row = conn.execute("SELECT * FROM assembly_outputs WHERE id = ?", (result_id,)).fetchone()
        if row is None:
            raise NotFound("Montagem não encontrada.", output_id=result_id)
        if row["kind"] not in ("preview", "final_mp4", "segment_final_mp4") or not row["sha256"]:
            raise InvalidOperation("Escolha uma montagem com MP4.", code="review_video_required")
        return {**dict(row), "revision": 1}
    if source != "library":
        raise InvalidOperation("Origem de resultado inválida.", code="invalid_source")
    row = conn.execute(
        "SELECT r.project_id, a.sha256, lr.revision FROM asset_results r "
        "LEFT JOIN library_references lr ON lr.id = r.reference_id JOIN assets a ON a.id = r.asset_id WHERE r.id = ?",
        (result_id,),
    ).fetchone()
    if row is None:
        raise NotFound("Resultado da Biblioteca não encontrado.", result_id=result_id)
    return dict(row)


def propose_result_review(
    db: Database, result_id: str, data: ResultReviewProposal, actor: str, evidence: list[dict[str, Any]],
    *, source: str = "scene",
) -> dict[str, Any]:
    """Parecer imutável no histórico; nunca altera status/revisão, aprovação ou fila."""
    with db.transaction() as conn:
        row = _review_result(conn, result_id, source)
        if row["revision"] != data.expected_revision:
            raise RevisionConflict("O resultado mudou; releia antes de propor.", current_revision=row["revision"])
        if not evidence or any(
            e["result_id"] != result_id or e.get("source") != source or e["result_revision"] != row["revision"]
            or e["result_sha256"] != row["sha256"] for e in evidence
        ):
            raise InvalidOperation("Os quadros recebidos não são da revisão atual.", code="stale_evidence")
        by_id = {e["evidence_id"]: e for e in evidence}
        if any(f.frame_id not in by_id or by_id[f.frame_id]["time_us"] != f.time_us for f in data.findings):
            raise InvalidOperation("Apontamento precisa citar o quadro e segundo recebidos.", code="frame_not_received")
        if data.request_id:
            request = conn.execute("SELECT * FROM agent_requests WHERE id = ?", (data.request_id,)).fetchone()
            if (request is None or request["type"] != "video_review" or request["state"] != "em_andamento"
                    or request["claimed_by"] != actor or request["target_id"] != result_id
                    or request["source"] != source or request["baseline_revision"] != row["revision"]
                    or request["baseline_sha256"] != row["sha256"] or data.recommendation != "advisory"):
                raise InvalidOperation("Pedido não corresponde a este parecer ou foi cancelado.", code="request_result_invalid")
            existing = conn.execute(
                "SELECT id, details_json FROM history WHERE event_kind = 'generation_result_review_proposed' "
                "AND json_extract(details_json, '$.request_id') = ?", (data.request_id,),
            ).fetchone()
            if existing:
                return {**json.loads(existing["details_json"]), "proposal_id": str(existing["id"])}
        now = utc_now()
        proposal = {
            "result_id": result_id, "result_revision": row["revision"], "result_sha256": row["sha256"],
            "source": source,
            "recommendation": data.recommendation, "rationale": data.rationale,
            "findings": [f.model_dump(mode="json") for f in data.findings],
            "limitations": data.limitations, "request_id": data.request_id,
            "frames_viewed": evidence, "actor": actor, "actor_kind": "agent", "created_at": now,
        }
        record_history(
            conn, row["project_id"], "generation_result_review_proposed",
            "Parecer do agente; sem decisão ou envio.",
            actor, subject_type={"scene": "generation_result", "library": "asset_result", "assembly": "assembly_output"}[source],
            subject_id=result_id, subject_revision=row["revision"],
            details=proposal, now=now,
        )
        proposal_id = str(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    return {**proposal, "proposal_id": proposal_id, "note": "Só parecer: a pessoa decide. Nada aprovado, rejeitado, refeito ou enviado."}


def result_review_proposals(db: Database, result_id: str, *, source: str = "scene") -> list[dict[str, Any]]:
    with db.read() as conn:
        result = _review_result(conn, result_id, source)
        rows = conn.execute(
            "SELECT id, details_json FROM history WHERE subject_id = ? "
            "AND event_kind = 'generation_result_review_proposed' ORDER BY id DESC", (result_id,),
        ).fetchall()
    return [
        {**(p := json.loads(r["details_json"])),
         "proposal_id": str(r["id"]),
         "current": p["result_revision"] == result["revision"] and p["result_sha256"] == result["sha256"]}
        for r in rows
    ]


def _video_type(data: bytes) -> tuple[str, str] | None:
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        return VIDEO_TYPES["mov"] if brand == b"qt  " else VIDEO_TYPES["mp4"]
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return VIDEO_TYPES["webm"]
    return None


def _match_item(
    conn: sqlite3.Connection, project_id: str, name: str | None, media_kind: str
) -> tuple[str | None, str | None, list[str]]:
    """(export_id, item_code, notas) a partir do prefixo AL-<código>-B<nn> no nome do arquivo."""
    notes: list[str] = []
    match = FILE_CODE_RE.search(name or "")
    if not match:
        return None, None, ["O nome do arquivo não tem o prefixo AL-<código>-B<nn>: escolha o item."]
    export = conn.execute(
        "SELECT * FROM flow_exports WHERE code = ? AND project_id = ?", (match.group(1).lower(), project_id)
    ).fetchone()
    code = match.group(2).upper()
    if export is None:
        return (
            None,
            None,
            [f"O código {match.group(0)} não é de uma exportação deste projeto: escolha o item."],
        )
    if _item(conn, export["id"], code) is None:
        return None, None, [f"A exportação {export['code']} não tem o item {code}: escolha o item."]
    if export["media_kind"] != media_kind:
        notes.append(
            f"A exportação pedia {MEDIA_KIND_LABELS[export['media_kind']]}, e o arquivo é "
            f"{MEDIA_KIND_LABELS[media_kind]}."
        )
    return export["id"], code, notes


# Fim da fala pela ENERGIA (RMS) em janelas de 50 ms, não por amostra: nas gerações reais de 02/10/2026 o chão de ruído
# tem RMS de −45 a −55 dB, mas picos acima de −40 dBFS, e o silencedetect (que compara amostra a amostra) não achava
# silêncio nenhum em 3 de 4 vídeos. Fala nesses vídeos: −14 a −30 dB RMS.
SPEECH_FLOOR_DB = -40.0  # janela abaixo disso é pausa, ruído ou respiração baixa
SPEECH_BELOW_P90_DB = 24.0  # áudio gravado baixo: o limiar desce para (p90 − 24 dB)
SPEECH_MIN_RANGE_DB = 12.0  # sem essa diferença entre fala e fundo, não mede (como a análise de áudio)
SPEECH_MIN_WINDOWS = 2  # ≥ 100 ms seguidos acima do limiar: um estalo isolado não conta como fala


def last_sound_us(db: list[float], window_us: int) -> int | None:
    """Fim do último trecho com som de fala (≥ 100 ms acima do limiar). None = nenhum trecho assim."""
    if not db:
        return None
    ordered = sorted(db)
    p10 = ordered[round(0.1 * (len(ordered) - 1))]
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
    if p90 - p10 < SPEECH_MIN_RANGE_DB:
        return None  # tudo no mesmo nível (só ruído, ou som contínuo): não dá para separar fala de fundo
    threshold = min(SPEECH_FLOOR_DB, p90 - SPEECH_BELOW_P90_DB)
    run = 0
    last = None
    for index, value in enumerate(db):
        run = run + 1 if value >= threshold else 0
        if run >= SPEECH_MIN_WINDOWS:
            last = index
    return None if last is None else (last + 1) * window_us


def speech_end_us(target: Path, settings: Settings, duration_us: int) -> int | None:
    """Onde termina a última fala do vídeo (energia em janelas de 50 ms). None = não medido ou sem fala."""
    from ..analysis.audio import envelope, extract_wav  # noqa: PLC0415 - só quando há vídeo com áudio

    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return None
    with tempfile.TemporaryDirectory(prefix="alterlife-fala-") as folder:
        try:
            wav = extract_wav(ffmpeg, target, 0, Path(folder) / "audio.wav", tracks=1, timeout_s=120)
            env = envelope(wav)
        except (DomainError, OSError):
            return None
    end = last_sound_us(env.db, env.window_us)
    return None if end is None else min(end, duration_us)


def _probe_video(target: Path, settings: Settings) -> dict[str, Any]:
    """Confere o vídeo pelo ffprobe. Separa ferramenta ausente (unchecked) de arquivo inválido (invalid)."""
    try:
        probe = probe_media(target, settings)
    except ToolUnavailable as exc:
        return {"media_check": "unchecked", "media_problem": f"Não deu para conferir o vídeo: {exc.message}"}
    except DomainError as exc:
        return {
            "media_check": "invalid",
            "media_problem": f"{exc.message} Substitua o arquivo: este não pode ser aprovado.",
        }
    if probe.width is None or not probe.duration_us:
        return {
            "media_check": "invalid",
            "media_problem": "O arquivo não tem imagem de vídeo legível. Substitua o arquivo: este não pode ser aprovado.",
        }
    # Uma extração só: a classificação do som (Fase 2, MF1) e o fim antigo, calculado como sempre (speech_end_us).
    measure, legacy_end = measure_sound(target, settings, probe.duration_us, has_audio=bool(probe.audio_tracks))
    return {
        "media_check": "ok",
        "media_problem": None,
        "duration_us": probe.duration_us,
        "width": probe.width,
        "height": probe.height,
        "has_audio": bool(probe.audio_tracks),
        "speech_end_us": legacy_end,
        "speech_measure_json": measure.to_json(),
    }


def import_result(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    raw: bytes,
    file_name: str | None,
    actor: str,
    *,
    extra_note: str | None = None,
    expected_kind: str | None = None,
    chosen_export_id: str | None = None,
    chosen_item: str | None = None,
) -> ResultImported:
    """Guarda um arquivo gerado fora e tenta ligá-lo a um item pelo prefixo AL-<código>-B<nn> no nome.

    O conteúdo é guardado uma vez (por SHA-256), mas o mesmo arquivo pode valer para itens diferentes: importar de
    novo com o prefixo de outro item/pacote cria a ligação nova; repetir o mesmo item (ou sem prefixo) não duplica.
    """
    if not raw:
        raise InvalidOperation("Arquivo vazio.", code="empty_file")
    if len(raw) > MAX_RESULT_BYTES:
        raise InvalidOperation("Arquivo grande demais (máximo 500 MB).", code="file_too_large")
    name = clean_original_name(file_name)
    digest = hashlib.sha256(raw).hexdigest()

    video = _video_type(raw)
    width = height = None
    if video is not None:
        media_kind, (mime, extension) = "video", video
    else:
        try:
            info = inspect_image(raw)
        except InvalidOperation:
            raise InvalidOperation(
                "Arquivo não reconhecido: envie vídeo (MP4, MOV, WebM) ou imagem (PNG, JPEG, WebP).",
                code="unsupported_result",
            ) from None
        media_kind, mime, extension, width, height = (
            "image",
            info.mime_type,
            info.extension,
            info.width,
            info.height,
        )
    if expected_kind is not None and media_kind != expected_kind:
        raise InvalidOperation(
            f"Era esperado {MEDIA_KIND_LABELS[expected_kind]} e chegou {MEDIA_KIND_LABELS[media_kind]}.",
            code="unexpected_media_kind",
        )

    with db.read() as conn:
        _check_project(conn, project_id)
        export_id, item_code, notes = _match_item(conn, project_id, name, media_kind)
        association = "matched" if export_id else "unassigned"
        if chosen_export_id:
            if export_id is not None and (export_id, item_code) != (chosen_export_id, chosen_item):
                raise InvalidOperation(
                    "O nome do arquivo já liga a outro item (pelo prefixo): importe sem escolher, ou renomeie.",
                    code="prefix_conflict",
                )
            chosen = conn.execute(
                "SELECT id FROM flow_exports WHERE id = ? AND project_id = ?", (chosen_export_id, project_id)
            ).fetchone()
            if chosen is None or _item(conn, chosen_export_id, chosen_item) is None:
                raise InvalidOperation("Item inexistente nas exportações deste projeto.", code="unknown_item")
            if export_id is None:
                export_id, item_code, association = chosen_export_id, chosen_item, "chosen"
                notes = [
                    f"Ligado à mão na importação por {actor} (o nome do arquivo não tinha o prefixo do item)."
                ]
        if extra_note:
            notes.insert(0, extra_note)
        same_content = conn.execute(
            "SELECT * FROM generation_results WHERE project_id = ? AND sha256 = ? ORDER BY created_at DESC",
            (project_id, digest),
        ).fetchall()
        positions = _positions(conn, project_id)
        for existing in same_content:
            # Mesmo item (ou sem prefixo): é o mesmo resultado, não duplica.
            if export_id is None or (existing["export_id"], existing["item_code"]) == (export_id, item_code):
                return ResultImported(result=_result_view(conn, existing, positions), created=False)

    result_id = str(uuid.uuid4())
    reused = same_content[0] if same_content else None
    if reused is not None:
        relative = reused["relative_path"]
        notes.append("O mesmo arquivo já estava no estúdio para outro item; agora vale também para este.")
    else:
        relative = f"flow/resultados/{result_id}{extension}"
    target = store.resolve(project_id=project_id, storage="project", relative_path=relative, linked_root=None)
    wrote = False
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        wrote = True
    measured: dict[str, Any] = {"media_check": "ok", "media_problem": None}
    if media_kind == "video":
        measured = _probe_video(target, settings)
    duration = measured.get("duration_us")
    width = measured.get("width", width)
    height = measured.get("height", height)
    has_audio = measured.get("has_audio")
    if measured["media_problem"]:
        notes.append(measured["media_problem"])

    try:
        with db.transaction() as conn:
            now = utc_now()
            conn.execute(
                "INSERT INTO generation_results (id, project_id, media_kind, relative_path, original_name, mime_type, "
                "sha256, size_bytes, duration_us, width, height, has_audio, media_check, media_problem, export_id, "
                "item_code, association, association_note, status, created_at, updated_at, speech_end_us, "
                "audio_default, speech_measure_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "'needs_review', ?, ?, ?, ?, ?)",
                (
                    result_id, project_id, media_kind, relative, name, mime, digest, len(raw), duration, width,
                    height, None if has_audio is None else int(has_audio), measured["media_check"],
                    measured["media_problem"], export_id, item_code, association, " ".join(notes) or None, now, now,
                    measured.get("speech_end_us"),
                    # Resultado novo: o áudio aprovado do vídeo é preservado na montagem (no lugar do original).
                    "preserve" if media_kind == "video" else None,
                    measured.get("speech_measure_json"),
                ),
            )  # fmt: skip
            record_history(
                conn,
                project_id,
                "generation_result_imported",
                f"Resultado importado ({MEDIA_KIND_LABELS[media_kind]}"
                + (f", item {item_code}" if item_code else ", sem item")
                + f"): {name or 'sem nome'}. Aguarda revisão.",
                actor,
                subject_type="generation_result",
                subject_id=result_id,
                details={
                    "sha256": digest,
                    "association": association,
                    "media_check": measured["media_check"],
                    "same_file_as": reused["id"] if reused is not None else None,
                },
                now=now,
            )
            row = _row(conn, result_id)
            return ResultImported(result=_result_view(conn, row, _positions(conn, project_id)), created=True)
    except BaseException:
        if wrote:
            target.unlink(missing_ok=True)
        raise


def recheck_media(db: Database, store: MediaStore, settings: Settings, result_id: str) -> None:
    """Vídeo que não pôde ser conferido (ferramenta ausente): confere de novo antes de uma aprovação."""
    with db.read() as conn:
        row = _row(conn, result_id)
    if row["media_kind"] != "video" or row["media_check"] != "unchecked":
        return
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=row["relative_path"], linked_root=None
    )
    if not path.is_file():
        return
    measured = _probe_video(path, settings)
    if measured["media_check"] == "unchecked":
        return
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET media_check = ?, media_problem = ?, duration_us = COALESCE(?, duration_us), "
            "width = COALESCE(?, width), height = COALESCE(?, height), has_audio = COALESCE(?, has_audio), "
            "speech_end_us = COALESCE(?, speech_end_us), speech_measure_json = COALESCE(?, speech_measure_json), "
            "updated_at = ? WHERE id = ? AND media_check = 'unchecked'",
            (measured["media_check"], measured["media_problem"], measured.get("duration_us"), measured.get("width"),
             measured.get("height"), None if measured.get("has_audio") is None else int(measured["has_audio"]),
             measured.get("speech_end_us"), measured.get("speech_measure_json"), utc_now(), result_id),
        )  # fmt: skip


def remeasure_sound(
    db: Database,
    store: MediaStore,
    settings: Settings,
    result_id: str,
    actor: str = "estúdio",
    actor_kind: str = "human",
) -> SoundMeasure:
    """“Medir o áudio de novo” (Fase 2, MF1): grava SÓ ``speech_measure_json``. O ``speech_end_us`` antigo do resultado
    nunca é reescrito por aqui (a montagem dos projetos com vídeo continua usando o valor de antes). Quem pediu
    (pessoa ou agente delegado) fica no histórico."""
    with db.read() as conn:
        row = _row(conn, result_id)
    if row["media_kind"] != "video":
        raise InvalidOperation("Só vídeo tem som para medir.", code="not_video")
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=row["relative_path"], linked_root=None
    )
    if not path.is_file():
        measure = SoundMeasure(status="nao_medido", reason="arquivo_ausente")
    else:
        measure, _legacy = measure_sound(path, settings, row["duration_us"] or 0, has_audio=bool(row["has_audio"]))
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET speech_measure_json = ? WHERE id = ?", (measure.to_json(), result_id)
        )
        record_history(
            conn, row["project_id"], "result_sound_measured",
            f"Som medido de novo: {sound_label(measure)}. A fala de antes (speech_end_us) não foi reescrita.", actor,
            subject_type="generation_result", subject_id=result_id,
            details={"status": measure.status, "end_us": measure.end_us, "measure_sha256": measure.sha256(),
                     "actor_kind": "agent" if actor_kind == "agent" else "human"},
        )  # fmt: skip
    return measure


def _check_revision(row: sqlite3.Row, expected: int) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(
            f"O resultado mudou (revisão {row['revision']}, você viu a {expected}). Recarregue antes de alterar.",
            current_revision=row["revision"],
        )


def assign_result(db: Database, result_id: str, data: ResultAssign, actor: str) -> GenerationResultView:
    """A pessoa escolhe a qual item (bloco) o arquivo pertence. Volta para "a revisar"."""
    with db.transaction() as conn:
        row = _row(conn, result_id)
        _check_revision(row, data.expected_revision)
        export = conn.execute(
            "SELECT * FROM flow_exports WHERE id = ? AND project_id = ?", (data.export_id, row["project_id"])
        ).fetchone()
        item = _item(conn, data.export_id, data.item_code) if export else None
        if item is None:
            raise InvalidOperation("Item inexistente nas exportações deste projeto.", code="unknown_item")
        if row["status"] == "approved":
            raise InvalidOperation(
                "Resultado aprovado: rejeite-o antes de trocar o item.", code="approved_result"
            )
        twin = conn.execute(
            "SELECT id FROM generation_results WHERE project_id = ? AND sha256 = ? AND export_id = ? "
            "AND item_code = ? AND id <> ?",
            (row["project_id"], row["sha256"], data.export_id, data.item_code, result_id),
        ).fetchone()
        if twin is not None:
            raise InvalidOperation(
                "Este mesmo arquivo já está ligado a esse item; use o resultado que já existe.",
                code="already_linked",
                result_id=twin["id"],
            )
        now = utc_now()
        conn.execute(
            "UPDATE generation_results SET export_id = ?, item_code = ?, association = 'chosen', association_note = ?, "
            "status = 'needs_review', decided_by = NULL, decided_at = NULL, decision_note = NULL, revision = ?, "
            "updated_at = ? WHERE id = ?",
            (data.export_id, data.item_code, f"Escolhido por {actor}.", row["revision"] + 1, now, result_id),
        )
        record_history(
            conn,
            row["project_id"],
            "generation_result_assigned",
            f"Resultado {row['original_name'] or ''} ligado ao item {data.item_code} da exportação {export['code']}.",
            actor,
            subject_type="generation_result",
            subject_id=result_id,
            subject_revision=row["revision"] + 1,
            now=now,
        )
        return _result_view(conn, _row(conn, result_id), _positions(conn, row["project_id"]))


def decide_result(
    db: Database,
    result_id: str,
    data: ResultDecision,
    actor: str,
    *,
    store: MediaStore | None = None,
    settings: Settings | None = None,
    actor_kind: str = "human",
    agent: str | None = None,
) -> GenerationResultView:
    """Revisão audiovisual (usuário ou agente, com o nome e o tipo). Aprovar exige item escolhido, prompt ainda aprovado, mídia conferida e válida (e o arquivo
    presente) e, havendo outro aprovado para o bloco, `replace` (o anterior vira substituído). Rejeitar nunca
    apaga.

    F2-24: ``agent`` é o agente do pedido (cabeçalho ``X-Alterlife-Agente``), gravado na decisão. Rejeitado só volta a
    ser aprovado pelo autor da rejeição ou por uma pessoa com nota (``check_reapproval``); imagem de cena só é aprovada
    com a conferência de identidade de cada personagem do elenco (``identity_record``)."""
    if not actor or not actor.strip():
        raise InvalidOperation("Decisões precisam identificar o revisor humano.")
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    approving = data.decision in ("approved", "provisional")  # uso provisório também entra na montagem
    if approving and store is not None and settings is not None:
        recheck_media(db, store, settings, result_id)
    with db.transaction() as conn:
        row = _row(conn, result_id)
        _check_revision(row, data.expected_revision)
        project_id = row["project_id"]
        positions = _positions(conn, project_id)
        item = _item(conn, row["export_id"], row["item_code"])
        now = utc_now()
        replaced: list[str] = []
        requested = _requested(conn, item, positions)
        rejected_by = rejection_author(row)
        override = check_reapproval(rejected_by, actor, actor_kind, agent, data.note) if approving else False
        if approving:
            if item is None:
                raise InvalidOperation("Escolha antes a qual bloco o arquivo pertence.", code="unassigned")
            if reason := _stale(conn, item, positions):
                raise InvalidOperation(
                    f"Resultado desatualizado: {reason} Exporte de novo e gere outra vez.",
                    code="stale_result",
                )
            if row["media_check"] == "invalid":
                raise InvalidOperation(
                    row["media_problem"]
                    or "O arquivo é inválido e não pode ser aprovado. Substitua o arquivo.",
                    code="invalid_media",
                )
            if row["media_check"] == "unchecked":
                raise InvalidOperation(
                    (row["media_problem"] or "O vídeo ainda não foi conferido.")
                    + " Instale o FFmpeg (ffprobe) e tente aprovar de novo: o estúdio confere antes.",
                    code="unchecked_media",
                )
            if store is not None:
                path = store.resolve(
                    project_id=project_id,
                    storage="project",
                    relative_path=row["relative_path"],
                    linked_root=None,
                )
                if not path.is_file():
                    raise InvalidOperation(
                        "O arquivo deste resultado sumiu da pasta do estúdio. Importe-o de novo.",
                        code="file_missing",
                    )
            others = conn.execute(
                "SELECT r.id FROM generation_results r JOIN flow_export_items i "
                "ON i.export_id = r.export_id AND i.item_code = r.item_code JOIN flow_exports e ON e.id = r.export_id "
                "WHERE i.block_id = ? AND r.id <> ? AND r.status = 'approved' AND COALESCE(e.frame, '') = ?",
                (item["block_id"], result_id, item["export_frame"] or ""),
            ).fetchall()
            if others and not data.replace:
                raise InvalidOperation(
                    "Este bloco já tem um resultado aprovado. Confirme a troca para substituí-lo.",
                    code="already_approved",
                    approved=[o["id"] for o in others],
                )
            stages = _result_view(conn, row, positions).stages
            if stages is not None and stages.technical.blocking:
                raise InvalidOperation(
                    "A verificação técnica bloqueia a aprovação: "
                    + "; ".join(stages.technical.blocking)
                    + ".",
                    code="technical_block",
                    blocking=stages.technical.blocking,
                )
        # Depois das exigências técnicas: um arquivo não conforme mostra esse motivo primeiro; depois os critérios e
        # a conferência de identidade (imagem de cena, F2-24). Nada foi gravado até aqui.
        review = decide_review(data.decision, data.criteria, data.note, row["media_kind"],
                               bool(requested and requested.has_dialogue))  # fmt: skip
        if row["media_kind"] == "image" and item is not None:
            review["identity"] = identity_record(data.identity, characters_of(conn, item), approving)
        elif data.identity:
            raise InvalidOperation(
                "A conferência de identidade vale para imagem de cena ligada a um item do pacote.",
                code="identity_not_applicable",
            )
        review["author"] = {"by": actor, "kind": actor_kind, "agent": agent, "at": now}
        if approving:
            for other in others:
                conn.execute(
                    "UPDATE generation_results SET status = 'superseded', revision = revision + 1, updated_at = ?, "
                    "decision_note = ? WHERE id = ?",
                    (now, f"Substituído por outro resultado, por {actor}.", other["id"]),
                )
                replaced.append(other["id"])
        criteria = review["criteria"]
        conn.execute(
            "UPDATE generation_results SET status = ?, decided_by = ?, decided_at = ?, decision_note = ?, "
            "revision = ?, updated_at = ?, review_json = ?, decided_kind = ? WHERE id = ?",
            (
                "approved" if approving else "rejected",
                actor,
                now,
                (data.note or "").strip() or None,
                row["revision"] + 1,
                now,
                dumps(review),
                actor_kind,
                result_id,
            ),
        )
        labels = dict(criteria_keys(row["media_kind"], bool(requested and requested.has_dialogue)))
        pending = [labels[k].lower() for k, c in criteria.items() if c["status"] == "nao_avaliado"]
        label = f"item {row['item_code']}" if row["item_code"] else "sem item"
        who = "agente" + (f": {agent}" if agent else " não identificado") if actor_kind == "agent" else "usuário"
        record_history(
            conn,
            project_id,
            "generation_result_approved" if approving else "generation_result_rejected",
            f"Resultado {row['original_name'] or ''} ({label}) "
            + {
                "approved": "aprovado com a revisão audiovisual concluída",
                "provisional": "em uso provisório (revisão audiovisual não concluída)",
                "rejected": "rejeitado (continua na lista)",
            }[data.decision]
            + f" por {actor} ({who})"
            + (f", desfazendo a rejeição de {describe_author(rejected_by)}" if override and rejected_by else "")
            + (f"; {len(replaced)} anterior(es) substituído(s)" if replaced else "")
            + (f"; critérios não avaliados: {', '.join(pending)}" if pending else "")
            + (
                "; identidade: " + ", ".join(f"{c['entity_name']} {c['status']}" for c in review["identity"])
                if review.get("identity")
                else ""
            )
            + ".",
            actor,
            subject_type="generation_result",
            subject_id=result_id,
            subject_revision=row["revision"] + 1,
            details={
                "replaced": replaced,
                "note": data.note,
                "actor_kind": actor_kind,
                "agent": agent,
                "decision": data.decision,
                "review": review,
                "overrides_rejection_by": rejected_by if override else None,
            },
            now=now,
        )
        return _result_view(conn, _row(conn, result_id), positions)


def result_file(db: Database, store: MediaStore, result_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = _row(conn, result_id)
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=row["relative_path"], linked_root=None
    )
    if not path.is_file():
        raise NotFound("Arquivo do resultado ausente.", code="file_missing")
    return path, row["mime_type"]


def approved_results(
    conn: sqlite3.Connection, project_id: str, *, include_stale: bool = False
) -> dict[str, sqlite3.Row]:
    """Resultado aprovado por bloco (entrada da linha do tempo da etapa 6), com o item exportado.

    Resultado cujo prompt mudou ou perdeu a aprovação depois da exportação **não entra**: a nova versão precisa
    ser gerada e revisada antes. ``include_stale=True`` só serve para mostrar o motivo ao lado do bloco.
    """
    rows = conn.execute(
        "SELECT r.*, i.block_id, i.planned_duration_us, i.prompt_id, i.prompt_revision FROM generation_results r "
        "JOIN flow_export_items i ON i.export_id = r.export_id AND i.item_code = r.item_code "
        "JOIN flow_exports e ON e.id = r.export_id "
        # O quadro inicial/final aprovado é entrada do vídeo em Frames, não o resultado da cena: fica fora da montagem.
        "WHERE r.project_id = ? AND r.status = 'approved' AND e.frame IS NULL ORDER BY r.decided_at",
        (project_id,),
    ).fetchall()
    positions = _positions(conn, project_id)
    selected: dict[str, sqlite3.Row] = {}
    for row in rows:
        if not include_stale and _stale(conn, _item(conn, row["export_id"], row["item_code"]), positions):
            continue
        selected[row["block_id"]] = row
    return selected


# ------------------------------------------------------------------ recibo da execução


def set_result_receipt(
    db: Database, result_id: str, data: ReceiptIn, actor: str, actor_kind: str, source: str = "formulario"
) -> GenerationResultView:
    """Grava o que foi informado sobre a execução real (o anterior fica no histórico). Não aprova nada."""
    with db.transaction() as conn:
        row = _row(conn, result_id)
        positions = _positions(conn, row["project_id"])
        requested = _requested(conn, _item(conn, row["export_id"], row["item_code"]), positions)
        allowed = [r.file for r in requested.references if r.file] if requested else []
        receipt = receipt_record(data, source, actor, actor_kind, utc_now(), row["media_kind"], allowed)
        conn.execute(
            "UPDATE generation_results SET receipt_json = ?, updated_at = ? WHERE id = ?",
            (dumps(receipt.model_dump()), receipt.at, result_id),
        )
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, row["project_id"], "generation_result_receipt",
            f"Recibo da execução de {row['original_name'] or 'resultado'} ({'JSON' if source == 'json' else 'formulário'}), "
            f"informado por {actor} ({who}). O recibo não aprova.",
            actor, subject_type="generation_result", subject_id=result_id,
            details={"receipt": receipt.model_dump(), "previous": json.loads(row["receipt_json"]) if row["receipt_json"] else None},
            now=receipt.at,
        )  # fmt: skip
        return _result_view(conn, _row(conn, result_id), positions)


def apply_receipt_document(
    db: Database, project_id: str, doc: ReceiptDocument, actor: str, actor_kind: str
) -> GenerationResultView:
    """Recibo em JSON de um vídeo: confere projeto, pacote, item, revisão do prompt e o SHA-256 do arquivo importado."""
    if doc.project_id != project_id:
        raise InvalidOperation("O recibo é de outro projeto.", code="receipt_project")
    with db.read() as conn:
        export = conn.execute(
            "SELECT * FROM flow_exports WHERE project_id = ? AND code = ?", (project_id, doc.package.lower())
        ).fetchone()
        if export is None:
            raise InvalidOperation(f"O pacote {doc.package} não é deste projeto.", code="receipt_package")
        item = _item(conn, export["id"], doc.item.upper())
        if item is None:
            raise InvalidOperation(
                f"O pacote {export['code']} não tem o item {doc.item.upper()}.", code="receipt_item"
            )
        if set(doc.revision) != {"prompt"} or doc.revision["prompt"] != item["prompt_revision"]:
            raise InvalidOperation(
                f"A revisão do recibo ({doc.revision}) não é a do item no pacote (prompt revisão {item['prompt_revision']}).",
                code="receipt_revision",
            )
        result = conn.execute(
            "SELECT id FROM generation_results WHERE project_id = ? AND export_id = ? AND item_code = ? AND sha256 = ?",
            (project_id, export["id"], item["item_code"], doc.file.sha256.lower()),
        ).fetchone()
        if result is None:
            elsewhere = conn.execute(
                "SELECT 1 FROM generation_results WHERE project_id = ? AND sha256 = ?",
                (project_id, doc.file.sha256.lower()),
            ).fetchone()
            raise InvalidOperation(
                f"Nenhum arquivo importado para {item['item_code']} do pacote {export['code']} tem esse SHA-256"
                + (
                    ": o arquivo está ligado a outro item."
                    if elsewhere
                    else ": importe o arquivo antes do recibo."
                ),
                code="receipt_file",
            )
    return set_result_receipt(db, result["id"], doc.receipt, actor, actor_kind, source="json")
