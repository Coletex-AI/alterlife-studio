"""Montagem fina, Tarefa 7: pacote CapCut (continua pacote, não draft) e falas nos tempos montados (Contrato 6).

Sem ajuste, o pacote é o de hoje. Com ajuste, ``tempos.csv`` ganha entrada e ganho, o LEIA-ME diz como aplicar à mão,
o ``falas.srt`` sai nos tempos da montagem e a conferência de volta acusa entrada ou ganho diferentes."""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clipe_tom, importar, linha, obra
from obra_autoral_apoio import cena
from test_corte_fino_api import conferir, gravar

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg
HEADER = "ordem;bloco;arquivo;inicio_s;fim_s;usar_do_clip_s;falta_imagem_s;audio_do_clip;situacao"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _obra(client, db, store, tmp_path):
    e = obra(
        db,
        store,
        lambda e: [cena(e, "A", 6, [("Mãe, chegamos.", 1.0, 2.0)]), cena(e, "B", 4, [("Oi.", 1.0, 2.0)])],
    )
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe_tom(tmp_path, "a", 6.0, trechos=[(0.3, 5.7)]))
    importar(client, e.project_id, b["c02"]["id"], clipe_tom(tmp_path, "b", 4.0, trechos=[(0.3, 3.7)]))
    return e.project_id, b["c01"]["id"], b["c02"]["id"]


def _pacote(client, store, pid) -> tuple[zipfile.ZipFile, bytes]:
    r = client.post(f"/api/projects/{pid}/assembly/capcut")
    assert r.status_code == 201, r.text
    data = client.get(f"/api/assembly-outputs/{r.json()['id']}/file").content
    return zipfile.ZipFile(io.BytesIO(data)), data


def test_capcut_sem_ajuste_igual_ao_de_hoje(client, db, store, tmp_path) -> None:
    pid, _, _ = _obra(client, db, store, tmp_path)
    z, _ = _pacote(client, store, pid)
    csv = z.read("tempos.csv").decode("utf-8").splitlines()
    assert csv[0] == HEADER
    manifest = json.loads(z.read("manifesto.json"))
    assert all("gain_tenths_db" not in c and "edit_id" not in c for c in manifest["clips"])
    assert "entrada_do_clip_s" not in z.read("LEIA-ME.txt").decode("utf-8")
    srt = z.read("falas.srt").decode("utf-8")
    assert "00:00:01,000 --> 00:00:02,000" in srt and "00:00:07,000 --> 00:00:08,000" in srt


def test_capcut_com_ajuste_leva_entrada_saida_e_ganho_e_srt_montado(client, db, store, tmp_path) -> None:
    pid, c1, _ = _obra(client, db, store, tmp_path)
    c = conferir(client, pid, c1, 400_000, 4_700_000, -3.0)
    gravar(client, pid, c1, c, i=400_000, o=4_700_000, g=-3.0, note="ouvi")
    z, _ = _pacote(client, store, pid)
    csv = z.read("tempos.csv").decode("utf-8").splitlines()
    assert csv[0] == HEADER + ";entrada_do_clip_s;ganho_db"
    row = csv[1].split(";")
    assert row[3:6] == ["0,00", "4,30", "4,70"] and row[-2:] == ["0,40", "-3,0"]
    manifest = json.loads(z.read("manifesto.json"))
    entry = manifest["clips"][0]
    assert (entry["source_in_us"], entry["source_out_us"], entry["gain_tenths_db"]) == (
        400_000,
        4_700_000,
        -30,
    )
    assert entry["edit_id"] and manifest["duration_us"] == 4_300_000 + 4 * S
    readme = z.read("LEIA-ME.txt").decode("utf-8")
    assert (
        "entrada_do_clip_s" in readme
        and "ganho_db" in readme
        and "NÃO É UM PROJETO (DRAFT) DO CAPCUT" in readme
    )
    srt = z.read("falas.srt").decode("utf-8")
    # c01: 1,0–2,0 s na cena, com entrada em 0,4 s → 0,6–1,6 s; c02 começa em 4,3 s → 5,3–6,3 s
    assert "00:00:00,600 --> 00:00:01,600" in srt and "00:00:05,300 --> 00:00:06,300" in srt
    # arquivos de mídia continuam os aprovados, inteiros
    with db.read() as conn:
        sha = conn.execute("SELECT result_sha256 FROM timeline_clip_edits").fetchone()[0]
    assert entry["file_sha256"] == sha


def test_conferir_pacote_acusa_entrada_ou_ganho_diferentes(client, db, store, tmp_path) -> None:
    pid, c1, _ = _obra(client, db, store, tmp_path)
    gravar(client, pid, c1, conferir(client, pid, c1, 400_000, 4_700_000, -3.0), i=400_000, o=4_700_000, g=-3.0,
           note="ouvi")  # fmt: skip
    _, data = _pacote(client, store, pid)
    check = client.post(f"/api/projects/{pid}/assembly/capcut/verify", content=data,
                        headers={"content-type": "application/zip"}).json()  # fmt: skip
    assert check["same_timeline"], check
    gravar(client, pid, c1, conferir(client, pid, c1, 400_000, 4_700_000, -6.0), i=400_000, o=4_700_000, g=-6.0,
           note="ouvi")  # fmt: skip
    check = client.post(f"/api/projects/{pid}/assembly/capcut/verify", content=data,
                        headers={"content-type": "application/zip"}).json()  # fmt: skip
    assert not check["same_timeline"] and any("ganho" in d for d in check["differences"])
    gravar(
        client, pid, c1, conferir(client, pid, c1, 0, 4_700_000, -3.0), i=0, o=4_700_000, g=-3.0, note="ouvi"
    )
    check = client.post(f"/api/projects/{pid}/assembly/capcut/verify", content=data,
                        headers={"content-type": "application/zip"}).json()  # fmt: skip
    assert any("trecho usado" in d for d in check["differences"])
    _ = linha
