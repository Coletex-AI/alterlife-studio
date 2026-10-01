"""Análise de ponta a ponta pelo job: vídeo enviado → rascunho revisável; projeto com trabalho humano →
proposta comparável, sem mexer no que existe; falhas opcionais não bloqueiam; comparação com o piloto.

O TVideo daqui é SIMULADO (falas fixas): a transcrição real só roda no computador do usuário.
"""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.analysis import boundaries as boundaries_module
from alterlife.api.app import create_app
from alterlife.config import Settings
from ferramentas_simuladas import fake_tvideo, fake_tvideo_real
from midia_sintetica import make_video, needs_ffmpeg

BASE = "http://127.0.0.1:8742"
S = 1_000_000
pytestmark = needs_ffmpeg

SEGMENTS = [
    {"text": " Primeira fala.", "start": 0.3, "end": 2.6, "speaker": None,
     "words": [{"word": " Primeira", "start": 0.3, "end": 1.2, "probability": 0.9},
               {"word": " fala.", "start": 1.3, "end": 2.6, "probability": 0.8}]},
    {"text": " Segunda fala.", "start": 3.4, "end": 5.5, "speaker": None},
    {"text": " Terceira.", "start": 6.3, "end": 8.6, "speaker": None, "avg_logprob": -1.3},
]  # fmt: skip


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    return make_video(
        tmp_path_factory.mktemp("pipeline") / "tres cenas.mp4",
        [("grade", 3), ("barras", 3), ("cores", 3)],
        audio=[(0.3, 2.6), (3.4, 5.5), (6.3, 8.6)],
    )


@pytest.fixture
def configured(settings: Settings, tmp_path: Path) -> Settings:
    tool = fake_tvideo(tmp_path / "Tvideo", SEGMENTS)
    return replace(settings, tvideo_dir=tool, tvideo_python=Path(sys.executable), tool_search_dirs=())


def upload(client: TestClient, video: Path, **params) -> dict:
    response = client.post(
        "/api/imports/video", params={"arquivo": video.name, **params}, content=video.read_bytes()
    )
    assert response.status_code == 201, response.text
    return response.json()


def run(app) -> None:
    while app.state.worker.run_once() is not None:
        pass


def test_video_enviado_vira_rascunho_revisavel_com_as_tres_camadas(configured: Settings, video: Path) -> None:
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    run(app)
    job = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert job["status"] == "succeeded", job
    assert [s["status"] for s in job["steps"]] == ["done"] * len(job["steps"])
    assert job["outputs"]["analysis_id"] and job["outputs"]["project_id"] == body["project_id"]

    ws = client.get(f"/api/projects/{body['project_id']}").json()
    assert ws["project"]["language"] == "pt"  # idioma da fala detectado (o projeto estava "und")
    blocks = ws["blocks"]
    assert len(blocks) >= 2
    assert blocks[0]["source_start_us"] == 0 and blocks[-1]["source_end_us"] == 9 * S
    for a, b in zip(blocks, blocks[1:], strict=False):
        assert a["source_end_us"] == b["source_start_us"]
    assert {b["review"]["state"] for b in blocks} == {"needs_review"}
    assert {b["boundary_kind"] for b in blocks} == {"approximate_editorial_group"}
    frames = {f["id"]: f for f in ws["frames"]}
    assert len(frames) >= 5
    for b in blocks:
        assert len(b["frame_asset_ids"]) == 1
        frame = frames[b["frame_asset_ids"][0]]
        assert b["source_start_us"] <= frame["time_us"] < b["source_end_us"]
    some = next(iter(frames.values()))
    assert some["provenance"]["observed_in_final_video"] is True
    assert some["provenance"]["original_anchor_image"] is False
    assert some["provenance"]["analysis_run_id"] == job["outputs"]["analysis_id"]
    segments = ws["segments"]
    assert [s["text"] for s in segments] == ["Primeira fala.", "Segunda fala.", "Terceira."]
    assert all(s["review"]["state"] == "needs_review" for s in segments)
    assert "TVideo" in segments[0]["source_method"] and "base" in segments[0]["source_method"]
    assert ws["storyboard_review"]["state"] == "needs_review"

    srt = client.get(f"/api/projects/{body['project_id']}/exports/transcript.srt").text
    assert srt.count(" --> ") == 3 and srt.count("Segunda fala.") == 1

    runs = client.get(f"/api/projects/{body['project_id']}/analyses").json()
    assert [r["mode"] for r in runs] == ["initial"]
    detail = client.get(f"/api/analyses/{runs[0]['id']}").json()
    assert detail["speech"]["available"] and detail["speech"]["method"]["model"] == "base"
    assert detail["segments"][0]["words"][0]["word"] == "Primeira"
    assert len(detail["boundaries"]) == len(blocks) - 1
    assert all(b["evidence"] for b in detail["boundaries"])
    assert any(p["kind"] == "doubtful_speech" for p in detail["points"])
    assert detail["media"]["audio_tracks"][0]["position"] == 0
    assert detail["visual"]["stats"]["frames"] > 0
    assert len(detail["frames"]) == len(frames)
    image = client.get(f"/api/analysis-frames/{detail['frames'][0]['id']}/content")
    assert image.status_code == 200 and image.content[:3] == b"\xff\xd8\xff"
    history = client.get(f"/api/projects/{body['project_id']}/history").json()
    assert any(h["event_kind"] == "analysis_saved" for h in history)
    with app.state.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0


def test_sem_tvideo_a_analise_segue_so_com_imagens_e_audio(settings: Settings, video: Path) -> None:
    app = create_app(replace(settings, tool_search_dirs=()))
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    run(app)
    job = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert job["status"] == "succeeded"
    transcribe = next(s for s in job["steps"] if s["step"] == "transcribe")
    assert transcribe["status"] == "unavailable" and "não está configurado" in transcribe["message"]
    ws = client.get(f"/api/projects/{body['project_id']}").json()
    assert ws["segments"] == [] and len(ws["blocks"]) >= 2 and ws["frames"]
    detail = client.get(f"/api/analyses/{job['outputs']['analysis_id']}").json()
    assert [p["kind"] for p in detail["points"] if p["kind"] == "transcription_unavailable"] == [
        "transcription_unavailable"
    ]


def test_tvideo_com_o_contrato_real_registra_o_modelo_dele_e_a_falta_de_palavras(
    settings: Settings, video: Path, tmp_path: Path
) -> None:
    # TVideo real: transcribe_audio(audio_path, language=None); modelo na configuração dele; sem tempos por palavra.
    real = [{"text": s["text"], "start": s["start"], "end": s["end"]} for s in SEGMENTS]
    tool = fake_tvideo_real(tmp_path / "Tvideo", real)
    app = create_app(replace(settings, tvideo_dir=tool, tvideo_python=Path(sys.executable)))
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    run(app)
    job = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert job["status"] == "succeeded", job
    detail = client.get(f"/api/analyses/{job['outputs']['analysis_id']}").json()
    method = detail["speech"]["method"]
    assert method["model"] == "base" and method["model_source"] == "configuração do TVideo"
    assert method["model_requested"] is None and detail["speech"]["words_requested"] is False
    words = [p for p in detail["points"] if p["kind"] == "words_unaligned"]
    assert len(words) == 1 and "não aceita tempos por palavra" in words[0]["message"]

    # Perfil preciso com este TVideo: indisponível com o motivo; o resto da análise segue.
    again = client.post(
        f"/api/projects/{body['project_id']}/analyses", json={"analysis": {"transcription": "precise"}}
    )
    assert again.status_code == 202, again.text
    run(app)
    second = client.get(f"/api/jobs/{again.json()['id']}").json()
    assert second["status"] == "succeeded", second
    transcribe = next(s for s in second["steps"] if s["step"] == "transcribe")
    assert transcribe["status"] == "unavailable" and "não recebe o modelo" in transcribe["message"]


def test_reanalise_de_projeto_revisado_e_proposta_e_nao_toca_no_trabalho_humano(
    configured: Settings, video: Path
) -> None:
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    run(app)
    project = body["project_id"]
    ws = client.get(f"/api/projects/{project}").json()
    first = ws["blocks"][0]
    approved = client.post(
        "/api/approvals",
        json={
            "subject_type": "storyboard_block",
            "subject_id": first["id"],
            "subject_revision": first["revision"],
        },
    )
    assert approved.status_code == 200, approved.text
    segment = ws["segments"][1]
    edited = client.patch(
        f"/api/segments/{segment['id']}",
        json={"expected_revision": segment["revision"], "patch": {"text": "Segunda fala, corrigida."}},
    )
    assert edited.status_code == 200, edited.text
    before = client.get(f"/api/projects/{project}").json()

    response = client.post(f"/api/projects/{project}/analyses", json={"analysis": {"transcription": "basic"}})
    assert response.status_code == 202, response.text
    again = client.post(f"/api/projects/{project}/analyses", json={"analysis": {"transcription": "basic"}})
    assert again.json()["id"] == response.json()["id"]
    run(app)
    job = client.get(f"/api/jobs/{response.json()['id']}").json()
    assert job["status"] == "succeeded", job
    after = client.get(f"/api/projects/{project}").json()
    assert after["blocks"] == before["blocks"]
    assert after["segments"] == before["segments"]
    assert after["frames"] == before["frames"]
    assert after["blocks"][0]["review"]["state"] == "approved"

    runs = client.get(f"/api/projects/{project}/analyses").json()
    assert [r["mode"] for r in runs] == ["proposal", "initial"]
    proposal = client.get(f"/api/analyses/{runs[0]['id']}").json()
    comparison = proposal["comparison"]
    assert comparison["reference"]["kind"] == "partial"
    assert comparison["reference"]["approved_blocks"] == 1
    assert len(comparison["boundaries"]["reference"]) == len(before["blocks"]) - 1
    # Transcrição nova contra as falas do projeto: a única diferença é a palavra que a pessoa acrescentou.
    assert comparison["speech"]["compared"] is True
    assert comparison["speech"]["word_difference"] == 1
    assert "não é taxa de erro" in comparison["speech"]["note"]
    assert (
        comparison["speech"]["reference_segments"] == 3 and comparison["speech"]["reference_human"] is False
    )
    assert "distância de edição em palavras" in comparison["speech"]["measure"]
    history = client.get(f"/api/projects/{project}/history").json()
    assert any(h["event_kind"] == "analysis_proposal" for h in history)

    adopted = client.post(
        f"/api/analyses/{runs[0]['id']}/frames/adopt", json={"frame_ids": [proposal["frames"][0]["id"]]}
    )
    assert adopted.status_code == 200, adopted.text
    assert len(client.get(f"/api/projects/{project}").json()["frames"]) == len(before["frames"]) + 1


def test_cancelar_durante_a_transcricao_nao_grava_nada(configured: Settings, video: Path) -> None:
    app = create_app(replace(configured, tvideo_model="lento"))
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    worker = threading.Thread(target=app.state.worker.run_once)
    worker.start()
    deadline = time.monotonic() + 20
    while (
        client.get(f"/api/jobs/{body['job']['id']}").json()["step"] != "transcribe"
        and time.monotonic() < deadline
    ):
        time.sleep(0.05)
    time.sleep(0.5)
    client.post(f"/api/jobs/{body['job']['id']}/cancel")
    worker.join(20)
    assert not worker.is_alive()
    job = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert job["status"] == "cancelled"
    ws = client.get(f"/api/projects/{body['project_id']}").json()
    assert ws["blocks"] == [] and ws["segments"] == [] and ws["frames"] == []


def test_nova_tentativa_reaproveita_os_passos_prontos(
    configured: Settings, video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)
    body = upload(client, video)
    real = boundaries_module.suggest_blocks

    def broken(*args, **kwargs):
        raise RuntimeError("falha proposital nos blocos")

    monkeypatch.setattr(boundaries_module, "suggest_blocks", broken)
    run(app)
    failed = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert failed["status"] == "failed" and "falha proposital" in failed["error_detail"]
    monkeypatch.setattr(boundaries_module, "suggest_blocks", real)
    client.post(f"/api/jobs/{body['job']['id']}/retry")
    run(app)
    done = client.get(f"/api/jobs/{body['job']['id']}").json()
    assert done["status"] == "succeeded" and done["attempt"] == 2
    attempts = {s["step"]: s["attempt"] for s in done["steps"]}
    assert attempts["scan"] == 1 and attempts["transcribe"] == 1 and attempts["blocks"] == 2


def test_reanalise_do_piloto_compara_com_a_referencia_e_os_pontos_conhecidos(settings: Settings) -> None:
    app = create_app(replace(settings, tool_search_dirs=()))
    client = TestClient(app, base_url=BASE)
    package = client.get("/api/packages").json()[0]
    imported = client.post("/api/imports/pilot", json={"package_id": package["package_id"], "mode": "link"})
    project = imported.json()["project_id"]
    before = client.get(f"/api/projects/{project}").json()
    response = client.post(f"/api/projects/{project}/analyses", json={"analysis": {"transcription": "keep"}})
    assert response.status_code == 202, response.text
    run(app)
    job = client.get(f"/api/jobs/{response.json()['id']}").json()
    assert job["status"] == "succeeded", job
    assert client.get(f"/api/projects/{project}").json()["blocks"] == before["blocks"]
    detail = client.get(f"/api/analyses/{job['outputs']['analysis_id']}").json()
    comparison = detail["comparison"]
    assert comparison["reference"]["kind"] == "automatic"
    assert "não é referência humana" in comparison["reference"]["label"]
    assert len(comparison["boundaries"]["reference"]) == 11
    inspection = {item["id"]: item for item in comparison["inspection"]}
    assert set(inspection) == {"riso_16s", "limite_02_03"}
    assert "16,50" in inspection["limite_02_03"]["finding"]
    assert (
        "visual_change" not in inspection["limite_02_03"]["finding"]
    )  # rótulo em português, não o nome interno
    assert comparison["frames"]["reference_blocks"] == 12
    # Falas mantidas não são comparadas com elas mesmas.
    assert comparison["speech"]["compared"] is False
    assert "manteve as falas do projeto" in comparison["speech"]["reason"]
