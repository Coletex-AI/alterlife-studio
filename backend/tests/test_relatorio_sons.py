"""Etapa 3 (fechamento): relatório comparativo por vídeo e anotações de sons separadas das falas.

- O relatório distingue **concordância** (contra o conteúdo atual, aprovado ou não) de **precisão conferida** (só o
  aprovado por humano); sem aprovação, diz que a precisão não foi verificada; referência parcial não é "humana".
- Anotações de sons: marcação manual (conferida), sugestões da análise com origem e incerteza (a conferir), nunca
  viram fala; o SRT padrão não as inclui.

O TVideo daqui é SIMULADO (falas fixas): a transcrição real só roda no computador do usuário.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.config import Settings
from ferramentas_simuladas import fake_tvideo
from midia_sintetica import make_video, needs_ffmpeg

BASE = "http://127.0.0.1:8742"
S = 1_000_000
pytestmark = needs_ffmpeg

# O tom de 7,0 a 7,8 s não tem fala transcrita: fica como "som sem fala". A segunda traz um riso escrito.
SEGMENTS = [
    {"text": " Primeira fala.", "start": 0.3, "end": 2.6, "speaker": None},
    {"text": " Segunda fala, hahaha.", "start": 3.4, "end": 5.5, "speaker": None},
]


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    return make_video(
        tmp_path_factory.mktemp("relatorio") / "sons e falas.mp4",
        [("grade", 3), ("barras", 3), ("cores", 3)],
        audio=[(0.3, 2.6), (3.4, 5.5), (7.0, 7.8)],
    )


@pytest.fixture
def client_app(settings: Settings, tmp_path: Path):
    tool = fake_tvideo(tmp_path / "Tvideo", SEGMENTS)
    configured = replace(settings, tvideo_dir=tool, tvideo_python=Path(sys.executable), tool_search_dirs=())
    app = create_app(configured)
    return TestClient(app, base_url=BASE), app


def analyzed_project(client: TestClient, app, video: Path) -> tuple[str, dict]:
    response = client.post("/api/imports/video", params={"arquivo": video.name}, content=video.read_bytes())
    assert response.status_code == 201, response.text
    while app.state.worker.run_once() is not None:
        pass
    job = client.get(f"/api/jobs/{response.json()['job']['id']}").json()
    assert job["status"] == "succeeded", job
    project = response.json()["project_id"]
    return project, client.get(f"/api/projects/{project}").json()


def approve(client: TestClient, subject_type: str, item: dict) -> None:
    response = client.post(
        "/api/approvals",
        json={"subject_type": subject_type, "subject_id": item["id"], "subject_revision": item["revision"]},
    )
    assert response.status_code == 200, response.text


# ------------------------------------------------------------------ relatório comparativo


def test_relatorio_sem_aprovacao_mostra_concordancia_e_diz_que_a_precisao_nao_foi_verificada(
    client_app, video: Path
) -> None:
    client, app = client_app
    project, ws = analyzed_project(client, app, video)
    response = client.get(f"/api/projects/{project}/analysis-report")
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["reference"]["kind"] == "automatic"
    assert "não é referência humana" in report["reference"]["label"]
    [run] = report["runs"]
    assert run["mode"] == "initial"
    # Método, tempo e recursos registrados (o dispositivo é limitação declarada, não um número inventado).
    assert run["method"]["tool"] == "TVideo" and run["method"]["model"] == "base"
    assert run["time"]["total_ms"] > 0 and run["time"]["steps_ms"]
    assert run["resources"]["device"] is None and "não informa" in run["resources"]["device_note"]
    # Cobertura: falas cobrem só uma parte do vídeo; todos os blocos com frame bom (vídeo sintético nítido).
    speech = run["coverage"]["speech"]
    assert speech["segments"] == 2 and 0 < speech["ratio"] < 1
    assert run["coverage"]["visual"]["project_blocks"] == len(ws["blocks"])
    # Concordância com o próprio resultado (nada mudou) e precisão não verificada (nada aprovado).
    assert run["agreement"]["speech"]["compared"] and run["agreement"]["speech"]["word_difference"] == 0
    assert run["verified"]["speech"]["verified"] is False
    assert "Nenhuma fala está aprovada" in run["verified"]["speech"]["reason"]
    assert run["verified"]["boundaries"]["verified"] is False
    assert run["verified"]["label"].startswith("Precisão não verificada")
    adjustments = run["human_adjustments"]
    assert adjustments["segments"]["words_changed"] == 0 and adjustments["segments"]["analysis_words"] == 5
    assert adjustments["blocks"]["kept_boundaries"] == adjustments["blocks"]["current_boundaries"]
    assert "Perfil preciso" in report["integration_limitations"][0]
    assert any("Tradução" in item for item in report["deferred"])
    assert any("OCR" in item for item in report["deferred"])
    # Calculado na hora: nada foi gravado nem aprovado.
    with app.state.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0


def test_relatorio_mede_precisao_so_no_que_foi_aprovado_e_conta_os_ajustes_humanos(
    client_app, video: Path
) -> None:
    client, app = client_app
    project, ws = analyzed_project(client, app, video)
    first, second = ws["segments"]
    edited = client.patch(
        f"/api/segments/{second['id']}",
        json={"expected_revision": second["revision"], "patch": {"text": "Segunda fala com riso."}},
    )
    assert edited.status_code == 200, edited.text
    approve(client, "transcript_segment", edited.json())
    approve(client, "storyboard_block", ws["blocks"][0])

    report = client.get(f"/api/projects/{project}/analysis-report").json()
    # Parcial: a primeira fala e os outros blocos não foram revisados; isso não é exigido nem chamado de humano.
    assert report["reference"]["kind"] == "partial"
    assert report["reference"]["label"].startswith("Referência parcial")
    [run] = report["runs"]
    verified = run["verified"]["speech"]
    assert verified["verified"] is True and verified["approved_segments"] == 1
    # "segunda fala hahaha" × "segunda fala com riso": 2 trocas sobre 4 palavras aprovadas.
    assert verified["reference_words"] == 4 and verified["word_difference"] == 2
    assert verified["segments_without_analysis"] == 0
    assert run["verified"]["label"].startswith("Precisão conferida")
    # Concordância usa todas as falas atuais, mas não é precisão.
    assert run["agreement"]["speech"]["word_difference"] == 2
    assert "não é taxa de erro" in run["agreement"]["label"]
    boundaries = run["verified"]["boundaries"]
    assert boundaries["verified"] is True and boundaries["edges"] == 1 and boundaries["within_500ms"] == 1
    adjustments = run["human_adjustments"]
    assert adjustments["segments"]["words_changed"] == 2 and adjustments["segments"]["edited_text"] == 1
    assert adjustments["segments"]["changes"] == {"edições": 1}
    assert (
        adjustments["decisions"]["segments_approved"] == 1
        and adjustments["decisions"]["blocks_approved"] == 1
    )

    markdown = client.get(f"/api/projects/{project}/exports/relatorio-comparativo.md")
    assert markdown.status_code == 200
    assert "attachment" in markdown.headers["content-disposition"]
    text = markdown.text
    assert "### Concordância (não é precisão)" in text and "### Precisão conferida" in text
    assert "Referência parcial" in text and "Ajustes humanos depois da análise" in text
    assert "Limitações da integração atual" in text and "Adiado formalmente" in text

    # Nova análise (proposta): a comparação gravada também separa a parte conferida.
    response = client.post(f"/api/projects/{project}/analyses", json={"analysis": {"transcription": "basic"}})
    assert response.status_code == 202, response.text
    while app.state.worker.run_once() is not None:
        pass
    runs = client.get(f"/api/projects/{project}/analyses").json()
    assert [r["mode"] for r in runs] == ["proposal", "initial"]
    comparison = client.get(f"/api/analyses/{runs[0]['id']}").json()["comparison"]
    assert comparison["reference"]["kind"] == "partial"
    assert comparison["speech"]["verified"]["approved_segments"] == 1
    assert comparison["speech"]["verified"]["word_difference"] == 2
    assert comparison["boundaries"]["verified"]["edges"] == 1
    report = client.get(f"/api/projects/{project}/analysis-report").json()
    assert [r["mode"] for r in report["runs"]] == ["initial", "proposal"]
    assert report["runs"][1]["human_adjustments"] is None


def test_relatorio_de_projeto_sem_analise_explica_e_nao_inventa(client_app) -> None:
    client, _ = client_app
    created = client.post("/api/projects", json={"name": "Vazio", "language": "pt", "aspect_ratio": "9:16"})
    assert created.status_code == 201, created.text
    response = client.get(f"/api/projects/{created.json()['id']}/analysis-report")
    assert response.status_code == 404 and response.json()["detail"]["code"] == "no_analysis"


# ------------------------------------------------------------------ anotações de sons


def test_som_marcado_a_mao_fica_fora_das_falas_e_do_srt_padrao(client_app, video: Path) -> None:
    client, app = client_app
    project, ws = analyzed_project(client, app, video)
    transcript_revision = ws["project"]["transcript_revision"]
    created = client.post(
        f"/api/projects/{project}/sounds",
        json={"start_us": int(6.3 * S), "end_us": int(8.6 * S), "kind": "laugh", "note": "  riso  ao fundo "},
    )
    assert created.status_code == 201, created.text
    sound = created.json()
    assert sound["origin"] == "human" and sound["status"] == "confirmed" and sound["kind_label"] == "riso"
    assert sound["note"] == "riso ao fundo" and sound["method"] is None

    after = client.get(f"/api/projects/{project}").json()
    assert after["segments"] == ws["segments"]
    assert after["project"]["transcript_revision"] == transcript_revision

    srt = client.get(f"/api/projects/{project}/exports/transcript.srt").text
    assert "[riso]" not in srt and srt.count(" --> ") == 2
    with_sounds = client.get(
        f"/api/projects/{project}/exports/transcript.srt", params={"include_sounds": True}
    ).text
    assert with_sounds.count("[riso]") == 1 and with_sounds.count(" --> ") == 3
    assert with_sounds.count("Primeira fala.") == 1 and with_sounds.count("Segunda fala, hahaha.") == 1
    assert "00:00:06,300 --> 00:00:08,600\r\n[riso]" in with_sounds

    document = client.get(f"/api/projects/{project}/exports/storyboard.json").json()
    assert len(document["segments"]) == 2
    assert [s["kind"] for s in document["sound_annotations"]] == ["laugh"]
    markdown = client.get(f"/api/projects/{project}/exports/storyboard.md").text
    assert "## Sons anotados (fora das falas)" in markdown and "riso · conferida (marcado à mão)" in markdown

    # Regras: tipo obrigatório, intervalo dentro do vídeo, revisão esperada.
    bad = client.post(f"/api/projects/{project}/sounds", json={"start_us": 0, "end_us": S, "kind": "unknown"})
    assert bad.status_code == 422
    outside = client.post(f"/api/projects/{project}/sounds", json={"start_us": 8 * S, "end_us": 20 * S})
    assert outside.status_code == 422 and outside.json()["detail"]["code"] == "invalid_interval"
    conflict = client.patch(
        f"/api/sounds/{sound['id']}", json={"expected_revision": 9, "patch": {"kind": "music"}}
    )
    assert conflict.status_code == 409
    edited = client.patch(
        f"/api/sounds/{sound['id']}", json={"expected_revision": 1, "patch": {"kind": "music"}}
    )
    assert (
        edited.status_code == 200
        and edited.json()["kind_label"] == "música"
        and edited.json()["revision"] == 2
    )
    back = client.patch(
        f"/api/sounds/{sound['id']}", json={"expected_revision": 2, "patch": {"status": "suggested"}}
    )
    assert back.status_code == 422
    removed = client.delete(f"/api/sounds/{sound['id']}", params={"expected_revision": 2})
    assert removed.status_code == 204
    assert client.get(f"/api/projects/{project}/sounds").json() == []
    revisions = client.get(f"/api/sounds/{sound['id']}/revisions").json()
    assert [r["change_kind"] for r in revisions] == ["created", "edited", "deleted"]
    history = client.get(f"/api/projects/{project}/history").json()
    assert {"sound_annotation_created", "sound_annotation_edited", "sound_annotation_deleted"} <= {
        h["event_kind"] for h in history
    }


def test_sugestoes_da_analise_tem_origem_e_incerteza_e_esperam_conferencia(client_app, video: Path) -> None:
    client, app = client_app
    project, ws = analyzed_project(client, app, video)
    [run] = client.get(f"/api/projects/{project}/analyses").json()
    detail = client.get(f"/api/analyses/{run['id']}").json()
    assert any(p["kind"] == "sound_without_speech" for p in detail["points"])

    response = client.post(f"/api/analyses/{run['id']}/sounds/suggest")
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["created"] >= 2 and result["already_present"] == 0
    sounds = result["annotations"]
    assert {s["origin"] for s in sounds} == {"analysis"} and {s["status"] for s in sounds} == {"suggested"}
    for s in sounds:
        assert s["method"] and s["uncertainty"] and s["analysis_run_id"] == run["id"]
    unknown = next(s for s in sounds if s["kind"] == "unknown")
    assert unknown["start_us"] >= 6 * S and "não é identificado" in unknown["uncertainty"]
    laugh = next(s for s in sounds if s["kind"] == "laugh")
    assert "hahaha" in laugh["method"] and "Só o texto da transcrição" in laugh["uncertainty"]

    # Repetir não duplica; nada entrou nas falas nem no SRT.
    again = client.post(f"/api/analyses/{run['id']}/sounds/suggest").json()
    assert again["created"] == 0 and again["already_present"] == result["created"]
    assert client.get(f"/api/projects/{project}").json()["segments"] == ws["segments"]
    srt = client.get(f"/api/projects/{project}/exports/transcript.srt", params={"include_sounds": True}).text
    assert srt.count(" --> ") == 2  # sugestões não conferidas não entram nem quando os sons são pedidos

    # Confirmar exige escolher o tipo; descartar não apaga.
    refused = client.patch(
        f"/api/sounds/{unknown['id']}", json={"expected_revision": 1, "patch": {"status": "confirmed"}}
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "kind_required"
    confirmed = client.patch(
        f"/api/sounds/{unknown['id']}",
        json={"expected_revision": 1, "patch": {"status": "confirmed", "kind": "music"}},
    )
    assert confirmed.status_code == 200 and confirmed.json()["origin"] == "analysis"
    dismissed = client.patch(
        f"/api/sounds/{laugh['id']}", json={"expected_revision": 1, "patch": {"status": "dismissed"}}
    )
    assert dismissed.status_code == 200
    no_delete = client.delete(f"/api/sounds/{laugh['id']}", params={"expected_revision": 2})
    assert no_delete.status_code == 422 and no_delete.json()["detail"]["code"] == "dismiss_instead"

    srt = client.get(f"/api/projects/{project}/exports/transcript.srt", params={"include_sounds": True}).text
    assert srt.count("[música]") == 1 and "[riso]" not in srt

    sounds_report = client.get(f"/api/projects/{project}/analysis-report").json()["sounds"]
    assert sounds_report["suggestions_confirmed"] == 1 and sounds_report["suggestions_dismissed"] == 1
    assert sounds_report["by_kind"] == {"música": 1}
    markdown = client.get(f"/api/projects/{project}/exports/storyboard.md").text
    assert "Origem: Análise local do áudio" in markdown and "descartada(s)" in markdown
