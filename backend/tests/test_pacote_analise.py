"""Pacote de análise para o Claude sem MCP (rodada 2, entrega 2.3): exportar as cenas escolhidas com versões e
evidências, importar a resposta como proposta revisável, recusar referência fora do pacote ou de outro projeto,
avisar resposta baseada em versão antiga e não duplicar na reimportação."""

from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import BlockPatch
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import update_block
from test_propostas import piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
OCTET = {"content-type": "application/octet-stream"}


def _export(client, project_id, block_ids):
    response = client.post(f"/api/projects/{project_id}/analysis-packages", json={"block_ids": block_ids})
    assert response.status_code == 201, response.text
    package = response.json()
    raw = client.get(f"/api/analysis-packages/{package['id']}/package.zip")
    assert raw.status_code == 200 and package["file_name"] in raw.headers["content-disposition"]
    return package, zipfile.ZipFile(io.BytesIO(raw.content))


def _answer(archive, **over):
    """Resposta do Claude feita só com o pacote: o modelo, com evidência tirada dos arquivos."""
    doc = json.loads(archive.read("resposta-modelo.json"))
    blocks = json.loads(archive.read("blocos.json"))
    b0 = blocks[0]
    doc["agent"] = "Claude (teste do pacote)"
    doc["blocks"] = [
        {
            "block_id": b0["block_id"],
            "title": "O cartaz e a semelhança",
            "setting": {
                "text": "Rua de terra.",
                "basis": "observado",
                "evidence": {"frame_ids": [b0["frame_ids"][0]]},
            },
            "dialogue": [
                {
                    "segment_id": b0["segment_ids"][0],
                    "speaker": None,
                    "basis": "inferido",
                    "confidence": "baixa",
                }
            ],
        }
    ]
    doc["skipped_blocks"] = [
        {"block_id": b["block_id"], "reason": "Frames escuros demais."} for b in blocks[1:2]
    ]
    doc.update(over)
    return doc


def _import(client, project_id, doc):
    return client.post(
        f"/api/projects/{project_id}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    )


def test_pacote_tem_projeto_versoes_evidencias_e_instrucoes(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    chosen = [ws.blocks[2].id, ws.blocks[0].id, ws.blocks[1].id]  # ordem da escolha não importa
    package, archive = _export(client, piloto, chosen)
    names = set(archive.namelist())
    for name in ("LEIA-ME.txt", "INSTRUCOES-PARA-O-CLAUDE.md", "pacote.json", "blocos.json", "transcricao.txt",
                 "transcricao.json", "biblioteca.json", "leituras-existentes.json", "contexto.json",
                 "resposta-modelo.json", "esquema-resposta.json"):  # fmt: skip
        assert name in names
    manifest = json.loads(archive.read("pacote.json"))
    assert manifest["project"]["id"] == piloto and manifest["package_id"] == package["id"]
    assert [c["position"] for c in manifest["chosen"]] == [1, 2, 3] == package["positions"]
    assert set(manifest["versions"]["blocks"]) == set(chosen)
    assert all(f["file"] in names for f in manifest["frames"]) and package["frames"] == len(
        manifest["frames"]
    )
    blocks = json.loads(archive.read("blocos.json"))
    assert all(len(b["frame_ids"]) <= 8 for b in blocks) and blocks[0]["next_block"]["position"] == 2
    template = json.loads(archive.read("resposta-modelo.json"))
    assert template["project_id"] == piloto and template["package_id"] == package["id"]
    instructions = archive.read("INSTRUCOES-PARA-O-CLAUDE.md").decode("utf-8")
    assert (
        "Não invente" in instructions and "skipped_blocks" in instructions and package["code"] in instructions
    )
    # A foto não muda: o zip baixado de novo é igual.
    again = client.get(f"/api/analysis-packages/{package['id']}/package.zip").content
    assert zipfile.ZipFile(io.BytesIO(again)).read("blocos.json") == archive.read("blocos.json")
    history = client.get(f"/api/projects/{piloto}/history?limit=5").json()
    assert history[0]["event_kind"] == "analysis_package_exported"


def test_resposta_vira_proposta_com_cobertura_e_nao_duplica(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    package, archive = _export(client, piloto, [b.id for b in ws.blocks[:3]])
    doc = _answer(archive)
    first = _import(client, piloto, doc)
    assert first.status_code == 201, first.text
    proposal = first.json()["proposal"]
    assert proposal["status"] == "pending" and proposal["package_code"] == package["code"]
    assert proposal["agent"] == "Claude (teste do pacote)" and proposal["version_warnings"] == []
    cov = proposal["package_coverage"]
    assert cov["read"] == [1] and cov["skipped"] == [{"position": 2, "reason": "Frames escuros demais."}]
    assert cov["no_answer"] == [3]
    assert any("Cobertura do pacote" in w and "sem resposta: 03" in w for w in proposal["warnings"])
    again = _import(client, piloto, doc)
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["proposal"]["id"] == proposal["id"]
    listed = client.get(f"/api/projects/{piloto}/analysis-packages").json()
    assert [r["proposal_id"] for r in listed[0]["responses"]] == [proposal["id"]]
    # Nada foi aplicado: a cena continua sem leitura aceita.
    view = client.get(f"/api/projects/{piloto}/narrative").json()
    assert view["blocks"][0]["reading"] is None


def test_recusa_referencia_fora_do_pacote_e_outro_projeto(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    package, archive = _export(client, piloto, [ws.blocks[0].id])
    outside = ws.blocks[5]
    frame_out = next(f for f in ws.frames if outside.source_start_us <= f.time_us < outside.source_end_us)
    seg_out = next(s for s in ws.segments if outside.id in s.block_ids)
    cases = {
        "block_not_in_package": _answer(
            archive, blocks=[{"block_id": outside.id, "title": "Fora"}], skipped_blocks=[]
        ),
        "invalid_evidence": None,
        "unknown_package": _answer(archive, package_id="00000000-0000-4000-8000-000000000000"),
        "other_project": _answer(archive, project_id="11111111-1111-4111-8111-111111111111"),
    }
    bad_frame = _answer(archive)
    bad_frame["blocks"][0]["setting"]["evidence"]["frame_ids"] = [frame_out.id]
    bad_frame["blocks"][0]["dialogue"][0]["segment_id"] = seg_out.id
    cases["invalid_evidence"] = bad_frame
    for code, doc in cases.items():
        response = _import(client, piloto, doc)
        assert response.status_code == 422, (code, response.text)
        assert response.json()["detail"]["code"] == code
    problems = _import(client, piloto, bad_frame).json()["detail"]["problems"]
    assert any(f"não estava no pacote {package['code']}" in p for p in problems)
    assert client.get(f"/api/projects/{piloto}/narrative").json()["proposals"] == []


def test_resposta_de_versao_antiga_e_sinalizada(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b0 = ws.blocks[0]
    package, archive = _export(client, piloto, [b0.id, ws.blocks[1].id])
    update_block(db, b0.id, b0.revision, BlockPatch(title="Título mudado depois do pacote"), actor="Coletex")
    listed = client.get(f"/api/projects/{piloto}/analysis-packages").json()[0]
    assert listed["changed_since"] == [f"a cena 01 mudou (revisão {b0.revision} → {b0.revision + 1})"]
    proposal = _import(client, piloto, _answer(archive)).json()["proposal"]
    assert proposal["status"] == "pending"
    assert f"a cena 01 mudou (revisão {b0.revision} → {b0.revision + 1})" in proposal["version_warnings"]
    history = client.get(f"/api/projects/{piloto}/history?limit=5").json()
    received = next(e for e in history if e["event_kind"] == "narrative_proposal_received")
    assert received["details"]["package_id"] == package["id"] and received["details"]["version_warnings"]


def test_documento_antigo_sem_pacote_mantem_a_mesma_impressao(settings, db, store, piloto):  # noqa: F811
    from alterlife.domain.narrative import NarrativeReadingDoc

    ws = get_workspace(db, store, piloto)
    doc = NarrativeReadingDoc.model_validate(
        {"project_id": piloto, "agent": "x", "blocks": [{"block_id": ws.blocks[0].id, "title": "t"}]}
    )
    old_canonical = doc.model_dump_json(exclude={"package_id", "skipped_blocks"})
    client = TestClient(create_app(settings), base_url=BASE)
    first = client.post(
        f"/api/projects/{piloto}/narrative/proposals", content=old_canonical.encode(), headers=OCTET
    )
    assert first.status_code == 201
    import hashlib

    with db.read() as conn:
        stored = conn.execute("SELECT fingerprint FROM narrative_proposals").fetchone()["fingerprint"]
    assert stored == hashlib.sha256(old_canonical.encode("utf-8")).hexdigest()
