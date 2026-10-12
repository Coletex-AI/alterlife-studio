"""G01: candidatos do Colab/Gemini entram por pacote; só a pessoa aprova, recusa ou pede variação."""
import base64
import hashlib
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from alterlife import agent_requests
from alterlife.api.app import create_app
from alterlife.caixa.service import pending
from alterlife.domain.models import ProjectCreate
from alterlife.library import service
from alterlife.projects.service import create_project
from test_biblioteca import png

AGENT = {"X-Alterlife-Agente": "GeminiOMP"}


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def c06_package(seed=2026101120, color=(10, 20, 30)):
    """Mesmo formato do pacote escolhido no C06 (três vistas, seeds reais, licença e hashes)."""
    ref = png(color=(1, 2, 3))
    views, files = [], {}
    for i, view in enumerate(("corpo-inteiro", "frente", "tres-quartos")):
        data = png(color=(color[0] + i, color[1], color[2]))
        name = f"klein-02-{view}.png"
        files[name] = b64(data)
        views.append({"view": view, "filename": name, "seed": seed + i, "prompt": f"Jonny {view}",
                      "refs": ["referencia.png"], "sha256": hashlib.sha256(data).hexdigest(),
                      "refs_sha256": {"referencia.png": hashlib.sha256(ref).hexdigest()}})
    candidate = {"id": "klein-02", "seed": seed, "views": views, "model": "FLUX.2 Klein 4B NF4", "license": "Apache-2.0",
                 "adapter_revision": None, "status": "complete", "provenance": "generated-c06",
                 "sheet": {"nome": "Jonny", "conceito": "Homem adulto fictício.", "traco_marca": "Monocelha grossa.",
                           "roupa": "Jaqueta azul.", "estilo": "Fotografia realista de estúdio, fundo branco",
                           "fonte": "producao/influencer/jonny/jonny-rosto-e-corpo.png"}}
    return {"schema": "c06.library-candidate/1", "candidate": candidate, "files": files}


def gemini_package(**extra):
    files = {"ref.png": b64(png(color=(9, 9, 9)))}
    views = []
    for i, view in enumerate(("Perfil", "costas", "expressao-alegre", "frente")):
        files[f"{view}.png"] = b64(png(color=(100, 100 + i, 50)))
        views.append({"vista": view, "arquivo": f"{view}.png"})
    candidate = {"id": "dino-01", "origem": "gemini", "tipo": "cenário", "estilo": "desenho infantil", "nome": "Quintal do Dino",
                 "modelo": "Gemini 2.5 Flash Image", "licenca": "Termos de uso do Google Gemini",
                 "prompt": "Quintal colorido em traço infantil", "referencia": {"arquivo": "ref.png", "descricao": "dino1.jpg"},
                 "vistas": views, **extra}
    return {"schema": "dramatika.candidatos/1", "candidate": candidate, "files": files}


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as c:
        yield c


def send(client, package, headers=AGENT):
    return client.post("/api/candidatos", content=json.dumps(package), headers={**headers, "Content-Type": "application/json"})


def test_pacote_c06_entra_pelo_agente_aparece_em_para_aprovar_e_reenvio_nao_duplica(client, db, store, settings):
    first = send(client, c06_package())
    assert first.status_code == 201, first.text
    item = first.json()["results"][0]["candidate"]
    assert (item["origin"], item["kind"], item["state"], item["submitted_kind"]) == ("colab", "character", "pending", "agent")
    assert [v["view"] for v in item["views"]] == ["frente", "tres-quartos", "corpo-inteiro"]
    assert item["style"] == "Fotografia realista de estúdio" and item["seed"] == 2026101120
    assert client.get(item["views"][0]["url"]).content.startswith(b"\x89PNG")
    again = send(client, c06_package()).json()["results"][0]
    assert again["created"] is False and again["candidate"]["id"] == item["id"]
    inbox = [i for i in pending(db, store, settings).items if i.source == "personagens_novos"]
    assert len(inbox) == 1 and inbox[0].decider == "pessoa" and "Apache-2.0" in inbox[0].detail


@pytest.mark.parametrize("agent_instance,header", [(True, {}), (False, AGENT)])
def test_agente_envia_mas_nao_aprova_recusa_nem_pede_variacao(settings, db, agent_instance, header):
    project = create_project(db, ProjectCreate(name="Série")).id
    app = create_app(replace(settings, reviewer_kind="agent" if agent_instance else "human"))
    with TestClient(app, base_url="http://127.0.0.1") as c:
        cid = send(c, c06_package(), header).json()["results"][0]["candidate"]["id"]
        for path, body in (("aprovar", {"project_id": project}), ("recusar", {}), ("variacao", {"comment": "mais alto"})):
            answer = c.post(f"/api/candidatos/{cid}/{path}", json=body, headers=header)
            assert answer.status_code == 422 and answer.json()["detail"]["code"] == "candidate_human_required"
        assert c.get(f"/api/candidatos/{cid}").json()["state"] == "pending"


def test_pessoa_aprova_e_item_vira_base_aprovada_com_vistas_e_proveniencia(client, db, store, settings):
    project = create_project(db, ProjectCreate(name="Série")).id
    cid = send(client, c06_package()).json()["results"][0]["candidate"]["id"]
    approved = client.post(f"/api/candidatos/{cid}/aprovar", json={"project_id": project})
    assert approved.status_code == 200, approved.text
    entity = service.get_entity(db, store, approved.json()["entity_id"])
    assert entity.project_id == project and entity.kind == "character" and entity.name == "Jonny"
    assert entity.review.state == "approved" and len(entity.references) == 3
    assert all(r.review.state == "approved" for r in entity.references)
    assert "FLUX.2 Klein 4B NF4" in entity.notes and "licença Apache-2.0" in entity.notes and "seed 2026101120" in entity.notes
    assert [r.caption.split(" · ")[0] for r in entity.references] == ["Frente", "3/4", "Corpo inteiro"]
    assert entity.references[0].caption.startswith("Frente · seed 2026101121")
    assert not [i for i in pending(db, store, settings).items if i.source == "personagens_novos"]
    again = client.post(f"/api/candidatos/{cid}/aprovar", json={"project_id": project})
    assert again.json()["detail"]["code"] == "candidate_decided"
    assert len(service.library_view(db, store, project).entities) == 1


def test_pacote_gemini_de_outro_estilo_aceita_vistas_livres_e_referencia(client):
    item = send(client, gemini_package()).json()["results"][0]["candidate"]
    assert (item["origin"], item["kind"], item["style"], item["seed"]) == ("gemini", "setting", "desenho infantil", None)
    assert [v["label"] for v in item["views"]] == ["Frente", "Perfil", "Costas", "Expressão: alegre"]
    assert item["reference"]["descricao"] == "dino1.jpg" and client.get(item["reference"]["url"]).status_code == 200


def test_fenaky_sem_seed_preserva_origem_e_atributos_na_aprovacao(client, db, store):
    license_ = "Fenaky, autorização de reuso do criador relatada por Coletex em 11/10/2026"
    package = gemini_package(
        id="fenaky-reuso-01", origem="fenaky", tipo="personagem", nome="Personagem Fenaky",
        modelo="Modelo não publicado; recorte sem geração", licenca=license_,
        atributos={"hair": "Bob geométrico"}, seed=None,
    )
    response = send(client, package)
    assert response.status_code == 201, response.text
    candidate = response.json()["results"][0]["candidate"]
    assert candidate["origin"] == "fenaky" and candidate["seed"] is None
    with db.read() as conn:
        saved = json.loads(conn.execute(
            "SELECT provenance_json FROM library_candidates WHERE id = ?", (candidate["id"],)
        ).fetchone()[0])
    assert saved["candidate"]["atributos"] == {"hair": "Bob geométrico"}
    project = create_project(db, ProjectCreate(name="Curadoria Fenaky")).id
    refused = client.post(f"/api/candidatos/{candidate['id']}/aprovar", json={"project_id": project}, headers=AGENT)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "candidate_human_required"
    approved = client.post(f"/api/candidatos/{candidate['id']}/aprovar", json={"project_id": project})
    assert approved.status_code == 200, approved.text
    entity = service.get_entity(db, store, approved.json()["entity_id"])
    assert license_ in entity.notes and "Fenaky" in entity.notes
    with db.read() as conn:
        origins = [json.loads(r["provenance_json"]) for r in conn.execute(
            "SELECT a.provenance_json FROM assets a JOIN library_references r ON r.asset_id = a.id "
            "WHERE r.entity_id = ?", (entity.id,)
        )]
    assert all(o["candidato"]["origem"] == "fenaky" for o in origins)


@pytest.mark.parametrize("change,message", [
    (lambda p: p["candidate"].pop("license"), "licença"),
    (lambda p: p["candidate"].update(seed=None) or [v.update(seed=None) for v in p["candidate"]["views"]], "seed"),
    (lambda p: p["candidate"]["views"][0].update(sha256="0" * 64), "SHA-256"),
    (lambda p: p["files"].update({"klein-02-frente.png": b64(b"nao e imagem")}), "Imagem"),
])
def test_pacote_invalido_e_recusado_sem_gravar(client, settings, change, message):
    package = c06_package()
    change(package)
    answer = send(client, package)
    assert answer.status_code == 422 and message in answer.json()["detail"]["message"]
    assert client.get("/api/candidatos").json()["candidates"] == []
    folder = settings.data_dir / "candidatos"
    assert not folder.exists() or not any(folder.iterdir())


def test_variacao_cria_pedido_e_o_agente_conclui_com_o_candidato_novo(client, db):
    cid = send(client, gemini_package()).json()["results"][0]["candidate"]["id"]
    asked = client.post(f"/api/candidatos/{cid}/variacao", json={"comment": "dino mais redondo"}).json()
    assert asked["state"] == "variation"
    request = agent_requests.list_requests(db, cid)[0]
    assert request["type"] == "candidate_variation" and "dino mais redondo" in request["instruction"]
    agent_requests.claim_request(db, request["id"], "GeminiOMP")
    with pytest.raises(Exception, match="candidato novo"):
        agent_requests.complete_request(db, request["id"], cid, "GeminiOMP")
    new = send(client, gemini_package(id="dino-02", variacao_de=cid)).json()["results"][0]["candidate"]
    assert agent_requests.complete_request(db, request["id"], new["id"], "GeminiOMP")["state"] == "respondido"
    rejected = client.post(f"/api/candidatos/{cid}/recusar", json={"reason": "fica a variação"}).json()
    assert (rejected["state"], rejected["decision_note"]) == ("rejected", "fica a variação")


def antigravity_package():
    views = [
        {"vista": view, "arquivo": f"{i:02}-{view}.png", "prompt": f"Lontrinha vista {view}",
         "tentativas": 2 if view == "perfil" else 1, "observacao": "fixture, não é geração"}
        for i, view in enumerate(("frente", "tres-quartos", "perfil", "costas", "close", "alegria", "raiva", "susto"), 1)
    ]
    return {
        "schema": "antigravity.character-candidate/1", "origem": "gemini-antigravity",
        "tipo": "personagem", "estilo": "desenho infantil 3D pastel", "nome": "Lontrinha Pastel",
        "descricao": "Lontra fictícia de casaco amarelo", "referencias": ["referencias/dino1.jpg"],
        "vistas": views, "status": "candidato; aprovação de Coletex pendente",
        "files": {v["arquivo"]: b64(png(color=(10 + i, 20, 30))) for i, v in enumerate(views)},
    }


def test_antigravity_pendente_reenvio_e_aprovacao_preservam_identidade_vistas_e_proveniencia(client, db, store):
    package = antigravity_package()
    response = send(client, package)
    assert response.status_code == 201, response.text
    candidate = response.json()["results"][0]["candidate"]
    assert (candidate["origin"], candidate["model"], candidate["state"]) == (
        "gemini", "gerador de imagem do Antigravity", "pending",
    )
    assert candidate["identity_spec"] == package["descricao"]
    assert candidate["license"].startswith("Não informada") and candidate["reference"]["url"] is None
    assert candidate["reference"]["descricao"] == "referencias/dino1.jpg"
    assert [v["view"] for v in candidate["views"]] == [
        "frente", "tres-quartos", "perfil", "costas", "close", "expressao-alegria", "expressao-raiva", "expressao-susto",
    ]
    with db.read() as conn:
        row = conn.execute("SELECT provenance_json FROM library_candidates WHERE id = ?", (candidate["id"],)).fetchone()
        original = json.loads(row[0])["candidate"]["antigravity"]
    assert original["vistas"][2]["tentativas"] == 2
    assert original["status"] == package["status"] and "files" not in original
    repeated = send(client, package).json()["results"][0]
    assert repeated["created"] is False and repeated["candidate"]["id"] == candidate["id"]
    project = create_project(db, ProjectCreate(name="Ensaio Antigravity")).id
    approved = client.post(f"/api/candidatos/{candidate['id']}/aprovar", json={"project_id": project})
    assert approved.status_code == 200, approved.text
    entity = service.get_entity(db, store, approved.json()["entity_id"])
    assert entity.review.state == "approved" and all(r.review.state == "approved" for r in entity.references)
    assert "gerador de imagem do Antigravity" in entity.notes and "Não informada" in entity.notes


@pytest.mark.parametrize("file", ["ausente.png", "../01-frente.png", r"C:\imagem.png"])
def test_antigravity_arquivo_ausente_ou_caminho_nao_grava_candidato(client, file):
    package = antigravity_package()
    package["vistas"][0]["arquivo"] = file
    response = send(client, package)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "candidate_invalid"
    assert client.get("/api/candidatos").json()["candidates"] == []


@pytest.mark.parametrize("headers", [{}, AGENT], ids=["pessoa", "agente"])
def test_remetente_retira_pendente_com_motivo_sem_apagar_pacote_ou_midia(client, db, store, settings, headers):
    item = send(client, c06_package(), headers).json()["results"][0]["candidate"]
    url = item["views"][0]["url"]
    before = client.get(url).content
    withdrawn = client.post(f"/api/candidatos/{item['id']}/retirar", json={"reason": " Duplicata do mesmo envio "}, headers=headers)
    assert withdrawn.status_code == 200, withdrawn.text
    result = withdrawn.json()
    assert (result["state"], result["decided_by"], result["decision_note"]) == (
        "withdrawn", item["submitted_by"], "Duplicata do mesmo envio"
    )
    assert result["decided_at"] and result["entity_id"] is None
    assert client.get(url).content == before
    assert client.get("/api/candidatos").json()["candidates"] == [result]
    assert send(client, c06_package(), headers).json()["results"][0]["candidate"] == result
    assert not [i for i in pending(db, store, settings).items if i.source == "personagens_novos"]
    for action, body in (("recusar", {}), ("variacao", {"comment": "novo"})):
        denied = client.post(f"/api/candidatos/{item['id']}/{action}", json=body)
        assert denied.json()["detail"]["code"] == "candidate_decided"


@pytest.mark.parametrize("wrong", [{}, {"X-Alterlife-Agente": "Outro"}, {"X-Alterlife-Agente": "Revisor de teste"}],
                         ids=["pessoa", "outro-agente", "mesmo-nome-outro-tipo"])
def test_retirada_nao_aceita_outro_remetente(client, wrong):
    item = send(client, c06_package()).json()["results"][0]["candidate"]
    denied = client.post(f"/api/candidatos/{item['id']}/retirar", json={"reason": "duplicado"}, headers=wrong)
    assert denied.status_code == 422
    assert denied.json()["detail"]["code"] == "candidate_sender_required"
    assert client.get(f"/api/candidatos/{item['id']}").json() == item


@pytest.mark.parametrize("state", ["approved", "rejected", "variation"])
def test_retirada_nao_altera_candidato_decidido_ou_variacao(client, db, state):
    item = send(client, c06_package(), {}).json()["results"][0]["candidate"]
    cid = item["id"]
    if state == "approved":
        project = create_project(db, ProjectCreate(name="Preservar aprovado")).id
        path, body = "aprovar", {"project_id": project}
    elif state == "rejected":
        path, body = "recusar", {"reason": "não serve"}
    else:
        path, body = "variacao", {"comment": "mais alto"}
    decided = client.post(f"/api/candidatos/{cid}/{path}", json=body).json()
    denied = client.post(f"/api/candidatos/{cid}/retirar", json={"reason": "duplicado"})
    assert denied.json()["detail"]["code"] == "candidate_not_pending"
    assert client.get(f"/api/candidatos/{cid}").json() == decided


@pytest.mark.parametrize("reason", ["", "   ", "x" * 501])
def test_retirada_exige_motivo_util(client, reason):
    item = send(client, c06_package(), {}).json()["results"][0]["candidate"]
    denied = client.post(f"/api/candidatos/{item['id']}/retirar", json={"reason": reason})
    assert denied.status_code == 422
    assert client.get(f"/api/candidatos/{item['id']}").json() == item
