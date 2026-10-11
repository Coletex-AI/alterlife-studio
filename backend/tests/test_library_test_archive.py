"""P47: descoberta conservadora, decisão humana e reversão sem perda de mídia/aprovações."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.caixa.service import pending
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityCreate, EntityPatch, ReferenceAttach, VariantCreate
from alterlife.domain.models import Decision as Verdict
from alterlife.domain.models import ProjectCreate, SubjectType
from alterlife.imports.pilot import import_pilot
from alterlife.library import service
from alterlife.library.test_archive import (
    Decision,
    SelectedItem,
    Selection,
    candidates,
    decide,
    propose,
    restore,
)
from alterlife.projects.service import create_project
from conftest import PILOT
from test_biblioteca import png


def entity(db, store, name="Juca", project_name="Biblioteca"):
    pid = create_project(db, ProjectCreate(name=project_name)).id
    return service.create_entity(db, store, pid, EntityCreate(kind="character", name=name, identity_spec="Personagem fictício adulto de ensaio."))


def proposal(db, item):
    return propose(db, Selection(items=[SelectedItem(entity_id=item.id, revision=item.revision)]), "Agente")[0]


def test_propor_nao_oculta_e_aprovar_restaurar_preserva_todos_os_insumos(db, store, settings):
    item = entity(db, store)
    variant = service.add_entity_variant(db, store, item.id, VariantCreate(name="Roupa de ensaio"))
    upload = service.upload_reference_image(db, store, item.project_id, png(), "juca.png")
    reference = service.attach_reference(db, store, item.id, ReferenceAttach(asset_id=upload.asset.id, variant_id=variant.id))
    service.record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, item.id, item.revision, Verdict.APPROVED, "Pessoa")
    before = service.get_entity(db, store, item.id).model_dump()
    archived = proposal(db, item)
    assert service.get_entity(db, store, item.id).model_dump() == before
    box = pending(db, store, settings)
    waiting = next(i for i in box.items if i.source == "arquivo_teste")
    assert waiting.decider == "pessoa" and waiting.action.subject_id == archived["id"]
    decide(db, archived["id"], Decision(expected_revision=item.revision, decision="approved"), "Pessoa")
    assert item.id not in {e.id for e in service.library_view(db, store, item.project_id).entities}
    with db.read() as conn:
        assert conn.execute("SELECT deleted FROM library_references WHERE id = ?", (reference.id,)).fetchone()[0] == 0
        assert conn.execute("SELECT deleted FROM library_variants WHERE id = ?", (variant.id,)).fetchone()[0] == 0
    restore(db, archived["id"], "Pessoa")
    assert service.get_entity(db, store, item.id).model_dump() == before


def test_nome_nao_e_prova_e_nome_de_projeto_so_oferece_sem_uso(db, store):
    wanted = entity(db, store, name="Ana", project_name="Ensaio técnico")
    false_positive = entity(db, store, name="Testemunha", project_name="Produção")
    with db.read() as conn:
        found = {i["entity_id"] for i in candidates(conn)}
    assert wanted.id in found and false_positive.id not in found


def test_elenco_existente_e_elenco_novo_impedem_arquivar(db, store):
    project = import_pilot(db, store, PILOT).project_id
    item = service.create_entity(db, store, project, EntityCreate(kind="character", name="Juca"))
    archived = proposal(db, item)
    with db.read() as conn:
        block = service.load_library(conn, project).blocks[0]["id"]
    from alterlife.domain.library import BlockCastUpdate, CastLink
    service.set_block_cast(db, block, BlockCastUpdate(links=[CastLink(entity_id=item.id)]))
    with db.read() as conn:
        assert item.id not in {i["entity_id"] for i in candidates(conn)}
    with pytest.raises(InvalidOperation, match="passou a ter uso"):
        decide(db, archived["id"], Decision(expected_revision=1, decision="approved"), "Pessoa")
    assert service.get_entity(db, store, item.id).name == "Juca"


def test_mudanca_de_revisao_bloqueia_aceite_mas_permite_recusar(db, store):
    item = entity(db, store)
    archived = proposal(db, item)
    service.update_entity(db, store, item.id, item.revision, EntityPatch(name="Juca revisto"))
    with pytest.raises(InvalidOperation):
        decide(db, archived["id"], Decision(expected_revision=1, decision="approved"), "Pessoa")
    decide(db, archived["id"], Decision(expected_revision=1, decision="rejected"), "Pessoa")
    assert service.get_entity(db, store, item.id).name == "Juca revisto"
    with pytest.raises(InvalidOperation):
        restore(db, archived["id"], "Pessoa")


def test_proposta_com_lista_obsoleta_e_atomica(db, store):
    item = entity(db, store)
    selection = Selection(items=[SelectedItem(entity_id=item.id, revision=1), SelectedItem(entity_id="ausente", revision=1)])
    with pytest.raises(InvalidOperation):
        propose(db, selection, "Agente")
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM library_test_archives").fetchone()[0] == 0


@pytest.mark.parametrize("agent_instance,header", [(True, {}), (False, {"X-Alterlife-Agente": "Codex"})])
def test_agente_pode_propor_mas_nao_confirmar_ou_restaurar(db, store, settings, agent_instance, header):
    item = entity(db, store)
    archive = proposal(db, item)
    app = create_app(replace(settings, reviewer_kind="agent" if agent_instance else "human"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        answer = client.post(f"/api/library/test-archive/{archive['id']}/decision", json={"expected_revision": 1, "decision": "approved"}, headers=header)
        assert answer.status_code == 422 and answer.json()["detail"]["code"] == "archive_human_required"
        assert client.post(f"/api/library/test-archive/{archive['id']}/restore", headers=header).status_code == 422
    assert service.get_entity(db, store, item.id).name == "Juca"
