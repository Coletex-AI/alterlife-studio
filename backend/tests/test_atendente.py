"""Atendente de pedidos ao agente (A01) com o modelo simulado e o MCP do estúdio em processo (banco temporário)."""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from mcp import Client

from alterlife import agent_requests as requests
from alterlife.influencer import profiles
from alterlife.mcp.server import build_server
from influencer_apoio import FIELDS, approved_influencer, character, reference, save

ARQUIVO = Path(__file__).resolve().parents[2] / "scripts" / "atendente" / "atendente.py"
_spec = importlib.util.spec_from_file_location("atendente_a01", ARQUIVO)
atendente = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = atendente
_spec.loader.exec_module(atendente)
from alterlife.agents.omp import ModeloFalhou  # noqa: E402 - carregado pelo atendente

AGENTE = "Atendente teste"
RESPOSTA = {
    **{k: v for k, v in FIELDS.items()},
    "persona": "Personal trainer que transforma tarefas domésticas em provas olímpicas.",
    "language": "português do Brasil",
    "face": "Rosto oval, sobrancelhas arqueadas.",
    "disclosure": "Personagem virtual criado com IA.",
}


class Modelo:
    nome = "modelo-simulado"

    def __init__(self, resposta=RESPOSTA, antes=None):  # noqa: ANN001
        self.resposta, self.antes, self.chamadas = resposta, antes, []

    def responder(self, sistema, contexto, imagem):  # noqa: ANN001
        self.chamadas.append({"contexto": json.loads(contexto), "imagem": imagem})
        if self.antes:
            self.antes()
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta if isinstance(self.resposta, str) else "Working...\n" + json.dumps(self.resposta)


class Relogio:
    agora = 0.0

    def __call__(self) -> float:
        return self.agora


def novo(settings, db, store, modelo):  # noqa: ANN001
    return atendente.Atendente(AGENTE, modelo, lambda: Client(build_server(settings, db=db, store=store)),
                               lambda _m: None, relogio=Relogio())  # fmt: skip


def rodar(a, db) -> int:  # noqa: ANN001
    return asyncio.run(a.ciclo(requests.list_requests(db)))


def pedir(db, eid, **extra):  # noqa: ANN001
    return requests.create_request(db, requests.RequestCreate(target_id=eid, **extra), "Coletex")


def estado(db, rid):  # noqa: ANN001
    return next(r for r in requests.list_requests(db) if r["id"] == rid)


def test_pedido_de_ficha_vira_rascunho_respondido_sem_aprovar(settings, db, store):
    _, eid = character(db, store)
    pedido = pedir(db, eid, instruction="Humor de academia")
    modelo = Modelo()
    assert rodar(novo(settings, db, store, modelo), db) == 1

    feito = estado(db, pedido["id"])
    assert feito["state"] == "respondido" and feito["result_ref"] == f"{eid}:1"
    assert feito["claimed_by"] == f"agente via MCP ({AGENTE})"
    view = profiles.profile_view(db, store, eid)
    assert view.approved is None and view.current.status == "draft" and view.current.author_kind == "agent"
    campos = view.current.fields
    assert campos.persona == RESPOSTA["persona"] and len(campos.catchphrases) == 3
    assert campos.voice == "sem fala" and "sem clonagem" in campos.voice_rights
    assert campos.face.startswith("Direção proposta")  # sem imagem: não é aparência observada
    assert modelo.chamadas[0]["imagem"] is None
    assert "Humor de academia" in modelo.chamadas[0]["contexto"]["pedido"]["instrucao_do_estudio"]


def test_pedido_de_ficha_completa_so_o_que_coletex_deixou_vazio(settings, db, store):
    _, eid = character(db, store)
    save(db, store, eid, {}, fields={"face": "Rosto escrito por Coletex.", "persona": ""})
    pedido = pedir(db, eid)
    assert rodar(novo(settings, db, store, Modelo()), db) == 1
    assert estado(db, pedido["id"])["result_ref"] == f"{eid}:2"
    campos = profiles.profile_view(db, store, eid).current.fields
    assert campos.face == "Rosto escrito por Coletex."
    assert campos.persona == RESPOSTA["persona"]


def test_pedido_de_aparencia_envia_a_imagem_e_preserva_o_conceito(settings, db, store):
    pid, eid, refs = approved_influencer(db, store)
    nova = reference(db, store, pid, eid, "frente nova", (10, 120, 220))
    pedido = pedir(db, eid, type="influencer_appearance", reference_id=nova)
    modelo = Modelo()
    assert rodar(novo(settings, db, store, modelo), db) == 1

    imagem = modelo.chamadas[0]["imagem"]
    ref = next(r for r in profiles.profile_view(db, store, eid).options.references if r.id == nova)
    assert imagem[1] == "image/png" and hashlib.sha256(imagem[0]).hexdigest() == ref.asset.sha256
    assert estado(db, pedido["id"])["state"] == "respondido"
    atual = profiles.profile_view(db, store, eid).current
    assert atual.revision == 2 and atual.status == "draft"
    assert atual.look.master_reference_id == nova
    assert [v.reference_id for v in atual.look.views] == [refs["perfil"], refs["corpo"]]
    assert atual.fields.persona == FIELDS["persona"]  # conceito aprovado preservado
    assert atual.fields.face == RESPOSTA["face"]  # aparência observada, sem “direção proposta”
    assert any(s.kind == "imagem" and s.ref_id == nova for s in atual.sources)


def test_aparencia_fora_do_quadro_mantem_a_ficha_anterior_com_a_fonte(settings, db, store):
    pid, eid, _ = approved_influencer(db, store)
    close = reference(db, store, pid, eid, "close novo", (10, 120, 220))
    pedir(db, eid, type="influencer_appearance", reference_id=close)
    resposta = {**RESPOSTA, "body": "Não visível na imagem: corpo cortado no peito."}
    assert rodar(novo(settings, db, store, Modelo(resposta)), db) == 1

    atual = profiles.profile_view(db, store, eid).current
    assert atual.fields.body == atendente.ANTERIOR + FIELDS["body"]  # fora do quadro não apaga o corpo descrito antes
    assert atual.fields.face == RESPOSTA["face"]
    assert f"visto na imagem {close}: face" in atual.note
    assert "da ficha anterior (não visível nesta imagem): body" in atual.note


def test_erro_do_modelo_deixa_aberto_e_espera_antes_de_tentar_de_novo(settings, db, store):
    _, eid = character(db, store)
    pedido = pedir(db, eid)
    modelo = Modelo(ModeloFalhou("cota esgotada"))
    a = novo(settings, db, store, modelo)
    assert rodar(a, db) == 0
    assert estado(db, pedido["id"])["state"] == "aberto" and estado(db, pedido["id"])["claimed_by"] is None
    assert profiles.profile_view(db, store, eid).current is None
    rodar(a, db)
    assert len(modelo.chamadas) == 1  # ainda na espera
    a.relogio.agora += 61
    modelo.resposta = RESPOSTA
    assert rodar(a, db) == 1 and estado(db, pedido["id"])["state"] == "respondido"


@pytest.mark.parametrize("resposta", [
    "Não consegui gerar a ficha.",
    json.dumps({**RESPOSTA, "adult_age": "16 anos"}),
    json.dumps({**RESPOSTA, "catchphrases": ["Só um bordão."]}),
    json.dumps({**RESPOSTA, "disclosure": "Perfil oficial."}),
], ids=["sem-json", "menor", "dois-bordoes", "sem-aviso-ia"])  # fmt: skip
def test_resposta_invalida_nao_grava_nem_pega(settings, db, store, resposta):
    _, eid = character(db, store)
    pedido = pedir(db, eid)
    assert rodar(novo(settings, db, store, Modelo(resposta)), db) == 0
    assert estado(db, pedido["id"])["state"] == "aberto"
    assert profiles.profile_view(db, store, eid).current is None


def test_pedido_cancelado_no_meio_nao_recebe_proposta(settings, db, store):
    _, eid = character(db, store)
    pedido = pedir(db, eid)
    modelo = Modelo(antes=lambda: requests.cancel_request(db, pedido["id"]))
    assert rodar(novo(settings, db, store, modelo), db) == 0
    assert estado(db, pedido["id"])["state"] == "cancelado"
    assert profiles.profile_view(db, store, eid).current is None


def test_conflito_depois_de_pegar_retoma_o_proprio_pedido(settings, db, store):
    _, eid = character(db, store)
    pedido = pedir(db, eid)
    modelo = Modelo(antes=lambda: save(db, store, eid, {}))  # Coletex grava a ficha enquanto o modelo pensa
    a = novo(settings, db, store, modelo)
    assert rodar(a, db) == 0
    meio = estado(db, pedido["id"])
    assert meio["state"] == "em_andamento" and meio["claimed_by"] == a.ator
    modelo.antes = None
    a.relogio.agora += 61
    assert rodar(a, db) == 1
    assert estado(db, pedido["id"])["result_ref"] == f"{eid}:2"
    assert profiles.profile_view(db, store, eid).approved is None
