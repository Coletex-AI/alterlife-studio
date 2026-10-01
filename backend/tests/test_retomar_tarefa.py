"""Pela tarefa inteira (job), com FFmpeg real e vTower/TVideo SIMULADOS nos contratos reais:

- o caso do relato de 885f8c4: uma mudança de cena perto do fim fazia o candidato "depois da mudança" cair no fim
  exclusivo do vídeo e o passo de frames falhava;
- retomar a MESMA tarefa depois de uma falha no passo de frames: download, registro, áudio, transcrição, leitura das
  imagens e blocos são reaproveitados (nada é baixado nem transcrito de novo);
- a tarefa de link mostra o projeto registrado (jobs.project_id ficava vazio).
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.analysis import visual
from alterlife.api.app import create_app
from alterlife.config import Settings
from alterlife.domain.errors import ToolFailed
from ferramentas_simuladas import CALLS_ENV, fake_tvideo_real, fake_vtower
from midia_sintetica import make_video, needs_ffmpeg

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg

SEGMENTS = [{"text": " Uma fala.", "start": 0.3, "end": 1.6}]


@pytest.fixture(scope="module")
def end_cut(tmp_path_factory) -> Path:
    """2,2 s a 30 fps: corte seco em 2,0 s e uma cena de 0,2 s no fim (66 quadros; último em 2,166667 s)."""
    return make_video(tmp_path_factory.mktemp("fim") / "corte-no-fim.mp4", [("grade", 2.0), ("barras", 0.2)],
                      audio=[(0.3, 1.6)])  # fmt: skip


def run(app) -> None:
    while app.state.worker.run_once() is not None:
        pass


def test_mudanca_perto_do_fim_nao_pede_o_fim_exclusivo(settings: Settings, end_cut: Path) -> None:
    app = create_app(settings)
    client = TestClient(app, base_url=BASE)
    response = client.post(
        "/api/imports/video",
        params={"arquivo": end_cut.name, "perfil": "nenhum"},
        content=end_cut.read_bytes(),
    )
    assert response.status_code == 201, response.text
    run(app)
    job = client.get(f"/api/jobs/{response.json()['job']['id']}").json()
    assert job["status"] == "succeeded", job
    detail = client.get(f"/api/analyses/{job['outputs']['analysis_id']}").json()
    times = [f["time_us"] for f in detail["frames"]]
    assert max(times) == 2_166_667  # o último quadro, não 2,2 s
    last = next(f for f in detail["frames"] if f["time_us"] == 2_166_667)
    assert (
        any(r.startswith("depois da mudança") for r in last["reasons"])
        and "último quadro do vídeo" in last["reasons"]
    )
    timeline = detail["visual"]["selection"]["frame_timeline"]
    assert timeline == {"first_us": 0, "last_us": 2_166_667, "rate": "30", "source": "quadros decodificados"}


def test_retomar_a_mesma_tarefa_sem_baixar_nem_transcrever_de_novo(
    settings: Settings, end_cut: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = tmp_path / "chamadas.txt"
    monkeypatch.setenv(CALLS_ENV, str(calls))
    configured = replace(
        settings,
        vtower_dir=fake_vtower(tmp_path / "vtower", source=end_cut, title="Bebê tomate (simulado)"),
        vtower_python=Path(sys.executable),
        tvideo_dir=fake_tvideo_real(tmp_path / "Tvideo", SEGMENTS),
        tvideo_python=Path(sys.executable),
    )
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)

    # 1.ª tentativa: o passo de frames falha (como no Windows com 885f8c4).
    real_extract = visual.extract_frames

    def broken(*args, **kwargs):
        raise ToolFailed("O FFmpeg não extraiu o frame de 2.200 s.", code="ffmpeg_failed")

    monkeypatch.setattr(visual, "extract_frames", broken)
    created = client.post("/api/imports/url", json={"url": "https://www.exemplo.com/v/bebe", "analysis": {}})
    assert created.status_code == 202, created.text
    job_id = created.json()["id"]
    run(app)
    failed = client.get(f"/api/jobs/{job_id}").json()
    assert failed["status"] == "failed" and "2.200 s" in failed["error_detail"]
    steps = {s["step"]: s for s in failed["steps"]}
    assert all(steps[name]["status"] == "done" for name in
               ("download", "register", "prepare", "audio", "transcribe", "scan", "blocks"))  # fmt: skip
    assert steps["frames"]["status"] == "failed"
    project_id = steps["register"]["output"]["project_id"]
    # A tarefa de link aponta para o projeto que ela registrou, e aparece na lista do projeto.
    assert failed["project_id"] == project_id
    listed = client.get("/api/jobs", params={"project_id": project_id}).json()
    assert [j["id"] for j in listed] == [job_id]
    assert calls.read_text(encoding="utf-8").split() == ["vtower", "tvideo"]

    # Depois de "atualizar" (a extração volta a funcionar): Retomar a MESMA tarefa.
    monkeypatch.setattr(visual, "extract_frames", real_extract)
    retried = client.post(f"/api/jobs/{job_id}/retry")
    assert retried.status_code == 200, retried.text
    assert retried.json()["id"] == job_id
    run(app)
    done = client.get(f"/api/jobs/{job_id}").json()
    assert done["status"] == "succeeded", done
    assert done["attempt"] == 2 and done["project_id"] == project_id
    assert calls.read_text(encoding="utf-8").split() == [
        "vtower",
        "tvideo",
    ]  # nada baixado nem transcrito de novo
    again = {s["step"]: s for s in done["steps"]}
    for name in ("download", "register", "prepare", "audio", "transcribe", "scan", "blocks"):
        assert again[name]["finished_at"] == steps[name]["finished_at"], name  # reaproveitados, não refeitos
    workspace = client.get(f"/api/projects/{project_id}").json()
    assert [s["text"] for s in workspace["segments"]] == ["Uma fala."]
    assert workspace["frames"] and max(f["time_us"] for f in workspace["frames"]) == 2_166_667
    with app.state.db.read() as conn:
        stored = conn.execute("SELECT project_id FROM jobs WHERE id = ?", (job_id,)).fetchone()["project_id"]
    assert stored == project_id
