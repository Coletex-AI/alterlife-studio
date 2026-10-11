"""Atualização da extensão: vínculo existente, arquivo fresco e leitura sem efeitos colaterais."""

import importlib
import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from test_fila_flow import EXT, FLOW_PROJECT, OTHER_EXT, FakeExtension
from test_fila_pacotes import _event, _ready
from test_vez_global_flow import _act, _mundo, _running


def test_version_reads_disk_each_time_without_writes(settings, tmp_path, monkeypatch):
    app_module = importlib.import_module("alterlife.api.app")
    manifest = tmp_path / "extensao" / "alterlife-flow" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"version": "1.5.3.35"}), encoding="utf-8")
    monkeypatch.setattr(app_module, "REPO_ROOT", tmp_path)
    with TestClient(create_app(settings), base_url="http://127.0.0.1:18742") as client:
        code = client.post("/api/flow-ponte/codigo").json()["code"]
        ext = FakeExtension(client)
        assert ext.pair(code).status_code == 201
        path = "/api/ponte/extensao/versao"
        assert client.post(path).status_code == 403
        assert client.post(path, headers={"origin": EXT}).status_code == 401
        assert client.post(path, headers=ext.headers(origin=OTHER_EXT)).status_code == 401
        assert client.post(path, headers={"origin": EXT, "authorization": "Bearer errado"}).status_code == 401
        before = settings.db_path.read_bytes()
        response = client.post(path, headers=ext.headers())
        assert response.status_code == 200
        assert response.json() == {"version": "1.5.3.35", "fila_ativa": False}
        assert response.headers["cache-control"] == "no-store"
        manifest.write_text(json.dumps({"version": "1.5.3.36"}), encoding="utf-8")
        assert client.post(path, headers=ext.headers()).json()["version"] == "1.5.3.36"
        assert settings.db_path.read_bytes() == before
        link = client.get("/api/flow-ponte").json()["links"][0]["id"]
        assert client.delete(f"/api/flow-ponte/vinculos/{link}").status_code == 204
        assert client.post(path, headers=ext.headers()).status_code == 401


def test_queue_lock_survives_gaps_and_pause_with_unconfirmed_submission(settings, db, store):
    client, ext, packs = _mundo(settings, db, store, names=("Atualização",))
    path = "/api/ponte/extensao/versao"
    assert client.post(path, headers=ext.headers()).json()["fila_ativa"] is False
    run = _running(client, ext, packs["Atualização"])
    # Entre itens, sem uma chamada da extensão em curso, a fila continua segurando o reload.
    assert client.post(path, headers=ext.headers()).json()["fila_ativa"] is True
    task = ext.next()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["antigo-1"], cost_credits=0)["ok"]
    assert _act(client, run, "pause")["status"] == "paused"
    assert client.post(path, headers=ext.headers()).json()["fila_ativa"] is True
    _event(ext, task, "failed", message="Recusa simulada, sem geração real.")
    assert client.post(path, headers=ext.headers()).json()["fila_ativa"] is False
