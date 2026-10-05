"""Esteira da obra autoral (plano da Esteira autoral, rev. 2): a cena vem do roteiro autoral APROVADO; Biblioteca,
imagens, prompt, aprovação e produção pelos mecanismos de hoje. Contrato EA1: fonte alterada trava só quem a cita;
aprovação atualizada é aviso. Nada é gerado; pacotes só simulados (quadro A por imagem sintética importada)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityPatch, ReferenceAttach, VariantPatch
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    delete_entity,
    delete_variant,
    library_view,
    record_library_decision,
    update_entity,
    update_variant,
    upload_reference_image,
)
from obra_autoral_apoio import blocos, cena, cenas_atuais, decidir, elenco, projeto_vazio, propor

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _com_imagens(db, store, e) -> None:
    """Imagem aprovada para os itens das cenas (na aparência usada), como no ponto 4 da Fase 1."""
    from test_biblioteca import png

    cor = 10
    for key, variant in (("framboesa", "aluna"), ("melancia", None), ("entrada", "manha"), ("entrada", "tarde"),
                         ("caixa", None)):  # fmt: skip
        cor += 30
        asset = upload_reference_image(
            db, store, e.project_id, png(64, 64, (cor, 80, 120)), f"{key}-{variant}.png", "Coletex"
        ).asset
        ref = attach_reference(db, store, e.ids[key], ReferenceAttach(
            asset_id=asset.id, variant_id=e.variants.get(variant) if variant else None, caption=key), "Coletex")  # fmt: skip
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )


def _entity(db, store, project_id: str, entity_id: str):
    return next(x for x in library_view(db, store, project_id).entities if x.id == entity_id)


def _rev(db, store, project_id: str, entity_id: str) -> int:
    return _entity(db, store, project_id, entity_id).revision


def _variant_rev(db, store, project_id: str, entity_id: str, variant_id: str) -> int:
    return next(v for v in _entity(db, store, project_id, entity_id).variants if v.id == variant_id).revision


def _decide(db, store, project_id: str, entity_id: str, decision: Decision) -> None:
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, entity_id, _rev(db, store, project_id, entity_id),
                            decision, "Coletex", "teste")  # fmt: skip


@pytest.fixture
def obra(db, store):
    """c01: entrada de manhã, com a caixa de bolo. c02: entrada de tarde, sem objeto. Assim cada mudança de fonte
    tem uma cena que a cita e outra que não."""
    e = elenco(db, store, projeto_vazio(db))
    _com_imagens(db, store, e)
    tarde = {"entity_id": e.ids["entrada"], "variant_id": e.variants["tarde"]}
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6, [("Oi.", 1, 2)]),
                   cena(e, "A mãe entrega a caixa", 4, props=[], setting=tarde)])  # fmt: skip
    decidir(db, e.project_id)
    return e


def _scene(client, db, project_id: str, key: str) -> dict:
    block_id = blocos(db, project_id)[key]["id"]
    view = client.get(f"/api/projects/{project_id}/pipeline").json()
    return next(s for s in view["scenes"] if s["block_id"] == block_id)


def _origens(client, db, project_id: str) -> dict[str, dict]:
    return {k: _scene(client, db, project_id, k)["stages"][0] for k in ("c01", "c02")}


def _stage(scene: dict, key: str) -> dict:
    return next(s for s in scene["stages"] if s["key"] == key)


def _run(client, project_id: str, scene: dict) -> dict:
    out = client.post(
        f"/api/projects/{project_id}/pipeline/run",
        json={"block_ids": [scene["block_id"]], "expected": {scene["block_id"]: scene["next"]["kind"]}},
    )
    assert out.status_code == 200, out.text
    return out.json()


# ---------------------------------------------------------------- origem


def test_origem_e_o_roteiro_autoral_aprovado(client, db, obra) -> None:
    scene = _scene(client, db, obra.project_id, "c01")
    origem = scene["stages"][0]
    assert (origem["key"], origem["label"], origem["status"], origem["area"]) == (
        "leitura", "Roteiro autoral", "ok", "roteiro"
    )  # fmt: skip
    assert origem["summary"].startswith("Roteiro autoral aprovado (rev. 1")
    titulo = _stage(scene, "titulo")
    assert titulo["status"] == "ok" and titulo["summary"] == "Framboesa esconde a mãe"


def test_revisao_proposta_nao_vale_ate_aprovar(client, db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[0]["title"] = "Título novo ainda não aprovado"
    propor(db, obra, scenes)
    scene = _scene(client, db, obra.project_id, "c01")
    assert _stage(scene, "titulo")["summary"] == "Framboesa esconde a mãe"
    assert any("Revisão 2 proposta" in w for w in scene["stages"][0]["warnings"])


def test_texto_mudou_trava_so_quem_cita_e_renovar_destrava(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, obra.project_id, caixa),
                  EntityPatch(identity_spec="Caixa de papelão com laço azul."), "Coletex")  # fmt: skip
    c01 = _scene(client, db, obra.project_id, "c01")
    origem = c01["stages"][0]
    assert origem["status"] == "bloqueado" and origem["summary"].startswith(
        "Fonte alterada desde a aprovação"
    )
    assert any("Caixa de bolo" in d for d in origem["details"])
    assert c01["next"] is None and "Renove as fontes" in c01["blocker"]
    assert {s["status"] for s in c01["stages"][1:]} == {"espera"}
    c02 = _scene(client, db, obra.project_id, "c02")["stages"][0]
    assert c02["status"] == "ok" and any("esta cena segue" in w for w in c02["warnings"])
    assert authored.script_view(db, obra.project_id).approved_needs_review  # o Roteiro diz o mesmo
    # Renovação legítima (o conteúdo mudou): mesmo texto, fontes de agora, aprovada pela decisão do roteiro.
    propor(db, obra, cenas_atuais(authored.script_view(db, obra.project_id)))
    decidir(db, obra.project_id)
    assert _origens(client, db, obra.project_id)["c01"]["status"] == "ok"


# ---------------------------------------------------------------- EA2


def test_retirar_a_aprovacao_trava_so_quem_cita_sem_renovar_nem_aprovar(client, db, store, obra) -> None:
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.REVOKED)
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and o["c02"]["status"] == "ok"
    assert any("Caixa de bolo" in w and "esta cena segue" in w for w in o["c02"]["warnings"])
    assert len(authored.script_view(db, obra.project_id).revisions) == 1  # nada renovado
    caixa = _entity(db, store, obra.project_id, obra.ids["caixa"])
    assert caixa.review.state != "approved"  # nada aprovado sozinho


def test_aprovar_de_novo_na_mesma_revisao_segue_com_aviso(client, db, store, obra) -> None:
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.REVOKED)
    _decide(db, store, obra.project_id, obra.ids["caixa"], Decision.APPROVED)
    c01 = _origens(client, db, obra.project_id)["c01"]
    assert c01["status"] == "ok"
    assert any(w.startswith("Aprovação atualizada:") and "Caixa de bolo" in w for w in c01["warnings"])
    view = authored.script_view(db, obra.project_id)
    assert not view.approved_needs_review and view.approved_approval_updates  # o Roteiro diz o mesmo


def test_aparencia_alterada_trava_so_quem_a_usa(client, db, store, obra) -> None:
    manha = obra.variants["manha"]
    update_variant(db, store, manha, _variant_rev(db, store, obra.project_id, obra.ids["entrada"], manha),
                   VariantPatch(variant_spec="Luz da manhã com neblina."), "Coletex")  # fmt: skip
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and any("manhã" in d for d in o["c01"]["details"])
    assert o["c02"]["status"] == "ok"  # usa a aparência “tarde” do mesmo cenário


def test_aparencia_retirada_pede_ajustar_a_cena(client, db, store, obra) -> None:
    manha = obra.variants["manha"]
    delete_variant(db, manha, _variant_rev(db, store, obra.project_id, obra.ids["entrada"], manha), "Coletex")
    c01 = _scene(client, db, obra.project_id, "c01")
    assert c01["stages"][0]["status"] == "bloqueado"
    assert "Tire o item da cena ou escolha outro" in c01["blocker"]
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"


def test_item_removido_trava_so_quem_o_cita(client, db, store, obra) -> None:
    caixa = obra.ids["caixa"]
    delete_entity(db, caixa, _rev(db, store, obra.project_id, caixa), "Coletex")
    o = _origens(client, db, obra.project_id)
    assert o["c01"]["status"] == "bloqueado" and any("não está mais ativo" in d for d in o["c01"]["details"])
    assert o["c02"]["status"] == "ok"


def test_esteira_segue_as_fontes_da_aprovada_e_nao_as_da_posterior(client, db, store, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["cast"] = [
        *scenes[1]["cast"],
        {"entity_id": obra.ids["ameixa"], "variant_id": None},
    ]  # só a rev. 2
    propor(db, obra, scenes)
    ameixa = obra.ids["ameixa"]
    update_entity(db, store, ameixa, _rev(db, store, obra.project_id, ameixa),
                  EntityPatch(identity_spec="Ameixa de chapéu."), "Coletex")  # fmt: skip
    view = authored.script_view(db, obra.project_id)
    assert view.needs_review and not view.approved_needs_review
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"  # proposta: não mistura
    decidir(db, obra.project_id, "rejected")
    view = authored.script_view(db, obra.project_id)
    assert view.shown.revision == 1 and not view.shown_needs_review
    assert _origens(client, db, obra.project_id)["c02"]["status"] == "ok"  # recusada: não mistura


def test_aprovada_com_fonte_alterada_e_proposta_em_dia_pede_aprovar_a_proposta(
    client, db, store, obra
) -> None:
    caixa = obra.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, obra.project_id, caixa),
                  EntityPatch(identity_spec="Caixa azul."), "Coletex")  # fmt: skip
    propor(
        db, obra, cenas_atuais(authored.script_view(db, obra.project_id))
    )  # escrita sobre as fontes de agora
    view = authored.script_view(db, obra.project_id)
    assert not view.needs_review and view.approved_needs_review
    c01 = _scene(client, db, obra.project_id, "c01")
    assert c01["stages"][0]["status"] == "bloqueado"
    assert "Aprove no Roteiro autoral a revisão 2 proposta" in c01["blocker"]


# ---------------------------------------------------------------- Biblioteca, Prompt e percurso

LEITURA = {"aplicar_titulo", "aplicar_adaptacao", "aplicar_biblioteca", "propor_prompt", "aceitar_proposta"}


def test_percurso_do_roteiro_aprovado_ao_pacote_pronto(client, db, obra) -> None:
    from quadro_aprovado import aprovar_quadro_montado

    scene = _scene(client, db, obra.project_id, "c01")
    assert _stage(scene, "biblioteca")["status"] == "ok" and _stage(scene, "imagens")["status"] == "ok"
    seen = []
    for _ in range(8):
        scene = _scene(client, db, obra.project_id, "c01")
        if scene["next"] is None:
            break
        seen.append(scene["next"]["kind"])
        result = _run(client, obra.project_id, scene)
        assert all(step["ok"] for step in result["steps"]), result
    assert seen[0] == "aprovar_conjunto" and seen[-1] == "exportar_quadro" and not LEITURA & set(seen)
    assert scene["production"] == "aguarda_quadro" and scene["next"] is None
    aprovar_quadro_montado(client, obra.project_id, scene["block_id"])  # imagem sintética; nada é gerado
    scene = _scene(client, db, obra.project_id, "c01")
    assert scene["next"]["kind"] == "exportar"
    assert all(step["ok"] for step in _run(client, obra.project_id, scene)["steps"])
    scene = _scene(client, db, obra.project_id, "c01")
    assert scene["production"] == "pacote_pronto" and "ainda não gerado" in scene["stages"][-1]["summary"]


def test_item_pendente_aprovado_no_conjunto_nao_trava_roteiro_nem_esteira(client, db, store) -> None:
    """EA1, sem ciclo: roteiro aprovado citando item pendente → conjunto aprova o item → Roteiro e Esteira só avisam."""
    e = elenco(db, store, projeto_vazio(db))
    _com_imagens(db, store, e)
    caixa = e.ids["caixa"]
    update_entity(db, store, caixa, _rev(db, store, e.project_id, caixa),
                  EntityPatch(identity_spec="Caixa de papelão com laço azul."), "Coletex")  # fmt: skip
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6)])  # a fonte gravada: caixa sem aprovação
    decidir(db, e.project_id)
    scene = _scene(client, db, e.project_id, "c01")
    assert any(
        "Caixa de bolo: cadastro ainda sem aprovação" in w for w in _stage(scene, "biblioteca")["warnings"]
    )
    assert scene["next"]["kind"] == "aprovar_conjunto"
    assert any("Caixa de bolo" in line for line in scene["next"]["summary"])
    _run(client, e.project_id, scene)
    origem = _scene(client, db, e.project_id, "c01")["stages"][0]
    assert origem["status"] == "ok" and any(w.startswith("Aprovação atualizada:") for w in origem["warnings"])
    view = authored.script_view(db, e.project_id)
    assert not view.needs_review and view.approval_updates and len(view.revisions) == 1


def test_proposta_pelo_roteiro_autoral_aparece_para_decidir_em_prompts(client, db, obra) -> None:
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.prompts import service as prompts
    from obra_autoral_apoio import roteiros

    p = roteiros(db, obra.project_id)["c02"]
    prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(camera="Close no rosto da mãe (direção)."))
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["camera"] = "Plano aberto."
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    scene = _scene(client, db, obra.project_id, "c02")
    prompt = _stage(scene, "prompt")
    assert prompt["status"] == "bloqueado" and prompt["area"] == "prompts"
    assert prompt["summary"].startswith("Proposta pelo roteiro autoral por decidir")
    assert any("Câmera" in d for d in prompt["details"])
    assert scene["next"] is None and "página Prompts" in scene["blocker"]
    assert (
        roteiros(db, obra.project_id)["c02"].fields.camera == "Close no rosto da mãe (direção)."
    )  # nada sobrescrito


def test_camera_vazia_volta_ao_roteiro_autoral_sem_pergunta_de_direcao(client, db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[0]["camera"] = ""
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    scene = _scene(client, db, obra.project_id, "c01")
    prompt = _stage(scene, "prompt")
    assert prompt["status"] == "bloqueado" and prompt["area"] == "roteiro" and "Câmera" in prompt["summary"]
    assert scene["next"] is None and "Roteiro autoral" in scene["blocker"]
    assert not [c for c in scene["choices"] if c["kind"] == "campo" and c["key"] == "camera"]
