"""Pendências da 2.4: duração por modelo (sem limite universal), referências de identidade ausentes visíveis,
aparência do cenário pela leitura e títulos pela leitura com revisão antes de substituir."""

from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.flow_capabilities import capability
from alterlife.production.duration import duration_fit
from alterlife.projects.service import get_workspace
from alterlife.prompts.service import get_prompt
from quadro_aprovado import aprovar_quadro
from test_prompts import _criar_aprovado, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
LINES = [  # cena de 10,22 s com 6 falas (como a cena 07 da novela), em µs absolutos a partir de 37,6 s
    (37_780_000, 38_780_000, "Anda logo."), (38_780_000, 40_780_000, "A casa ainda está uma bagunça."),
    (40_780_000, 41_780_000, "Sim, pai."), (41_780_000, 43_780_000, "Quando terminar aqui, traz mais chá pra mim."),
    (43_780_000, 45_780_000, "Filha, ela está fazendo o melhor que pode."), (45_780_000, 47_780_000, "Ela nasceu para servir."),
]  # fmt: skip


def test_duracao_vem_do_perfil_e_oferece_dividir_ou_adaptar_sem_truncar():
    import dataclasses

    # Modelo com 8 s CONFIRMADO e máximo não conhecido (o Omni antes de 03/10/2026): "acima do confirmado", não "não cabe".
    sem_maximo = dataclasses.replace(capability("video", "video-omni"), max_clip_us=None)
    omni = duration_fit(sem_maximo, 10_220_000, 37_600_000, LINES)
    assert omni.status == "acima_do_confirmado" and omni.fits is None
    assert omni.confirmed_clip_us == 8_000_000 and omni.max_clip_us is None
    assert (
        "o máximo não é conhecido" in omni.message and "Nada é cortado nem acelerado sozinho" in omni.message
    )
    assert omni.options[-1].startswith("Manter a cena inteira e conferir no Flow")
    assert (
        omni.options[0].startswith("Dividir em 2 cortes nas pausas entre falas")
        and "corte 1: 0,00 s–6,18 s" in omni.options[0]
    )
    assert "Adaptar o ritmo NÃO preserva as falas: elas somam 10,00 s" in omni.options[1]
    short = duration_fit(
        sem_maximo,
        9_000_000,
        0,
        [(0, 2_000_000, "Oi."), (5_000_000, 6_000_000, "Tchau.")],
    )
    assert (
        short.status == "acima_do_confirmado"
        and "Adaptar o ritmo para caber em 8,00 s: as falas somam 3,00 s" in short.options[1]
    )
    unknown = duration_fit(capability("video", None), 10_220_000, 0, [])
    assert unknown.status == "nao_confirmada" and "nenhuma duração de clipe confirmada" in unknown.message
    # Com máximo conhecido (o Omni oferece até 10 s, 03/10/2026), passar dele é "não cabe"; abaixo dele, cabe.
    known = capability("video", "video-omni")
    assert known.max_clip_us == 10_000_000
    assert duration_fit(known, 10_220_000, 37_600_000, LINES).status == "nao_cabe"
    assert duration_fit(known, 9_000_000, 0, []).fits is True
    assert duration_fit(capability("video", "video-veo-fast"), 6_000_000, 0, []).fits is True


def test_pacote_mostra_falta_de_referencia_de_identidade_e_duracao(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    prompt = _criar_aprovado(db, store, piloto, 1)
    aprovar_quadro(client, piloto, prompt.block_id)
    export = client.post(
        f"/api/projects/{piloto}/flow/exports",
        json={"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]},
    ).json()
    item = export["items"][0]
    assert item["reference_mode"] in ("texto", "parcial") and item["identity_gaps"]
    assert all("vai só pelo texto" in g for g in item["identity_gaps"])
    assert item["duration_fit"]["fits"] is True and item["duration_fit"]["confirmed_clip_us"] == 8_000_000
    with zipfile.ZipFile(
        io.BytesIO(client.get(f"/api/flow-exports/{export['id']}/package.zip").content)
    ) as archive:
        listing = archive.read("prompts.txt").decode("utf-8")
        manifest = json.loads(archive.read("manifesto.json"))
    assert "Consistência visual NÃO validada" in listing and "Referências de identidade:" in listing
    assert manifest["items"][0]["identity_gaps"] == item["identity_gaps"]
    fits = get_prompt(db, prompt.id).duration_fits
    # Omni (até 10 s) e Veo (só 8 s) têm máximos diferentes desde 03/10/2026: dois grupos, pelo nome do Flow.
    assert [(f["model_label"], f["fits"]) for f in fits] == [
        ("Omni 1.1 Flash", True),
        ("Veo 3.1 Fast, Veo 3.1 Lite", True),
    ]
    assert "duração planejada" not in fits[0]["message"]


def test_duracao_planejada_diferente_da_cena_pede_estrategia_na_exportacao(settings, db, store, piloto):  # noqa: F811
    """D2: duração planejada ≠ cena só vale com decisão explícita (adaptar ou dividir); a exportação exige resolver ou
    confirmar. Nada é cortado; a duração confirmada não vira máximo."""
    from alterlife.domain.models import Decision, ReviewState
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.prompts.service import record_prompt_decision
    from test_prompts import _criar

    block = get_workspace(db, store, piloto).blocks[0]
    scene = block.source_end_us - block.source_start_us
    planned = scene + 400_000
    prompt = _criar(db, store, piloto, 1, fields=PromptFieldsPatch(
        camera="Plano médio, câmera parada.", style="Animação 3D realista.", planned_duration_us=planned))  # fmt: skip
    assert record_prompt_decision(
        db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex"
    ).review.state == (ReviewState.APPROVED)
    view = get_prompt(db, prompt.id)
    assert view.duration_divergence["decision"] is None and "Decida" in view.duration_divergence["message"]
    client = TestClient(create_app(settings), base_url=BASE)
    aprovar_quadro(client, piloto, prompt.block_id, duration_strategies={prompt.block_id: "adaptar"})
    url = f"/api/projects/{piloto}/flow/exports"
    body = {"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]}
    refused = client.post(url, json=body)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "duration_decision_required"
    assert refused.json()["detail"]["blocks"][0]["planned_us"] == planned
    exported = client.get(f"/api/projects/{piloto}/flow/exports").json()
    assert [e for e in exported if e["media_kind"] == "video"] == []  # nada foi exportado (só o quadro)
    # Confirmar a estratégia na exportação: registra quem decidiu e exporta.
    done = client.post(url, json={**body, "duration_strategies": {prompt.block_id: "adaptar"}})
    assert done.status_code == 201, done.text
    fit = done.json()["items"][0]["duration_fit"]
    assert fit["strategy"] == "adaptar" and "estratégia confirmada" in fit["message"]
    after = get_prompt(db, prompt.id).duration_divergence
    assert after["decision"]["strategy"] == "adaptar" and after["decision"]["actor"]
    again = client.post(url, json=body)  # decisão já registrada para estes valores
    assert (
        again.status_code == 201
        and "Estratégia confirmada" in again.json()["items"][0]["duration_fit"]["message"]
    )
    # Decidir em Prompts com valores velhos é recusado (409).
    stale = client.post(f"/api/prompts/{prompt.id}/duration-decision",
                        json={"strategy": "dividir", "expected_planned_us": planned, "expected_scene_us": 1})  # fmt: skip
    assert stale.status_code == 409


def test_titulos_pela_leitura_com_revisao_e_aparencia_do_cenario(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    prompt = _criar_aprovado(db, store, piloto, 1)
    aprovar_quadro(client, piloto, prompt.block_id)
    package = client.post(
        f"/api/projects/{piloto}/flow/exports", json={"media_kind": "video", "block_ids": [prompt.block_id]}
    ).json()
    ws = get_workspace(db, store, piloto)
    b0 = ws.blocks[0]
    f0 = next(f for f in ws.frames if b0.source_start_us <= f.time_us < b0.source_end_us)
    doc = {
        "project_id": piloto, "agent": "Claude (teste)",
        "blocks": [{
            "block_id": b0.id, "title": "A recompensa no cartaz", "setting_name": "rua de terra",
            "setting_appearance_label": "Dia nublado",
            "setting": {"text": "Rua de terra sob céu nublado.", "basis": "observado", "evidence": {"frame_ids": [f0.id]}},
        }],
    }  # fmt: skip
    proposal = client.post(f"/api/projects/{piloto}/narrative/proposals", content=json.dumps(doc).encode(),
                           headers={"content-type": "application/octet-stream"}).json()["proposal"]  # fmt: skip
    client.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={})
    # Aparência do cenário vem do rótulo da cena; a descrição da cena não vira identidade permanente do cenário.
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    street = next(i for i in plan["items"] if i["kind"] == "setting")
    assert [v["label"] for v in street["variants"]] == ["Dia nublado"] and street["identity"] is None
    # Títulos: prévia sem mudar nada.
    titles = client.get(f"/api/projects/{piloto}/narrative/titles").json()
    assert titles == [{**titles[0], "proposed": "A recompensa no cartaz", "current": b0.title}]
    assert get_workspace(db, store, piloto).blocks[0].title == b0.title
    out = client.post(f"/api/projects/{piloto}/narrative/titles/apply",
                      json={"items": [{"block_id": b0.id, "expected_revision": titles[0]["block_revision"], "title": "A recompensa no cartaz"}]}).json()  # fmt: skip
    assert out["failed"] == [] and "voltam para revisão" in out["message"]
    after = get_workspace(db, store, piloto).blocks[0]
    assert (
        after.title == "A recompensa no cartaz"
        and after.revision == b0.revision + 1
        and after.review.state.value != "approved"
    )
    assert (
        get_prompt(db, prompt.id).review.state.value == "stale"
    )  # o prompt depende da revisão anterior da cena
    # O pacote feito antes aponta que o prompt depende da versão anterior (a cena mudou), sem o prompt mudar de revisão.
    listed = next(
        e for e in client.get(f"/api/projects/{piloto}/flow/exports").json() if e["id"] == package["id"]
    )
    assert "ficou desatualizado depois da exportação" in listed["items"][0]["stale_reason"]
    history = client.get(f"/api/projects/{piloto}/history?limit=20").json()
    assert any(e["event_kind"] == "narrative_titles_applied" for e in history)
    assert client.get(f"/api/projects/{piloto}/narrative/titles").json() == []


def test_continuidade_de_cenario_nao_fala_de_rosto():
    from alterlife.domain.library import EntityKind
    from alterlife.prompts.template import TemplateBlock, TemplateInput, TemplateMember, draft_fields

    sala = TemplateMember(
        kind=EntityKind.SETTING, name="Sala da casa", identity_spec="Sala antiga.", style_spec="",
        other_positions=(6,), other_appearances=(("Noite de chuva", (4, 5)),),
    )  # fmt: skip
    block = TemplateBlock(position=7, title="Cena", start_us=0, end_us=1_000_000, observed_visual="")
    cont = draft_fields(TemplateInput(block=block, aspect_ratio="16:9", members=(sala,))).continuity
    assert "Sala da casa aparece com outra aparência (“Noite de chuva”) nos blocos 04, 05" in cont
    assert "o lugar (arquitetura, móveis, cores) é o mesmo." in cont and "rosto" not in cont


def test_decisao_sem_registro_do_tipo_de_ator_nao_vira_humana(settings, db, store, piloto):  # noqa: F811
    # Decisão gravada sem o registro (como as anteriores à 0016): "não registrado", nunca "humana" por suposição.
    prompt = _criar_aprovado(db, store, piloto, 1)
    assert get_prompt(db, prompt.id).review.last_decision.actor_kind == "not_recorded"
    # Decisão nova pela instância da pessoa: registra "human".
    client = TestClient(create_app(settings), base_url=BASE)
    body = {
        "subject_type": "prompt",
        "subject_id": prompt.id,
        "subject_revision": prompt.revision,
        "decision": "revoked",
    }
    assert client.post("/api/approvals", json=body).json()["decision"]["actor_kind"] == "human"
    assert get_prompt(db, prompt.id).review.last_decision.actor_kind == "human"
