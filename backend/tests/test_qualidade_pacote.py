"""F2-21 — qualidade do pacote de vídeo: escolha padrão das imagens (regra do agente) e conferência do pacote.

(a) Cena SEM escolha das imagens do vídeo: o estúdio PROPÕE a escolha padrão (essenciais com imagem da própria
    aparência, depois os só com a principal, ordem do elenco, até o limite do modelo com o Quadro A) e só a grava por
    ação explícita, como revisão em rascunho com autor "regra do agente". Nunca troca escolha existente; a exportação
    não anexa nada sozinha, mas avisa.
(b) Conferência do pacote exportado contra o roteiro aprovado, pelo texto exato do zip: ok/falta/diverge por item.

Nada fala com o Flow; quadros por importação manual simulada.
"""

from __future__ import annotations

import hashlib
import io
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import EntityKind
from alterlife.domain.models import Decision
from alterlife.domain.prompts import AppearanceSupport, CastVersion, PromptDependencies, ReferenceVersion
from alterlife.production.package_check import duration_entry
from alterlife.prompts.flow_refs import AGENT_RULE_ACTOR, default_video_choice
from alterlife.prompts.service import record_prompt_decision
from quadro_aprovado import aprovar_quadro
from test_fila_cenas import _cena
from test_flow import BASE, _cartaz_com_imagem, _export
from test_prompts import _entidade, piloto  # noqa: F401 - fixture
from test_video_elementos import _omni_com_limite


def _ref(rid: str, scope: str | None) -> ReferenceVersion:
    return ReferenceVersion(reference_id=rid, reference_revision=1, asset_id=f"a-{rid}", sha256=rid[0] * 64,
                            scope=scope)  # fmt: skip


def _member(eid, name, refs, decision=None, kind=EntityKind.CHARACTER) -> CastVersion:
    support = AppearanceSupport(decision=decision, actor="Coletex", actor_kind="human", at="t") if decision else None
    return CastVersion(entity_id=eid, entity_revision=1, entity_kind=kind, entity_name=name,
                       variant_id="v" if decision else None, variant_revision=1 if decision else None,
                       variant_name="Moça" if decision else None, references=refs, support=support)  # fmt: skip


def _deps(cast, essentials) -> PromptDependencies:
    return PromptDependencies(block_id="b", block_revision=1, block_position=1, block_title="Cena", block_start_us=0,
                              block_end_us=1, cast=cast, essential_entity_ids=essentials)  # fmt: skip


# ------------------------------------------------------------------ (a) regra padrão, pura


def test_regra_padrao_propria_antes_da_principal_ordem_do_elenco_e_limite():
    cast = [
        _member("luna", "Luna", [_ref("lp", "principal")], decision="apoio"),  # só a principal (apoio)
        _member("alba", "Alba", [_ref("ap", "aparencia"), _ref("a2", "aparencia")]),
        _member("rei", "Rei", []),  # essencial sem imagem
        _member("cartaz", "Cartaz", [_ref("cp", "aparencia")], kind=EntityKind.PROP),
        _member("extra", "Extra", [_ref("ep", "aparencia")]),  # não essencial: nunca entra
        _member("pai", "Pai", [_ref("pp", "principal")], decision="remover"),  # principal retirada
    ]
    deps = _deps(cast, ["cartaz", "rei", "luna", "alba", "pai"])
    full = default_video_choice(deps)
    assert [(c.entity_name, r.reference_id) for c, r, _ in full.chosen] == [
        ("Alba", "ap"),  # própria aparência, na ordem do elenco (não na ordem dos essenciais), uma imagem por item
        ("Cartaz", "cp"),
        ("Luna", "lp"),  # depois, só com a principal
    ]
    assert len(full.pending) == 2 and "Rei" in full.pending[0] and "Pai" in full.pending[1]
    cut = default_video_choice(deps, limit=2)
    assert [c.entity_name for c, _, _ in cut.chosen] == ["Alba", "Cartaz"]
    assert [c.entity_name for c, _, _ in cut.left_out] == ["Luna"]
    assert default_video_choice(_deps(cast, [])).chosen == []  # sem essenciais, sem proposta


# ------------------------------------------------------------------ (a) aplicar pela API


def _essenciais(client, prompt_id: str, entity_ids: list[str]) -> dict:
    current = client.get(f"/api/prompts/{prompt_id}").json()
    out = client.put(f"/api/prompts/{prompt_id}/essentials",
                     json={"expected_revision": current["revision"], "entity_ids": entity_ids})  # fmt: skip
    assert out.status_code == 200, out.text
    return out.json()


def _aplicar(client, view: dict, model: str = "video-omni"):
    return client.post(f"/api/prompts/{view['id']}/video-references/default",
                       json={"expected_revision": view["revision"], "model": model})  # fmt: skip


def _ids(db, store, piloto):  # noqa: F811
    return {n: _entidade(db, store, piloto, n).id for n in ("6 verde", "7 dourado", "Cartaz WANTED")}


def test_escolha_padrao_fica_registrada_como_regra_do_agente(settings, db, store, piloto):  # noqa: F811
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["6 verde"], ids["Cartaz WANTED"], ids["7 dourado"]])
    # Proposta visível, sem aplicar: o Cartaz (imagem própria) antes dos dois só com a principal, na ordem do elenco.
    assert marked["video_reference_choice"] is None and marked["dependencies"]["video_reference_ids"] is None
    proposed = [c["entity_name"] for c in marked["video_reference_default"]["candidates"]]
    assert proposed == ["Cartaz WANTED", "6 verde", "7 dourado"]
    applied = _aplicar(client, marked)
    assert applied.status_code == 200, applied.text
    view = applied.json()
    assert view["revision"] == marked["revision"] + 1 and view["review"]["state"] != "approved"  # aprove de novo
    assert [r["entity_name"] for r in view["video_references"]] == proposed  # Omni: 4 com o Quadro A
    choice = view["video_reference_choice"]
    assert choice["origin"] == "regra_padrao" and choice["actor"] == AGENT_RULE_ACTOR
    assert choice["requested_by"] == settings.reviewer_name and choice["revision"] == view["revision"]
    assert "Cartaz WANTED: essencial com imagem da própria aparência" in choice["reasons"]
    assert view["video_reference_default"] is None
    revision = client.get(f"/api/prompts/{prompt.id}/revisions").json()[0]
    assert revision["change_kind"] == "video_references_default" and revision["actor"] == AGENT_RULE_ACTOR
    history = client.get(f"/api/projects/{piloto}/history").json()
    event = next(h for h in history if h["event_kind"] == "prompt_video_references_default")
    assert event["actor"] == AGENT_RULE_ACTOR and "não escolha humana" in event["summary"]
    assert event["details"]["actor_kind"] == "agent" and event["details"]["requested_by"] == settings.reviewer_name
    again = _aplicar(client, view)  # a regra não sobrescreve nem a própria escolha
    assert again.status_code == 422 and again.json()["detail"]["code"] == "video_reference_choice_exists"


def test_escolha_humana_nunca_e_trocada_pela_regra(settings, db, store, piloto):  # noqa: F811
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["Cartaz WANTED"], ids["6 verde"]])
    six_ref = next(r["reference_id"] for c in marked["dependencies"]["cast"] if c["entity_id"] == ids["6 verde"]
                   for r in c["references"])  # fmt: skip
    human = client.put(f"/api/prompts/{prompt.id}/video-references",
                       json={"expected_revision": marked["revision"], "reference_ids": [six_ref]}).json()  # fmt: skip
    assert human["video_reference_choice"]["origin"] == "manual"
    refused = _aplicar(client, human)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "video_reference_choice_exists"
    assert client.get(f"/api/prompts/{prompt.id}").json()["dependencies"]["video_reference_ids"] == [six_ref]
    # “Só o Quadro A” escolhido pela pessoa (lista vazia, gravada como null) também é escolha: a regra não entra.
    cleared = client.put(f"/api/prompts/{prompt.id}/video-references",
                         json={"expected_revision": human["revision"], "reference_ids": []}).json()  # fmt: skip
    assert cleared["dependencies"]["video_reference_ids"] is None
    assert cleared["video_reference_choice"]["origin"] == "manual" and cleared["video_reference_default"] is None
    refused = _aplicar(client, cleared)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "video_reference_choice_exists"


def test_limite_do_modelo_conta_o_quadro_a(settings, db, store, piloto, monkeypatch):  # noqa: F811
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["7 dourado"], ids["6 verde"], ids["Cartaz WANTED"]])
    _omni_com_limite(monkeypatch, 1)  # só o Quadro A cabe
    empty = _aplicar(client, marked)
    assert empty.status_code == 422 and empty.json()["detail"]["code"] == "video_reference_default_empty"
    _omni_com_limite(monkeypatch, 3)  # Quadro A + 2
    view = _aplicar(client, marked).json()
    assert [r["entity_name"] for r in view["video_references"]] == ["Cartaz WANTED", "6 verde"]
    assert any("7 dourado" in r and "ficou fora pelo limite" in r for r in view["video_reference_choice"]["reasons"])
    unknown = _aplicar(client, view, model="video-inventado")
    assert unknown.status_code == 422 and unknown.json()["detail"]["code"] == "video_model_unknown"


def test_essencial_sem_imagem_fica_pendente_e_o_pacote_avisa(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)  # só o 6 verde tem imagem
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["7 dourado"], ids["6 verde"]])
    default = marked["video_reference_default"]
    assert [c["entity_name"] for c in default["candidates"]] == ["6 verde"]
    assert len(default["pending"]) == 1 and "7 dourado" in default["pending"][0]
    record_prompt_decision(db, prompt.id, marked["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, prompt.block_id)
    # Sem aplicar: o pacote NÃO anexa nada sozinho, mas avisa o que falta e a escolha padrão disponível.
    item = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])["items"][0]
    assert item["reference_versions"] == [] and item["video_reference_choice"] is None
    warnings = " ".join(item["reference_warnings"])
    assert "Sem escolha das imagens do vídeo: vai só o Quadro A" in warnings
    assert "Escolha padrão disponível (regra do agente): 6 verde" in warnings
    assert "“7 dourado” é essencial nesta cena e vai sem imagem própria no vídeo" in warnings
    applied = _aplicar(client, client.get(f"/api/prompts/{prompt.id}").json()).json()
    assert any("7 dourado" in r and "não tem imagem utilizável" in r for r in applied["video_reference_choice"]["reasons"])


# ------------------------------------------------------------------ (b) conferência do pacote


def _pacote_elementos(settings, db, store, piloto):  # noqa: F811
    """Cena 01 com os três essenciais, escolha padrão aplicada e aprovada, Quadro A aprovado e pacote Omni."""
    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["6 verde"], ids["Cartaz WANTED"]])
    view = _aplicar(client, marked).json()
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    return client, export


def _entries(check: dict) -> dict:
    return {e["key"]: e for e in check["items"][0]["entries"]}


def test_conferencia_do_pacote_ok_pelo_texto_exato(settings, db, store, piloto):  # noqa: F811
    client, export = _pacote_elementos(settings, db, store, piloto)
    out = client.get(f"/api/flow-exports/{export['id']}/check", params={"video_mode": "Elementos"})
    assert out.status_code == 200, out.text
    check = out.json()
    entries = _entries(check)
    assert check["status"] == "ok" and check["package_file"] == "ok", [e for e in entries.values() if e["status"] != "ok"]
    assert entries["campo:camera"]["found"] == "Câmera: Plano médio, câmera parada na altura dos olhos."
    assert entries["campo:action"]["status"] == "ok" and entries["campo:continuity"]["status"] == "ok"
    assert "campo:dialogue" not in entries  # sem falas no roteiro aprovado
    assert [k for k in entries if k.startswith("essencial:")] and all(
        e["status"] == "ok" for k, e in entries.items() if k.startswith("essencial:")
    )
    assert entries["imagem:quadro-inicio"]["status"] == "ok"
    assert len([k for k in entries if k.startswith("imagem:") and k != "imagem:quadro-inicio"]) == 2
    assert entries["escolha"]["found"].startswith("escolha padrão (regra do agente)")
    assert entries["imagens:limite"]["found"] == "3" and entries["duracao"]["status"] == "ok"
    listing = client.get(f"/api/flow-exports/{export['id']}/package.zip").content
    with zipfile.ZipFile(io.BytesIO(listing)) as archive:
        txt = archive.read("prompts.txt").decode("utf-8")
    assert "Imagens do vídeo: ESCOLHA PADRÃO (regra do agente, não escolha humana)" in txt


def _adulterar(path, edit_text, swap_reference: bool) -> None:
    with zipfile.ZipFile(path) as archive:
        members = {n: archive.read(n) for n in archive.namelist()}
    for name in list(members):
        if name.startswith("prompts/") and name.endswith(".txt"):
            members[name] = edit_text(members[name].decode("utf-8")).encode("utf-8")
    if swap_reference:
        ref = next(n for n in sorted(members) if n.startswith("referencias/") and "quadro" not in n)
        members[ref] = b"outra imagem"
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)


def test_conferencia_detecta_linha_de_direcao_ausente_e_imagem_trocada(settings, db, store, piloto):  # noqa: F811
    from alterlife.production.flow import flow_export_file

    client, export = _pacote_elementos(settings, db, store, piloto)
    path, _ = flow_export_file(db, store, export["id"])
    camera = "Câmera: Plano médio, câmera parada na altura dos olhos."
    # Linha presente com outro conteúdo: diverge, com o trecho encontrado.
    _adulterar(path, lambda t: t.replace("Plano médio", "Plano geral"), swap_reference=False)
    check = client.get(f"/api/flow-exports/{export['id']}/check").json()
    entries = _entries(check)
    assert check["status"] == "diverge" and check["package_file"] == "diverge"  # o zip não é o registrado
    assert entries["campo:camera"]["status"] == "diverge" and entries["campo:camera"]["expected"] == camera
    assert entries["campo:camera"]["found"] == "Câmera: Plano geral, câmera parada na altura dos olhos."
    # Linha de direção ausente e imagem trocada no zip.
    _adulterar(path, lambda t: t.replace(camera.replace("médio", "geral") + "\n", ""), swap_reference=True)
    entries = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())
    assert entries["campo:camera"]["status"] == "falta" and entries["campo:camera"]["expected"] == camera
    assert entries["texto"]["status"] == "diverge" and entries["texto"]["expected"] == camera
    assert entries["campo:action"]["status"] == "ok"  # o resto continua conferido
    swapped = [e for e in entries.values() if e["detail"].startswith("Imagem trocada")]
    assert len(swapped) == 1 and swapped[0]["found"].endswith(hashlib.sha256(b"outra imagem").hexdigest())


def test_conferencia_frames_x_elementos(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    aprovar_quadro(client, piloto, prompt.block_id)
    aprovar_quadro(client, piloto, prompt.block_id, "fim", color=(120, 120, 200))
    frames = _export(client, piloto, media_kind="video", video_mode="Frames", model="video-omni",
                     block_ids=[prompt.block_id])  # fmt: skip
    entries = _entries(client.get(f"/api/flow-exports/{frames['id']}/check").json())
    assert entries["modo"]["status"] == "ok" and entries["imagem:quadro-fim"]["status"] == "ok"
    assert "escolha" not in entries  # Frames: só Início e Fim
    wrong = _entries(client.get(f"/api/flow-exports/{frames['id']}/check", params={"video_mode": "Elementos"}).json())
    assert wrong["modo"]["status"] == "diverge" and wrong["modo"]["found"] == "Frames"
    elements = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    entries = _entries(client.get(f"/api/flow-exports/{elements['id']}/check", params={"video_mode": "Frames"}).json())
    assert entries["modo"]["status"] == "diverge" and entries["modo"]["expected"] == "Frames"
    old = _entries(client.get(f"/api/flow-exports/{frames['id']}/check").json())  # o de Frames foi substituído
    assert old["substituido"]["status"] == "diverge" and old["substituido"]["found"] == f"substituído por {elements['code']}"
    image = _export(client, piloto, media_kind="image", block_ids=[prompt.block_id])
    refused = client.get(f"/api/flow-exports/{image['id']}/check")
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "package_check_video_only"


def test_conferencia_aponta_cena_sem_escolha_e_quadro_que_mudou(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    ids = _ids(db, store, piloto)
    marked = _essenciais(client, prompt.id, [ids["6 verde"]])
    record_prompt_decision(db, prompt.id, marked["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    entries = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())
    escolha = entries["escolha"]  # personagens indo só com o Quadro A sem escolha de ninguém: divergência (C11)
    assert escolha["status"] == "diverge" and escolha["expected"] == "escolha padrão: 6 verde"
    aprovar_quadro(client, piloto, prompt.block_id, color=(10, 200, 10))  # outro Quadro A aprovado depois
    entries = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())
    assert entries["imagem:quadro-inicio"]["status"] == "diverge" and entries["aprovacao"]["status"] == "diverge"


def test_so_quadro_a_com_personagens_diverge_salvo_escolha_explicita(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)  # sem essenciais: não há escolha padrão
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    check = client.get(f"/api/flow-exports/{export['id']}/check").json()
    escolha = _entries(check)["escolha"]
    assert check["status"] == "diverge" and escolha["status"] == "diverge" and "C11" in escolha["detail"]
    assert escolha["expected"] == "imagens dos personagens ou “só o Quadro A” escolhido na cena"
    # A pessoa escolhe “só o Quadro A” numa cena ainda sem escolha: vira revisão (escolha explícita) e passa.
    view = client.get(f"/api/prompts/{prompt.id}").json()
    only_a = client.put(f"/api/prompts/{prompt.id}/video-references",
                        json={"expected_revision": view["revision"], "reference_ids": []}).json()  # fmt: skip
    assert only_a["revision"] == view["revision"] + 1 and only_a["video_reference_choice"]["origin"] == "manual"
    record_prompt_decision(db, prompt.id, only_a["revision"], Decision.APPROVED, "Coletex")
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    entries = _entries(client.get(f"/api/flow-exports/{export['id']}/check").json())
    assert entries["escolha"]["status"] == "ok" and export["items"][0]["reference_versions"] == []


def test_duracao_cabe_pela_tolerancia_de_40ms_e_nao_alem():
    def fit(planned_us, fits=False):
        return {"fits": fits, "status": "nao_cabe", "planned_us": planned_us, "max_clip_us": 10_000_000,
                "message": "não cabe num clipe"}  # fmt: skip

    assert duration_entry(fit(10_030_000)).status == "ok"  # Parte 1: 10,03 s no máximo de 10 s
    assert duration_entry(fit(10_040_000)).status == "ok"
    assert duration_entry(fit(10_041_000)).status == "diverge"
    assert duration_entry(fit(10_030_000, fits=None)).status == "falta"  # máximo não conhecido: não conferida
    assert duration_entry(None).status == "falta"
