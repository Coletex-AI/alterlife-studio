"""Fase 2, Tarefa 7: prévia e pacote CapCut da obra autoral. O som é o dos próprios clipes (onde a política libera),
não há áudio original; a prévia segue o padrão do Contrato 5 (prepare congelado, pedido velho recusado sem arquivo,
mudança durante a montagem vai ao histórico). A prévia dos projetos com vídeo continua como hoje (D-F2-4)."""

from __future__ import annotations

import io
import json
import re
import subprocess
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.assembly import AUTHORED_AUDIO_LABEL
from alterlife.exports.capcut import AUTHORED_AUDIO_NOTE
from alterlife.jobs import service as jobs
from alterlife.jobs.worker import Worker
from alterlife.projects.service import get_workspace
from alterlife.timeline import final_export
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import FFMPEG, needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, importar, linha, obra
from obra_autoral_apoio import cena
from test_biblioteca import png
from test_montagem import _approve_results
from test_prompts import piloto  # noqa: F401 - fixture (piloto com vídeo)

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


class Queda(BaseException):  # noqa: N818 - simula o processo do estúdio morrendo no meio
    pass


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def worker(db, store, settings):
    return Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)


def _obra_dois_blocos(client, db, store, tmp_path, *, segundo: bool = True):
    """Obra autoral sintética (agente, ensaio técnico): dois blocos de 3 s com tom de 0,2 a 2,0 s em cada clipe."""
    e = obra(db, store, lambda e: [cena(e, "A", 3), cena(e, "B", 3)])
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    if segundo:
        importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, [(0.2, 2.0)]))
    return e, b


def _politica(client, project_id, block_id, policy) -> None:
    r = client.put(f"/api/projects/{project_id}/timeline/blocks/{block_id}/audio", json={"policy": policy})
    assert r.status_code == 200, r.text


def _previa(client, project_id, body=None, status=202) -> dict:
    r = client.post(f"/api/projects/{project_id}/assembly/preview", json=body)
    assert r.status_code == status, r.text
    return r.json()


def _saida(client, project_id, kind="preview") -> dict | None:
    return next((o for o in linha(client, project_id)["outputs"] if o["kind"] == kind), None)


def _pasta(store, project_id) -> Path:
    return store.project_dir(project_id) / "montagem" / "previas"


def _arquivos(store, project_id) -> list[str]:
    folder = _pasta(store, project_id)
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _pico_db(path: Path, start: float, duration: float) -> float:
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-ss", f"{start}", "-t", f"{duration}", "-i", str(path),
         "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60, check=True,
    )  # fmt: skip
    found = re.search(r"max_volume: (-?[\d.]+|-inf) dB", run.stderr)
    assert found, run.stderr
    return float("-inf") if found.group(1) == "-inf" else float(found.group(1))


def _arquivo_da_saida(store, project_id, output: dict) -> Path:
    return _pasta(store, project_id) / output["file_name"]


# ---------------------------------------------------------------- prévia


def test_previa_autoral_usa_o_audio_dos_clipes_e_rotulo(client, db, store, worker, tmp_path) -> None:
    e, b = _obra_dois_blocos(client, db, store, tmp_path)
    _politica(client, e.project_id, b["c02"]["id"], "mute")
    started = _previa(client, e.project_id)
    assert worker.run_once() == started["job_id"]
    job = jobs.get_job(db, started["job_id"])
    assert job.status == "succeeded", job
    assert [s.step for s in job.steps] == ["prepare", "render", "register"]
    out = _saida(client, e.project_id)
    assert out["snapshot_sha256"] and out["current"] and out["audio_mode"] == "adaptation"
    assert "só áudio da adaptação" not in out["label"] and out["silent_blocks"] == [2]
    with db.read() as conn:
        manifest = json.loads(
            conn.execute("SELECT manifest_json FROM assembly_outputs WHERE id = ?", (out["id"],)).fetchone()[
                0
            ]
        )
    assert manifest["audio_label"] == AUTHORED_AUDIO_LABEL and manifest["original_audio_used"] is False
    path = _arquivo_da_saida(store, e.project_id, out)
    assert _pico_db(path, 0.4, 1.4) > -30  # tom do clipe do bloco 01 (preservar)
    assert _pico_db(path, 3.4, 1.4) < -60  # bloco 02 mudo: silêncio, mesmo com tom no clipe


def test_previa_autoral_recusa_modo_original(client, db, store, tmp_path) -> None:
    e, _ = _obra_dois_blocos(client, db, store, tmp_path)
    refused = _previa(client, e.project_id, {"audio_mode": "original"}, status=422)
    assert refused["detail"]["code"] == "audio_mode_mismatch"


def test_previa_autoral_recusa_insumo_trocado_antes_do_prepare(client, db, store, worker, tmp_path) -> None:
    """F2-I1 (reprodução do Codex): arquivo aprovado trocado no disco entre o pedido e o prepare."""
    from test_exportacao_final import resultado, trocar_antes_do_prepare

    e, _ = _obra_dois_blocos(client, db, store, tmp_path)
    started = _previa(client, e.project_id)
    before, approved, path = trocar_antes_do_prepare(db, store, e.project_id, tmp_path)
    worker.run_once()
    job = jobs.get_job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "input_changed")
    assert [s.step for s in job.steps] == ["prepare"]
    assert _arquivos(store, e.project_id) == [] and _saida(client, e.project_id) is None
    assert resultado(db, before["id"]) == before
    path.write_bytes(approved)
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    assert jobs.get_job(db, started["job_id"]).status == "succeeded"
    assert _saida(client, e.project_id)["current"] is True


def test_previa_autoral_pedido_velho_e_recusado_sem_arquivo(client, db, store, worker, tmp_path) -> None:
    e, b = _obra_dois_blocos(client, db, store, tmp_path)
    started = _previa(client, e.project_id)
    _politica(client, e.project_id, b["c01"]["id"], "mute")
    worker.run_once()
    job = jobs.get_job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "stale_snapshot")
    assert _arquivos(store, e.project_id) == [] and _saida(client, e.project_id) is None


def test_previa_autoral_mudanca_durante_vai_para_o_historico_com_os_insumos_usados(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, b = _obra_dois_blocos(client, db, store, tmp_path)
    started = _previa(client, e.project_id)
    real = final_export.render_montage

    def during(*a, **kw):
        _politica(client, e.project_id, b["c01"]["id"], "mute")
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    assert jobs.get_job(db, started["job_id"]).status == "succeeded"
    out = _saida(client, e.project_id)
    assert out["changed_during_render"] is True and out["current"] is False
    assert "mudou durante a montagem" in out["label"]
    with db.read() as conn:
        manifest = json.loads(
            conn.execute("SELECT manifest_json FROM assembly_outputs WHERE id = ?", (out["id"],)).fetchone()[
                0
            ]
        )
    assert manifest["snapshot"]["blocks"][0]["audio_policy"] == "preserve"  # o que foi montado
    assert _pico_db(_arquivo_da_saida(store, e.project_id, out), 0.4, 1.4) > -30


def test_previa_incompleta_verificada_e_baixavel_e_parcial_interrompido_nao(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _obra_dois_blocos(client, db, store, tmp_path, segundo=False)
    started = _previa(client, e.project_id, {"audio_mode": "adaptation"})

    def boom(*a, **kw):
        a[6].parent.mkdir(parents=True, exist_ok=True)
        a[6].write_bytes(b"parcial pela metade")
        raise Queda()

    monkeypatch.setattr(final_export, "render_montage", boom)
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    assert any(n.endswith(".parcial.mp4") for n in _arquivos(store, e.project_id))
    assert _saida(client, e.project_id) is None  # o parcial nunca é listado nem baixado
    worker.reconcile(now=datetime.now(UTC) + timedelta(minutes=10))
    assert jobs.get_job(db, started["job_id"]).status == "queued"  # passos locais: volta sozinho para a fila
    worker.run_once()
    preview = _saida(client, e.project_id)
    assert preview["label"].startswith("prévia incompleta") and preview["complete"] is False
    assert client.get(f"/api/assembly-outputs/{preview['id']}/file").status_code == 200
    assert not any(n.endswith(".parcial.mp4") for n in _arquivos(store, e.project_id))


def test_previa_dos_projetos_com_video_continua_como_hoje(client, db, store, worker, piloto) -> None:  # noqa: F811
    ws = get_workspace(db, store, piloto)
    first = min(ws.blocks, key=lambda b: b.position)
    _approve_results(client, db, store, piloto, {first.position: png(90, 160, (20, 140, 60))})
    started = _previa(client, piloto)
    worker.run_once()
    job = jobs.get_job(db, started["job_id"])
    assert job.status == "succeeded" and [s.step for s in job.steps] == ["render", "save"]
    out = _saida(client, piloto)
    assert out["snapshot_sha256"] is None and out["label"] == "prévia incompleta" and out["current"]
    assert out["file_name"].startswith("previa-incompleta-")


# ---------------------------------------------------------------- CapCut


def test_capcut_autoral_sem_audio_original_e_nota_e_confere_de_volta(client, db, store, tmp_path) -> None:
    e, b = _obra_dois_blocos(client, db, store, tmp_path)
    created = client.post(f"/api/projects/{e.project_id}/assembly/capcut")
    assert created.status_code == 201, created.text
    output = created.json()
    assert output["snapshot_sha256"] and output["current"]
    package = client.get(f"/api/assembly-outputs/{output['id']}/file").content
    archive = zipfile.ZipFile(io.BytesIO(package))
    names = set(archive.namelist())
    assert (
        "audio/audio-original.m4a" not in names and {"manifesto.json", "tempos.csv", "LEIA-ME.txt"} <= names
    )
    manifest = json.loads(archive.read("manifesto.json"))
    assert manifest["origin_kind"] == "autoral" and manifest["audio"]["note"] == AUTHORED_AUDIO_NOTE
    assert manifest["audio"]["packaged"] is None
    readme = archive.read("LEIA-ME.txt").decode("utf-8")
    assert "Não há áudio original (obra autoral)" in readme and "fala original inteira" not in readme
    assert "usar o áudio do clip" in archive.read("tempos.csv").decode("utf-8")
    url = f"/api/projects/{e.project_id}/assembly/capcut/verify"
    check = client.post(url, content=package).json()
    assert check["same_timeline"] and check["files_ok"] and check["differences"] == []
    _politica(client, e.project_id, b["c01"]["id"], "mute")
    assert _saida(client, e.project_id, "capcut")["current"] is False
    changed = client.post(url, content=package).json()
    assert changed["same_timeline"] is False and any("decisão de áudio" in d for d in changed["differences"])
