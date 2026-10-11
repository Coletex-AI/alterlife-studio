"""Pacote portátil com Jonny temporário; só conteúdo sintético e serviços locais."""

import hashlib
import io
import json
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityCreate, VariantCreate
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.influencer import persona, profiles
from alterlife.influencer.importar import JONNY, import_character
from alterlife.library.service import (
    add_entity_variant,
    create_entity,
    get_entity,
    library_view,
    record_library_decision,
)
from alterlife.projects.service import create_project
from influencer_apoio import FIELDS, decide, reference, save
from test_biblioteca import png

ACTOR = "Revisor temporário"


def seed_jonny(db, store, with_audio=False):
    project = create_project(db, ProjectCreate(name="Jonny — dados temporários"), ACTOR)
    imported = import_character(db, store, JONNY, png(18, 32, (90, 50, 200)), "jonny.png", ACTOR, "human", project.id)
    entity_id = imported["entity_id"]
    variant = add_entity_variant(db, store, entity_id, VariantCreate(name="Jaqueta branca", variant_spec="Mesma pessoa, jaqueta branca."), ACTOR)
    reference(db, store, project.id, entity_id, "Perfil de jaqueta branca", (80, 220, 90), variant_id=variant.id)
    reference(db, store, project.id, entity_id, "Vista ainda para conferir", (20, 80, 190), approve=False)
    prop = create_entity(db, store, project.id, EntityCreate(kind="prop", name="Pochete", identity_spec="Pochete preta de Jonny."), ACTOR)
    reference(db, store, project.id, prop.id, "Pochete", (180, 70, 100))
    for kind, key in [(SubjectType.LIBRARY_ENTITY, entity_id), (SubjectType.LIBRARY_VARIANT, variant.id), (SubjectType.LIBRARY_ENTITY, prop.id)]:
        record_library_decision(db, store, kind, key, 1, Decision.APPROVED, ACTOR)
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, imported["reference_id"], 1, Decision.APPROVED, ACTOR)
    fields = {**FIELDS, "handle": "", "face": JONNY.fields.face, "hair": JONNY.fields.hair,
              "beard": JONNY.fields.beard, "signature_trait": JONNY.fields.signature_trait}
    current = save(db, store, entity_id, {"master_reference_id": imported["reference_id"]}, fields)
    decide(db, store, entity_id, current.current.revision)
    if with_audio:
        out = io.BytesIO()
        with wave.open(out, "wb") as voice:
            voice.setnchannels(1)
            voice.setsampwidth(2)
            voice.setframerate(16000)
            voice.writeframes(b"\x00\x00" * 48000)
        data = out.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        relative = f"persona/audio/{digest}.wav"
        target = store.project_dir(project.id) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        with db.transaction() as conn:
            conn.execute("INSERT INTO persona_audio VALUES (?, ?, ?, ?, ?, ?)", (entity_id, relative, digest, len(data), "Amostra sintética de teste; nenhuma voz real.", "approved"))
    return project.id, entity_id, prop.id


def signature(entity):
    return (entity.kind, entity.name, entity.identity_spec, entity.style_spec, entity.notes, entity.origin, entity.review.state,
            [(v.name, v.variant_spec, v.notes, v.origin, v.review.state) for v in entity.variants],
            [(r.caption, r.asset.sha256, r.review.state, next((v.name for v in entity.variants if v.id == r.variant_id), None)) for r in entity.references])


def unpack(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {n: archive.read(n) for n in archive.namelist()}


def repack(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def change_manifest(data, mutate, resign_dir=None):
    files = unpack(data)
    document = json.loads(files["persona.json"])
    mutate(document)
    raw = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    files["persona.json"] = raw
    files["persona.sha256"] = hashlib.sha256(raw).hexdigest().encode()
    if resign_dir is not None:
        from alterlife.influencer.persona_signing import SIGNATURE_FILE, sign

        files[SIGNATURE_FILE] = sign(resign_dir, raw)
    return repack(files)


def count_rows(db, project_id):
    with db.read() as conn:
        return tuple(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", (project_id,)).fetchone()[0]
                     for table in ("library_entities", "library_variants", "library_references", "assets", "influencer_profiles", "history", "persona_imports"))


def test_jonny_roundtrip_hashes_states_objects_profile_audio_and_idempotence(db, store, settings):
    source, entity_id, prop_id = seed_jonny(db, store, with_audio=True)
    destination = create_project(db, ProjectCreate(name="Destino novo"), ACTOR).id
    package, name = persona.export_package(db, store, entity_id, [prop_id])
    assert name == "Jonny.persona.zip"
    document, files, _, signed_here = persona.read_package(package, settings)
    assert signed_here
    assert document.character.state == "approved"
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert signature(get_entity(db, store, entity_id)) == signature(get_entity(db, store, result.entity_id))
    assert signature(get_entity(db, store, prop_id)) == signature(get_entity(db, store, result.object_ids[0]))
    before = profiles.profile_view(db, store, entity_id).current
    after = profiles.profile_view(db, store, result.entity_id).current
    assert after.fields == before.fields and after.status == before.status == "approved"
    assert not profiles.profile_view(db, store, result.entity_id).needs_review
    inherited = get_entity(db, store, result.entity_id).review.last_decision
    assert inherited.note == "herdada do pacote Jonny (mesmo arquivo)"
    assert after.decision_note == inherited.note
    for entity in library_view(db, store, destination).entities:
        for ref in entity.references:
            path = store.project_dir(destination) / f"library/{ref.asset.sha256}.png"
            assert hashlib.sha256(path.read_bytes()).hexdigest() == ref.asset.sha256
    reexport, _ = persona.export_package(db, store, result.entity_id, result.object_ids)
    again, again_files, _, _ = persona.read_package(reexport, settings)
    assert again.audio.file == document.audio.file and again.audio.state == document.audio.state
    assert again_files[again.audio.file.path] == files[document.audio.file.path]
    counts = count_rows(db, destination)
    second = persona.import_package(db, store, settings, destination, repack(unpack(package)), ACTOR, "human")
    assert second.entity_id == result.entity_id and second.created is False
    assert count_rows(db, destination) == counts


@pytest.mark.parametrize("damage", ["image", "missing-image", "json", "checksum", "extra", "traversal", "duplicate", "audio"])
def test_tampered_incomplete_unsafe_package_refused_before_writes(db, store, settings, damage):
    _, entity_id, _ = seed_jonny(db, store, with_audio=True)
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    package, _ = persona.export_package(db, store, entity_id)
    files = unpack(package)
    image = next(n for n in files if n.startswith("visual/"))
    if damage == "image":
        files[image] += b"changed"
    elif damage == "missing-image":
        del files[image]
    elif damage == "json":
        files["persona.json"] = files["persona.json"].replace(b"Jonny", b"Outro")
    elif damage == "checksum":
        del files["persona.sha256"]
    elif damage == "extra":
        files["conta.txt"] = b"secret"
    elif damage == "traversal":
        files["../escape.png"] = files[image]
    elif damage == "audio":
        files[next(n for n in files if n.startswith("audio/"))] += b"changed"
    broken = repack(files)
    if damage == "duplicate":
        out = io.BytesIO(broken)
        with zipfile.ZipFile(out, "a") as archive, pytest.warns(UserWarning, match="Duplicate"):
            archive.writestr(image, files[image])
        broken = out.getvalue()
    counts = count_rows(db, destination)
    with pytest.raises(InvalidOperation, match="Pacote recusado"):
        persona.import_package(db, store, settings, destination, broken, ACTOR, "human")
    assert count_rows(db, destination) == counts
    assert not (store.project_dir(destination) / "library").exists()


@pytest.mark.parametrize("unverified", ["entity", "variant", "file", "profile"])
def test_unverified_or_changed_items_stay_draft(db, store, settings, unverified):
    _, entity_id, _ = seed_jonny(db, store)
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    package, _ = persona.export_package(db, store, entity_id)
    def mutate(document):
        if unverified == "entity":
            document["character"]["unchanged"] = False
        elif unverified == "variant":
            document["character"]["variants"][0]["unchanged"] = False
        elif unverified == "file":
            for ref in document["character"]["references"]:
                ref["file"]["verified"] = False
        else:
            document["influencer"]["sources_current"] = False
    result = persona.import_package(db, store, settings, destination,
        change_manifest(package, mutate, settings.data_dir), ACTOR, "human")
    entity = get_entity(db, store, result.entity_id)
    if unverified in {"entity", "file"}:
        assert entity.review.state == "draft"
        assert all(r.review.state == "draft" for r in entity.references)
    elif unverified == "variant":
        assert entity.variants[0].review.state == "draft"
    if unverified != "variant":
        assert profiles.profile_view(db, store, entity.id).current.status == "draft"


def test_no_image_never_inherits_approval_and_accounts_not_exported(db, store, settings):
    project = create_project(db, ProjectCreate(name="Temporário"), ACTOR)
    entity = create_entity(db, store, project.id, EntityCreate(kind="character", name="Sem imagem", identity_spec="Homem fictício.", notes=r"Origem C:\Users\Pessoa\imagem.png"), ACTOR)
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity.id, 1, Decision.APPROVED, ACTOR)
    package, _ = persona.export_package(db, store, entity.id)
    assert b"Users" not in unpack(package)["persona.json"]
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert get_entity(db, store, result.entity_id).review.state == "draft"


def test_concurrent_imports_share_one_character(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store)
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    package, _ = persona.export_package(db, store, entity_id)
    def run(_):
        return persona.import_package(db, store, settings, destination, package, ACTOR, "agent")
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(run, range(2))
    assert first.entity_id == second.entity_id
    assert {first.created, second.created} == {True, False}
    assert len(library_view(db, store, destination).entities) == 1


def test_partial_import_failure_rolls_back_and_retry_completes(db, store, settings, monkeypatch):
    _, entity_id, prop_id = seed_jonny(db, store)
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    package, _ = persona.export_package(db, store, entity_id, [prop_id])
    original = persona.attach_reference
    calls = 0
    def fail(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("interrupção simulada")
        return original(*args, **kwargs)
    counts = count_rows(db, destination)
    with monkeypatch.context() as patch:
        patch.setattr(persona, "attach_reference", fail)
        with pytest.raises(RuntimeError, match="interrupção"):
            persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert count_rows(db, destination) == counts
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert [e.name for e in library_view(db, store, destination).entities] == ["Jonny", "Pochete"]
    assert get_entity(db, store, result.entity_id).review.state == "approved"


def test_http_import_errors_are_clear_and_export_never_mutates(db, store, settings):
    _, entity_id, prop_id = seed_jonny(db, store)
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8868") as client:
        exported = client.get(f"/api/library/entities/{entity_id}/persona", params={"object_id": prop_id})
        assert exported.status_code == 200
        assert "attachment" in exported.headers["content-disposition"]
        failed = client.post(f"/api/projects/{destination}/library/persona-imports", content=b"not zip")
        assert failed.status_code == 400 or failed.status_code == 422
        assert "Importar pacote de personagem" in failed.json()["detail"]["message"]
        result = client.post(f"/api/projects/{destination}/library/persona-imports", content=exported.content)
        assert result.status_code == 200 and result.json()["created"]
        again = client.post(f"/api/projects/{destination}/library/persona-imports", content=exported.content)
        assert again.json()["entity_id"] == result.json()["entity_id"] and not again.json()["created"]


def test_source_hash_missing_downgrades_but_mismatch_refuses_export(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store)
    with db.transaction() as conn:
        ref = get_entity(persona._PackageDatabase(db, conn), store, entity_id).references[0]
        conn.execute("UPDATE assets SET sha256 = NULL WHERE id = ?", (ref.asset.id,))
    package, _ = persona.export_package(db, store, entity_id)
    document, _, _, _ = persona.read_package(package, settings)
    assert document.character.references[0].file.verified is False
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    copied = get_entity(db, store, result.entity_id)
    assert copied.review.state == "draft" and copied.references[0].review.state == "draft"
    with db.transaction() as conn:
        conn.execute("UPDATE assets SET sha256 = ? WHERE id = ?", ("0" * 64, ref.asset.id))
    with pytest.raises(InvalidOperation, match="alterada"):
        persona.export_package(db, store, entity_id)


def test_account_handle_redaction_makes_changed_profile_draft(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store)
    view = profiles.profile_view(db, store, entity_id).current
    fields = {**view.fields.model_dump(), "handle": "@conta.privada"}
    updated = save(db, store, entity_id, view.look.model_dump(), fields)
    decide(db, store, entity_id, updated.current.revision)
    package, _ = persona.export_package(db, store, entity_id)
    assert b"conta.privada" not in unpack(package)["persona.json"]
    document, _, _, _ = persona.read_package(package, settings)
    assert document.influencer.fields.handle == "" and document.influencer.unchanged is False
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert get_entity(db, store, result.entity_id).review.state == "approved"
    assert profiles.profile_view(db, store, result.entity_id).current.status == "draft"


def test_private_audio_origin_does_not_inherit_approval(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store, with_audio=True)
    with db.transaction() as conn:
        conn.execute("UPDATE persona_audio SET origin = ? WHERE entity_id = ?", (r"C:\Users\Pessoa\voz.wav", entity_id))
    package, _ = persona.export_package(db, store, entity_id)
    document, _, _, _ = persona.read_package(package, settings)
    assert document.audio.file.verified is False
    destination = create_project(db, ProjectCreate(name="Destino"), ACTOR).id
    result = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    with db.read() as conn:
        audio = conn.execute("SELECT * FROM persona_audio WHERE entity_id = ?", (result.entity_id,)).fetchone()
        assert audio["state"] == "draft" and "Users" not in audio["origin"]
