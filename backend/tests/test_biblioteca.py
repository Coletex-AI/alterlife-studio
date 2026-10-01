"""Biblioteca (etapa 2): itens, variantes, imagens da adaptação, vínculos aos blocos, decisões e sugestões."""

from __future__ import annotations

import struct
import zlib

import pytest
from pydantic import ValidationError

from alterlife.domain.errors import InvalidOperation, NotFound, RevisionConflict
from alterlife.domain.library import (
    BlockCastUpdate,
    CastLink,
    EntityBlockLink,
    EntityBlocksUpdate,
    EntityCreate,
    EntityKind,
    EntityPatch,
    ReferenceAttach,
    ReferencePatch,
    VariantCreate,
    VariantPatch,
)
from alterlife.domain.models import BlockPatch, Decision, ProjectCreate, ReviewState, SubjectType
from alterlife.imports.pilot import import_pilot
from alterlife.library.images import MAX_REFERENCE_IMAGE_BYTES, clean_original_name, inspect_image
from alterlife.library.service import (
    add_entity_variant,
    apply_pilot_suggestions,
    attach_reference,
    block_cast,
    create_entity,
    delete_entity,
    delete_variant,
    detach_reference,
    entity_revisions,
    get_entity,
    library_view,
    pilot_suggestions,
    record_library_decision,
    set_block_cast,
    set_entity_blocks,
    update_entity,
    update_reference,
    update_variant,
    upload_reference_image,
)
from alterlife.projects.service import create_project, get_workspace, project_history
from alterlife.storyboard.service import merge_with_next, record_decision, split_block, update_block
from conftest import PILOT

# ------------------------------------------------------------- imagens de teste


def png(width: int = 4, height: int = 3, color: tuple[int, int, int] = (200, 30, 30)) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + bytes(color) * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def webp_vp8x(width: int, height: int) -> bytes:
    payload = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    chunk = b"VP8X" + len(payload).to_bytes(4, "little") + payload
    return b"RIFF" + (4 + len(chunk)).to_bytes(4, "little") + b"WEBP" + chunk


def webp_vp8l(width: int, height: int) -> bytes:
    bits = (width - 1) | ((height - 1) << 14)
    payload = b"\x2f" + bits.to_bytes(4, "little") + b"\x00" * 8
    chunk = b"VP8L" + len(payload).to_bytes(4, "little") + payload
    return b"RIFF" + (4 + len(chunk)).to_bytes(4, "little") + b"WEBP" + chunk


def webp_vp8(width: int, height: int) -> bytes:
    payload = b"\x10\x02\x00" + b"\x9d\x01\x2a" + struct.pack("<HH", width, height) + b"\x00" * 10
    chunk = b"VP8 " + len(payload).to_bytes(4, "little") + payload
    return b"RIFF" + (4 + len(chunk)).to_bytes(4, "little") + b"WEBP" + chunk


JPEG_DO_PILOTO = (PILOT / "frames" / "frame_002_002.000.jpg").read_bytes()


# ------------------------------------------------------------- fixtures


@pytest.fixture
def piloto(db, store):
    result = import_pilot(db, store, PILOT, mode="link")
    return result.project_id


@pytest.fixture
def vazio(db):
    return create_project(db, ProjectCreate(name="Projeto vazio")).id


def _personagem(db, store, project_id, name="6 verde", identity="Figura verde em forma de 6."):
    return create_entity(
        db, store, project_id, EntityCreate(kind=EntityKind.CHARACTER, name=name, identity_spec=identity)
    )


def _blocos(db, store, project_id):
    return get_workspace(db, store, project_id).blocks


# ------------------------------------------------------------- imagens


@pytest.mark.parametrize(
    ("data", "mime", "size"),
    [
        (png(7, 5), "image/png", (7, 5)),
        (JPEG_DO_PILOTO, "image/jpeg", (576, 1024)),
        (webp_vp8x(640, 360), "image/webp", (640, 360)),
        (webp_vp8l(300, 533), "image/webp", (300, 533)),
        (webp_vp8(1080, 1920), "image/webp", (1080, 1920)),
    ],
    ids=[
        "png-7x5",
        "jpeg-do-piloto-576x1024",
        "webp-vp8x-640x360",
        "webp-vp8l-300x533",
        "webp-vp8-1080x1920",
    ],
)
def test_imagem_reconhecida_pelo_conteudo_com_dimensoes(data, mime, size):
    info = inspect_image(data)
    assert info.mime_type == mime and (info.width, info.height) == size


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"<!doctype html><title>x</title>",
        b"apenas texto",
        png()[:20],  # PNG truncado: dimensões ilegíveis
        b"\xff\xd8\xff\xe0" + b"\x00" * 10,  # JPEG sem quadro
        b"GIF89a\x01\x00\x01\x00",
    ],
    ids=["vazio", "svg-com-script", "html", "texto", "png-truncado", "jpeg-sem-quadro", "gif"],
)
def test_imagem_recusada_quando_nao_e_png_jpeg_ou_webp_legivel(data):
    with pytest.raises(InvalidOperation) as error:
        inspect_image(data)
    assert error.value.code == "unsupported_image"


def test_imagem_grande_demais_recusada():
    with pytest.raises(InvalidOperation) as error:
        inspect_image(png() + b"\x00" * MAX_REFERENCE_IMAGE_BYTES)
    assert error.value.code == "image_too_large"


def test_nome_original_so_para_exibicao():
    assert clean_original_name("C:\\Users\\eu\\Desktop\\6 verde.png") == "6 verde.png"
    assert clean_original_name("../../etc/passwd") == "passwd"
    assert clean_original_name("a\x00b<c>.png") == "a_b_c_.png"
    assert clean_original_name("") is None


# ------------------------------------------------------------- itens


def test_criar_item_comeca_em_rascunho_na_revisao_1(db, store, piloto):
    entity = _personagem(db, store, piloto)
    assert entity.revision == 1 and entity.review.state == ReviewState.DRAFT
    assert entity.kind == EntityKind.CHARACTER and entity.origin == "user"
    assert entity.variants == [] and entity.references == [] and entity.blocks == []
    summaries = [h.summary for h in project_history(db, piloto)]
    assert "Personagem “6 verde” criado na biblioteca." in summaries


def test_editar_item_cria_revisao_e_conflito_nao_grava(db, store, piloto):
    entity = _personagem(db, store, piloto)
    edited = update_entity(db, store, entity.id, 1, EntityPatch(identity_spec="Verde-limão, olhos grandes."))
    assert edited.revision == 2 and edited.identity_spec == "Verde-limão, olhos grandes."
    with pytest.raises(RevisionConflict):
        update_entity(db, store, entity.id, 1, EntityPatch(name="Outro nome"))
    assert get_entity(db, store, entity.id).name == "6 verde"
    # Patch sem mudança real não cria revisão.
    assert update_entity(db, store, entity.id, 2, EntityPatch(name="6 verde")).revision == 2
    revisions = entity_revisions(db, entity.id)
    assert [r.revision for r in revisions] == [2, 1]
    assert revisions[0].changed_fields == ["identity_spec"]
    assert revisions[1].snapshot["identity_spec"] == "Figura verde em forma de 6."


def test_patch_do_item_recusa_null_e_campos_desconhecidos():
    with pytest.raises(ValidationError):
        EntityPatch.model_validate({"identity_spec": None})
    with pytest.raises(ValidationError):
        EntityPatch.model_validate({"name": ""})
    with pytest.raises(ValidationError):
        EntityPatch.model_validate({"approved": True})
    with pytest.raises(ValidationError):
        EntityCreate.model_validate({"kind": "monstro", "name": "x"})


def test_mesmo_personagem_tem_variantes(db, store, piloto):
    entity = _personagem(db, store, piloto)
    antes = add_entity_variant(
        db, store, entity.id, VariantCreate(name="Antes", variant_spec="Vestido gasto.")
    )
    depois = add_entity_variant(
        db, store, entity.id, VariantCreate(name="Depois", variant_spec="Esguia, vestido preto.")
    )
    view = get_entity(db, store, entity.id)
    assert [v.name for v in view.variants] == ["Antes", "Depois"]
    assert {v.entity_id for v in view.variants} == {entity.id}
    with pytest.raises(InvalidOperation) as error:
        add_entity_variant(db, store, entity.id, VariantCreate(name="Antes"))
    assert error.value.code == "variant_exists"
    edited = update_variant(
        db, store, depois.id, 1, VariantPatch(variant_spec="Esguia, vestido preto longo.")
    )
    assert edited.revision == 2 and edited.review.state == ReviewState.DRAFT
    assert antes.revision == 1


def test_remover_variante_mantem_o_item_no_bloco(db, store, piloto):
    entity = _personagem(db, store, piloto)
    variant = add_entity_variant(db, store, entity.id, VariantCreate(name="Depois", variant_spec="x"))
    block = _blocos(db, store, piloto)[0]
    set_block_cast(
        db, block.id, BlockCastUpdate(links=[CastLink(entity_id=entity.id, variant_id=variant.id)])
    )
    delete_variant(db, variant.id, 1)
    cast = block_cast(db, block.id).members
    assert [(m.entity_id, m.variant_id) for m in cast] == [(entity.id, None)]
    with pytest.raises(NotFound):
        update_variant(db, store, variant.id, 2, VariantPatch(name="x"))


def test_remover_item_tira_do_elenco_e_guarda_historico(db, store, piloto):
    entity = _personagem(db, store, piloto)
    block = _blocos(db, store, piloto)[0]
    set_block_cast(db, block.id, BlockCastUpdate(links=[CastLink(entity_id=entity.id)]))
    delete_entity(db, entity.id, 1)
    assert library_view(db, store, piloto).entities == []
    assert block_cast(db, block.id).members == []
    assert entity_revisions(db, entity.id)[0].snapshot["deleted"] is True
    assert any(
        "removido da biblioteca. Saiu do elenco dos blocos 01." in h.summary
        for h in project_history(db, piloto)
    )


# ------------------------------------------------------------- imagens da adaptação


def test_upload_guarda_pelo_conteudo_sem_duplicar(db, store, piloto):
    first = upload_reference_image(db, store, piloto, png(), "C:\\fotos\\6 verde.png")
    assert (
        first.created and first.asset.mime_type == "image/png" and first.asset.original_name == "6 verde.png"
    )
    path = store.project_dir(piloto) / "library" / f"{first.asset.sha256}.png"
    assert path.read_bytes() == png()
    again = upload_reference_image(db, store, piloto, png(), "outro-nome.png")
    assert not again.created and again.asset.id == first.asset.id
    # Se o arquivo sumir da pasta, enviar a mesma imagem o devolve (mesmo registro).
    path.unlink()
    restored = upload_reference_image(db, store, piloto, png())
    assert restored.asset.id == first.asset.id and restored.asset.availability == "available"
    assert path.is_file()


def test_upload_recusa_conteudo_que_nao_e_imagem(db, store, piloto):
    with pytest.raises(InvalidOperation) as error:
        upload_reference_image(db, store, piloto, b"<svg/>", "x.png")
    assert error.value.code == "unsupported_image"
    assert not (store.project_dir(piloto) / "library").exists()


def test_referencia_aceita_so_imagem_da_adaptacao_do_mesmo_projeto(db, store, piloto, vazio):
    entity = _personagem(db, store, piloto)
    frame_id = get_workspace(db, store, piloto).frames[0].id
    with pytest.raises(InvalidOperation) as error:
        attach_reference(db, store, entity.id, ReferenceAttach(asset_id=frame_id))
    assert error.value.code == "not_a_reference_image"
    outro = upload_reference_image(db, store, vazio, png(color=(1, 2, 3))).asset
    with pytest.raises(InvalidOperation) as error:
        attach_reference(db, store, entity.id, ReferenceAttach(asset_id=outro.id))
    assert error.value.code == "unknown_asset"
    asset = upload_reference_image(db, store, piloto, png()).asset
    reference = attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption="Frente"))
    assert reference.revision == 1 and reference.review.state == ReviewState.DRAFT
    assert reference.asset.sha256 == asset.sha256
    with pytest.raises(InvalidOperation) as error:
        attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id))
    assert error.value.code == "reference_exists"
    outro_item = _personagem(db, store, piloto, name="7 dourado")
    variante_do_outro = add_entity_variant(db, store, outro_item.id, VariantCreate(name="Smoking"))
    with pytest.raises(InvalidOperation) as error:
        attach_reference(
            db, store, entity.id, ReferenceAttach(asset_id=asset.id, variant_id=variante_do_outro.id)
        )
    assert error.value.code == "unknown_variant"


def test_trocar_imagem_da_referencia_cria_revisao_e_remover_e_logico(db, store, piloto):
    entity = _personagem(db, store, piloto)
    first = upload_reference_image(db, store, piloto, png()).asset
    second = upload_reference_image(db, store, piloto, png(color=(10, 200, 10))).asset
    reference = attach_reference(db, store, entity.id, ReferenceAttach(asset_id=first.id))
    replaced = update_reference(db, store, reference.id, 1, ReferencePatch(asset_id=second.id))
    assert replaced.revision == 2 and replaced.asset.sha256 == second.sha256
    with pytest.raises(RevisionConflict):
        update_reference(db, store, reference.id, 1, ReferencePatch(caption="x"))
    detach_reference(db, reference.id, 2)
    assert get_entity(db, store, entity.id).references == []


# ------------------------------------------------------------- decisões humanas


def test_aprovar_item_vale_para_a_revisao_exata(db, store, piloto):
    entity = _personagem(db, store, piloto)
    outcome = record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity.id, 1, Decision.APPROVED, "Coletex"
    )
    assert outcome.recorded and outcome.review.state == ReviewState.APPROVED
    repeated = record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity.id, 1, Decision.APPROVED, "Coletex"
    )
    assert not repeated.recorded
    update_entity(db, store, entity.id, 1, EntityPatch(style_spec="Animação 3D."))
    assert get_entity(db, store, entity.id).review.state == ReviewState.STALE
    with pytest.raises(RevisionConflict):
        record_library_decision(
            db, store, SubjectType.LIBRARY_ENTITY, entity.id, 1, Decision.APPROVED, "Coletex"
        )
    rejected = record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity.id, 2, Decision.REJECTED, "Coletex", "estilo errado"
    )
    assert rejected.review.state == ReviewState.REJECTED and rejected.decision.note == "estilo errado"


def test_aprovacao_exige_identidade_descricao_da_variante_e_arquivo(db, store, piloto):
    entity = create_entity(db, store, piloto, EntityCreate(kind=EntityKind.PROP, name="Copo"))
    with pytest.raises(InvalidOperation) as error:
        record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity.id, 1, Decision.APPROVED, "eu")
    assert error.value.code == "identity_missing"
    variant = add_entity_variant(db, store, entity.id, VariantCreate(name="Vazio"))
    with pytest.raises(InvalidOperation) as error:
        record_library_decision(
            db, store, SubjectType.LIBRARY_VARIANT, variant.id, 1, Decision.APPROVED, "eu"
        )
    assert error.value.code == "variant_spec_missing"
    asset = upload_reference_image(db, store, piloto, png()).asset
    reference = attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id))
    (store.project_dir(piloto) / "library" / f"{asset.sha256}.png").unlink()
    with pytest.raises(InvalidOperation) as error:
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, reference.id, 1, Decision.APPROVED, "eu"
        )
    assert error.value.code == "file_missing"
    # Rejeitar continua possível.
    outcome = record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, reference.id, 1, Decision.REJECTED, "eu"
    )
    assert outcome.review.state == ReviewState.REJECTED


# ------------------------------------------------------------- elenco dos blocos


def test_elenco_do_bloco_nao_muda_o_storyboard_aprovado(db, store, piloto):
    blocks = _blocos(db, store, piloto)
    record_decision(db, SubjectType.STORYBOARD_BLOCK, blocks[0].id, 1, Decision.APPROVED, "Coletex")
    entity = _personagem(db, store, piloto)
    variant = add_entity_variant(db, store, entity.id, VariantCreate(name="Antes", variant_spec="x"))
    asset = upload_reference_image(db, store, piloto, png()).asset
    attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id))
    cast = set_block_cast(
        db, blocks[0].id, BlockCastUpdate(links=[CastLink(entity_id=entity.id, variant_id=variant.id)])
    )
    assert [(m.name, m.variant_name, len(m.references)) for m in cast.members] == [("6 verde", "Antes", 1)]
    after = _blocos(db, store, piloto)[0]
    assert after.revision == 1 and after.review.state == ReviewState.APPROVED
    assert get_entity(db, store, entity.id).blocks[0].position == 1


def test_elenco_recusa_variante_de_outro_item_e_item_repetido(db, store, piloto):
    six = _personagem(db, store, piloto)
    seven = _personagem(db, store, piloto, name="7 dourado")
    smoking = add_entity_variant(db, store, seven.id, VariantCreate(name="Smoking"))
    block = _blocos(db, store, piloto)[0]
    with pytest.raises(InvalidOperation) as error:
        set_block_cast(
            db, block.id, BlockCastUpdate(links=[CastLink(entity_id=six.id, variant_id=smoking.id)])
        )
    assert error.value.code == "unknown_variant"
    with pytest.raises(ValidationError):
        BlockCastUpdate(links=[CastLink(entity_id=six.id), CastLink(entity_id=six.id)])


def test_imagem_rejeitada_nao_entra_no_elenco(db, store, piloto):
    entity = _personagem(db, store, piloto)
    good = attach_reference(
        db,
        store,
        entity.id,
        ReferenceAttach(asset_id=upload_reference_image(db, store, piloto, png()).asset.id),
    )
    bad = attach_reference(
        db,
        store,
        entity.id,
        ReferenceAttach(asset_id=upload_reference_image(db, store, piloto, png(color=(0, 0, 0))).asset.id),
    )
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, bad.id, 1, Decision.REJECTED, "eu")
    block = _blocos(db, store, piloto)[0]
    members = set_block_cast(db, block.id, BlockCastUpdate(links=[CastLink(entity_id=entity.id)])).members
    assert [ref.id for ref in members[0].references] == [good.id]


def test_item_em_varios_blocos_pela_biblioteca(db, store, piloto):
    entity = _personagem(db, store, piloto)
    variant = add_entity_variant(db, store, entity.id, VariantCreate(name="Depois", variant_spec="x"))
    blocks = _blocos(db, store, piloto)
    view = set_entity_blocks(
        db,
        store,
        entity.id,
        EntityBlocksUpdate(
            blocks=[
                EntityBlockLink(block_id=blocks[0].id),
                EntityBlockLink(block_id=blocks[9].id, variant_id=variant.id),
            ]
        ),
    )
    assert [(b.position, b.variant_id) for b in view.blocks] == [(1, None), (10, variant.id)]
    view = set_entity_blocks(
        db, store, entity.id, EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=blocks[9].id)])
    )
    assert [(b.position, b.variant_id) for b in view.blocks] == [(10, None)]
    with pytest.raises(InvalidOperation):
        set_entity_blocks(
            db, store, entity.id, EntityBlocksUpdate(blocks=[EntityBlockLink(block_id="nao-existe")])
        )


def test_dividir_bloco_copia_o_elenco_e_unir_junta(db, store, piloto):
    six = _personagem(db, store, piloto)
    seven = _personagem(db, store, piloto, name="7 dourado")
    blocks = _blocos(db, store, piloto)
    first, second = blocks[0], blocks[1]
    set_block_cast(db, first.id, BlockCastUpdate(links=[CastLink(entity_id=six.id)]))
    set_block_cast(db, second.id, BlockCastUpdate(links=[CastLink(entity_id=seven.id)]))
    left, right = split_block(db, first.id, first.revision, 2_000_000)
    assert [m.name for m in block_cast(db, right.id).members] == ["6 verde"]
    # Une a parte 2 ao bloco seguinte (o antigo 02): o elenco do que sai entra no que fica.
    merged = merge_with_next(db, right.id, right.revision, second.id, second.revision)
    assert [m.name for m in block_cast(db, merged.id).members] == ["6 verde", "7 dourado"]


# ------------------------------------------------------------- sugestões do piloto


def test_projeto_vazio_nao_recebe_sugestoes(db, store, vazio):
    view = pilot_suggestions(db, vazio)
    assert not view.available and view.items == [] and "piloto" in (view.reason or "")
    with pytest.raises(InvalidOperation) as error:
        apply_pilot_suggestions(db, store, vazio, ["6-verde"], True)
    assert error.value.code == "not_pilot_project"
    assert library_view(db, store, vazio).entities == []


def test_sugestoes_do_piloto_so_entram_quando_escolhidas(db, store, piloto):
    assert library_view(db, store, piloto).entities == []  # importar não acrescenta nada
    view = pilot_suggestions(db, piloto)
    assert [item.key for item in view.items] == ["6-verde", "7-dourado", "cartaz", "frascos", "copo"]
    assert view.available and not any(item.already_added for item in view.items)

    applied = apply_pilot_suggestions(db, store, piloto, ["6-verde", "copo"], link_blocks=True)
    assert [e.name for e in applied.created] == ["6 verde", "Copo da bebida"]
    six = next(e for e in applied.created if e.suggestion_key == "6-verde")
    assert six.origin == "pilot_suggestion" and six.review.state == ReviewState.NEEDS_REVIEW
    assert [v.name for v in six.variants] == ["Antes da transformação", "Depois da transformação"]
    assert all(v.review.state == ReviewState.NEEDS_REVIEW for v in six.variants)
    assert [b.position for b in six.blocks] == [1, 3, 4, 5, 8, 9, 10, 11]
    depois = next(v.id for v in six.variants if v.name.startswith("Depois"))
    assert {b.position for b in six.blocks if b.variant_id == depois} == {10, 11}
    assert applied.links_created == 8 + 4 and applied.missing_block_labels == []

    again = apply_pilot_suggestions(db, store, piloto, ["6-verde", "cartaz"], link_blocks=False)
    assert again.skipped == ["6-verde"] and [e.name for e in again.created] == ["Cartaz WANTED"]
    assert again.created[0].blocks == []
    state = pilot_suggestions(db, piloto)
    assert {i.key for i in state.items if i.already_added} == {"6-verde", "copo", "cartaz"}

    # Sugestões continuam editáveis como qualquer item.
    edited = update_entity(db, store, six.id, 1, EntityPatch(name="Seis"))
    assert edited.name == "Seis" and edited.review.state == ReviewState.DRAFT


def test_exemplo_do_piloto_mostra_os_frames_da_referencia_de_40_e_52_s(db, store, piloto):
    view = pilot_suggestions(db, piloto, store)
    assert view.example is not None and view.example.entity_key == "6-verde"
    frames = view.example.frames
    assert [(f.time_us, f.file_name, f.availability) for f in frames] == [
        (40_000_000, "frame_021_040.000.jpg", "available"),
        (52_000_000, "frame_027_052.000.jpg", "available"),
    ]
    assert [f.label for f in frames] == ["Antes, na história original", "Depois, na história original"]
    # São os frames observados do próprio projeto (servidos por ID), não imagens novas.
    workspace_frames = {f.id: f for f in get_workspace(db, store, piloto).frames}
    assert all(workspace_frames[f.asset_id].time_us == f.time_us for f in frames)
    # Acrescentar todas as sugestões não tira o exemplo: ele só explica o conceito.
    apply_pilot_suggestions(db, store, piloto, ["6-verde", "7-dourado", "cartaz", "frascos", "copo"], True)
    after = pilot_suggestions(db, piloto, store)
    assert not after.available and after.example is not None
    assert all(
        e.references == [] for e in library_view(db, store, piloto).entities
    )  # nenhum frame virou referência


def test_exemplo_nao_aparece_fora_do_piloto_nem_por_coincidencia_de_nome(db, store, vazio):
    assert pilot_suggestions(db, vazio, store).example is None
    homonimo = create_project(db, ProjectCreate(name="Piloto 7647297738756967710 (6 verde)")).id
    view = pilot_suggestions(db, homonimo, store)
    assert view.example is None and view.items == []


def test_exemplo_com_frame_ausente_diz_que_falta(db, store, settings):
    project_id = import_pilot(db, store, PILOT, mode="copy").project_id
    frame = next(f for f in get_workspace(db, store, project_id).frames if f.time_us == 52_000_000)
    (store.project_dir(project_id) / "source" / "frames" / frame.file_name).unlink()
    frames = pilot_suggestions(db, project_id, store).example.frames
    assert [(f.time_us, f.availability) for f in frames] == [
        (40_000_000, "available"),
        (52_000_000, "missing"),
    ]


def test_sugestao_vincula_as_duas_partes_de_um_bloco_dividido(db, store, piloto):
    third = _blocos(db, store, piloto)[2]
    split_block(db, third.id, third.revision, third.source_start_us + 2_000_000)
    applied = apply_pilot_suggestions(db, store, piloto, ["frascos"], link_blocks=True)
    assert [b.position for b in applied.created[0].blocks] == [3, 4, 5, 6, 7, 9]


def test_operacoes_da_biblioteca_nao_alteram_aprovacoes_da_etapa_1(db, store, piloto):
    blocks = _blocos(db, store, piloto)
    record_decision(db, SubjectType.STORYBOARD_BLOCK, blocks[1].id, 1, Decision.APPROVED, "Coletex")
    apply_pilot_suggestions(db, store, piloto, ["6-verde", "7-dourado", "cartaz", "frascos", "copo"], True)
    after = _blocos(db, store, piloto)
    assert [(b.id, b.revision) for b in after] == [(b.id, b.revision) for b in blocks]
    assert after[1].review.state == ReviewState.APPROVED
    # Editar o bloco continua funcionando como antes.
    edited = update_block(db, blocks[1].id, 1, BlockPatch(title="A ideia"))
    assert edited.review.state == ReviewState.STALE
