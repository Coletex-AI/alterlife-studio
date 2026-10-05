"""Tarefa 5 do plano autoral: rotas REST do roteiro autoral (ler, propor, decidir) e origin_kind no resumo."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app

BASE = "http://127.0.0.1:8742"
S = 1_000_000


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _item(client, project_id, kind, name, approve=True):
    body = {
        "kind": kind,
        "name": name,
        "identity_spec": f"{name}, identidade.",
        "style_spec": "3D de bonequinho.",
    }
    entity = client.post(f"/api/projects/{project_id}/library/entities", json=body).json()
    if approve:
        r = client.post("/api/approvals", json={"subject_type": "library_entity", "subject_id": entity["id"],
                                                "subject_revision": entity["revision"]})  # fmt: skip
        assert r.status_code == 200, r.text
    return entity["id"]


def _scene(chars, setting, title="Cena", seconds=5, key=None):
    return {
        "key": key, "title": title, "planned_duration_us": seconds * S, "where": "Cozinha", "what": title,
        "cast": [{"entity_id": c} for c in chars], "setting": {"entity_id": setting}, "camera": "Plano médio.",
        "lines": [{"speaker_entity_id": chars[0], "text": "Oi.", "start_us": S, "end_us": 2 * S}],
    }  # fmt: skip


def test_roteiro_autoral_pela_api(client) -> None:
    project = client.post("/api/projects", json={"name": "Obra pela API (ensaio)"}).json()
    pid = project["id"]
    assert project["origin_kind"] == "vazio" and project["has_media"] is False
    framboesa = _item(client, pid, "character", "Framboesa")
    cozinha = _item(client, pid, "setting", "Cozinha")
    view = client.get(f"/api/projects/{pid}/authored-script").json()
    assert view["origin_kind"] == "vazio" and view["current"] is None
    sources = view["current_sources"]
    body = {"expected_revision": 0, "story": {"title": "Ensaio"}, "scenes": [_scene([framboesa], cozinha)],
            "sources_read": sources}  # fmt: skip
    r = client.post(f"/api/projects/{pid}/authored-script", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["current"]["status"] == "proposed"
    r = client.post(f"/api/projects/{pid}/authored-script", json=body)  # revisão velha
    assert r.status_code == 409
    bad = {**body, "expected_revision": 1, "scenes": [_scene([framboesa], framboesa)]}
    r = client.post(f"/api/projects/{pid}/authored-script", json=bad)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "wrong_kind"
    r = client.post(
        f"/api/projects/{pid}/authored-script/decision", json={"expected_revision": 1, "decision": "approved"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["origin_kind"] == "autoral" and r.json()["current"]["materialized_at"]
    ws = client.get(f"/api/projects/{pid}").json()
    assert ws["project"]["origin_kind"] == "autoral" and ws["project"]["duration_us"] == 5 * S
    assert [b["scene_key"] for b in ws["blocks"]] == ["c01"] and ws["segments"][0]["line_key"] == "f01"
    assert ws["blocks"][0]["review"]["state"] == "approved"
    listed = {p["id"]: p for p in client.get("/api/projects").json()}
    assert listed[pid]["origin_kind"] == "autoral"


def test_fonte_mudada_pela_api_e_422(client) -> None:
    pid = client.post("/api/projects", json={"name": "Obra"}).json()["id"]
    framboesa = _item(client, pid, "character", "Framboesa")
    cozinha = _item(client, pid, "setting", "Cozinha")
    sources = client.get(f"/api/projects/{pid}/authored-script").json()["current_sources"]
    entity = client.get(f"/api/library/entities/{cozinha}").json()
    r = client.patch(f"/api/library/entities/{cozinha}", json={"expected_revision": entity["revision"],
                                                                "patch": {"identity_spec": "Outra cozinha."}})  # fmt: skip
    assert r.status_code == 200, r.text
    body = {"expected_revision": 0, "story": {"title": "Ensaio"}, "scenes": [_scene([framboesa], cozinha)],
            "sources_read": sources}  # fmt: skip
    r = client.post(f"/api/projects/{pid}/authored-script", json=body)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "authored_sources_changed"
