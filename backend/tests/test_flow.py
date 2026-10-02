"""Etapa 5 (Flow assistido, parte sem Windows): exportar prompts aprovados com manifesto e importar resultados.

- só prompts aprovados na revisão atual entram; os demais aparecem como "de fora" com o motivo; nada é gerado;
- o manifesto liga cada item à revisão exata do prompt, do bloco e das referências;
- o arquivo volta pelo prefixo AL-<código>-B<nn>; sem prefixo fica sem item até a pessoa escolher;
- vários arquivos para o mesmo bloco: a pessoa escolhe; aprovar outro exige confirmar a troca (substituído);
- rejeitado não some; resultado de prompt que mudou depois fica desatualizado e não pode ser aprovado.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.library.service import attach_reference, record_library_decision, upload_reference_image
from alterlife.prompts.service import update_prompt
from midia_sintetica import make_video, needs_ffmpeg
from test_biblioteca import png
from test_prompts import _criar, _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def cenario(settings, db, store, piloto):  # noqa: F811
    six = _entidade(db, store, piloto, "6 verde")
    asset = upload_reference_image(db, store, piloto, png()).asset
    ref = attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id, caption="Frente"))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    approved = _criar_aprovado(db, store, piloto, 1)
    draft = _criar(db, store, piloto, 2)
    client = TestClient(create_app(settings), base_url=BASE)
    return client, piloto, approved, draft, asset


def _export(client, project, **body):
    response = client.post(f"/api/projects/{project}/flow/exports", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _upload(client, project, data: bytes, name: str):
    return client.post(
        f"/api/projects/{project}/flow/results", content=data, headers={"x-nome-arquivo": name}
    )


def test_exporta_so_aprovados_com_manifesto_e_nada_gerado(cenario):
    client, project, approved, draft, asset = cenario
    export = _export(client, project, media_kind="video")
    assert [i["code"] for i in export["items"]] == ["B01"]
    item = export["items"][0]
    assert item["prompt_id"] == approved.id and item["prompt_revision"] == approved.revision
    assert item["file_prefix"] == f"AL-{export['code']}-B01"
    assert item["planned_duration_us"] == approved.fields.planned_duration_us
    refs = item["reference_versions"]
    assert any(r["asset_id"] == asset.id and r["sha256"] == asset.sha256 for r in refs)
    skipped = {s["block_position"]: s["reason"] for s in export["skipped"]}
    assert skipped[2] == "prompt ainda não aprovado" and skipped[3] == "sem prompt"
    assert "nada foi gerado" in export["note"].lower()

    package = client.get(f"/api/flow-exports/{export['id']}/package.zip")
    assert package.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(package.content))
    names = set(archive.namelist())
    assert {"manifesto.json", "prompts.txt", "LEIA-ME.txt", f"prompts/{item['file_prefix']}.txt"} <= names
    assert any(n.startswith("referencias/B01/") for n in names)
    manifest = json.loads(archive.read("manifesto.json"))
    assert manifest["generated"] is False and manifest["format"] == "alterlife.flow_export/1"
    assert manifest["items"][0]["block_revision"] == item["block_revision"]
    assert "NADA FOI GERADO" in archive.read("LEIA-ME.txt").decode()
    history = client.get(f"/api/projects/{project}/history").json()
    assert history[0]["event_kind"] == "flow_export_created" and "Nada foi gerado" in history[0]["summary"]


def test_nada_aprovado_recusa(settings, db, store, piloto):  # noqa: F811
    _criar(db, store, piloto, 1)
    client = TestClient(create_app(settings), base_url=BASE)
    response = client.post(f"/api/projects/{piloto}/flow/exports", json={})
    assert response.status_code == 422 and response.json()["detail"]["code"] == "nothing_approved"


def test_resultados_associacao_escolha_rejeicao_e_desatualizado(cenario, db):
    client, project, approved, _draft, _asset = cenario
    export = _export(client, project, media_kind="image")
    prefix = export["items"][0]["file_prefix"]

    first = _upload(client, project, png(8, 8, (10, 200, 10)), f"{prefix}_tentativa1.png")
    assert first.status_code == 201, first.text
    one = first.json()["result"]
    assert one["association"] == "matched" and one["item_code"] == "B01" and one["block_position"] == 1
    assert one["status"] == "needs_review" and one["width"] == 8
    again = _upload(client, project, png(8, 8, (10, 200, 10)), "copia.png")
    assert again.status_code == 200 and again.json()["created"] is False

    loose = _upload(client, project, png(9, 9, (200, 200, 10)), "sem-prefixo.png").json()["result"]
    assert loose["association"] == "unassigned" and "escolha o item" in loose["association_note"]
    cannot = client.post(
        f"/api/flow-results/{loose['id']}/decision", json={"expected_revision": 1, "decision": "approved"}
    )
    assert cannot.json()["detail"]["code"] == "unassigned"
    loose = client.post(
        f"/api/flow-results/{loose['id']}/assign",
        json={"expected_revision": 1, "export_id": export["id"], "item_code": "B01"},
    ).json()
    assert loose["association"] == "chosen" and loose["competing"] == 1

    ok = client.post(
        f"/api/flow-results/{one['id']}/decision", json={"expected_revision": 1, "decision": "approved"}
    ).json()
    assert ok["status"] == "approved" and ok["decided_by"] == "Revisor de teste"
    clash = client.post(
        f"/api/flow-results/{loose['id']}/decision", json={"expected_revision": 2, "decision": "approved"}
    )
    assert clash.status_code == 422 and clash.json()["detail"]["code"] == "already_approved"
    swapped = client.post(
        f"/api/flow-results/{loose['id']}/decision",
        json={"expected_revision": 2, "decision": "approved", "replace": True},
    ).json()
    assert swapped["status"] == "approved"
    results = {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}
    assert results[one["id"]]["status"] == "superseded"

    third = _upload(client, project, png(7, 7, (1, 2, 3)), f"{prefix}_ruim.png").json()["result"]
    rejected = client.post(
        f"/api/flow-results/{third['id']}/decision",
        json={"expected_revision": 1, "decision": "rejected", "note": "rosto errado"},
    ).json()
    assert rejected["status"] == "rejected" and rejected["decision_note"] == "rosto errado"
    assert len(client.get(f"/api/projects/{project}/flow/results").json()) == 3  # nada some

    # O prompt muda depois da exportação: os resultados ficam desatualizados e não podem ser aprovados.
    update_prompt(db, approved.id, approved.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    stale = {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}
    assert stale[loose["id"]]["stale"] is True and "mudou" in stale[loose["id"]]["stale_reason"]
    blocked = client.post(
        f"/api/flow-results/{third['id']}/decision", json={"expected_revision": 2, "decision": "approved"}
    )
    assert blocked.json()["detail"]["code"] == "stale_result"


def test_codigo_de_outro_projeto_e_formato_invalido(cenario):
    client, project, *_ = cenario
    other = _upload(client, project, png(5, 5), "AL-zzzzzz-B01_x.png").json()["result"]
    assert (
        other["association"] == "unassigned"
        and "não é de uma exportação deste projeto" in other["association_note"]
    )
    bad = _upload(client, project, b"texto qualquer", "AL-x.txt")
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unsupported_result"


@needs_ffmpeg
def test_video_importado_mede_duracao_e_compara_com_planejado(cenario, tmp_path: Path):
    client, project, approved, *_ = cenario
    export = _export(client, project)
    prefix = export["items"][0]["file_prefix"]
    video = make_video(tmp_path / "v.mp4", [("grade", 2)], audio=[(0.2, 1.5)])
    result = _upload(client, project, video.read_bytes(), f"{prefix}.mp4").json()["result"]
    assert result["media_kind"] == "video" and result["has_audio"] is True
    assert abs(result["duration_us"] - 2_000_000) < 100_000
    assert result["duration_delta_us"] == result["duration_us"] - approved.fields.planned_duration_us
    content = client.get(f"/api/flow-results/{result['id']}/content")
    assert content.status_code == 200 and content.headers["content-type"] == "video/mp4"
