"""X03: identidade, recuperação única e refação de uma vista com fixtures reais de 12/10."""
from __future__ import annotations

import base64
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import ProjectCreate
from alterlife.library import gemini_web, vistas
from alterlife.projects.service import create_project
from test_biblioteca import png
from test_fila_flow import BASE
from test_gemini_vistas import setup as identity_setup
from test_gemini_web import deliver, nxt, sheet

FIX = Path(__file__).parent / "fixtures" / "gemini-identidade"
setup = identity_setup


def real(character, filename):
    return (FIX / character / filename).read_bytes()


CASES = [(folder.name, f.name) for folder in sorted(FIX.iterdir()) for f in sorted(folder.iterdir())
         if f.name not in ("01-frente.jpg", "02-folha.jpg", "referencia.jpg")]


@pytest.mark.parametrize("character,filename", CASES)
def test_identidade_real_separa_alegria_inconsistente_dos_controles(character, filename):
    view = filename.split("-", 1)[1].rsplit(".", 1)[0].removeprefix("folha-")
    ok, score = vistas.identidade_confere(real(character, "01-frente.jpg"), real(character, filename), view)
    divergent = character == "maracuja" and filename == "04-expressao-alegria.jpg"
    assert ok is not divergent
    assert score is not None


def test_sem_evidencia_nao_significa_identidade():
    assert vistas.identidade_confere(png(9, 16, (50, 50, 50)), png(8, 8, (60, 60, 60)), "close") == (False, None)


@pytest.mark.parametrize("character", ["maracuja", "valquiria"])
def test_recortes_novos_preservam_identidade_e_nao_invadem_metade_do_vao(character):
    image = real(character, "02-folha.jpg")
    decoded = vistas._decodificar(image)
    columns = vistas._dividir_nos_vales(decoded, vistas.colunas_das_figuras(decoded), 4)
    crops = vistas.recortar_folha(image)
    for i, crop in enumerate(crops):
        assert vistas.identidade_confere(real(character, "01-frente.jpg"), crop.png, crop.vista)[0]
        if i:
            boundary = (columns[i - 1][1] + columns[i][0]) // 2
            assert crop.caixa[0] >= boundary
            assert crops[i - 1].caixa[2] <= boundary
    # Nenhum pixel das regiões das figuras vizinhas entra na caixa.
    for i, crop in enumerate(crops):
        for j, (left, right) in enumerate(columns):
            if i != j:
                assert crop.caixa[2] <= left or crop.caixa[0] >= right


@pytest.mark.parametrize("recover", [False, True])
def test_identidade_retry_unico_anexa_frente_e_so_conclui_se_corrigida(setup, db, recover):
    client, ext = setup
    made = sheet(client, views=["frente", "expressao-alegria", "expressao-raiva"])
    front = real("maracuja", "01-frente.jpg")
    deliver(ext, nxt(ext)["task"], front)
    task = nxt(ext)["task"]
    bad = real("maracuja", "04-expressao-alegria.jpg")
    result = deliver(ext, task, bad).json()
    assert result["state"] == "retry" and result["candidate_id"] is None
    # A retentativa permanece na mesma conversa mesmo se atingir a renovação usual de 12 imagens.
    with db.transaction() as conn:
        conn.execute("UPDATE gemini_web_sheets SET conversation_images = 12 WHERE id = ?", (made["id"],))
    retry = nxt(ext)["task"]
    assert retry["id"] == task["id"] and retry["attempt"] == 2
    assert retry["conversation_url"] == task["conversation_url"]
    assert base64.b64decode(retry["references"][0]["data_base64"]) == front
    assert gemini_web.STRONGER_IDENTITY in retry["prompt"]
    replacement = real("maracuja", "05-expressao-raiva.jpg") if recover else bad
    result = deliver(ext, retry, replacement).json()
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    request = saved["requests"][1]
    assert request["identity_scores"]["expressao-alegria"] is not None
    assert client.get(request["image_url"]).content == replacement
    if recover:
        assert result["state"] == "done"
        final = deliver(ext, nxt(ext)["task"], real("maracuja", "06-expressao-susto.jpg")).json()
        assert final["candidate_id"]
    else:
        assert result["state"] == "review" and saved["candidate_id"] is None
        assert saved["requests"][2]["state"] == "cancelled"
        assert nxt(ext)["action"] == "wait"
        assert client.get("/api/candidatos").json()["candidates"] == []


def make_candidate(client, ext):
    made = sheet(client, views=["frente", "close", "expressao-raiva"])
    for filename in ("01-frente.jpg", "03-close.jpg", "05-expressao-raiva.jpg"):
        result = deliver(ext, nxt(ext)["task"], real("maracuja", filename)).json()
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    return made, candidate


@pytest.mark.parametrize("original_state", ["pending", "approved"])
def test_refazer_so_vista_preserva_ficha_original_e_outras_vistas(setup, settings, db, original_state):
    client, ext = setup
    made, original = make_candidate(client, ext)
    if original_state == "approved":
        project = create_project(db, ProjectCreate(name="Preservar original aprovado")).id
        answer = client.post(f"/api/candidatos/{original['id']}/aprovar", json={"project_id": project})
        assert answer.status_code == 200, answer.text
        original = answer.json()
    body = {"candidate_id": original["id"], "view": "expressao-raiva"}
    agent = TestClient(create_app(replace(settings, reviewer_kind="agent")), base_url=BASE)
    assert agent.post(gemini_web.REDO_VIEW_PATH, json=body).status_code == 422
    for invalid in ("frente", "folha", "perfil"):
        assert client.post(gemini_web.REDO_VIEW_PATH, json={**body, "view": invalid}).status_code == 422
    redo = client.post(gemini_web.REDO_VIEW_PATH, json=body)
    assert redo.status_code == 201, redo.text
    assert [r["view"] for r in redo.json()["requests"]] == ["expressao-raiva"]
    assert client.post(gemini_web.REDO_VIEW_PATH, json=body).status_code == 422
    task = nxt(ext)["task"]
    assert task["conversation_url"].endswith(made["id"])
    assert base64.b64decode(task["references"][0]["data_base64"]) == real("maracuja", "01-frente.jpg")
    result = deliver(ext, task, real("maracuja", "06-expressao-susto.jpg"), conversation=task["conversation_url"]).json()
    assert result["state"] == "done", result
    new = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert new["variation_of"] == original["id"] and new["state"] == "pending"
    old_hashes = {v["view"]: v["sha256"] for v in original["views"]}
    new_hashes = {v["view"]: v["sha256"] for v in new["views"]}
    assert set(new_hashes) == set(old_hashes)
    assert new_hashes["expressao-raiva"] != old_hashes["expressao-raiva"]
    for view in ("frente", "close"):
        assert new_hashes[view] == old_hashes[view]
    assert client.get(f"/api/candidatos/{original['id']}").json() == original
    assert nxt(ext)["action"] == "wait"


def test_folha_inconsistente_tambem_tem_trava_por_vista(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "folha"])
    deliver(ext, nxt(ext)["task"], real("maracuja", "01-frente.jpg"))
    # Folha de outra personagem: 4 figuras e poses válidas, identidade errada.
    task = nxt(ext)["task"]
    assert deliver(ext, task, real("valquiria", "02-folha.jpg")).json()["state"] == "retry"
    retry = nxt(ext)["task"]
    assert len(retry["references"]) == 1
    assert deliver(ext, retry, real("valquiria", "02-folha.jpg")).json()["state"] == "review"
    assert client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()["candidate_id"] is None
