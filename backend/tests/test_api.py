"""API HTTP: contratos do plano no OpenAPI, fluxo de revisão, mídia por ID e proteções locais."""

from __future__ import annotations

import dataclasses
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from conftest import PILOT

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def imported(client):
    package = client.get("/api/packages").json()[0]
    response = client.post("/api/imports/pilot", json={"package_id": package["package_id"], "mode": "link"})
    assert response.status_code == 201, response.text
    project_id = response.json()["project_id"]
    return project_id, client.get(f"/api/projects/{project_id}").json()


def test_saude_e_openapi_documentam_interfaces_do_plano(client):
    assert client.get("/api/health").json()["status"] == "ok"
    spec = client.get("/openapi.json").json()
    operations = {op["operationId"] for path in spec["paths"].values() for op in path.values()}
    assert {"import_pilot", "get_project", "update_block", "approve_subject"} <= operations
    assert "/api/blocks/{block_id}" in spec["paths"]
    assert "409" in spec["paths"]["/api/blocks/{block_id}"]["patch"]["responses"]


def test_importacao_pela_api_e_repeticao(client, imported):
    project_id, ws = imported
    assert ws["project"]["duration_us"] == 69_400_000
    assert len(ws["blocks"]) == 12 and len(ws["segments"]) == 31 and len(ws["frames"]) == 35
    package = client.get("/api/packages").json()[0]
    assert package["imported_projects"][0]["id"] == project_id
    again = client.post("/api/imports/pilot", json={"package_id": package["package_id"], "mode": "copy"})
    assert again.status_code == 200
    assert again.json()["created"] is False and again.json()["project_id"] == project_id
    assert again.json()["diagnostics"][0]["code"] == "already_imported"
    assert len(client.get("/api/projects").json()) == 1


def test_navegador_nao_envia_caminhos(client):
    unknown = client.post("/api/imports/pilot", json={"package_id": "nao-existe"})
    assert unknown.status_code == 404
    with_path = client.post("/api/imports/pilot", json={"package_id": "x", "path": str(PILOT)})
    assert with_path.status_code == 422
    assert with_path.json()["detail"]["code"] == "validation_error"


def test_conflito_de_revisao_retorna_409(client, imported):
    project_id, ws = imported
    block = ws["blocks"][3]
    first = client.patch(f"/api/blocks/{block['id']}", json={"expected_revision": 1, "patch": {"title": "A"}})
    assert first.status_code == 200 and first.json()["revision"] == 2
    second = client.patch(
        f"/api/blocks/{block['id']}", json={"expected_revision": 1, "patch": {"title": "B"}}
    )
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "revision_conflict"
    assert second.json()["detail"]["current_revision"] == 2
    assert client.get(f"/api/projects/{project_id}").json()["blocks"][3]["title"] == "A"


def test_aprovar_e_editar_bloco_pela_api(client, imported):
    project_id, ws = imported
    block = ws["blocks"][0]
    decision = client.post(
        "/api/approvals",
        json={"subject_type": "storyboard_block", "subject_id": block["id"], "subject_revision": 1},
    )
    assert decision.status_code == 200 and decision.json()["review"]["state"] == "approved"
    assert decision.json()["decision"]["actor_name"] == "Revisor de teste"
    edited = client.patch(
        f"/api/blocks/{block['id']}", json={"expected_revision": 1, "patch": {"observed_visual": "Revisado."}}
    )
    assert edited.json()["review"]["state"] == "stale"
    wrong = client.post(
        "/api/approvals",
        json={"subject_type": "storyboard_block", "subject_id": block["id"], "subject_revision": 1},
    )
    assert wrong.status_code == 409
    history = client.get(f"/api/projects/{project_id}/history").json()
    assert history[0]["event_kind"] == "block_updated"


def test_validacao_em_portugues(client, imported):
    _, ws = imported
    response = client.patch(
        f"/api/blocks/{ws['blocks'][0]['id']}", json={"expected_revision": 1, "patch": {"title": ""}}
    )
    assert response.status_code == 422
    assert "o título não pode ficar vazio" in response.json()["detail"]["message"]
    interval = client.patch(
        f"/api/blocks/{ws['blocks'][0]['id']}", json={"expected_revision": 1, "patch": {"source_end_us": 1}}
    )
    assert interval.status_code == 422 and interval.json()["detail"]["code"] == "invalid_interval"


def test_dividir_unir_e_falas_pela_api(client, imported):
    project_id, ws = imported
    block = ws["blocks"][4]
    split = client.post(
        f"/api/blocks/{block['id']}/split", json={"expected_revision": 1, "at_us": 28_000_000}
    )
    assert split.status_code == 200
    first, second = split.json()["first"], split.json()["second"]
    merged = client.post(
        f"/api/blocks/{first['id']}/merge-next",
        json={
            "expected_revision": first["revision"],
            "next_block_id": second["id"],
            "next_expected_revision": 1,
        },
    )
    assert merged.status_code == 200 and merged.json()["source_end_us"] == 31_000_000
    assert [r["change_kind"] for r in client.get(f"/api/blocks/{block['id']}/revisions").json()] == [
        "merged", "split", "imported",
    ]  # fmt: skip
    created = client.post(
        f"/api/projects/{project_id}/segments",
        json={
            "expected_transcript_revision": 1,
            "start_us": 66_800_000,
            "end_us": 68_000_000,
            "text": "[risos]",
        },
    )
    assert created.status_code == 201
    segment = created.json()
    edited = client.patch(
        f"/api/segments/{segment['id']}", json={"expected_revision": 1, "patch": {"speaker_label": "7"}}
    )
    assert edited.json()["speaker_label"] == "7"
    deleted = client.delete(f"/api/segments/{segment['id']}", params={"expected_revision": 2})
    assert deleted.status_code == 204
    assert len(client.get(f"/api/projects/{project_id}").json()["segments"]) == 31


def test_video_com_range_e_frames_por_id(client, imported):
    _, ws = imported
    media_id = ws["media"][0]["id"]
    partial = client.get(f"/api/media/{media_id}/content", headers={"Range": "bytes=0-99"})
    assert partial.status_code == 206
    assert partial.headers["content-range"] == "bytes 0-99/5159930"
    assert len(partial.content) == 100 and partial.content[4:8] == b"ftyp"
    full = client.head(f"/api/media/{media_id}/content")
    assert full.headers["accept-ranges"] == "bytes" and full.headers["content-type"] == "video/mp4"
    frame = client.get(f"/api/assets/{ws['frames'][0]['id']}/content")
    assert frame.status_code == 200 and frame.headers["content-type"] == "image/jpeg"
    assert frame.content[:2] == b"\xff\xd8"
    assert client.get("/api/media/nao-existe/content").status_code == 404


def test_midia_ausente_retorna_404_explicito(settings, mini_package):
    (mini_package.root / "referencia.mp4").unlink()
    local = dataclasses.replace(settings, import_roots=(mini_package.root,))
    client = TestClient(create_app(local), base_url=BASE)
    package = client.get("/api/packages").json()[0]
    result = client.post(
        "/api/imports/pilot", json={"package_id": package["package_id"], "mode": "copy"}
    ).json()
    assert any(d["code"] == "media_missing" for d in result["diagnostics"])
    ws = client.get(f"/api/projects/{result['project_id']}").json()
    assert ws["media"][0]["availability"] == "missing"
    response = client.get(f"/api/media/{ws['media'][0]['id']}/content")
    assert response.status_code == 404 and response.json()["detail"]["code"] == "file_missing"


def test_host_e_origem_estranhos_sao_recusados(settings, client, imported):
    _, ws = imported
    rebinding = TestClient(create_app(settings), base_url="http://ataque.example:8742")
    assert rebinding.get("/api/health").status_code == 400
    cross = client.patch(
        f"/api/blocks/{ws['blocks'][0]['id']}",
        json={"expected_revision": 1, "patch": {"title": "x"}},
        headers={"Origin": "http://ataque.example"},
    )
    assert cross.status_code == 403
    same = client.patch(
        f"/api/blocks/{ws['blocks'][0]['id']}",
        json={"expected_revision": 1, "patch": {"title": "x"}},
        headers={"Origin": BASE},
    )
    assert same.status_code == 200


def test_reiniciar_app_preserva_texto_editado(settings, client, imported):
    project_id, ws = imported
    segment = ws["segments"][5]
    response = client.patch(
        f"/api/segments/{segment['id']}",
        json={"expected_revision": 1, "patch": {"text": "I've got a great idea to become rich."}},
    )
    assert response.status_code == 200
    restarted = TestClient(create_app(settings), base_url=BASE)
    again = restarted.get(f"/api/projects/{project_id}").json()
    assert again["segments"][5]["text"] == "I've got a great idea to become rich."
    assert again["segments"][5]["review"]["state"] == "draft"


def test_exportacoes_pela_api(client, imported):
    project_id, _ = imported
    srt = client.get(f"/api/projects/{project_id}/exports/transcript.srt")
    assert srt.content == (PILOT / "transcricao_whisper.srt").read_bytes()
    assert srt.headers["content-disposition"].startswith("attachment;")
    doc = client.get(f"/api/projects/{project_id}/exports/storyboard.json").json()
    assert len(doc["blocks"]) == 12
    md = client.get(f"/api/projects/{project_id}/exports/storyboard.md")
    assert md.headers["content-type"].startswith("text/markdown") and "## 12 —" in md.text
    package = client.get(
        f"/api/projects/{project_id}/exports/review-package.zip", params={"include_media": "false"}
    )
    with zipfile.ZipFile(io.BytesIO(package.content)) as archive:
        assert "midia/referencia.mp4" not in archive.namelist()
        assert json.loads(archive.read("storyboard.json"))["schema"] == "alterlife.storyboard/1"


def test_raiz_sem_interface_compilada_explica_o_que_fazer(client):
    response = client.get("/")
    assert response.status_code == 200 and "ainda não foi compilada" in response.text
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_diagnostico_sem_segredos(client):
    data = client.get("/api/diagnostics").json()
    assert data["loopback"] is True and data["schema_version"] == 1
    assert data["reviewer_name"] == "Revisor de teste"
    assert "available" in data["ffmpeg"]
    assert data["import_roots"][0]["exists"] is True


def test_copia_sem_ffmpeg_configurado_retorna_indisponivel(settings, tmp_path):
    local = dataclasses.replace(settings, ffmpeg_path=str(tmp_path / "sem" / "ffmpeg.exe"))
    client = TestClient(create_app(local), base_url=BASE)
    package = client.get("/api/packages").json()[0]
    project_id = client.post(
        "/api/imports/pilot", json={"package_id": package["package_id"], "mode": "link"}
    ).json()["project_id"]
    media_id = client.get(f"/api/projects/{project_id}").json()["media"][0]["id"]
    response = client.post(f"/api/media/{media_id}/compat-copy", json={"format": "h264_aac_mp4"})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "tool_unavailable"


def test_criar_projeto_e_importar_nele(client):
    created = client.post(
        "/api/projects", json={"name": "Meu teste", "language": "pt-BR", "aspect_ratio": "9:16"}
    )
    assert created.status_code == 201
    project = created.json()
    assert project["block_count"] == 0 and project["has_media"] is False
    renamed = client.patch(
        f"/api/projects/{project['id']}", json={"expected_revision": 1, "patch": {"name": "Novo"}}
    )
    assert renamed.json()["name"] == "Novo" and renamed.json()["revision"] == 2
    package = client.get("/api/packages").json()[0]
    result = client.post(
        "/api/imports/pilot",
        json={"package_id": package["package_id"], "mode": "link", "target_project_id": project["id"]},
    )
    assert result.status_code == 201 and result.json()["project_id"] == project["id"]
    assert client.get(f"/api/projects/{project['id']}").json()["project"]["block_count"] == 12


def test_resumo_do_projeto_traz_capa_e_estados(client, imported):
    project_id, ws = imported
    summary = next(p for p in client.get("/api/projects").json() if p["id"] == project_id)
    assert summary["cover_frame_id"] == ws["blocks"][0]["frame_asset_ids"][0]
    assert summary["storyboard_state"] == "needs_review" and summary["transcript_state"] == "needs_review"
    assert (
        summary["storyboard_counts"]["needs_review"] == 12 and summary["transcript_counts"]["approved"] == 0
    )
    empty = client.post(
        "/api/projects", json={"name": "Vazio", "language": "pt-BR", "aspect_ratio": "9:16"}
    ).json()
    assert empty["cover_frame_id"] is None and empty["storyboard_state"] is None
