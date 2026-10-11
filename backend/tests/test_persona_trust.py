"""Herança só do manifesto assinado por esta instalação e da instância humana."""

import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.models import ProjectCreate
from alterlife.influencer import persona, persona_signing, profiles
from alterlife.library.service import library_view
from alterlife.projects.service import create_project
from alterlife.request_agent import AGENT_HEADER
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore
from test_biblioteca import png
from test_persona import ACTOR, count_rows, repack, seed_jonny, unpack


def assert_draft(db, store, project_id):
    entities = library_view(db, store, project_id).entities
    assert {e.name for e in entities} == {"Jonny", "Pochete"}
    for entity in entities:
        assert entity.review.state == "draft" and entity.review.last_decision is None
        for variant in entity.variants:
            assert variant.review.state == "draft" and variant.review.last_decision is None
        for reference in entity.references:
            assert reference.review.state == "draft" and reference.review.last_decision is None
    character = next(e for e in entities if e.kind == "character")
    profile = profiles.profile_view(db, store, character.id).current
    assert profile.status == "draft" and profile.decided_at is None
    with db.read() as conn:
        audio = conn.execute("SELECT * FROM persona_audio WHERE entity_id = ?", (character.id,)).fetchone()
        assert audio["state"] == "draft"
        assert conn.execute("SELECT COUNT(*) FROM approvals WHERE project_id = ?", (project_id,)).fetchone()[0] == 0
    return character, profile


@pytest.mark.parametrize("signature_mode", ["recalculated-hashes", "missing", "invalid"])
def test_external_or_forged_approvals_arrive_draft_with_reason(db, store, settings, signature_mode):
    _, entity_id, prop_id = seed_jonny(db, store, with_audio=True)
    package, _ = persona.export_package(db, store, entity_id, [prop_id])
    files = unpack(package)
    if signature_mode == "missing":
        del files[persona_signing.SIGNATURE_FILE]
    elif signature_mode == "invalid":
        files[persona_signing.SIGNATURE_FILE] = b"0" * 64
    else:
        document = json.loads(files["persona.json"])
        # Mídia substituída e todas as declarações "approved" com hashes coerentes não são autoridade.
        changed = document["character"]["references"][0]["file"]
        content = png(18, 32, (240, 80, 30))
        files[changed["path"]] = content
        changed.update(sha256=hashlib.sha256(content).hexdigest(), bytes=len(content), verified=True)
        for entity in [document["character"], *document["objects"]]:
            entity.update(state="approved", unchanged=True)
            for variant in entity["variants"]:
                variant.update(state="approved", unchanged=True)
            for reference in entity["references"]:
                reference["state"] = "approved"
                reference["file"]["verified"] = True
        document["influencer"].update(state="approved", unchanged=True, sources_current=True)
        raw = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        files["persona.json"] = raw
        files["persona.sha256"] = hashlib.sha256(raw).hexdigest().encode()
    destination = create_project(db, ProjectCreate(name="Destino sem herança"), ACTOR).id
    forged = repack(files)
    result = persona.import_package(db, store, settings, destination, forged, ACTOR, "human")
    character, profile = assert_draft(db, store, destination)
    assert persona.UNTRUSTED_NOTE in result.message and profile.note == persona.UNTRUSTED_NOTE
    with db.read() as conn:
        revision = conn.execute("SELECT note FROM library_entity_revisions WHERE entity_id = ?", (character.id,)).fetchone()
        assert revision["note"] == persona.UNTRUSTED_NOTE
        assert conn.execute("SELECT note FROM library_reference_revisions WHERE reference_id = ?", (character.references[0].id,)).fetchone()[0] == persona.UNTRUSTED_NOTE
    counts = count_rows(db, destination)
    again = persona.import_package(db, store, settings, destination, forged, ACTOR, "human")
    assert not again.created and again.entity_id == result.entity_id
    assert count_rows(db, destination) == counts


@pytest.mark.parametrize("mode", ["human", "agent-instance", "agent-header"])
def test_http_signature_requires_human_instance_without_agent_header(db, store, settings, mode, caplog):
    _, entity_id, prop_id = seed_jonny(db, store, with_audio=True)
    key_path = settings.data_dir / persona_signing.KEY_FILE
    assert not key_path.exists()
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8869") as client:
        exported = client.get(f"/api/library/entities/{entity_id}/persona", params={"object_id": prop_id})
        assert exported.status_code == 200
    secret = key_path.read_bytes()
    members = unpack(exported.content)
    assert persona_signing.verified(settings.data_dir, members["persona.json"], members[persona_signing.SIGNATURE_FILE])
    destination = create_project(db, ProjectCreate(name=f"Destino {mode}"), ACTOR).id
    used_settings = settings.with_overrides(reviewer_kind="agent") if mode == "agent-instance" else settings
    headers = {AGENT_HEADER: "Codex de teste"} if mode == "agent-header" else {}
    with TestClient(create_app(used_settings), base_url="http://127.0.0.1:8870") as client:
        response = client.post(f"/api/projects/{destination}/library/persona-imports", content=exported.content, headers=headers)
        assert response.status_code == 200
        if mode == "human":
            character = next(e for e in library_view(db, store, destination).entities if e.kind == "character")
            assert character.review.state == "approved" and character.variants[0].review.state == "approved"
            assert character.references[0].review.state == "approved"
            assert any(r.review.state == "draft" for r in character.references)
            assert profiles.profile_view(db, store, character.id).current.status == "approved"
            assert character.review.last_decision.note == "herdada do pacote Jonny (mesmo arquivo)"
        else:
            _, profile = assert_draft(db, store, destination)
            assert profile.note == "importação por agente: aprovações não herdadas"
        library_response = client.get(f"/api/projects/{destination}/library")
        assert library_response.status_code == 200
    for representation in (secret, secret.hex().encode(), base64.b64encode(secret)):
        assert representation not in exported.content
        assert all(representation not in content for content in members.values())
        assert representation not in response.content
        assert representation not in library_response.content
        assert representation not in caplog.text.encode()
    assert key_path.read_bytes() == secret  # Segunda instância com os mesmos dados não muda a chave.


def test_other_installation_stays_draft_and_import_never_creates_key(db, store, settings, tmp_path):
    _, entity_id, prop_id = seed_jonny(db, store, with_audio=True)
    package, _ = persona.export_package(db, store, entity_id, [prop_id])
    other = settings.with_overrides(data_dir=tmp_path / "outra-instalacao")
    other_db = Database(other.db_path)
    other_db.migrate(other.backups_dir)
    other_store = MediaStore(other.projects_dir)
    destination = create_project(other_db, ProjectCreate(name="Outra instalação"), ACTOR).id
    result = persona.import_package(other_db, other_store, other, destination, package, ACTOR, "human")
    assert_draft(other_db, other_store, destination)
    assert persona.UNTRUSTED_NOTE in result.message
    assert not (other.data_dir / persona_signing.KEY_FILE).exists()
    # Mesmo com sua própria chave já criada, esta instalação não confia na assinatura da primeira.
    persona.export_package(other_db, other_store, result.entity_id, result.object_ids)
    another = create_project(other_db, ProjectCreate(name="Outra assinatura já inicializada"), ACTOR).id
    persona.import_package(other_db, other_store, other, another, package, ACTOR, "human")
    assert_draft(other_db, other_store, another)


def test_agent_service_cannot_override_instance_or_upgrade_idempotent_draft(db, store, settings):
    _, entity_id, prop_id = seed_jonny(db, store, with_audio=True)
    package, _ = persona.export_package(db, store, entity_id, [prop_id])
    destination = create_project(db, ProjectCreate(name="Importação de agente"), ACTOR).id
    # Instância de agente continua restrita mesmo com argumento de serviço "human".
    result = persona.import_package(db, store, settings.with_overrides(reviewer_kind="agent"), destination, package, ACTOR, "human")
    assert_draft(db, store, destination)
    counts = count_rows(db, destination)
    again = persona.import_package(db, store, settings, destination, package, ACTOR, "human")
    assert not again.created and again.entity_id == result.entity_id
    assert_draft(db, store, destination)
    assert count_rows(db, destination) == counts


def test_concurrent_first_exports_share_key_and_do_not_rotate_it(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store)
    def export(_):
        return persona.export_package(db, store, entity_id)[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        packages = list(pool.map(export, range(2)))
    assert packages[0] == packages[1]
    for package in packages:
        members = unpack(package)
        assert persona_signing.verified(settings.data_dir, members["persona.json"], members[persona_signing.SIGNATURE_FILE])
    key_path = settings.data_dir / persona_signing.KEY_FILE
    secret = key_path.read_bytes()
    assert len(secret) == 32
    assert export(None) == packages[0] and key_path.read_bytes() == secret
    assert not list(settings.data_dir.glob(".persona-key-*"))


def test_invalid_existing_key_is_not_replaced_or_exposed(db, store, settings):
    _, entity_id, _ = seed_jonny(db, store)
    key_path = settings.data_dir / persona_signing.KEY_FILE
    key_path.write_bytes(b"chave danificada")
    with pytest.raises(InvalidOperation, match="chave local está inválida"):
        persona.export_package(db, store, entity_id)
    assert key_path.read_bytes() == b"chave danificada"
