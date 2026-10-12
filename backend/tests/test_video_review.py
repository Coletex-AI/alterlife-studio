"""P56: parecer não decide; cancelamento, propriedade e evidência verificável."""
from __future__ import annotations

import asyncio
import json

import pytest
from mcp import Client

from alterlife import agent_requests as requests
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.production import ResultReviewProposal
from alterlife.mcp.server import build_server
from alterlife.production import flow
from midia_sintetica import needs_ffmpeg
from test_atendente import novo, rodar
from test_mcp_m01 import mundo

pytestmark = needs_ffmpeg


class Reviewer:
    nome = "modelo-simulado"

    def __init__(self, before=None, invalid=False,
                 observation="F-ARTIFACT: sem faixa na referência → faixa vermelha → só neste quadro"):
        self.before, self.invalid, self.observation = before, invalid, observation

    def responder_imagens(self, sistema, contexto, imagens):
        data = json.loads(contexto)
        if self.before:
            self.before()
        frame = next(i for i in data["imagens"] if i["tipo"] == "quadro")
        return json.dumps({"findings": [{"frame_id": "inventado" if self.invalid else frame["evidence_id"],
            "time_us": frame["time_us"], "category": "artefato", "confidence": 0.95,
            "observation": self.observation}], "limitations": []})


def pedir(db, target):
    return requests.create_request(db, requests.RequestCreate(type="video_review", target_id=target), "Pessoa")


def test_cancelamento_durante_modelo_nao_grava_parecer(settings, db, store, tmp_path):
    _, _, _, a, _ = mundo(settings, db, store, tmp_path)
    pedido = pedir(db, a["id"])
    model = Reviewer(before=lambda: requests.cancel_request(db, pedido["id"]))
    assert rodar(novo(settings, db, store, model), db) == 0
    assert flow.result_review_proposals(db, a["id"]) == []
    assert flow.get_result(db, a["id"]).status == a["status"]


def test_quadro_inventado_deixa_pedido_aberto(settings, db, store, tmp_path):
    _, _, _, a, _ = mundo(settings, db, store, tmp_path)
    pedir(db, a["id"])
    assert rodar(novo(settings, db, store, Reviewer(invalid=True)), db) == 0
    assert requests.list_requests(db, a["id"])[0]["state"] == "aberto"
    assert flow.result_review_proposals(db, a["id"]) == []


def test_conclusao_exige_parecer_do_pedido_e_mesmo_autor(settings, db, store, tmp_path):
    _, _, _, a, z = mundo(settings, db, store, tmp_path)
    pedir(db, a["id"])
    pedir(db, z["id"])
    assert rodar(novo(settings, db, store, Reviewer()), db) == 2
    reviews = flow.result_review_proposals(db, a["id"])
    assert reviews[0]["findings"][0]["observation"].startswith("F-ARTIFACT:")
    result = requests.list_requests(db, a["id"])[0]
    assert result["state"] == "respondido"
    assert result["result_ref"] == reviews[0]["proposal_id"]
    assert flow.get_result(db, a["id"]).status == a["status"]
    new = pedir(db, a["id"])
    requests.claim_request(db, new["id"], "Outro agente")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, new["id"], result["result_ref"], "Outro agente")
    assert requests.list_requests(db, a["id"])[0]["state"] == "em_andamento"


@pytest.mark.parametrize("observation", ["Faixa vermelha no quadro.", "F-INVENTADO: faixa vermelha no quadro."])
def test_apontamento_sem_rotulo_de_falha_conhecido_vira_limitacao(settings, db, store, tmp_path, observation):
    _, _, _, a, _ = mundo(settings, db, store, tmp_path)
    pedir(db, a["id"])
    assert rodar(novo(settings, db, store, Reviewer(observation=observation)), db) == 1
    review = flow.result_review_proposals(db, a["id"])[0]
    assert review["findings"] == []
    assert any("não confirmado" in t and observation in t for t in review["limitations"])


def test_mcp_rejeita_instante_divergente_do_quadro(settings, db, store, tmp_path):
    _, _, _, a, _ = mundo(settings, db, store, tmp_path)

    async def go():
        async with Client(build_server(settings, db, store)) as client:
            image = await client.call_tool("get_flow_result_frame", {"result_id": a["id"], "time_us": 200000})
            frame = json.loads(next(c.text for c in image.content if c.type == "text"))
            proposal = ResultReviewProposal(expected_revision=a["revision"], rationale="Suspeita visível.",
                frames_viewed=[frame["evidence_id"]], findings=[{
                    "time_us": 400000, "frame_id": frame["evidence_id"], "category": "continuidade",
                    "confidence": 0.99, "observation": "Mudança de cor."}])
            result = await client.call_tool("propose_flow_result_review", {"result_id": a["id"], "agent": "Teste",
                "request": proposal.model_dump(mode="json")})
            assert result.is_error
            assert flow.result_review_proposals(db, a["id"]) == []
    asyncio.run(go())


def test_quadro_do_parecer_recusa_bytes_ou_revisao_diferentes(settings, db, store, tmp_path):
    from alterlife.production.video_review import frame

    _, _, _, a, _ = mundo(settings, db, store, tmp_path)
    for revision, sha in ((a["revision"] + 1, a["sha256"]), (a["revision"], "0" * 64)):
        with pytest.raises(InvalidOperation) as error:
            frame(settings, db, store, a["id"], "scene", 0, revision, sha)
        assert error.value.code == "stale_review"


def test_video_nao_chama_modelo_fora_do_pool_gratuito(settings, db, store, tmp_path):
    from modelo import ModeloOmp

    class ForaDoPool(ModeloOmp):
        def responder_imagens(self, sistema, contexto, imagens):
            pytest.fail("Não pode enviar vídeo a um modelo fora do pool autorizado.")

    _, _, _, a, _ = mundo(settings, db, store, tmp_path)
    pedir(db, a["id"])
    assert rodar(novo(settings, db, store, ForaDoPool("anthropic/claude-opus-5-5")), db) == 0
    assert requests.list_requests(db, a["id"])[0]["state"] == "aberto"
    assert flow.result_review_proposals(db, a["id"]) == []
