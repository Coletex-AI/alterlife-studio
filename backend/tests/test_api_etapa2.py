"""API da etapa 2: biblioteca, imagens, elenco, prompts, propostas de agente e pacote para o agente."""

from __future__ import annotations

import io
import json
import zipfile
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import MAX_UPLOAD_BODY_BYTES, create_app
from alterlife.library.images import MAX_REFERENCE_IMAGE_BYTES
from test_biblioteca import png

BASE = "http://127.0.0.1:8742"
ESSENCIAIS = {"camera": "Plano médio, câmera parada na altura dos olhos.", "style": "Animação 3D suave."}


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def piloto(client):
    package = client.get("/api/packages").json()[0]
    response = client.post("/api/imports/pilot", json={"package_id": package["package_id"], "mode": "link"})
    assert response.status_code == 201, response.text
    project_id = response.json()["project_id"]
    return project_id, client.get(f"/api/projects/{project_id}").json()


def _upload(client, project_id, data, name="retrato 6 verde.png"):
    return client.post(
        f"/api/projects/{project_id}/library/uploads",
        content=data,
        headers={"Content-Type": "application/octet-stream", "X-Nome-Arquivo": quote(name)},
    )


def _decidir(client, subject_type, subject_id, revision, decision="approved"):
    return client.post(
        "/api/approvals",
        json={
            "subject_type": subject_type,
            "subject_id": subject_id,
            "subject_revision": revision,
            "decision": decision,
        },
    )


def _personagem(client, project_id, name="6 verde", identity="Boneco verde, olhos grandes."):
    response = client.post(
        f"/api/projects/{project_id}/library/entities",
        json={"kind": "character", "name": name, "identity_spec": identity, "style_spec": "3D suave."},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _entrada(client, project_id, block_id):
    board = client.get(f"/api/projects/{project_id}/prompts").json()
    return next(e for e in board["entries"] if e["block_id"] == block_id)


def _versoes_do_bloco(entry):
    return [
        {
            "entity_id": m["entity_id"],
            "entity_revision": m["entity_revision"],
            "variant_id": m["variant_id"],
            "variant_revision": m["variant_revision"],
        }
        for m in entry["cast"]
    ]


# ------------------------------------------------------------------ contrato


def test_openapi_documenta_biblioteca_prompts_e_corpos_brutos(client):
    spec = client.get("/openapi.json").json()
    operations = {op["operationId"] for path in spec["paths"].values() for op in path.values()}
    assert {
        "get_library",
        "create_entity",
        "add_entity_variant",
        "upload_reference_image",
        "attach_reference",
        "set_block_cast",
        "list_pilot_suggestions",
        "apply_pilot_suggestions",
        "list_prompts",
        "create_prompt",
        "update_prompt",
        "refresh_prompt",
        "import_prompt_proposal",
        "accept_prompt_proposal",
        "discard_prompt_proposal",
        "export_prompt_package",
    } <= operations
    upload = spec["paths"]["/api/projects/{project_id}/library/uploads"]["post"]
    assert set(upload["requestBody"]["content"]) == {"image/png", "image/jpeg", "image/webp"}
    assert "413" in upload["responses"]
    proposal = spec["paths"]["/api/projects/{project_id}/prompt-proposals"]["post"]
    assert "application/json" in proposal["requestBody"]["content"]
    subjects = spec["components"]["schemas"]["SubjectType"]["enum"]
    assert {"library_entity", "library_variant", "library_reference", "prompt"} <= set(subjects)
    assert "409" in spec["paths"]["/api/prompts/{prompt_id}"]["patch"]["responses"]


# ------------------------------------------------------------------ biblioteca


def test_biblioteca_pela_api_com_revisao_esperada_e_null_recusado(client, piloto):
    project_id, _ = piloto
    vazia = client.get(f"/api/projects/{project_id}/library").json()
    assert vazia["entities"] == [] and vazia["suggestions_available"] is True
    item = _personagem(client, project_id)
    assert item["revision"] == 1 and item["review"]["state"] == "draft" and item["origin"] == "user"
    editado = client.patch(
        f"/api/library/entities/{item['id']}",
        json={"expected_revision": 1, "patch": {"identity_spec": "Boneco verde de feltro."}},
    )
    assert editado.status_code == 200 and editado.json()["revision"] == 2
    conflito = client.patch(
        f"/api/library/entities/{item['id']}", json={"expected_revision": 1, "patch": {"name": "Outro"}}
    )
    assert conflito.status_code == 409 and conflito.json()["detail"]["code"] == "revision_conflict"
    nulo = client.patch(
        f"/api/library/entities/{item['id']}", json={"expected_revision": 2, "patch": {"name": None}}
    )
    assert nulo.status_code == 422
    estranho = client.patch(
        f"/api/library/entities/{item['id']}", json={"expected_revision": 2, "patch": {"cor": "verde"}}
    )
    assert estranho.status_code == 422
    assert client.get(f"/api/library/entities/{item['id']}").json()["name"] == "6 verde"

    variante = client.post(
        f"/api/library/entities/{item['id']}/variants", json={"name": "Depois", "variant_spec": "Sem óculos."}
    )
    assert variante.status_code == 201 and variante.json()["revision"] == 1
    repetida = client.post(
        f"/api/library/entities/{item['id']}/variants", json={"name": "depois", "variant_spec": "x"}
    )
    assert repetida.status_code == 422 and repetida.json()["detail"]["code"] == "variant_exists"

    revisoes = client.get(f"/api/library/entities/{item['id']}/revisions").json()
    assert [r["revision"] for r in revisoes] == [2, 1]
    removido = client.delete(f"/api/library/entities/{item['id']}?expected_revision=2")
    assert removido.status_code == 204
    assert client.get(f"/api/library/entities/{item['id']}").status_code == 404
    assert client.get(f"/api/projects/{project_id}/library").json()["entities"] == []
    # O histórico do item removido continua consultável.
    assert len(client.get(f"/api/library/entities/{item['id']}/revisions").json()) == 3


def test_upload_por_corpo_bruto_dedup_e_imagem_servida_por_id(client, piloto):
    project_id, _ = piloto
    data = png(8, 6)
    primeiro = _upload(client, project_id, data)
    assert primeiro.status_code == 201, primeiro.text
    asset = primeiro.json()["asset"]
    assert primeiro.json()["created"] is True
    assert asset["original_name"] == "retrato 6 verde.png"
    assert (asset["width"], asset["height"], asset["mime_type"]) == (8, 6, "image/png")
    assert asset["kind"] == "reference_image" and asset["availability"] == "available"
    de_novo = _upload(client, project_id, data, name="outro nome.png")
    assert de_novo.status_code == 200 and de_novo.json()["created"] is False
    assert de_novo.json()["asset"]["id"] == asset["id"]
    servida = client.get(f"/api/assets/{asset['id']}/content")
    assert servida.status_code == 200 and servida.content == data
    assert servida.headers["content-type"] == "image/png"
    assert servida.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    "conteudo",
    [
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"<!doctype html><html><body>oi</body></html>",
        b"GIF89a\x01\x00\x01\x00",
        b"",
    ],
    ids=["svg", "html", "gif", "vazio"],
)
def test_upload_recusa_tipos_nao_suportados(client, piloto, conteudo):
    project_id, _ = piloto
    response = _upload(client, project_id, conteudo, name="x.png")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_image"
    assert client.get(f"/api/projects/{project_id}/library").json()["entities"] == []


def test_upload_grande_demais_e_limite_json_continua(client, piloto):
    project_id, _ = piloto
    # Até o limite do corpo, o endpoint lê e recusa pelo tamanho da imagem.
    pouco_acima = png() + b"\x00" * (MAX_REFERENCE_IMAGE_BYTES + 1 - len(png()))
    response = _upload(client, project_id, pouco_acima)
    assert response.status_code == 413 and response.json()["detail"]["code"] == "image_too_large"
    # Acima do limite do corpo, o guarda recusa antes de ler.
    muito_acima = b"\x00" * (MAX_UPLOAD_BODY_BYTES + 1)
    response = _upload(client, project_id, muito_acima)
    assert response.status_code == 413 and response.json()["detail"]["code"] == "body_too_large"
    # O limite maior vale só para o upload; os outros endpoints seguem com 2 MB.
    grande = client.post(
        f"/api/projects/{project_id}/library/entities",
        content=json.dumps({"kind": "prop", "name": "x", "notes": "a" * (3 * 1024 * 1024)}),
        headers={"Content-Type": "application/json"},
    )
    assert grande.status_code == 413 and grande.json()["detail"]["code"] == "body_too_large"


def test_origem_estranha_nao_carrega_imagem_nem_proposta(client, piloto):
    project_id, _ = piloto
    upload = client.post(
        f"/api/projects/{project_id}/library/uploads",
        content=png(),
        headers={"Origin": "http://evil.example"},
    )
    assert upload.status_code == 403
    proposta = client.post(
        f"/api/projects/{project_id}/prompt-proposals",
        content=b"{}",
        headers={"Origin": "http://evil.example", "Content-Type": "application/json"},
    )
    assert proposta.status_code == 403


def test_referencia_aprovacao_e_troca_de_imagem(client, piloto):
    project_id, _ = piloto
    item = _personagem(client, project_id)
    asset = _upload(client, project_id, png()).json()["asset"]
    ref = client.post(
        f"/api/library/entities/{item['id']}/references", json={"asset_id": asset["id"], "caption": "Frente"}
    )
    assert ref.status_code == 201, ref.text
    ref = ref.json()
    assert ref["review"]["state"] == "draft" and ref["variant_id"] is None
    repetida = client.post(f"/api/library/entities/{item['id']}/references", json={"asset_id": asset["id"]})
    assert repetida.status_code == 422 and repetida.json()["detail"]["code"] == "reference_exists"
    # Um frame observado do vídeo original não vira imagem da adaptação.
    frame_id = client.get(f"/api/projects/{project_id}").json()["frames"][0]["id"]
    frame = client.post(f"/api/library/entities/{item['id']}/references", json={"asset_id": frame_id})
    assert frame.status_code == 422 and frame.json()["detail"]["code"] == "not_a_reference_image"

    aprovada = _decidir(client, "library_reference", ref["id"], 1)
    assert aprovada.status_code == 200 and aprovada.json()["review"]["state"] == "approved"
    outra = _upload(client, project_id, png(color=(10, 200, 10))).json()["asset"]
    trocada = client.patch(
        f"/api/library/references/{ref['id']}",
        json={"expected_revision": 1, "patch": {"asset_id": outra["id"]}},
    )
    assert trocada.status_code == 200
    assert trocada.json()["revision"] == 2 and trocada.json()["review"]["state"] == "stale"
    revisoes = client.get(f"/api/library/references/{ref['id']}/revisions").json()
    assert [r["change_kind"] for r in revisoes] == ["replaced", "attached"]
    assert client.delete(f"/api/library/references/{ref['id']}?expected_revision=1").status_code == 409
    assert client.delete(f"/api/library/references/{ref['id']}?expected_revision=2").status_code == 204


def test_aprovacoes_da_biblioteca_pela_api_conferem_pre_requisitos(client, piloto):
    project_id, _ = piloto
    vazio = client.post(
        f"/api/projects/{project_id}/library/entities", json={"kind": "setting", "name": "Cozinha"}
    ).json()
    sem_identidade = _decidir(client, "library_entity", vazio["id"], 1)
    assert sem_identidade.status_code == 422
    assert sem_identidade.json()["detail"]["code"] == "identity_missing"
    item = _personagem(client, project_id)
    ok = _decidir(client, "library_entity", item["id"], 1)
    assert ok.status_code == 200 and ok.json()["recorded"] is True
    assert ok.json()["decision"]["actor_name"] == "Revisor de teste"
    repetida = _decidir(client, "library_entity", item["id"], 1)
    assert repetida.status_code == 200 and repetida.json()["recorded"] is False
    antiga = _decidir(client, "library_entity", item["id"], 7)
    assert antiga.status_code == 409
    retirada = _decidir(client, "library_entity", item["id"], 1, decision="revoked")
    assert retirada.json()["review"]["state"] == "draft"  # volta ao estado de origem (criado pelo usuário)
    trocado = _decidir(client, "library_variant", item["id"], 1)
    assert trocado.status_code == 404
    historico = client.get(f"/api/projects/{project_id}/history").json()
    assert any(h["subject_type"] == "library_entity" for h in historico)


# ------------------------------------------------------------------ elenco e sugestões


def test_elenco_do_bloco_nao_muda_o_bloco_e_aparece_no_resumo(client, piloto):
    project_id, ws = piloto
    bloco = ws["blocks"][0]
    assert _decidir(client, "storyboard_block", bloco["id"], 1).status_code == 200
    item = _personagem(client, project_id)
    elenco = client.put(f"/api/blocks/{bloco['id']}/cast", json={"links": [{"entity_id": item["id"]}]})
    assert elenco.status_code == 200
    assert [m["name"] for m in elenco.json()["members"]] == ["6 verde"]
    depois = client.get(f"/api/projects/{project_id}").json()["blocks"][0]
    assert depois["revision"] == 1 and depois["review"]["state"] == "approved"
    resumo = client.get(f"/api/projects/{project_id}/adaptation").json()
    primeiro = next(r for r in resumo if r["block_id"] == bloco["id"])
    assert [c["name"] for c in primeiro["cast"]] == ["6 verde"] and primeiro["prompt_id"] is None
    repetido = client.put(
        f"/api/blocks/{bloco['id']}/cast",
        json={"links": [{"entity_id": item["id"]}, {"entity_id": item["id"]}]},
    )
    assert repetido.status_code == 422
    blocos = client.put(
        f"/api/library/entities/{item['id']}/blocks",
        json={"blocks": [{"block_id": b["id"]} for b in ws["blocks"][:3]]},
    )
    assert blocos.status_code == 200
    assert [b["position"] for b in blocos.json()["blocks"]] == [1, 2, 3]


def test_sugestoes_do_piloto_so_por_escolha_e_nunca_em_projeto_vazio(client, piloto):
    project_id, _ = piloto
    lista = client.get(f"/api/projects/{project_id}/library/suggestions").json()
    assert lista["available"] is True
    assert {s["key"] for s in lista["items"]} == {"6-verde", "7-dourado", "cartaz", "frascos", "copo"}
    assert client.get(f"/api/projects/{project_id}/library").json()["entities"] == []
    aplicadas = client.post(
        f"/api/projects/{project_id}/library/suggestions", json={"keys": ["cartaz", "copo"]}
    )
    assert aplicadas.status_code == 201, aplicadas.text
    criadas = aplicadas.json()["created"]
    assert sorted(e["suggestion_key"] for e in criadas) == ["cartaz", "copo"]
    assert all(e["review"]["state"] == "needs_review" and e["origin"] == "pilot_suggestion" for e in criadas)
    de_novo = client.post(f"/api/projects/{project_id}/library/suggestions", json={"keys": ["cartaz"]})
    assert de_novo.json()["created"] == [] and de_novo.json()["skipped"] == ["cartaz"]
    desconhecida = client.post(f"/api/projects/{project_id}/library/suggestions", json={"keys": ["dragao"]})
    assert desconhecida.status_code == 422

    vazio = client.post("/api/projects", json={"name": "Projeto novo"}).json()
    sem = client.get(f"/api/projects/{vazio['id']}/library/suggestions").json()
    assert sem["available"] is False and sem["items"] == [] and sem["reason"]
    recusada = client.post(f"/api/projects/{vazio['id']}/library/suggestions", json={"keys": ["cartaz"]})
    assert recusada.status_code == 422 and recusada.json()["detail"]["code"] == "not_pilot_project"
    assert client.get(f"/api/projects/{vazio['id']}/library").json()["entities"] == []
    assert client.get(f"/api/projects/{vazio['id']}/prompts").json()["entries"] == []


# ------------------------------------------------------------------ prompts


def _preparar_bloco(client, project_id, bloco):
    """Bloco aprovado com um personagem aprovado (com imagem aprovada) no elenco."""
    item = _personagem(client, project_id)
    asset = _upload(client, project_id, png()).json()["asset"]
    ref = client.post(f"/api/library/entities/{item['id']}/references", json={"asset_id": asset["id"]}).json()
    assert _decidir(client, "library_entity", item["id"], 1).status_code == 200
    assert _decidir(client, "library_reference", ref["id"], 1).status_code == 200
    client.put(f"/api/blocks/{bloco['id']}/cast", json={"links": [{"entity_id": item["id"]}]})
    return item, ref


def test_prompt_pela_api_aprovacao_bloqueada_e_desatualizada_pela_identidade(client, piloto):
    project_id, ws = piloto
    bloco, vizinho = ws["blocks"][0], ws["blocks"][1]
    item, ref = _preparar_bloco(client, project_id, bloco)
    entrada = _entrada(client, project_id, bloco["id"])
    criado = client.post(
        f"/api/blocks/{bloco['id']}/prompt",
        json={"expected_block_revision": 1, "entity_versions": _versoes_do_bloco(entrada)},
    )
    assert criado.status_code == 201, criado.text
    prompt = criado.json()
    # Texto gerado pelo modelo determinístico: precisa de revisão humana antes de qualquer aprovação.
    assert prompt["revision"] == 1 and prompt["review"]["state"] == "needs_review"
    assert prompt["provenance"]["method"] == "template"
    assert prompt["dependencies"]["cast"][0]["entity_revision"] == 1
    assert prompt["dependencies"]["cast"][0]["references"][0]["reference_id"] == ref["id"]
    assert "6 verde" in prompt["fields"]["identity"] and prompt["text"].startswith("Bloco 01")
    repetido = client.post(
        f"/api/blocks/{bloco['id']}/prompt",
        json={"expected_block_revision": 1, "entity_versions": _versoes_do_bloco(entrada)},
    )
    assert repetido.status_code == 422 and repetido.json()["detail"]["code"] == "prompt_exists"
    versao_errada = client.post(
        f"/api/blocks/{vizinho['id']}/prompt",
        json={
            "expected_block_revision": 1,
            "entity_versions": [{"entity_id": item["id"], "entity_revision": 1}],
        },
    )
    assert versao_errada.status_code == 409 and versao_errada.json()["detail"]["code"] == "cast_changed"

    bloqueado = _decidir(client, "prompt", prompt["id"], 1)
    assert bloqueado.status_code == 422 and bloqueado.json()["detail"]["code"] == "prompt_blocked"
    tipos = {b["kind"] for b in bloqueado.json()["detail"]["blockers"]}
    assert tipos == {"block", "field"}
    editado = client.patch(f"/api/prompts/{prompt['id']}", json={"expected_revision": 1, "patch": ESSENCIAIS})
    assert editado.status_code == 200 and editado.json()["revision"] == 2
    assert _decidir(client, "storyboard_block", bloco["id"], 1).status_code == 200
    aprovado = _decidir(client, "prompt", prompt["id"], 2)
    assert aprovado.status_code == 200 and aprovado.json()["review"]["state"] == "approved"

    client.patch(
        f"/api/library/entities/{item['id']}",
        json={"expected_revision": 1, "patch": {"identity_spec": "Boneco verde, sem chapéu."}},
    )
    atual = client.get(f"/api/prompts/{prompt['id']}").json()
    assert atual["review"]["state"] == "stale" and atual["revision"] == 2
    assert [c["kind"] for c in atual["changes"]] == ["entity"]
    assert atual["changes"][0]["recorded_revision"] == 1 and atual["changes"][0]["current_revision"] == 2
    # O histórico da aprovação continua: a decisão sobre a revisão 2 não some.
    assert atual["review"]["last_decision"]["decision"] == "approved"
    assert atual["review"]["approved_revision"] == 2

    novo = _entrada(client, project_id, bloco["id"])
    refeito = client.post(
        f"/api/prompts/{prompt['id']}/refresh",
        json={
            "expected_revision": 2,
            "expected_block_revision": 1,
            "entity_versions": _versoes_do_bloco(novo),
            "mode": "keep_fields",
        },
    )
    assert refeito.status_code == 200, refeito.text
    refeito = refeito.json()
    assert refeito["revision"] == 3 and refeito["fields"]["camera"] == ESSENCIAIS["camera"]
    assert refeito["dependencies"]["cast"][0]["entity_revision"] == 2 and refeito["changes"] == []
    assert refeito["review"]["state"] == "stale"  # aprovado antes, precisa de nova decisão
    revisoes = client.get(f"/api/prompts/{prompt['id']}/revisions").json()
    assert [r["change_kind"] for r in revisoes] == ["refreshed", "edited", "generated"]


def test_resumo_da_adaptacao_conta_pendencias_e_desatualizados(client, piloto):
    project_id, ws = piloto
    url = f"/api/projects/{project_id}/adaptation/overview"
    vazio = client.get(url)
    assert vazio.status_code == 200
    vazio = vazio.json()
    assert vazio["library"] == {
        "items": 0,
        "counts": {"draft": 0, "needs_review": 0, "approved": 0, "rejected": 0, "stale": 0},
        "pending": 0,
        "stale": 0,
        "suggestions_available": True,
    }
    assert vazio["prompts"]["blocks"] == len(ws["blocks"]) == vazio["prompts"]["without_prompt"]
    assert vazio["prompts"]["pending_proposals"] == 0

    bloco = ws["blocks"][0]
    item, _ref = _preparar_bloco(client, project_id, bloco)  # item e imagem aprovados
    client.post(
        f"/api/library/entities/{item['id']}/variants", json={"name": "smoking"}
    )  # variante em rascunho
    entrada = _entrada(client, project_id, bloco["id"])
    prompt = client.post(
        f"/api/blocks/{bloco['id']}/prompt",
        json={
            "expected_block_revision": 1,
            "entity_versions": _versoes_do_bloco(entrada),
            "fields": ESSENCIAIS,
        },
    ).json()
    assert _decidir(client, "storyboard_block", bloco["id"], 1).status_code == 200
    assert _decidir(client, "prompt", prompt["id"], prompt["revision"]).status_code == 200

    resumo = client.get(url).json()
    assert resumo["library"]["items"] == 1 and resumo["library"]["counts"]["approved"] == 1
    assert resumo["library"]["pending"] == 1 and resumo["library"]["stale"] == 0  # só a variante
    assert resumo["prompts"]["counts"]["approved"] == 1
    assert resumo["prompts"]["without_prompt"] == len(ws["blocks"]) - 1

    client.patch(
        f"/api/library/entities/{item['id']}",
        json={"expected_revision": 1, "patch": {"identity_spec": "Boneco verde, sem chapéu."}},
    )
    depois = client.get(url).json()
    assert depois["library"]["counts"]["stale"] == 1 and depois["library"]["stale"] == 1
    assert depois["library"]["pending"] == 2
    assert depois["prompts"]["counts"]["stale"] == 1 and depois["prompts"]["counts"]["approved"] == 0
    assert (
        client.get("/api/projects/00000000-0000-0000-0000-000000000000/adaptation/overview").status_code
        == 404
    )


def test_prompt_nulo_campo_desconhecido_e_conflito(client, piloto):
    project_id, ws = piloto
    bloco = ws["blocks"][2]
    criado = client.post(f"/api/blocks/{bloco['id']}/prompt", json={"expected_block_revision": 1}).json()
    for patch in ({"camera": None}, {"lente": "50mm"}, {"planned_duration_us": 10}):
        response = client.patch(f"/api/prompts/{criado['id']}", json={"expected_revision": 1, "patch": patch})
        assert response.status_code == 422, patch
    conflito = client.patch(
        f"/api/prompts/{criado['id']}", json={"expected_revision": 3, "patch": ESSENCIAIS}
    )
    assert conflito.status_code == 409
    assert client.get(f"/api/prompts/{criado['id']}").json()["revision"] == 1
    assert client.get("/api/prompts/nao-existe").status_code == 404
    board = client.get(f"/api/projects/{project_id}/prompts").json()
    assert board["without_prompt"] == 11 and board["counts"]["needs_review"] == 1


# ------------------------------------------------------------------ propostas e pacote


def _proposta(project_id, prompt_id, base_revision, fields, agent="Agente de teste"):
    return json.dumps(
        {
            "format": "alterlife.prompt_proposal/1",
            "project_id": project_id,
            "agent": agent,
            "proposals": [
                {
                    "prompt_id": prompt_id,
                    "base_revision": base_revision,
                    "fields": fields,
                    "rationale": "Mais claro.",
                }
            ],
        },
        ensure_ascii=False,
    ).encode("utf-8")


def _importar(client, project_id, raw, name="proposta.json"):
    return client.post(
        f"/api/projects/{project_id}/prompt-proposals",
        content=raw,
        headers={"Content-Type": "application/json", "X-Nome-Arquivo": quote(name)},
    )


def test_propostas_pela_api_ficam_pendentes_e_aceite_por_campo(client, piloto):
    project_id, ws = piloto
    bloco = ws["blocks"][3]
    prompt = client.post(f"/api/blocks/{bloco['id']}/prompt", json={"expected_block_revision": 1}).json()
    raw = _proposta(project_id, prompt["id"], 1, {"camera": "Travelling lento.", "style": "Aquarela."})
    importada = _importar(client, project_id, raw, name="proposta agente ç.json")
    assert importada.status_code == 201, importada.text
    resultado = importada.json()
    assert resultado["created"] is True and resultado["agent"] == "Agente de teste"
    proposta = resultado["proposals"][0]
    assert proposta["status"] == "pending" and proposta["file_name"] == "proposta agente ç.json"
    assert sorted(proposta["differences"]) == ["camera", "style"]
    assert client.get(f"/api/prompts/{prompt['id']}").json()["fields"]["camera"] == ""
    assert client.get(f"/api/prompts/{prompt['id']}").json()["pending_proposals"] == 1
    mesma = _importar(client, project_id, raw)
    assert mesma.status_code == 200 and mesma.json()["created"] is False

    errado = client.post(
        f"/api/prompt-proposals/{proposta['id']}/accept",
        json={"expected_prompt_revision": 1, "fields": ["action"]},
    )
    assert errado.status_code == 422 and errado.json()["detail"]["code"] == "field_not_proposed"
    aceita = client.post(
        f"/api/prompt-proposals/{proposta['id']}/accept",
        json={"expected_prompt_revision": 1, "fields": ["camera"]},
    )
    assert aceita.status_code == 200, aceita.text
    assert aceita.json()["revision"] == 2 and aceita.json()["fields"]["camera"] == "Travelling lento."
    assert aceita.json()["fields"]["style"] == prompt["fields"]["style"]
    assert aceita.json()["review"]["state"] in {"draft", "needs_review"}
    assert aceita.json()["provenance"]["method"] == "agent_proposal"
    de_novo = client.post(
        f"/api/prompt-proposals/{proposta['id']}/accept",
        json={"expected_prompt_revision": 2, "fields": ["style"]},
    )
    assert de_novo.status_code == 422 and de_novo.json()["detail"]["code"] == "proposal_resolved"
    aceitas = client.get(f"/api/projects/{project_id}/prompt-proposals?status=accepted").json()
    assert [p["resolved_fields"] for p in aceitas] == [["camera"]]
    assert client.get(f"/api/projects/{project_id}/prompt-proposals?status=qualquer").status_code == 422

    # Proposta baseada numa revisão antiga: aceitar com a revisão vista desatualizada é conflito.
    velha = _importar(
        client, project_id, _proposta(project_id, prompt["id"], 1, {"action": "Ela sorri."})
    ).json()
    velha_id = velha["proposals"][0]["id"]
    assert velha["proposals"][0]["based_on_old_revision"] is True
    conflito = client.post(
        f"/api/prompt-proposals/{velha_id}/accept", json={"expected_prompt_revision": 1, "fields": ["action"]}
    )
    assert conflito.status_code == 409
    descartada = client.post(f"/api/prompt-proposals/{velha_id}/discard")
    assert descartada.status_code == 200 and descartada.json()["status"] == "discarded"
    assert client.get(f"/api/prompts/{prompt['id']}").json()["fields"]["action"] != "Ela sorri."


@pytest.mark.parametrize(
    ("raw", "trecho"),
    [
        (b"", "vazio"),
        (b"{nao e json", "JSON"),
        (json.dumps({"format": "outro/1"}).encode(), "format"),
        (b"\xff\xfe\x00", "UTF-8"),
    ],
    ids=["vazio", "json-quebrado", "formato", "codificacao"],
)
def test_proposta_invalida_pela_api_nao_grava_nada(client, piloto, raw, trecho):
    project_id, _ = piloto
    response = _importar(client, project_id, raw)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_proposal" and detail["errors"]
    assert trecho in " ".join(detail["errors"]) + detail["message"]
    assert client.get(f"/api/projects/{project_id}/prompt-proposals").json() == []


def test_pacote_para_agente_pela_api(client, piloto):
    project_id, ws = piloto
    bloco = ws["blocks"][0]
    _preparar_bloco(client, project_id, bloco)
    entrada = _entrada(client, project_id, bloco["id"])
    client.post(
        f"/api/blocks/{bloco['id']}/prompt",
        json={"expected_block_revision": 1, "entity_versions": _versoes_do_bloco(entrada)},
    )
    response = client.get(f"/api/projects/{project_id}/exports/prompt-package.zip")
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert ".prompts-para-agente.zip" in response.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    assert {"LEIA-ME.md", "pacote.json", "proposta-modelo.json"} <= names
    assert any(n.startswith("imagens/") and n.endswith(".png") for n in names)
    assert any(n.startswith("frames/") for n in names)
    assert not any(n.endswith(".mp4") for n in names)
    pacote = json.loads(archive.read("pacote.json"))
    assert pacote["format"] == "alterlife.prompt_package/1" and len(pacote["prompts"]) == 1
    assert pacote["blocks"][0]["composition_frame"]["kind"] == "observed_frame"
    modelo = json.loads(archive.read("proposta-modelo.json"))
    # O modelo sem preencher é recusado: o agente precisa propor algo.
    recusado = _importar(client, project_id, json.dumps(modelo).encode())
    assert recusado.status_code == 422
    assert client.get("/api/projects/nao-existe/exports/prompt-package.zip").status_code == 404
