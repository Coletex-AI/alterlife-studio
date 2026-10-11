"""F2-38: preparo sem aprovação do roteiro, idempotência e interrupção entre efeitos."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityCreate, ReferenceAttach, VariantCreate
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.library.service import (
    add_entity_variant,
    attach_reference,
    create_entity,
    library_view,
    record_library_decision,
    upload_reference_image,
)
from alterlife.projects.service import create_project
from alterlife.routine import episode_state
from alterlife.routine.client import StudioApi
from alterlife.routine.episode import EpisodeRoutine
from test_biblioteca import png


@pytest.fixture
def episode_input(settings, db, store):
    project = create_project(db, ProjectCreate(name="Série de ensaio — Ep. 6")).id
    entities = []
    for kind, name in (("character", "Dona Ameixa"), ("setting", "Sala de jantar"), ("prop", "Chave preta")):
        entity = create_entity(db, store, project, EntityCreate(kind=kind, name=name, identity_spec=f"Identidade de {name}."), "Coletex")
        record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity.id, entity.revision, Decision.APPROVED, "Coletex")
        variant = add_entity_variant(db, store, entity.id, VariantCreate(name="Principal", variant_spec="Aparência canônica."), "Coletex")
        record_library_decision(db, store, SubjectType.LIBRARY_VARIANT, variant.id, variant.revision, Decision.APPROVED, "Coletex")
        asset = upload_reference_image(db, store, project, png(32, 32, (40 + len(entities) * 50, 90, 180)), f"{kind}.png", "Coletex").asset
        reference = attach_reference(db, store, entity.id, ReferenceAttach(asset_id=asset.id, variant_id=variant.id, caption=name), "Coletex")
        record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, reference.id, reference.revision, Decision.APPROVED, "Coletex")
        entities.append({"entity_id": entity.id, "variant_id": variant.id})
    character, setting, prop = entities
    script = {
        "expected_revision": 0,
        "story": {"title": "O Brinde do Patriarca", "cast": [character]},
        "scenes": [{"title": "Dona Ameixa ergue a chave", "planned_duration_us": 8_000_000,
                    "where": "Sala de jantar", "what": "A governanta revela o segredo.", "starts": "Chave na cintura.", "ends": "Chave erguida.",
                    "camera": "Plano médio fixo", "cast": [character], "setting": setting, "props": [prop],
                    "acting": [{"entity_id": character["entity_id"], "visible": "Ergue a chave", "emotion": "Triunfo"}],
                    "lines": [{"speaker_entity_id": character["entity_id"], "text": "O patriarca inventou teatro, mas a verdade sempre vence!", "start_us": 500_000, "end_us": 5_000_000}]}],
        "sources_read": [s.model_dump() for s in authored.script_view(db, project).current_sources],
    }
    return TestClient(create_app(settings), base_url="http://127.0.0.1:8868"), {"series": "Série de ensaio", "episode": 7, "source_project_id": project, "script": script}


def _prepare(client, body):
    response = client.post("/api/episodes/new", json=body, headers={"X-Alterlife-Agente": "Operador de ensaio"})
    assert response.status_code == 200, response.text
    return response.json()


def test_same_library_proposal_pending_and_no_generation(episode_input, db, store, tmp_path):
    client, body = episode_input
    out = _prepare(client, body)
    project = out["project_id"]
    source = library_view(db, store, body["source_project_id"]).entities
    copies = library_view(db, store, project).entities
    def signature(items):
        return sorted((e.name, e.kind, e.identity_spec, e.style_spec, e.review.state.value,
                       sorted((v.name, v.variant_spec, v.review.state.value) for v in e.variants),
                       sorted((r.caption, r.asset.sha256, r.review.state.value) for r in e.references)) for e in items)
    assert signature(source) == signature(copies)
    for entity in copies:
        for item in [entity, *entity.variants, *entity.references]:
            assert item.review.last_decision.note == f"herdada do {body['source_project_id']} (mesmo arquivo)"
            assert item.review.last_decision.actor_kind == "agent"
    script = client.get(f"/api/projects/{project}/authored-script").json()
    assert script["current"]["status"] == "proposed"
    assert script["approved"] is None
    ids = {e.id for e in copies}
    scene = script["current"]["scenes"][0]
    assert scene["cast"][0]["entity_id"] in ids
    assert scene["acting"][0]["entity_id"] == scene["lines"][0]["speaker_entity_id"] == scene["cast"][0]["entity_id"]
    assert client.get(f"/api/projects/{project}/publicacao").json()["status"] == "rascunho"
    state = out["episode"]
    assert state["stage"] == "roteiro" and state["completed"] == ["preparo"]
    assert state["waiting"]["code"] == "roteiro_nao_aprovado"
    repeat = _prepare(client, body)
    assert repeat["project_id"] == project and repeat["episode"]["revision"] == state["revision"]
    # A CLI de continuação não passa por cima da proposta, nem chama geração.
    stopped = EpisodeRoutine(StudioApi(client), project, tmp_path / "esteira").run()
    assert stopped["waiting"]["code"] == "roteiro_nao_aprovado"
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM library_entities WHERE project_id = ? AND deleted = 0", (project,)).fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM authored_scripts WHERE project_id = ?", (project,)).fetchone()[0] == 1
        for table in ("storyboard_blocks", "transcript_segments", "asset_runs", "jobs"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table} WHERE project_id = ?", (project,)).fetchone()[0] == 0


@pytest.mark.parametrize("summary", ["Novo episódio:", "Preparo: Biblioteca", "Preparo: roteiro", "Preparo concluído"])
def test_interruption_rolls_back_current_effect_and_resumes(episode_input, db, monkeypatch, summary):
    client, body = episode_input
    original = episode_state._save
    def interrupt(conn, state, actor, message):
        result = original(conn, state, actor, message)
        if message.startswith(summary):
            raise RuntimeError("interrupção simulada após o efeito")
        return result
    with monkeypatch.context() as patch:
        patch.setattr(episode_state, "_save", interrupt)
        with pytest.raises(RuntimeError, match="interrupção simulada"):
            _prepare(client, body)
    with db.read() as conn:
        projects_before = [r[0] for r in conn.execute("SELECT id FROM projects WHERE id != ?", (body["source_project_id"],))]
        if projects_before:
            partial = episode_state._load(conn, projects_before[0])
            assert partial["stage"] == "preparo"
            assert "preparo" not in partial["completed"]
    resumed = _prepare(client, body)
    if projects_before:
        assert resumed["project_id"] == projects_before[0]
    assert resumed["episode"]["waiting"]["code"] == "roteiro_nao_aprovado"
    repeat = _prepare(client, body)
    assert repeat["episode"]["revision"] == resumed["episode"]["revision"]
    with db.read() as conn:
        for table, count in (("projects", 2), ("library_entity_origins", 3), ("authored_scripts", 1), ("publications", 1)):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == count


@pytest.mark.parametrize("mode", ["changed_bytes", "unverified_hash", "draft_source"])
def test_hash_and_source_approval_are_required(episode_input, db, store, mode):
    client, body = episode_input
    source = library_view(db, store, body["source_project_id"]).entities[0]
    asset = source.references[0].asset
    with db.read() as conn:
        row = conn.execute("SELECT relative_path FROM assets WHERE id = ?", (asset.id,)).fetchone()
    if mode == "changed_bytes":
        path = store.resolve(project_id=source.project_id, storage="project", relative_path=row[0], linked_root=None)
        path.write_bytes(png(32, 32, (1, 2, 3)))
    elif mode == "unverified_hash":
        with db.transaction() as conn:
            conn.execute("UPDATE assets SET sha256 = ? WHERE id = ?", ("0" * 64, asset.id))
    else:
        reference = source.references[0]
        record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, reference.id, reference.revision, Decision.REVOKED, "Coletex")
    out = _prepare(client, body)
    copy = next(e for e in library_view(db, store, out["project_id"]).entities if e.name == source.name)
    assert copy.review.state.value == ("approved" if mode == "draft_source" else "draft")
    assert copy.variants[0].review.state.value == ("approved" if mode == "draft_source" else "draft")
    assert copy.references[0].review.state.value == "draft"


def test_same_number_conflicting_document_is_not_silently_accepted(episode_input, db):
    client, body = episode_input
    out = _prepare(client, body)
    body["script"]["story"]["title"] = "Outro roteiro"
    conflict = client.post("/api/episodes/new", json=body)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["project_id"] == out["project_id"]
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 2


def test_concurrent_requests_share_episode_and_proposal(episode_input, db):
    client, body = episode_input
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _prepare(client, body), range(2)))
    assert results[0]["project_id"] == results[1]["project_id"]
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM authored_scripts").fetchone()[0] == 1
