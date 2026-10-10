"""Prompts de imagem dos itens da Biblioteca, pacote para gerar no Flow e importação das imagens geradas.

Fonte única: a ficha APROVADA do item (Quem é + aparência) e a direção de arte gravada no pacote. O estúdio não gera
nada. Uma aparência (variante) só sai depois que a aparência principal tem imagem gerada e aprovada: essa imagem vai
anexada para manter o mesmo rosto. Imagens de apoio (ex.: a figura de um retrato) precisam estar aprovadas; desenho
provisório (não gerado) gera aviso.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import secrets
import sqlite3
import uuid
import zipfile
from pathlib import Path

from .. import __version__
from ..domain.asset_prompts import (
    CHARACTER_SHEET_PROMPT,
    AssetExportCreate,
    AssetExportItem,
    AssetExportView,
    AssetImportResult,
    AssetPreset,
    AssetPromptItem,
    AssetPromptsView,
    AssetSupportCandidate,
    ImageResultView,
    SupportImage,
)
from ..domain.errors import InvalidOperation, NotFound
from ..domain.library import EntityView, ReferenceAttach, ReferenceView
from ..domain.models import ReviewState
from ..exports.storyboard import slugify
from ..production.returns import (
    Check,
    ReceiptDocument,
    ReceiptIn,
    Received,
    Requested,
    RequestedReference,
    ResultStages,
    ReviewIn,
    aspect_from_text,
    criteria_keys,
    decide_review,
    load_receipt,
    load_requirements,
    receipt_record,
    review_view,
    shape_checks,
    stored_review,
    summarize,
    unknown_fields,
)
from ..projects.service import resolve_file
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath
from .ages import age_conflict
from .service import attach_reference, library_view, upload_reference_image

ASSET_EXPORT_FORMAT = "alterlife.asset-export/1"
GENERATED_KIND = "asset_generation"
FILE_CODE_RE = re.compile(r"AL-([0-9a-z]{6})-(R\d{2})", re.IGNORECASE)
ATTEMPT_RE = re.compile(r"tentativa[ _-]?(\d+)", re.IGNORECASE)
MAX_IMAGE_BYTES = 40 * 1024 * 1024

KIND_LABEL = {"character": "Personagem", "setting": "Cenário", "prop": "Objeto"}

DEFAULT_ART_DIRECTION = (
    "Animação 3D cinematográfica de longa-metragem: modelagem 3D completa, com volume, materiais e texturas realistas, "
    "iluminação suave e quente, sombras de contato. Nada de desenho plano, vetor, ilustração 2D ou traço simples."
)

FRAMING = {
    "character": (
        "Enquadramento: corpo inteiro, da cabeça aos pés (os pés aparecem inteiros), de frente, em pé, pose neutra com os "
        "braços ao lado do corpo; personagem sozinho, centralizado, ocupando cerca de 85% da altura do quadro; fundo liso "
        "cinza-claro de estúdio, sem cenário; luz suave e uniforme; formato vertical 9:16. É uma imagem de referência de "
        "personagem (ficha de modelo)."
    ),
    "setting": (
        "Enquadramento: o cenário vazio, sem nenhum personagem, pessoa ou animal; vista ampla na altura dos olhos, como "
        "um plano de estabelecimento; formato vertical 9:16."
    ),
    "prop": "Enquadramento: o objeto inteiro, de frente e reto, nítido, ocupando a maior parte do quadro; formato vertical 9:16.",
}
TEXT_RULE = {
    "character": "Texto na imagem: nenhum — sem letras, números, legendas, logotipos ou marca d'água.",
    "setting": "Texto na imagem: nenhum — sem letras, números, legendas, logotipos ou marca d'água.",
    "prop": (
        "Texto na imagem: só o que a descrição manda, em português, escrito exatamente assim, letra por letra; nada em "
        "inglês; sem legendas nem marca d'água."
    ),
}
AVOID = "Evitar: desenho plano, vetor, cartoon 2D, traço simples; personagens ou objetos extras; mudar a forma ou as cores descritas."

README = """Pacote de IMAGENS DE REFERÊNCIA para gerar no Flow — {name}
Gerado pelo AlterLife Studio {version} em {when} (UTC). Código: {code}.

NADA FOI GERADO e nenhum crédito foi gasto. Cada prompt sai da ficha APROVADA do item na Biblioteca e da direção
de arte deste pacote (em manifesto.json).

Como usar
1. No Flow, gere UMA IMAGEM por item (modo imagem). Cole o texto de prompts/<item>.txt inteiro, sem editar.
2. Se o item tiver a pasta apoio/<item>/, anexe essas imagens na ordem (a função de cada uma está no texto).
3. Escolha a melhor e salve começando pelo prefixo do item, por exemplo {example}_tentativa1.png.
4. Na Biblioteca do projeto, use "Importar imagens geradas": cada arquivo vai para o item e a aparência certos,
   em rascunho. Confira e aprove. Itens que dependem desta geração (outra aparência, um retrato) ficam liberados
   para o próximo pacote.

Conteúdo
- prompts.txt: todos os itens, com prefixo e texto.
- prompts/<item>.txt: o texto de cada item, sozinho.
- apoio/<item>/: imagens aprovadas da Biblioteca para anexar (rosto da mesma personagem, figura de um retrato).
- manifesto.json: formato {format}; liga cada item à revisão exata da ficha e das imagens de apoio.
"""


def _label(entity: EntityView, variant_name: str | None) -> str:
    base = f"{KIND_LABEL.get(entity.kind, 'Item')}: {entity.name}"
    return f"{base} — aparência “{variant_name}”" if variant_name else base


def _generated_assets(conn: sqlite3.Connection, project_id: str) -> set[str]:
    """Imagens geradas da aparência (fora as de texto fixo, como a ficha de 3 painéis: não são a imagem do item)."""
    found: set[str] = set()
    for row in conn.execute(
        "SELECT id, provenance_json FROM assets WHERE project_id = ? AND kind = 'reference_image'",
        (project_id,),
    ):
        provenance = json.loads(row["provenance_json"] or "{}")
        if provenance.get("kind") == GENERATED_KIND and not provenance.get("preset"):
            found.add(row["id"])
    return found


def _approved(state: ReviewState) -> bool:
    return state == ReviewState.APPROVED


def _role(
    target: EntityView,
    target_variant_id: str | None,
    ref_entity: EntityView,
    ref_variant_id: str | None,
    variant_name: str | None,
    identity_only: bool = False,
) -> str:
    where = variant_name or "aparência principal"
    if identity_only and ref_entity.id == target.id and ref_variant_id is None:
        # Decisão “preparar a imagem certa”: a principal não é esta aparência (ex.: adulta × menina).
        return (
            f"Apoio de identidade — {ref_entity.name} (aparência principal): use dela só rosto, cabeça, cores e "
            "acabamento; idade, estatura, proporções do corpo e roupa são as desta aparência, descritas acima."
        )
    if ref_entity.id == target.id and ref_variant_id == target_variant_id:
        # A mesma imagem, gerada antes: guia do que não muda; a correção vem do texto.
        return (
            f"Versão anterior desta imagem — {ref_entity.name} ({where}): mantenha o que o texto não muda (roupa, "
            "acessórios, composição, acabamento); onde o texto pedir outra coisa, siga o texto."
        )
    if ref_entity.id == target.id:
        if target.kind == "character":
            return (
                f"Mesmo personagem — {ref_entity.name} ({where}): copie tudo o que a descrição desta imagem não manda "
                "mudar — cabeça, rosto, cor da pele, acabamento, estatura e proporções do corpo (tamanho da cabeça em "
                "relação ao corpo, comprimento do tronco, dos braços e das pernas) —, no mesmo enquadramento e na mesma "
                "escala."
            )
        return (
            f"Mesmo item — {ref_entity.name} ({where}): copie tudo o que a descrição desta imagem não manda mudar "
            "(forma, cores, acabamento)."
        )
    if target.kind == "prop":
        return (
            f"Figura retratada — {ref_entity.name} ({where}): a figura que aparece no objeto é exatamente esta, de corpo "
            "inteiro, com o mesmo corpo e a mesma roupa."
        )
    return f"{KIND_LABEL.get(ref_entity.kind, 'Item')}: {ref_entity.name} ({where}): mantenha igual a esta imagem."


PRESERVE = {
    "character": (
        "rosto, cabeça (forma e tamanho) e cor da pele;",
        "altura total e comprimento do tronco, dos braços e das pernas;",
        "pose, enquadramento, escala, fundo, luz e acabamento.",
    ),
    "setting": ("composição, enquadramento, perspectiva, luz e acabamento.",),
    "prop": ("forma, composição, enquadramento, luz e acabamento.",),
}


def _change_items(spec: str) -> list[str]:
    """“O que muda” da ficha, um item por frase (ou por ponto e vírgula)."""
    parts = re.split(r"(?<=[.;])\s+|\n+", spec.strip())
    return [part.strip().rstrip(".;") for part in parts if part.strip().rstrip(".;")]


def _edit_text(entity: EntityView, variant, support: list[SupportImage]) -> str:
    """Prompt de EDIÇÃO: a imagem da aparência principal é a base; começa pela mudança, depois o que preservar.

    Não repete direção de arte, ficha nem enquadramento: estilo, identidade e enquadramento vêm da imagem anexada.
    """
    single = len(support) == 1
    base = "a única imagem anexada" if single else "a imagem anexada 1"
    lines = [
        f"Edição de imagem — {_label(entity, variant.name)}.",
        f"Edite {base} ({entity.name}, aparência principal) para a aparência “{variant.name}”, mudando só isto:",
    ]
    lines += [f"• {item}." for item in _change_items(variant.variant_spec)]
    lines.append(f"Preservar exatamente como na {'imagem anexada' if single else 'imagem anexada 1'}:")
    lines += [f"• {item}" for item in PRESERVE.get(entity.kind, PRESERVE["prop"])]
    if entity.kind == "character":
        lines.append("A roupa e os acessórios da imagem anexada saem; entram só os descritos acima.")
    for n, image in enumerate(support[1:], start=2):
        lines.append(f"Imagem anexada {n}: {image.role_label}")
    lines.append("Sem texto, letras ou marca d'água.")
    return "\n".join(lines)


def _is_edit(entity: EntityView, variant_id: str | None, support: list[SupportImage]) -> bool:
    """Aparência com a imagem da principal como base (a primeira anexada) → prompt de edição."""
    return bool(
        variant_id and support and support[0].entity_id == entity.id and support[0].variant_id is None
    )


def _portraits(
    entity: EntityView, support: list[SupportImage], entities_kind: dict[str, str]
) -> list[SupportImage]:
    """Imagens de personagens de OUTRO item anexadas a um objeto: figuras retratadas (ex.: o retrato de um cartaz)."""
    if entity.kind != "prop":
        return []
    return [s for s in support if s.entity_id != entity.id and entities_kind.get(s.entity_id) == "character"]


def _portrait_text(entity: EntityView, support: list[SupportImage], portraits: list[SupportImage]) -> str:
    """Objeto com figura retratada: a imagem anexada manda no retrato; o texto descreve o objeto, o texto e o quadro."""
    lines = [f"Imagem de referência — {_label(entity, None)}."]
    lines.append(entity.identity_spec or "(sem descrição)")
    if entity.style_spec:
        lines.append(f"Aparência: {entity.style_spec}")
    for image in portraits:
        n = support.index(image) + 1
        which = "da imagem anexada" if len(support) == 1 else f"da imagem anexada {n}"
        lines.append(
            f"Retrato: reproduza a figura {which} ({image.entity_name}"
            + (f", {image.variant_name}" if image.variant_name else "")
            + ") exatamente como ela é — rosto, cabeça, corpo, roupa e acessórios —, de corpo inteiro, da cabeça aos pés."
        )
    for n, image in enumerate(support, start=1):
        if image not in portraits:
            lines.append(f"Imagem anexada {n}: {image.role_label}")
    lines.append(
        "Acabamento 3D cinematográfico, o mesmo da imagem anexada; o objeto inteiro, de frente e reto, ocupando a maior "
        "parte do quadro; vertical 9:16."
    )
    lines.append(
        "Texto na imagem: só o que está entre aspas na descrição, em português, letra por letra; nada em inglês; sem "
        "legendas nem marca d'água."
    )
    return "\n".join(lines)


def assemble_asset_text(
    entity: EntityView,
    variant_id: str | None,
    art_direction: str,
    support: list[SupportImage],
    entities_kind: dict[str, str] | None = None,
    identity_only: bool = False,
) -> str:
    variant = next((v for v in entity.variants if v.id == variant_id), None) if variant_id else None
    # Edição da principal mantém altura e proporções: não serve quando a aparência é outra pessoa visualmente (ex.:
    # a mesma personagem criança). Com “preparar a imagem certa”, gera pela ficha e a principal é só apoio.
    if variant is not None and not identity_only and _is_edit(entity, variant_id, support):
        return _edit_text(entity, variant, support)
    portraits = _portraits(entity, support, entities_kind or {})
    if variant is None and portraits:
        return _portrait_text(entity, support, portraits)
    lines = [f"Imagem de referência — {_label(entity, variant.name if variant else None)}"]
    lines.append(f"Direção de arte (igual em todas as imagens deste projeto): {art_direction}")
    if variant is not None:
        # Aparência gerada pela ficha (sem a principal como base): “Quem é” dá só a identidade; idade, corpo e roupa
        # são da aparência (a idade da principal não pode vir junto).
        lines.append(
            f"Quem é (identidade, igual em todas as aparências): {entity.identity_spec or '(sem descrição)'}"
        )
        lines.append(f"Aparência nesta imagem — “{variant.name}”: {variant.variant_spec}")
        lines.append(
            f"Idade, estatura, proporções do corpo e roupa: as da aparência “{variant.name}”, acima; de “Quem é” vêm "
            "só cabeça, rosto e cores."
        )
    else:
        lines.append(f"Quem é (não pode mudar): {entity.identity_spec or '(sem descrição)'}")
        if entity.style_spec:
            lines.append(f"Aparência nesta imagem (principal): {entity.style_spec}")
        if entity.variants:
            # Só o nome da outra aparência: descrever o que NÃO entra puxa esses detalhes para a imagem.
            names = ", ".join(f"“{v.name}”" for v in entity.variants)
            other = "a outra aparência" if len(entity.variants) == 1 else "as outras aparências"
            verb = "não entra" if len(entity.variants) == 1 else "não entram"
            lines.append(f"Esta é a aparência principal; {other} ({names}) {verb} nesta imagem.")
    lines.append(FRAMING.get(entity.kind, FRAMING["prop"]))
    if support:
        lines.append("Imagens anexadas (na ordem):")
        lines += [f"  {n}. {s.role_label}" for n, s in enumerate(support, 1)]
    lines.append(TEXT_RULE.get(entity.kind, TEXT_RULE["prop"]))
    lines.append(AVOID)
    return "\n".join(lines)


def _support_image(
    target: EntityView,
    target_variant_id: str | None,
    entities: dict[str, EntityView],
    ref: ReferenceView,
    generated: set[str],
    identity_only: bool = False,
) -> SupportImage:
    owner = entities[ref.entity_id]
    variant_name = (
        next((v.name for v in owner.variants if v.id == ref.variant_id), None) if ref.variant_id else None
    )
    return SupportImage(
        reference_id=ref.id,
        reference_revision=ref.revision,
        asset_id=ref.asset.id,
        sha256=ref.asset.sha256,
        entity_id=owner.id,
        entity_name=owner.name,
        variant_id=ref.variant_id,
        variant_name=variant_name,
        role_label=_role(target, target_variant_id, owner, ref.variant_id, variant_name, identity_only),
        generated=ref.asset.id in generated,
    )


def _latest_generated(
    entity: EntityView, variant_id: str | None, generated: set[str]
) -> ReferenceView | None:
    found = [
        r for r in entity.references
        if r.variant_id == variant_id and _approved(r.review.state) and r.asset.id in generated
    ]  # fmt: skip
    return max(found, key=lambda r: r.created_at) if found else None


def _preset_item(
    entity: EntityView,
    preset: AssetPreset,
    entities: dict[str, EntityView],
    generated: set[str],
    support_ids: list[str] | None,
    references: dict[str, ReferenceView],
) -> AssetPromptItem:
    """Texto fixo (ficha de 3 painéis): exatamente UMA imagem aprovada deste personagem vai anexada; o texto não usa a
    direção de arte nem a descrição da Biblioteca, então vai igual em todo pacote."""
    if entity.kind != "character":
        raise InvalidOperation("A ficha de 3 painéis é só para personagem.", code="preset_not_character")
    if not support_ids or len(support_ids) != 1:
        raise InvalidOperation(
            "A ficha de 3 painéis anexa exatamente uma imagem aprovada do personagem.", code="preset_support"
        )
    ref = references.get(support_ids[0])
    if ref is None or ref.entity_id != entity.id:
        raise InvalidOperation(
            "A imagem da ficha de 3 painéis precisa ser deste personagem.", code="preset_support"
        )
    if not _approved(ref.review.state):
        raise InvalidOperation(
            "Imagem de apoio ainda não aprovada: aprove na Biblioteca antes de usar.",
            code="support_not_approved",
        )
    return AssetPromptItem(
        key=f"{entity.id}:{preset}",
        preset=preset,
        entity_id=entity.id,
        entity_name=entity.name,
        entity_kind=entity.kind,
        entity_revision=entity.revision,
        label=f"Ficha de 3 painéis: {entity.name}",
        text=CHARACTER_SHEET_PROMPT,
        support=[
            _support_image(entity, None, entities, ref, generated).model_copy(
                update={
                    "role_label": f"Imagem aprovada de {entity.name}: a pessoa da ficha (rosto, corpo e roupa)."
                }
            )
        ],
        generated_count=0,
        ready=True,
    )


def _item(
    entity: EntityView,
    variant_id: str | None,
    entities: dict[str, EntityView],
    generated: set[str],
    art_direction: str,
    support_ids: list[str] | None,
    references: dict[str, ReferenceView],
    prepare: set[tuple[str, str]] | None = None,
    preset: AssetPreset | None = None,
) -> AssetPromptItem:
    if preset is not None:
        if variant_id:
            raise InvalidOperation("A ficha de 3 painéis vale para o personagem todo.", code="preset_support")
        return _preset_item(entity, preset, entities, generated, support_ids, references)
    variant = next((v for v in entity.variants if v.id == variant_id), None) if variant_id else None
    identity_only = bool(variant_id) and (entity.id, variant_id) in (prepare or set())
    if variant_id and variant is None:
        raise InvalidOperation("Aparência inexistente neste item.", code="unknown_variant")
    blockers: list[str] = []
    warnings: list[str] = []
    depends_on: list[str] = []
    if not _approved(entity.review.state):
        blockers.append(f"Aprove a ficha de “{entity.name}” na Biblioteca (o prompt sai dela).")
    if variant is not None and not _approved(variant.review.state):
        blockers.append(f"Aprove a aparência “{variant.name}” de “{entity.name}”.")
    support: list[SupportImage] = []
    if support_ids is None:
        if variant is not None:
            main = _latest_generated(entity, None, generated)
            if main is None:
                depends_on.append(entity.id)
                blockers.append(
                    f"Gere, importe e aprove primeiro a imagem de “{entity.name}” (aparência principal): ela vai junto "
                    "para manter o mesmo rosto."
                )
            else:
                support.append(_support_image(entity, variant_id, entities, main, generated, identity_only))
    else:
        for ref_id in support_ids:
            ref = references.get(ref_id)
            if ref is None:
                raise InvalidOperation("Imagem de apoio inexistente neste projeto.", code="unknown_reference")
            if not _approved(ref.review.state):
                raise InvalidOperation(
                    "Imagem de apoio ainda não aprovada: aprove na Biblioteca antes de usar.",
                    code="support_not_approved",
                )
            image = _support_image(entity, variant_id, entities, ref, generated, identity_only)
            if not image.generated:
                warnings.append(
                    f"A imagem de apoio de “{image.entity_name}” é provisória (não gerada): o resultado pode herdar o "
                    "acabamento dela."
                )
            support.append(image)
        if variant is not None and not any(
            s.entity_id == entity.id and s.variant_id is None for s in support
        ):
            warnings.append("Sem a imagem da aparência principal anexada, o rosto pode sair diferente.")
    conflicts: list[str] = []
    if variant is not None and (identity_only or not _is_edit(entity, variant_id, support)):
        # Gerada pela ficha: “Quem é” vai no texto junto com a aparência — a idade não pode vir das duas.
        conflict = age_conflict(entity.name, entity.identity_spec, variant.name, variant.variant_spec)
        if conflict:
            conflicts.append(conflict)
    elif variant is None and entity.style_spec:
        conflict = age_conflict(entity.name, entity.identity_spec, "principal", entity.style_spec)
        if conflict:
            conflicts.append(conflict)
    blockers += conflicts
    generated_count = sum(
        1
        for r in entity.references
        if r.variant_id == variant_id and _approved(r.review.state) and r.asset.id in generated
    )
    return AssetPromptItem(
        key=f"{entity.id}:{variant_id}" if variant_id else entity.id,
        entity_id=entity.id,
        entity_name=entity.name,
        entity_kind=entity.kind,
        entity_revision=entity.revision,
        variant_id=variant_id,
        variant_name=variant.name if variant else None,
        variant_revision=variant.revision if variant else None,
        label=_label(entity, variant.name if variant else None),
        text=assemble_asset_text(
            entity,
            variant_id,
            art_direction,
            support,
            {e.id: e.kind for e in entities.values()},
            identity_only,
        ),
        support=support,
        generated_count=generated_count,
        ready=not blockers,
        blockers=blockers,
        warnings=warnings,
        depends_on=depends_on,
        conflicts=conflicts,
    )


def _to_prepare(conn: sqlite3.Connection, project_id: str) -> set[tuple[str, str]]:
    """Aparências com a decisão “preparar a imagem certa” (a principal não é esta aparência)."""
    return {
        (r["entity_id"], r["variant_id"])
        for r in conn.execute(
            "SELECT entity_id, variant_id FROM appearance_reference_decisions WHERE project_id = ? AND decision = 'preparar'",
            (project_id,),
        )
    }


def _last_art_direction(conn: sqlite3.Connection, project_id: str) -> str:
    row = conn.execute(
        "SELECT manifest_json FROM asset_exports WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    return (
        json.loads(row["manifest_json"]).get("art_direction", DEFAULT_ART_DIRECTION)
        if row
        else DEFAULT_ART_DIRECTION
    )


def asset_prompts(db: Database, store: MediaStore, project_id: str) -> AssetPromptsView:
    library = library_view(db, store, project_id)
    with db.read() as conn:
        generated = _generated_assets(conn, project_id)
        art = _last_art_direction(conn, project_id)
        prepare = _to_prepare(conn, project_id)
    entities = {e.id: e for e in library.entities}
    references = {r.id: r for e in library.entities for r in e.references}
    items: list[AssetPromptItem] = []
    for entity in library.entities:
        items.append(_item(entity, None, entities, generated, art, None, references, prepare))
        for variant in entity.variants:
            items.append(_item(entity, variant.id, entities, generated, art, None, references, prepare))
    candidates = [
        AssetSupportCandidate(
            reference_id=r.id,
            entity_id=e.id,
            entity_name=e.name,
            variant_id=r.variant_id,
            variant_name=next((v.name for v in e.variants if v.id == r.variant_id), None)
            if r.variant_id
            else None,
            caption=r.caption,
            asset_id=r.asset.id,
            generated=r.asset.id in generated,
        )
        for e in library.entities
        for r in e.references
        if _approved(r.review.state)
    ]
    return AssetPromptsView(project_id=project_id, art_direction=art, items=items, candidates=candidates)


def _new_code(conn: sqlite3.Connection) -> str:
    while True:
        code = secrets.token_hex(3)
        taken = conn.execute(
            "SELECT 1 FROM flow_exports WHERE code = ? UNION SELECT 1 FROM asset_exports WHERE code = ?",
            (code, code),
        ).fetchone()
        if taken is None:
            return code


def _view(row: sqlite3.Row) -> AssetExportView:
    manifest = json.loads(row["manifest_json"])
    return AssetExportView(
        id=row["id"],
        project_id=row["project_id"],
        code=row["code"],
        created_at=row["created_at"],
        actor=row["actor"],
        art_direction=manifest["art_direction"],
        items=[AssetExportItem(**item) for item in manifest["items"]],
        package_sha256=row["package_sha256"],
        superseded_by=row["superseded_by"],
        superseded_at=row["superseded_at"],
        requirements=load_requirements(manifest.get("requirements")),
    )


class _Current:
    """O que a Biblioteca diria hoje de cada item exportado (para saber se o pacote ainda vale)."""

    def __init__(self, db: Database, store: MediaStore, project_id: str) -> None:
        library = library_view(db, store, project_id)
        self.entities = {e.id: e for e in library.entities}
        self.references = {r.id: r for e in library.entities for r in e.references}
        with db.read() as conn:
            self.generated = _generated_assets(conn, project_id)
            self.prepare = _to_prepare(conn, project_id)

    def stale_reason(self, item: AssetExportItem, art_direction: str) -> str | None:
        """O texto que este item teria hoje (mesma direção de arte e mesmas imagens de apoio do pacote) é outro?"""
        entity = self.entities.get(item.entity_id)
        if entity is None or (item.variant_id and not any(v.id == item.variant_id for v in entity.variants)):
            return "o item ou a aparência saiu da Biblioteca"
        support = [s.reference_id for s in item.support] or None
        if support and any(r not in self.references for r in support):
            return "uma imagem de apoio saiu da Biblioteca"
        try:
            now = _item(entity, item.variant_id, self.entities, self.generated, art_direction, support,
                        self.references, self.prepare, item.preset)  # fmt: skip
        except InvalidOperation as exc:
            return f"o item não sairia mais assim ({exc})"
        if now.text != item.text:
            return (
                "o prompt de imagem mudou depois deste pacote (ficha, aparência ou decisão sobre a imagem): não gere "
                "por este item"
            )
        return None


def _with_state(views: list[AssetExportView], current: _Current) -> list[AssetExportView]:
    """Marca, ao ler, os itens desatualizados e os levados por um pacote mais novo com o mesmo texto."""
    newest: dict[tuple[str, str | None], tuple[str, str]] = {}  # item → (código do pacote mais novo, texto)
    for view in views:  # mais novo primeiro
        for item in view.items:
            item.stale_reason = current.stale_reason(item, view.art_direction)
            key = (item.entity_id, item.variant_id, item.preset)
            later = newest.get(key)
            if later is not None and later[1] == item.text and later[0] != view.code:
                item.replaced_by = later[0]
            newest.setdefault(key, (view.code, item.text))
    codes = {v.id: v.code for v in views}
    for view in views:
        view.superseded_by_code = codes.get(view.superseded_by or "")
    return views


def _supersede_older_assets(
    conn: sqlite3.Connection, project_id: str, new: AssetExportView, current: _Current, actor: str, now: str
) -> list[str]:
    """Pacote de imagens antigo cujos itens estão todos desatualizados ou no pacote novo (com o mesmo texto): fica
    marcado como substituído, para ninguém gerar por ele. Nada é apagado."""
    carried = {(i.entity_id, i.variant_id, i.preset): i.text for i in new.items}
    marked: list[str] = []
    for row in conn.execute(
        "SELECT * FROM asset_exports WHERE project_id = ? AND id != ? AND superseded_by IS NULL",
        (project_id, new.id),
    ).fetchall():
        old = _view(row)
        if old.items and all(
            carried.get((i.entity_id, i.variant_id, i.preset)) == i.text
            or current.stale_reason(i, old.art_direction)
            for i in old.items
        ):
            conn.execute("UPDATE asset_exports SET superseded_by = ?, superseded_at = ? WHERE id = ?",
                         (new.id, now, old.id))  # fmt: skip
            marked.append(old.code)
    if marked:
        record_history(
            conn, project_id, "asset_export_superseded",
            f"Pacote(s) de imagens {', '.join(marked)} substituído(s) pelo pacote {new.code}: não use os antigos para "
            "gerar (continuam no histórico).",
            actor, subject_type="asset_export", subject_id=new.id, details={"superseded": marked}, now=now,
        )  # fmt: skip
    return marked


def create_asset_export(
    db: Database, store: MediaStore, project_id: str, data: AssetExportCreate, actor: str
) -> AssetExportView:
    """Monta o pacote de imagens de referência. Recusa item bloqueado (ficha não aprovada, dependência não gerada)."""
    library = library_view(db, store, project_id)
    entities = {e.id: e for e in library.entities}
    references = {r.id: r for e in library.entities for r in e.references}
    with db.read() as conn:
        generated = _generated_assets(conn, project_id)
        assets = {
            r["id"]: r for r in conn.execute("SELECT * FROM assets WHERE project_id = ?", (project_id,))
        }
        roots = {
            r["id"]: r["package_root"]
            for r in conn.execute("SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,))
        }
        code = _new_code(conn)
        project = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
        prepare = _to_prepare(conn, project_id)
    seen: set[tuple[str, str | None, str | None]] = set()
    items: list[AssetExportItem] = []
    files: dict[str, Path] = {}
    for n, wanted in enumerate(data.items, start=1):
        entity = entities.get(wanted.entity_id)
        if entity is None:
            raise InvalidOperation("Item da Biblioteca inexistente neste projeto.", code="unknown_entity")
        if (wanted.entity_id, wanted.variant_id, wanted.preset) in seen:
            raise InvalidOperation(f"“{entity.name}” aparece duas vezes no pedido.", code="duplicate_item")
        seen.add((wanted.entity_id, wanted.variant_id, wanted.preset))
        prepared = _item(
            entity,
            wanted.variant_id,
            entities,
            generated,
            data.art_direction,
            wanted.support_reference_ids,
            references,
            prepare,
            wanted.preset,
        )
        if not prepared.ready:
            raise InvalidOperation(
                f"{prepared.label}: " + " ".join(prepared.blockers),
                code="asset_item_blocked",
                item=prepared.key,
            )
        item_code = f"R{n:02d}"
        prefix = f"AL-{code}-{item_code}"
        support: list[SupportImage] = []
        for order, image in enumerate(prepared.support, start=1):
            row = assets.get(image.asset_id)
            try:
                path = resolve_file(store, row, roots) if row is not None else None
            except UnsafePath:
                path = None
            if path is None or not path.is_file():
                raise InvalidOperation(
                    f"Arquivo da imagem de apoio de “{image.entity_name}” ausente.", code="file_missing"
                )
            name = f"apoio/{prefix}/{order}-{slugify(image.entity_name + ' ' + (image.variant_name or 'principal'))}{path.suffix}"
            files[name] = path
            support.append(image.model_copy(update={"file": name}))
        items.append(
            AssetExportItem(
                code=item_code,
                file_prefix=prefix,
                entity_id=prepared.entity_id,
                entity_name=prepared.entity_name,
                entity_kind=prepared.entity_kind,
                entity_revision=prepared.entity_revision,
                variant_id=prepared.variant_id,
                variant_name=prepared.variant_name,
                variant_revision=prepared.variant_revision,
                label=prepared.label,
                text=prepared.text,
                support=support,
                warnings=prepared.warnings,
                preset=prepared.preset,
            )
        )
    export_id = str(uuid.uuid4())
    now = utc_now()
    manifest = {
        "format": ASSET_EXPORT_FORMAT,
        "export_id": export_id,
        "code": code,
        "project_id": project_id,
        "created_at": now,
        "actor": actor,
        "studio_version": __version__,
        "art_direction": data.art_direction,
        **(
            {"requirements": data.requirements.model_dump()}
            if data.requirements and not data.requirements.empty()
            else {}
        ),
        "items": [
            {
                **item.model_dump(mode="json"),
                "text_sha256": hashlib.sha256(item.text.encode("utf-8")).hexdigest(),
            }
            for item in items
        ],
    }
    lines = [f"Pacote de imagens de referência {code}", ""]
    for item in items:
        lines += [f"[{item.file_prefix}] {item.label}"]
        if data.requirements and not data.requirements.empty():
            lines.append(
                f"Exigências do arquivo nesta tarefa: {data.requirements.label()} (fora disso, a imagem é não conforme)."
            )
        lines.append(item.text)
        lines += [f"Anexar: {s.file}" for s in item.support] or ["Sem imagem de apoio: só o texto."]
        lines += [f"Aviso: {w}" for w in item.warnings]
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
                name=project["name"] if project else project_id, version=__version__, when=now, code=code,
                example=items[0].file_prefix, format=ASSET_EXPORT_FORMAT,
            ),
        )  # fmt: skip
    content = buffer.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    relative = f"biblioteca/pacotes/{code}.zip"
    target = store.resolve(project_id=project_id, storage="project", relative_path=relative, linked_root=None)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    current = _Current(db, store, project_id)
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO asset_exports (id, project_id, code, manifest_json, package_relative_path, package_sha256, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (export_id, project_id, code, dumps(manifest), relative, digest, actor, now),
        )
        record_history(
            conn,
            project_id,
            "asset_export_created",
            f"Pacote de imagens de referência {code}: {', '.join(i.label for i in items)}. Nada foi gerado.",
            actor,
            subject_type="asset_export",
            subject_id=export_id,
            details={"code": code, "items": [i.code for i in items]},
            now=now,
        )
        view = _view(conn.execute("SELECT * FROM asset_exports WHERE id = ?", (export_id,)).fetchone())
        _supersede_older_assets(conn, project_id, view, current, actor, now)
        return view


def list_asset_exports(db: Database, store: MediaStore, project_id: str) -> list[AssetExportView]:
    """Pacotes de imagens, mais novo primeiro, com o estado de cada item calculado agora (desatualizado, levado por um
    pacote mais novo) e a marca de substituído."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM asset_exports WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
    views = [_view(row) for row in rows]
    return _with_state(views, _Current(db, store, project_id)) if views else views


def asset_export_file(db: Database, store: MediaStore, export_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM asset_exports WHERE id = ?", (export_id,)).fetchone()
    if row is None:
        raise NotFound("Pacote não encontrado.", export_id=export_id)
    path = store.resolve(
        project_id=row["project_id"],
        storage="project",
        relative_path=row["package_relative_path"],
        linked_root=None,
    )
    if not path.is_file():
        raise NotFound("Arquivo do pacote ausente.", code="file_missing")
    return path, f"referencias-{row['code']}.zip"


def import_asset_result(
    db: Database,
    store: MediaStore,
    project_id: str,
    content: bytes,
    file_name: str | None,
    actor: str,
    model: str | None = None,
    chosen_export_code: str | None = None,
    chosen_item: str | None = None,
    actor_kind: str = "human",
) -> AssetImportResult:
    """Liga uma imagem gerada ao item e à aparência do pacote, pelo prefixo AL-<código>-R<nn>. Entra em rascunho.

    ``model``: o modelo usado no Flow, como informado por quem gerou (fica na origem do asset e na legenda).
    """
    model = " ".join((model or "").split())[:80] or None
    match = FILE_CODE_RE.search(file_name or "")
    link = "prefix"
    if match is None:
        if not (chosen_export_code and chosen_item):
            raise InvalidOperation(
                "O nome do arquivo precisa começar pelo prefixo do item (ex.: AL-abc123-R01_tentativa1.png), ou "
                "escolha na importação a qual item do pacote ele pertence.",
                code="missing_prefix",
            )
        code, item_code, link = chosen_export_code.lower(), chosen_item.upper(), "manual"
    else:
        code, item_code = match.group(1).lower(), match.group(2).upper()
        if chosen_export_code and (chosen_export_code.lower(), (chosen_item or "").upper()) != (
            code,
            item_code,
        ):
            raise InvalidOperation(
                "O nome do arquivo já liga a outro item (pelo prefixo): importe sem escolher, ou renomeie.",
                code="prefix_conflict",
            )
    with db.read() as conn:
        row = conn.execute(
            "SELECT * FROM asset_exports WHERE project_id = ? AND code = ?", (project_id, code)
        ).fetchone()
    if row is None:
        raise InvalidOperation(f"Pacote {code} não é deste projeto.", code="unknown_export")
    export = _view(row)
    item = next((i for i in export.items if i.code == item_code), None)
    if item is None:
        raise InvalidOperation(f"O pacote {code} não tem o item {item_code}.", code="unknown_item")
    library = library_view(db, store, project_id)
    entity = next((e for e in library.entities if e.id == item.entity_id), None)
    if entity is None or (item.variant_id and not any(v.id == item.variant_id for v in entity.variants)):
        raise InvalidOperation(
            f"{item.label}: o item ou a aparência saiu da Biblioteca.", code="item_removed"
        )
    attempt = ATTEMPT_RE.search(file_name or "")
    uploaded = upload_reference_image(
        db, store, project_id, content, file_name, actor,
        provenance_extra={"kind": GENERATED_KIND, "asset_export": code, "item": item_code,
                          "attempt": int(attempt.group(1)) if attempt else None, "model": model,
                          "model_source": "informado por quem gerou" if model else None,
                          **({"preset": item.preset} if item.preset else {})},
    )  # fmt: skip
    existing = next(
        (r for r in entity.references if r.asset.id == uploaded.asset.id and r.variant_id == item.variant_id),
        None,
    )
    notes = []
    if entity.revision != item.entity_revision:
        notes.append("a ficha mudou depois do pacote; confira antes de aprovar")
    if export.superseded_by:
        notes.append(
            f"o pacote {code} foi substituído por um mais novo; confira se a imagem segue o texto atual"
        )
    if existing is not None:
        reference_id, created = existing.id, False
    else:
        caption = (
            f"Gerada no Flow — pacote {code}, item {item_code}"
            + (f", tentativa {attempt.group(1)}" if attempt else "")
            + (f", modelo {model} (informado)" if model else "")
            + f": {item.label}."
        )
        reference = attach_reference(
            db,
            store,
            entity.id,
            ReferenceAttach(asset_id=uploaded.asset.id, variant_id=item.variant_id, caption=caption),
            actor,
        )
        reference_id, created = reference.id, True
    message = (
        f"{item.label}: imagem ligada em rascunho. Confira e aprove na Biblioteca."
        if created
        else f"{item.label}: esta imagem já estava ligada."
    )
    current = _Current(db, store, project_id)
    if reason := current.stale_reason(item, export.art_direction):
        notes.append(f"o item do pacote está desatualizado ({reason}); esta imagem não pode ser aprovada")
    width, height = uploaded.asset.width, uploaded.asset.height
    with db.transaction() as conn:
        found = conn.execute(
            "SELECT id FROM asset_results WHERE export_id = ? AND item_code = ? AND asset_id = ?",
            (export.id, item_code, uploaded.asset.id),
        ).fetchone()
        if found is not None:
            result_id = found["id"]
        else:
            result_id = str(uuid.uuid4())
            now = utc_now()
            receipt = (
                receipt_record(ReceiptIn(model=model), "formulario", actor, actor_kind, now, "image", [])
                if model
                else None
            )
            conn.execute(
                "INSERT INTO asset_results (id, project_id, export_id, item_code, reference_id, asset_id, link, "
                "original_name, attempt, width, height, receipt_json, review_json, actor, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
                (result_id, project_id, export.id, item_code, reference_id, uploaded.asset.id, link, file_name,
                 int(attempt.group(1)) if attempt else None, width, height,
                 dumps(receipt.model_dump()) if receipt else None, actor, now),
            )  # fmt: skip
            record_history(
                conn, project_id, "asset_result_imported",
                f"{item.label}: tentativa importada do pacote {code}, item {item_code} "
                + ("(pelo prefixo do nome)." if link == "prefix" else "(item escolhido à mão na importação)."),
                actor, subject_type="asset_result", subject_id=result_id,
                details={"export": code, "item": item_code, "link": link, "reference_id": reference_id}, now=now,
            )  # fmt: skip
    if link == "manual":
        message += f" Ligada à mão ao item {item_code} do pacote {code}."
    if notes:
        message += " Atenção: " + "; ".join(notes) + "."
    return AssetImportResult(
        export_code=code,
        item_code=item_code,
        entity_id=entity.id,
        entity_name=entity.name,
        variant_id=item.variant_id,
        variant_name=item.variant_name,
        reference_id=reference_id,
        created=created,
        model=model,
        message=message,
        result_id=result_id,
        link=link,
    )


# ------------------------------------------------------------------ tentativas de imagem (retorno da geração externa)


def _image_views(db: Database, store: MediaStore, project_id: str, rows: list[sqlite3.Row],
                 current: _Current | None = None) -> list[ImageResultView]:  # fmt: skip
    current = current or _Current(db, store, project_id)
    with db.read() as conn:
        exports = {
            r["id"]: _view(r)
            for r in conn.execute("SELECT * FROM asset_exports WHERE project_id = ?", (project_id,))
        }
    out: list[ImageResultView] = []
    for row in rows:
        export = exports[row["export_id"]]
        item = next(i for i in export.items if i.code == row["item_code"])
        ref = current.references.get(row["reference_id"])
        requested = Requested(
            package=export.code, item=item.code, target=item.label,
            revision=f"ficha revisão {item.entity_revision}"
            + (f", aparência revisão {item.variant_revision}" if item.variant_revision else ""),
            references=[RequestedReference(file=s.file, role=s.role_label) for s in item.support],
            aspect_ratio=aspect_from_text(item.text),
            requirements=export.requirements,
        )  # fmt: skip
        checks = [
            Check(key="arquivo", label="Arquivo", level="obrigatoria", status="ok" if ref else "falhou",
                  detail="imagem legível, na Biblioteca" if ref else "a imagem saiu da Biblioteca"),
        ]  # fmt: skip
        stale = current.stale_reason(item, export.art_direction)
        checks.append(
            Check(key="item", label="Ligação à tarefa", level="obrigatoria", status="falhou", detail=stale)
            if stale
            else Check(
                key="item",
                label="Ligação à tarefa",
                level="obrigatoria",
                status="ok",
                detail=f"{export.code} {item.code}, {requested.revision}, ainda vale",
            )  # fmt: skip
        )
        checks += shape_checks(row["width"], row["height"], requested.aspect_ratio, export.requirements)
        receipt = load_receipt(row["receipt_json"])
        state = getattr(ref.review.state, "value", ref.review.state) if ref else None
        last = ref.review.last_decision if ref else None
        status = {"approved": "aprovado", "rejected": "rejeitado"}.get(state or "", "pendente")
        kind = last.actor_kind if last and last.actor_kind != "not_recorded" else None
        out.append(ImageResultView(
            id=row["id"], project_id=project_id, export_id=export.id, export_code=export.code, item_code=item.code,
            label=item.label, entity_id=item.entity_id, variant_id=item.variant_id, reference_id=row["reference_id"],
            reference_revision=ref.revision if ref else None, asset_id=row["asset_id"], attempt=row["attempt"],
            link=row["link"], actor=row["actor"], created_at=row["created_at"],
            stages=ResultStages(
                received=Received(
                    file_name=row["original_name"], sha256=ref.asset.sha256 if ref else "", width=row["width"],
                    height=row["height"], link="prefixo" if row["link"] == "prefix" else "manual",
                    link_label="ligada pelo prefixo do nome do arquivo" if row["link"] == "prefix"
                    else f"ligada à mão na importação por {row['actor']}",
                    requested=requested, receipt=receipt, receipt_status="informado" if receipt else "nao_informado",
                    unknown=unknown_fields(receipt, "image"), name_attempt=row["attempt"],
                ),
                technical=summarize(checks),
                review=review_view(
                    status, last.actor_name if last and status != "pendente" else None,
                    kind if status != "pendente" else None, last.created_at if last and status != "pendente" else None,
                    last.note if last and status != "pendente" else None,
                    json.loads(row["review_json"]) if row["review_json"] else None, "image", False,
                ),
            ),
        ))  # fmt: skip
    return out


def list_asset_results(db: Database, store: MediaStore, project_id: str) -> list[ImageResultView]:
    """Tentativas de imagem, mais nova primeiro (nenhuma é sobrescrita)."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM asset_results WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
    return _image_views(db, store, project_id, rows) if rows else []


def _result_row(conn: sqlite3.Connection, result_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM asset_results WHERE id = ?", (result_id,)).fetchone()
    if row is None:
        raise NotFound("Tentativa de imagem não encontrada.", result_id=result_id)
    return row


def get_asset_result(db: Database, store: MediaStore, result_id: str) -> ImageResultView:
    with db.read() as conn:
        row = _result_row(conn, result_id)
    return _image_views(db, store, row["project_id"], [row])[0]


def blocked_references(db: Database, store: MediaStore, project_id: str) -> dict[str, str]:
    """Imagens importadas de um pacote cuja verificação técnica bloqueia a aprovação (referência → motivo)."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM asset_results WHERE project_id = ? ORDER BY created_at, rowid", (project_id,)
        ).fetchall()
    latest = {r["reference_id"]: r for r in rows}  # a tentativa mais nova de cada imagem
    if not latest:
        return {}
    views = _image_views(db, store, project_id, list(latest.values()))
    return {
        v.reference_id: "; ".join(v.stages.technical.blocking) for v in views if v.stages.technical.blocking
    }


def reference_block(db: Database, store: MediaStore, reference_id: str) -> str | None:
    with db.read() as conn:
        row = conn.execute(
            "SELECT project_id FROM library_references WHERE id = ?", (reference_id,)
        ).fetchone()
    return blocked_references(db, store, row["project_id"]).get(reference_id) if row else None


def set_asset_receipt(
    db: Database, store: MediaStore, result_id: str, data: ReceiptIn, actor: str, actor_kind: str,
    source: str = "formulario",
) -> ImageResultView:  # fmt: skip
    """Grava o recibo da execução desta tentativa (o anterior fica no histórico). Não aprova nada."""
    view = get_asset_result(db, store, result_id)
    allowed = (
        [r.file for r in view.stages.received.requested.references if r.file]
        if view.stages.received.requested
        else []
    )
    receipt = receipt_record(data, source, actor, actor_kind, utc_now(), "image", allowed)
    with db.transaction() as conn:
        row = _result_row(conn, result_id)
        conn.execute(
            "UPDATE asset_results SET receipt_json = ?, attempt = COALESCE(?, attempt) WHERE id = ?",
            (dumps(receipt.model_dump()), receipt.attempt, result_id),
        )
        record_history(
            conn, row["project_id"], "asset_result_receipt",
            f"Recibo da execução de {view.label} ({'JSON' if source == 'json' else 'formulário'}), informado por {actor} "
            f"({'agente' if actor_kind == 'agent' else 'usuário'}). O recibo não aprova.",
            actor, subject_type="asset_result", subject_id=result_id,
            details={"receipt": receipt.model_dump(), "previous": json.loads(row["receipt_json"]) if row["receipt_json"] else None},
            now=receipt.at,
        )  # fmt: skip
    return get_asset_result(db, store, result_id)


def review_asset_result(
    db: Database, store: MediaStore, result_id: str, data: ReviewIn, actor: str, actor_kind: str
) -> ImageResultView:
    """Revisão audiovisual da imagem: grava os critérios e decide a imagem na Biblioteca (com o tipo do ator)."""
    from ..domain.models import Decision, SubjectType  # noqa: PLC0415
    from .service import record_library_decision  # noqa: PLC0415

    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    view = get_asset_result(db, store, result_id)
    if view.reference_revision is None:
        raise InvalidOperation("A imagem desta tentativa saiu da Biblioteca.", code="reference_removed")
    approving = data.decision in ("approved", "provisional")  # uso provisório também libera a imagem
    if approving and view.stages.technical.blocking:
        raise InvalidOperation(
            "A verificação técnica bloqueia a aprovação: " + "; ".join(view.stages.technical.blocking) + ".",
            code="technical_block", blocking=view.stages.technical.blocking,
        )  # fmt: skip
    review = decide_review(data.decision, data.criteria, data.note, "image", False)
    criteria = review["criteria"]
    outcome = record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, view.reference_id, data.expected_revision,
        Decision.APPROVED if approving else Decision.REJECTED, actor, data.note,
    )  # fmt: skip
    with db.transaction() as conn:
        if outcome.recorded:
            conn.execute(
                "INSERT OR REPLACE INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, ?)",
                (outcome.decision.id, actor_kind),
            )
        conn.execute("UPDATE asset_results SET review_json = ? WHERE id = ?", (dumps(review), result_id))
        labels = dict(criteria_keys("image", False))
        pending = [labels[k].lower() for k, c in criteria.items() if c["status"] == "nao_avaliado"]
        record_history(
            conn, view.project_id, "asset_result_reviewed",
            f"{view.label}: imagem "
            + {"approved": "aprovada com a revisão audiovisual concluída",
               "provisional": "em uso provisório (revisão audiovisual não concluída)",
               "rejected": "rejeitada"}[data.decision]
            + f" por {actor} "
            f"({'agente' if actor_kind == 'agent' else 'usuário'})"
            + (f"; critérios não avaliados: {', '.join(pending)}" if pending else "") + ".",
            actor, subject_type="asset_result", subject_id=result_id,
            details={"decision": data.decision, "review": review, "actor_kind": actor_kind, "note": data.note},
        )  # fmt: skip
    return get_asset_result(db, store, result_id)


def apply_asset_receipt_document(
    db: Database, store: MediaStore, project_id: str, doc: ReceiptDocument, actor: str, actor_kind: str
) -> ImageResultView:
    """Recibo em JSON de uma imagem: confere projeto, pacote, item, revisão da ficha/aparência e o SHA-256."""
    if doc.project_id != project_id:
        raise InvalidOperation("O recibo é de outro projeto.", code="receipt_project")
    with db.read() as conn:
        row = conn.execute(
            "SELECT * FROM asset_exports WHERE project_id = ? AND code = ?", (project_id, doc.package.lower())
        ).fetchone()
        if row is None:
            raise InvalidOperation(f"O pacote {doc.package} não é deste projeto.", code="receipt_package")
        export = _view(row)
        item = next((i for i in export.items if i.code == doc.item.upper()), None)
        if item is None:
            raise InvalidOperation(
                f"O pacote {export.code} não tem o item {doc.item.upper()}.", code="receipt_item"
            )
        wanted = {
            "entity": item.entity_revision,
            **({"variant": item.variant_revision} if item.variant_id else {}),
        }
        if dict(doc.revision) != wanted:
            raise InvalidOperation(
                f"A revisão do recibo ({dict(doc.revision)}) não é a do item no pacote ({wanted}).",
                code="receipt_revision",
            )
        found = conn.execute(
            "SELECT r.id FROM asset_results r JOIN assets a ON a.id = r.asset_id WHERE r.export_id = ? "
            "AND r.item_code = ? AND a.sha256 = ?",
            (export.id, item.code, doc.file.sha256.lower()),
        ).fetchone()
        if found is None:
            raise InvalidOperation(
                f"Nenhuma imagem importada para {item.code} do pacote {export.code} tem esse SHA-256: importe a imagem "
                "antes do recibo.",
                code="receipt_file",
            )
    return set_asset_receipt(db, store, found["id"], doc.receipt, actor, actor_kind, source="json")


def attempt_references(db: Database, project_id: str) -> set[str]:
    """Imagens da Biblioteca que são tentativas importadas de um pacote (sujeitas à revisão audiovisual)."""
    with db.read() as conn:
        return {
            r["reference_id"]
            for r in conn.execute(
                "SELECT reference_id FROM asset_results WHERE project_id = ?", (project_id,)
            )
        }


def mark_provisional(db: Database, reference_ids: list[str], note: str) -> int:
    """Aprovação em conjunto de tentativas de imagem: registra o modo “uso provisório” (critérios não avaliados) na
    tentativa mais nova de cada imagem, sem mexer numa revisão já concluída. Devolve quantas ficaram provisórias."""
    marked = 0
    with db.transaction() as conn:
        for reference_id in reference_ids:
            row = conn.execute(
                "SELECT * FROM asset_results WHERE reference_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (reference_id,),
            ).fetchone()
            if row is None:
                continue
            mode, _ = stored_review(json.loads(row["review_json"]) if row["review_json"] else None)
            if mode == "concluido":
                continue
            review = {"mode": "provisorio", "via": "conjunto", "note": note,
                      "criteria": {k: {"status": "nao_avaliado", "note": ""} for k, _ in criteria_keys("image", False)}}  # fmt: skip
            conn.execute("UPDATE asset_results SET review_json = ? WHERE id = ?", (dumps(review), row["id"]))
            marked += 1
    return marked
