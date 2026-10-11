"""Cadastro do Jonny no Estúdio (T40): personagem na Biblioteca, a imagem de referência e a ficha de influencer em
RASCUNHO. Nada é aprovado, gerado ou enviado; rodar de novo não duplica (mesmo nome, mesma imagem pelo SHA-256, ficha
só se ainda não existir).

    python -m alterlife.influencer.importar jonny <imagem> [--projeto <id>] [--data-dir <banco-isolado>]

Sem ``--projeto``: o projeto onde a área Influencers cria influencers (o com mais fichas, ou um com “influencer” no
nome); sem nenhum, cria o projeto “Influencers”. A descrição vem da imagem e das decisões já registradas (homem, sem
barba nem bigode, monocelha, lágrimas de cristal pequenas); persona, nicho, idade e bordões ficam para Coletex.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from ..config import load_settings
from ..domain.errors import DomainError
from ..domain.influencer import InfluencerFields, InfluencerLook, ProfileSave, SourceRef
from ..domain.library import EntityCreate, ReferenceAttach
from ..domain.models import ProjectCreate
from ..library.service import attach_reference, create_entity, library_view, upload_reference_image
from ..projects.service import create_project
from ..routine.client import ApiError
from ..storage.database import Database
from ..storage.media import MediaStore
from .hub import hub
from .persona import MAX_PACKAGE_BYTES
from .persona_client import import_via_http, local_client
from .profiles import profile_view, save_profile


@dataclass(frozen=True)
class Preset:
    name: str
    identity_spec: str
    style_spec: str
    caption: str
    fields: InfluencerFields
    notes: str = ""


JONNY = Preset(
    name="Jonny",
    identity_spec=(
        "Homem adulto fictício. Sem barba e sem bigode: lábio superior liso. Sobrancelha única, grossa e contínua "
        "(monocelha). Cabelo lilás curto e espetado. Olhos azul-acinzentados. Pequenas lágrimas de cristal: 2 ou 3 "
        "gotinhas facetadas sob cada olho."
    ),
    style_spec=(
        "Foto realista de estúdio. Jaqueta esportiva azul-marinho acolchoada, com ombros e braços gigantes e listras "
        "azuis nas mangas; gola alta azul-marinho sobre camiseta branca; pochete preta transversal; calça balão "
        "azul-marinho presa no tornozelo; meias brancas altas; tênis azuis."
    ),
    caption="Jonny — rosto e corpo inteiro (referência original, producao/influencer/jonny)",
    notes="Importado pela T40 a partir de producao/influencer/jonny/jonny-rosto-e-corpo.png. Nada aprovado.",
    fields=InfluencerFields(
        face="Rosto largo, olhos azul-acinzentados; monocelha grossa e contínua.",
        hair="Lilás, curto e espetado.",
        beard="Sem barba e sem bigode (lábio superior liso).",
        skin="Morena clara, com sardas leves; 2 ou 3 gotinhas de cristal facetadas sob cada olho.",
        body=(
            "Ombros e braços gigantes pela jaqueta acolchoada azul-marinho com listras azuis; calça balão, meias "
            "brancas altas e tênis azuis."
        ),
        signature_trait="Ombros gigantes e lágrimas de cristal (pequenas, sob cada olho).",
    ),
)

PRESETS = {"jonny": JONNY}


def import_character(
    db: Database, store: MediaStore, preset: Preset, image: bytes, image_name: str, actor: str, actor_kind: str,
    project_id: str | None = None,
) -> dict:  # fmt: skip
    created: list[str] = []
    if project_id is None:
        project_id = hub(db, store).home_project_id
    if project_id is None:
        project_id = create_project(db, ProjectCreate(name="Influencers"), actor).id
        created.append("projeto “Influencers”")
    library = library_view(db, store, project_id)
    entity = next(
        (
            e
            for e in library.entities
            if e.kind == "character" and e.name.casefold() == preset.name.casefold()
        ),
        None,
    )
    if entity is None:
        entity = create_entity(db, store, project_id, EntityCreate(
            kind="character", name=preset.name, identity_spec=preset.identity_spec, style_spec=preset.style_spec,
            notes=preset.notes,
        ), actor)  # fmt: skip
        created.append("personagem na Biblioteca")
    asset = upload_reference_image(db, store, project_id, image, image_name, actor).asset
    reference = next((r for r in entity.references if r.asset.id == asset.id), None)
    if reference is None:
        reference = attach_reference(
            db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption=preset.caption), actor
        )
        created.append("imagem de referência")
    view = profile_view(db, store, entity.id)
    if view.current is None:
        options = view.options
        ref = next(r for r in options.references if r.id == reference.id)
        view = save_profile(db, store, entity.id, ProfileSave(
            expected_revision=0, fields=preset.fields, look=InfluencerLook(master_reference_id=reference.id),
            sources_read=[
                SourceRef(kind="identidade", ref_id=entity.id, revision=options.entity_revision,
                          state=options.entity_state or None, decision_id=options.entity_decision_id),
                SourceRef(kind="imagem", ref_id=ref.id, revision=ref.revision, state=ref.state or None,
                          decision_id=ref.decision_id),
            ],
            note="Ficha em rascunho importada pela T40: complete persona, nicho, idade e bordões e aprove.",
        ), actor, actor_kind)  # fmt: skip
        created.append("ficha de influencer em rascunho")
    assert view.current is not None
    return {
        "project_id": project_id,
        "entity_id": entity.id,
        "reference_id": reference.id,
        "profile_revision": view.current.revision,
        "profile_status": view.current.status,
        "created": created,
        "missing_to_approve": view.approval_blockers,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cadastra um influencer conhecido (Biblioteca + ficha em rascunho)."
    )
    parser.add_argument("preset", choices=[*sorted(PRESETS), "pacote"])
    parser.add_argument("image", type=Path, help="Imagem de referência ou arquivo .persona.zip.")
    parser.add_argument("--projeto", help="ID do projeto; omitido usa o projeto da área Influencers.")
    parser.add_argument("--data-dir", type=Path, help="Banco de destino; omitido usa a configuração local.")
    parser.add_argument("--url", help="Endereço local do Estúdio aberto (para pacote).")
    args = parser.parse_args()
    if args.preset == "pacote":
        if not args.projeto or args.data_dir:
            parser.error("Para pacote, informe --projeto e --url; não use --data-dir. A importação usa o Estúdio aberto.")
        try:
            if args.image.stat().st_size > MAX_PACKAGE_BYTES:
                parser.exit(1, "O pacote passa de 100 MB. Baixe um pacote menor.\n")
            result = import_via_http(local_client(args.url or f"http://127.0.0.1:{load_settings().port}"),
                                     args.projeto, args.image.read_bytes())
        except (ApiError, OSError, ValueError) as exc:
            parser.exit(1, f"Importação recusada: {exc}\n")
        print(result.model_dump_json(indent=2))
        return 0
    settings = load_settings().with_overrides(data_dir=args.data_dir.resolve() if args.data_dir else None)
    try:
        db = Database(settings.db_path)
        db.migrate(settings.backups_dir)
        result = import_character(
            db, MediaStore(settings.projects_dir), PRESETS[args.preset], args.image.read_bytes(), args.image.name,
            settings.reviewer_name, settings.reviewer_kind, args.projeto,
        )  # fmt: skip
    except (DomainError, ValidationError, OSError) as exc:
        parser.exit(1, f"Importação recusada: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
