"""Entrega 2.4: propostas de prompt pela leitura aceita e pelas fichas; revisão em conjunto; dependências (leitura e
pacote) e tipo de ator das decisões."""

from __future__ import annotations

import dataclasses
import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision
from alterlife.projects.service import get_workspace
from alterlife.prompts.service import get_prompt, record_prompt_decision
from quadro_aprovado import aprovar_quadro
from test_prompts import _criar_aprovado, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"


def _reading(db, store, project_id, action="Ela lê a recompensa em voz alta.", base=None):
    ws = get_workspace(db, store, project_id)
    b0 = ws.blocks[0]
    f0 = next(f for f in ws.frames if b0.source_start_us <= f.time_us < b0.source_end_us)
    seg = next(s for s in ws.segments if b0.id in s.block_ids)
    doc = {
        "project_id": project_id,
        "agent": "Claude (teste)",
        "base_proposal_id": base,
        "blocks": [
            {
                "block_id": b0.id,
                "title": "O cartaz",
                "setting_name": "rua",
                "setting": {
                    "text": "Rua de terra.",
                    "basis": "observado",
                    "evidence": {"frame_ids": [f0.id]},
                },
                "action": {"text": action, "basis": "inferido"},
                "initial_state": {
                    "text": "Os dois diante do cartaz.",
                    "basis": "observado",
                    "evidence": {"frame_ids": [f0.id]},
                },
                "characters": [
                    {
                        "name": "6 verde",
                        "behavior": [
                            {
                                "text": "Mão no queixo.",
                                "basis": "observado",
                                "evidence": {"frame_ids": [f0.id]},
                            }
                        ],
                        "emotion": {"text": "Encanto.", "basis": "inferido"},
                        "intention": {
                            "text": "Entender a recompensa.",
                            "basis": "inferido",
                            "confidence": "baixa",
                        },
                    }
                ],
                "dialogue": [
                    {"segment_id": seg.id, "speaker": "6 verde", "basis": "inferido", "confidence": "baixa"}
                ],
                "uncertainties": ["Quem fala não é confirmado."],
            }
        ],
    }
    return doc, b0, seg


def _accept_reading(client, project_id, doc):
    proposal = client.post(
        f"/api/projects/{project_id}/narrative/proposals",
        content=json.dumps(doc, ensure_ascii=False).encode("utf-8"),
        headers={"content-type": "application/octet-stream"},
    ).json()["proposal"]
    assert client.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={}).status_code == 200
    return proposal["id"]


def test_proposta_pela_leitura_so_direcao_no_texto_e_duvidas_para_decidir(settings, db, store, piloto):  # noqa: F811
    """D3: o texto de geração leva só direção. Base (visto/inferido), certeza e incertezas ficam na leitura; dúvida
    de locutor e dúvida livre viram decisão no prompt, e o prompt não aprova sem ela."""
    client = TestClient(create_app(settings), base_url=BASE)
    doc, b0, seg = _reading(db, store, piloto)
    doc["blocks"][0]["uncertainties"] = ["Quem fala não é confirmado.", "O frame de 2,10 s está tremido."]
    _accept_reading(client, piloto, doc)
    out = client.post(f"/api/projects/{piloto}/narrative/prompt-proposals", json={}).json()
    first = next(i for i in out["items"] if i["block_id"] == b0.id)
    assert first["prompt_created"] is True and first["proposal_id"] and "action" in first["fields"]
    others = [i for i in out["items"] if i["block_id"] != b0.id]
    assert others and all(i["skipped"].startswith("sem leitura aceita") for i in others)  # não inventa
    proposal = next(p for p in client.get(f"/api/projects/{piloto}/prompt-proposals?status=pending").json()
                    if p["id"] == first["proposal_id"])  # fmt: skip
    action = proposal["fields"]["action"]
    assert "Onde: Rua de terra." in action and "O que acontece: Ela lê a recompensa em voz alta." in action
    assert (
        "o que se vê: Mão no queixo" in action
        and "emoção a transmitir pelo que se vê acima: Encanto" in action
    )
    for technical in ("(visto", "(inferido", "certeza baixa", "Incertezas da leitura", "frame", "tremido"):
        assert technical not in action, technical
    dialogue = proposal["fields"]["dialogue"]
    assert (
        f"6 verde: “{seg.text}”" in dialogue and "certeza baixa" not in dialogue and "locutor" not in dialogue
    )
    assert (
        "sem voz gerada" not in proposal["fields"].get("negatives", "")
        and "português do Brasil" in proposal["fields"]["negatives"]
    )
    assert "camera" not in proposal["fields"] and "composition" not in proposal["fields"]
    # Repetir não cria outra proposta igual.
    again = client.post(
        f"/api/projects/{piloto}/narrative/prompt-proposals", json={"block_ids": [b0.id]}
    ).json()["items"][0]
    assert again["proposal_id"] == first["proposal_id"] and "já tinha sido gerada" in again["warnings"][0]
    # Aceita: as dúvidas essenciais aparecem no prompt e bloqueiam a aprovação; a nota técnica fica só para revisão.
    prompt = get_prompt(db, first["prompt_id"])
    accepted = client.post(f"/api/prompt-proposals/{first['proposal_id']}/accept",
                           json={"expected_prompt_revision": prompt.revision, "fields": first["fields"]})  # fmt: skip
    assert accepted.status_code == 200, accepted.text
    view = accepted.json()
    kinds = sorted(d["kind"] for d in view["reading_doubts"])
    assert kinds == ["leitura", "locutor"], view["reading_doubts"]
    assert view["reading_notes"] == ["O frame de 2,10 s está tremido."] and view["technical_markers"] == []
    assert any(b["kind"] == "doubt" for b in view["blockers"]) and view["can_approve"] is False
    for d in view["reading_doubts"]:
        r = client.post(f"/api/prompts/{view['id']}/doubts", json={"doubt_key": d["key"], "decision": "assumida",
                                                                    "note": "assumido pela direção"})  # fmt: skip
        assert r.status_code == 200, r.text
    after = get_prompt(db, view["id"])
    assert all(d["decision"]["decision"] == "assumida" for d in after.reading_doubts)
    assert not any(b.kind == "doubt" for b in after.blockers)
    bad = client.post(
        f"/api/prompts/{view['id']}/doubts", json={"doubt_key": "locutor:x@y", "decision": "resolvida"}
    )
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unknown_doubt"


def test_texto_antigo_com_notas_da_analise_nao_aprova_nem_exporta(settings, db, store, piloto):  # noqa: F811
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.prompts.service import update_prompt

    approved = _criar_aprovado(db, store, piloto, 1)
    text = "\n".join(
        [
            "(visto = nos frames; dito = nas falas)",
            "Onde: Rua (visto).",
            "Incertezas da leitura (não mostrar como fato): x",
        ]
    )
    edited = update_prompt(db, approved.id, approved.revision, PromptFieldsPatch(action=text), "Coletex")
    assert (
        edited.technical_markers
        and any(b.kind == "technical" for b in edited.blockers)
        and not edited.can_approve
    )
    # Composição antiga com a origem do frame: o estúdio oferece o texto sem a nota (a direção aplica, se quiser).
    old_composition = (
        "Formato 9:16 (vertical). Guia de enquadramento: frame observado no vídeo original em 42,73 s (bloco 07); "
        "use só como referência de composição, não como imagem da adaptação."
    )
    with_origin = update_prompt(
        db, approved.id, edited.revision, PromptFieldsPatch(composition=old_composition), "Coletex"
    )
    assert with_origin.composition_without_origin.endswith(
        "use a imagem de enquadramento anexada só como referência "
        "de composição, não como imagem da adaptação."
    )
    assert "42,73" not in with_origin.composition_without_origin


def test_prompt_aprovado_fica_aprovado_ate_aceitar_e_leitura_mudada_e_apontada(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    approved = _criar_aprovado(db, store, piloto, 1)
    doc, b0, _seg = _reading(db, store, piloto)
    reading_id = _accept_reading(client, piloto, doc)
    item = client.post(
        f"/api/projects/{piloto}/narrative/prompt-proposals", json={"block_ids": [b0.id]}
    ).json()["items"][0]
    assert item["prompt_created"] is False and item["prompt_id"] == approved.id
    still = get_prompt(db, approved.id)
    assert (
        still.revision == approved.revision
        and still.review.state.value == "approved"
        and still.pending_proposals == 1
    )
    accepted = client.post(
        f"/api/prompt-proposals/{item['proposal_id']}/accept",
        json={"expected_prompt_revision": approved.revision, "fields": item["fields"]},
    )
    assert accepted.status_code == 200, accepted.text
    after = get_prompt(db, approved.id)
    assert after.revision == approved.revision + 1 and after.review.state.value != "approved"
    revisions = client.get(f"/api/prompts/{approved.id}/revisions").json()
    assert any(
        r["revision"] == approved.revision for r in revisions
    )  # a revisão aprovada continua no histórico
    assert after.reading_notice is None
    # Nova leitura da cena: o prompt aponta que veio da leitura anterior.
    doc2, _b, _s = _reading(db, store, piloto, action="Ela relê o cartaz, desconfiada.", base=reading_id)
    _accept_reading(client, piloto, doc2)
    notice = get_prompt(db, approved.id).reading_notice
    assert notice and reading_id[:8] in notice and "Proponha de novo pela leitura" in notice
    # Proposta pela leitura nova feita: o aviso não manda propor de novo, aponta a que espera decisão.
    client.post(f"/api/projects/{piloto}/narrative/prompt-proposals", json={"block_ids": [b0.id]})
    notice = get_prompt(db, approved.id).reading_notice
    assert notice and "já está aqui, aguardando decisão" in notice and "Proponha de novo" not in notice


def test_revisao_em_conjunto_aprova_tudo_ou_nada_pela_pessoa(settings, db, store, piloto):  # noqa: F811
    from alterlife.domain.library import BlockCastUpdate, CastLink, EntityCreate
    from alterlife.library.service import create_entity, set_block_cast

    ws = get_workspace(db, store, piloto)
    b0 = ws.blocks[0]
    draft = create_entity(
        db, store, piloto, EntityCreate(kind="prop", name="Chapéu", identity_spec="Chapéu de palha."), "teste"
    )
    from alterlife.prompts.service import prompts_board

    entry = next(e for e in prompts_board(db, piloto).entries if e.block_id == b0.id)
    links = [CastLink(entity_id=m.entity_id, variant_id=m.variant_id) for m in entry.cast]
    set_block_cast(db, b0.id, BlockCastUpdate(links=[*links, CastLink(entity_id=draft.id)]), "teste")
    reviewer = TestClient(
        create_app(
            dataclasses.replace(settings, reviewer_name="Coletex", reviewer_kind="human")
        ),
        base_url=BASE,
    )
    view = reviewer.get(f"/api/projects/{piloto}/review-set?blocks={b0.id}").json()
    kinds = [i["subject_type"] for i in view["items"]]
    assert "library_entity" in kinds and any(
        e["label"].startswith("Prompt da cena 01") for e in view["excluded"]
    )
    # Algo mudou entre abrir e aprovar: nada é aprovado.
    stale = [
        dict(i, revision=i["revision"] + 1) if i["subject_type"] == "library_entity" else i
        for i in view["items"]
    ]
    refused = reviewer.post(f"/api/projects/{piloto}/review-set/approve",
                         json={"block_ids": [b0.id], "items": [{k: i[k] for k in ("subject_type", "subject_id", "revision")} for i in stale]})  # fmt: skip
    assert refused.status_code == 409
    assert reviewer.get(f"/api/projects/{piloto}/review-set?blocks={b0.id}").json()["items"] == view["items"]
    done = reviewer.post(f"/api/projects/{piloto}/review-set/approve",
                      json={"block_ids": [b0.id], "items": [{k: i[k] for k in ("subject_type", "subject_id", "revision")} for i in view["items"]],
                            "note": "Conferência humana do conjunto"})  # fmt: skip
    assert done.status_code == 200, done.text
    assert done.json()["failed"] == []
    assert reviewer.get(f"/api/projects/{piloto}/review-set?blocks={b0.id}").json()["items"] == []
    entity = reviewer.get(f"/api/library/entities/{draft.id}").json()
    assert (
        entity["review"]["state"] == "approved" and entity["review"]["last_decision"]["actor_kind"] == "human"
    )


def test_pacote_desatualizado_e_decisao_da_interface_com_tipo_de_ator(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    prompt = _criar_aprovado(db, store, piloto, 1)
    aprovar_quadro(client, piloto, prompt.block_id)
    export = client.post(
        f"/api/projects/{piloto}/flow/exports", json={"media_kind": "video", "block_ids": [prompt.block_id]}
    ).json()
    listed = client.get(f"/api/projects/{piloto}/flow/exports").json()[0]
    assert listed["id"] == export["id"] and listed["items"][0]["stale_reason"] is None
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.REVOKED, "Coletex")
    listed = client.get(f"/api/projects/{piloto}/flow/exports").json()[0]
    assert listed["items"][0]["stale_reason"] == "o prompt perdeu a aprovação depois da exportação"
    agent = TestClient(
        create_app(
            dataclasses.replace(settings, reviewer_name="Claude Code — agente", reviewer_kind="agent")
        ),
        base_url=BASE,
    )
    from datetime import UTC, datetime, timedelta

    delegation = client.post("/api/autonomia", json={
        "project_id": piloto, "scope_kind": "project", "agent": "Claude",
        "decision_types": ["prompt_cena"],
        "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    })
    assert delegation.status_code == 201, delegation.text
    decided = agent.post("/api/autonomia/decidir", headers={"X-Alterlife-Agente": "Claude"}, json={
        "delegation_id": delegation.json()["id"], "project_id": piloto,
        "decision_type": "prompt_cena", "subject_id": prompt.id, "action": "approved",
        "payload": {"expected_revision": prompt.revision}, "note": "Prompt revisado.",
    })
    assert decided.status_code == 200, decided.text
    assert decided.json()["approved_by_kind"] == "agent"
    assert get_prompt(db, prompt.id).review.last_decision.actor_kind == "agent"


def test_continuidade_por_aparencia_moca_nao_aparece_onde_e_bebe(settings, db, store, piloto):  # noqa: F811
    """Regressão (2.4): “Moça” não pode ser descrita como presente nas cenas em que a personagem é “Bebê”."""
    from alterlife.domain.library import EntityBlockLink, EntityBlocksUpdate, EntityCreate, VariantCreate
    from alterlife.library.service import add_entity_variant, create_entity, set_entity_blocks
    from test_prompts import _criar

    ws = get_workspace(db, store, piloto)
    b1, b2, b3 = ws.blocks[0], ws.blocks[1], ws.blocks[2]
    luna = create_entity(
        db,
        store,
        piloto,
        EntityCreate(kind="character", name="Luna", identity_spec="Cabeça de rosa negra."),
        "t",
    )
    baby = add_entity_variant(
        db, store, luna.id, VariantCreate(name="Bebê", variant_spec="Bebê na manta."), "t"
    )
    girl = add_entity_variant(
        db, store, luna.id, VariantCreate(name="Moça", variant_spec="Moça de vestido escuro."), "t"
    )
    set_entity_blocks(db, store, luna.id, EntityBlocksUpdate(blocks=[
        EntityBlockLink(block_id=b1.id, variant_id=baby.id), EntityBlockLink(block_id=b2.id, variant_id=baby.id),
        EntityBlockLink(block_id=b3.id, variant_id=girl.id),
    ]), "t")  # fmt: skip
    cont = _criar(db, store, piloto, 3).fields.continuity
    luna_lines = [line for line in cont.splitlines() if "Luna" in line]
    assert not any("Moça" in line and ("01" in line or "02" in line) for line in luna_lines), luna_lines
    assert "Luna aparece com outra aparência (“Bebê”) nos blocos 01, 02" in cont
    cont_baby = _criar(db, store, piloto, 1).fields.continuity
    assert "Luna (variante “Bebê”) aparece assim também nos blocos 02" in cont_baby
    assert "Luna aparece com outra aparência (“Moça”) nos blocos 03" in cont_baby


def test_continuidade_vinda_da_proposta_pela_leitura_continua_sendo_do_modelo(settings, db, store, piloto):  # noqa: F811
    """Revisão integrada: a Continuidade trocada pela proposta do próprio estúdio (modelo) continua sendo refeita;
    só a edição da direção a congela (antes, qualquer proposta aceita congelava e o texto velho ficava)."""
    from alterlife.domain.library import EntityBlockLink, EntityBlocksUpdate, EntityCreate
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.library.service import create_entity, set_entity_blocks
    from alterlife.prompts.service import update_prompt
    from test_prompts import _criar

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    prompt = _criar(db, store, piloto, 1)
    doc, b0, _seg = _reading(db, store, piloto)
    _accept_reading(client, piloto, doc)
    luna = create_entity(
        db, store, piloto, EntityCreate(kind="character", name="Luna", identity_spec="Rosa negra."), "t"
    )

    def link(*blocks):
        set_entity_blocks(
            db,
            store,
            luna.id,
            EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=b.id) for b in blocks]),
            "t",
        )

    def propose():
        out = client.post(
            f"/api/projects/{piloto}/narrative/prompt-proposals", json={"block_ids": [b0.id]}
        ).json()
        return out["items"][0]

    link(ws.blocks[0], ws.blocks[1])
    first = propose()
    assert "continuity" in first["fields"]
    current = get_prompt(db, prompt.id)
    accepted = client.post(f"/api/prompt-proposals/{first['proposal_id']}/accept",
                           json={"expected_prompt_revision": current.revision, "fields": first["fields"]})  # fmt: skip
    assert accepted.status_code == 200, accepted.text
    link(ws.blocks[0], ws.blocks[1], ws.blocks[2])
    second = propose()
    assert "continuity" in second["fields"]
    assert not any("editada pela direção" in w for w in second["warnings"])
    # A direção edita a Continuidade: daí em diante ela não é refeita.
    client.post(f"/api/prompt-proposals/{second['proposal_id']}/discard")
    current = get_prompt(db, prompt.id)
    update_prompt(
        db, prompt.id, current.revision, PromptFieldsPatch(continuity="Escrita pela direção."), "Coletex"
    )
    link(ws.blocks[0], ws.blocks[3])
    third = propose()
    assert "continuity" not in third["fields"]
    assert any("editada pela direção" in w for w in third["warnings"])
