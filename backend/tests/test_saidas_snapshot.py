"""Fase 2, Tarefa 4: snapshot de validade e as três categorias de final (Contrato 3; MF3).

- Obra autoral: marcar como final grava o snapshot; retirar uma aprovação, mudar política, decisão, ordem ou duração
  a desatualiza; marcar exige confirmar as emendas novas.
- Projeto com vídeo: a marcação anterior à 0034 aparece como hoje, mas nunca libera um MP4 novo; a marcação nova
  segue o snapshot; o modo de áudio tem de ser o da marcação."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision, SubjectType
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import record_decision
from alterlife.timeline import outputs as assembly
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clipe, decidir_bloco, importar, linha, nova_revisao, obra
from obra_autoral_apoio import cena
from test_biblioteca import png
from test_montagem import _approve_results
from test_prompts import piloto  # noqa: F401 - fixture (piloto com vídeo)

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _marcar(client, project_id, *, juncoes=(), mode=None, status=201) -> dict:
    t = linha(client, project_id)
    body = {"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": list(juncoes)}
    if mode:
        body["audio_mode"] = mode
    r = client.post(f"/api/projects/{project_id}/assembly/final", json=body)
    assert r.status_code == status, r.text
    return r.json()


def _final(client, project_id) -> dict:
    return linha(client, project_id)["final"]


def _revogar_uma_fala(db, store, project_id) -> None:
    seg = get_workspace(db, store, project_id).segments[0]
    record_decision(
        db, SubjectType.TRANSCRIPT_SEGMENT, seg.id, seg.revision, Decision.REVOKED, "Revisor de teste"
    )


# ---------------------------------------------------------------- obra autoral


def _obra_completa(client, db, store, tmp_path):
    e = obra(db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 4)])
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    assert linha(client, e.project_id)["complete"]
    return e, b


@needs_ffmpeg
def test_retirar_aprovacao_de_fala_desatualiza_o_final_autoral(client, db, store, tmp_path: Path) -> None:
    e, _ = _obra_completa(client, db, store, tmp_path)
    final = _marcar(client, e.project_id)
    assert final["final_kind"] == "marcacao_nova" and final["snapshot_sha256"] and final["current"]
    assert final["audio_mode"] == "adaptation" and final["actor_kind"] in ("human", "agent")
    assert final["provisional_blocks"] == [1, 2]  # D-F2-3: uso provisório identificado
    _revogar_uma_fala(db, store, e.project_id)
    assert _final(client, e.project_id)["current"] is False


@needs_ffmpeg
@pytest.mark.parametrize("mudanca", ["politica", "decisao", "ordem", "duracao"])
def test_trocar_politica_ordem_duracao_ou_decisao_desatualiza(client, db, store, tmp_path, mudanca) -> None:
    e, b = _obra_completa(client, db, store, tmp_path)
    _marcar(client, e.project_id)
    if mudanca == "politica":
        r = client.put(
            f"/api/projects/{e.project_id}/timeline/blocks/{b['c01']['id']}/audio", json={"policy": "mute"}
        )
        assert r.status_code == 200, r.text
    elif mudanca == "decisao":
        decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_black")
    elif mudanca == "ordem":
        nova_revisao(db, e, lambda s: [s[1], s[0]])
    else:

        def mudar(s):
            s[0]["planned_duration_us"] = 4 * S

        nova_revisao(db, e, mudar)
    assert _final(client, e.project_id)["current"] is False


@needs_ffmpeg
def test_marcar_final_exige_confirmar_as_emendas_novas(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 3), cena(e, "B", 3)])
    b = blocos(db, e.project_id)
    for key in ("c01", "c02"):
        importar(client, e.project_id, b[key]["id"], clipe(tmp_path, key, 3.0, [(0.2, 2.0)]))
    nova_revisao(db, e, lambda s: [s[1], s[0]])
    t = linha(client, e.project_id)
    keys = [j["key"] for j in t["new_junctions"]]
    assert keys == ["c02>c01"]
    refused = _marcar(client, e.project_id, status=422)
    assert refused["detail"]["code"] == "junctions_not_confirmed"
    final = _marcar(client, e.project_id, juncoes=keys)
    with_doc = client.get(f"/api/projects/{e.project_id}/timeline").json()["final"]
    assert final["current"] and with_doc["id"] == final["id"]


# ---------------------------------------------------------------- MF3, projeto com vídeo


def _piloto_completo(client, db, store, project) -> dict:
    ws = get_workspace(db, store, project)
    _approve_results(
        client, db, store, project, {b.position: png(9, 16, (b.position * 20, 80, 120)) for b in ws.blocks}
    )
    for segment in ws.segments:
        record_decision(
            db, SubjectType.TRANSCRIPT_SEGMENT, segment.id, segment.revision, Decision.APPROVED, "Coletex"
        )
    t = linha(client, project)
    assert t["final_blockers"] == []
    return t


def _marcacao_antiga(db, project, t) -> str:
    """Linha ``final`` como as gravadas antes da 0034 (sem snapshot), com o hash e as falas de agora."""
    output_id = str(uuid.uuid4())
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, "
            "relative_path, sha256, size_bytes, job_id, actor, created_at) "
            "VALUES (?, ?, 'final', 1, ?, ?, NULL, NULL, NULL, NULL, 'Coletex', '2026-10-04T12:00:00.000Z')",
            (output_id, project, t["timeline_sha256"],
             json.dumps({"file_name": None, "clips": [], "speech_sha256": t["speech_sha256"]})),
        )  # fmt: skip
    return output_id


def test_marcacao_antiga_aparece_como_hoje_e_nao_libera_mp4(client, db, store, piloto) -> None:  # noqa: F811
    t = _piloto_completo(client, db, store, piloto)
    legacy = _marcacao_antiga(db, piloto, t)
    final = _final(client, piloto)
    assert final["id"] == legacy and final["final_kind"] == "marcacao_antiga" and final["current"]
    assert "marcação anterior" in final["label"]
    _revogar_uma_fala(db, store, piloto)
    assert _final(client, piloto)["current"] is True  # regra antiga preservada: não vê a aprovação retirada
    elig = assembly.export_eligibility(db, store, piloto, "original")
    assert (elig.ok, elig.code) == (False, "final_mark_legacy")


def test_marcacao_nova_e_desatualizada_ao_retirar_aprovacao(client, db, store, piloto) -> None:  # noqa: F811
    _piloto_completo(client, db, store, piloto)
    final = _marcar(client, piloto)
    assert final["final_kind"] == "marcacao_nova" and final["current"] and final["label"] == "montagem final"
    _revogar_uma_fala(db, store, piloto)
    assert _final(client, piloto)["current"] is False
    elig = assembly.export_eligibility(db, store, piloto, "original")
    assert (elig.ok, elig.code) == (False, "stale_snapshot")


def test_controle_sem_mudancas_libera_exportacao(client, db, store, piloto) -> None:  # noqa: F811
    _piloto_completo(client, db, store, piloto)
    final = _marcar(client, piloto)
    elig = assembly.export_eligibility(db, store, piloto, "original")
    assert elig.ok and elig.final_id == final["id"]


def test_modo_de_audio_diferente_da_marcacao_e_recusado(client, db, store, piloto) -> None:  # noqa: F811
    _piloto_completo(client, db, store, piloto)
    _marcar(client, piloto)  # original (padrão do projeto com vídeo)
    elig = assembly.export_eligibility(db, store, piloto, "adaptation")
    assert (elig.ok, elig.code) == (False, "audio_mode_mismatch")


def test_argumentos_e_hash_antigos_preservados_nao_liberam_operacao_nova(client, db, store, piloto) -> None:  # noqa: F811
    t = _piloto_completo(client, db, store, piloto)
    _marcacao_antiga(db, piloto, t)
    again = linha(client, piloto)
    assert again["timeline_sha256"] == t["timeline_sha256"]  # o hash da linha do tempo não mudou
    elig = assembly.export_eligibility(db, store, piloto, "original")
    assert (elig.ok, elig.code) == (False, "final_mark_legacy")


def test_sem_marcacao_nao_libera(client, db, store, piloto) -> None:  # noqa: F811
    _piloto_completo(client, db, store, piloto)
    assert assembly.export_eligibility(db, store, piloto, "original").code == "not_final"
