"""Rodada 3.2 — a idade é da aparência, não da identidade; o pacote de imagens antigo fica marcado como substituído;
a decisão sobre a imagem principal pode ser revista pela Esteira, com o que ela afeta."""

from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.ages import age_conflict, ages_in, describes_appearance
from alterlife.library.asset_prompts import asset_prompts
from alterlife.library.service import library_view, record_library_decision
from alterlife.projects.service import get_workspace
from test_adaptacao import BASE, _accept, _derive, _reading
from test_biblioteca import png
from test_esteira import _walk
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

ADULT = " Mulher adulta, voz feminina."


def test_idade_por_palavras_e_por_anos():
    assert set(ages_in("Esfera roxa. Mulher adulta, voz feminina.")) == {"adulta"}
    assert set(ages_in("Menina pequena (uns 6 anos), avental claro.")) == {"crianca"}
    assert set(ages_in("Moça jovem e esguia.")) == {"adulta"}
    assert ages_in("Cabeça de jabuticaba, olhos castanhos.") == {}
    conflict = age_conflict(
        "Luna", "Cabeça roxa. Mulher adulta, voz feminina.", "Menina", "Menina de uns 6 anos."
    )
    assert conflict and "“Mulher adulta, voz feminina”" in conflict and "“Menina”" in conflict
    assert age_conflict("Luna", "Mulher adulta.", "Moça", "Moça jovem e esguia.") is None  # a mesma faixa
    assert age_conflict("Luna", "Cabeça roxa, voz feminina.", "Menina", "Menina de uns 6 anos.") is None
    # O Estilo da ficha ora é a aparência principal (sai para quem está noutra aparência), ora só o acabamento (fica).
    assert describes_appearance("Antes da transformação: estatura baixa, corpo redondo; vestido de chita.")
    assert describes_appearance("Mulher adulta.")
    assert not describes_appearance("No original: render 3D realista, texturas envelhecidas, luz quente.")


def _setup(client, db, store, source):
    """Derivado com “Seis” (cópia do 6 verde, imagem principal gerada e aprovada) em duas cenas: “Moça de avental”
    (imagem principal como apoio) e “Menina” (preparar a imagem certa)."""
    six = next(e for e in library_view(db, store, source).entities if e.name == "6 verde")
    export = client.post(f"/api/projects/{source}/asset-exports",
                         json={"art_direction": "Animação 3D cinematográfica, luz suave.", "items": [{"entity_id": six.id}]})  # fmt: skip
    imported = client.post(
        f"/api/projects/{source}/asset-results", content=png(64, 96, (20, 160, 40)),
        headers={"content-type": "application/octet-stream", "x-nome-arquivo": f"{export.json()['items'][0]['file_prefix']}_tentativa1.png"},
    )  # fmt: skip
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, imported.json()["reference_id"], 1,
                            Decision.APPROVED, "Coletex")  # fmt: skip
    ws = get_workspace(db, store, source)
    docs = [
        _reading(ws, ws.blocks[1], label="Moça"),
        {**_reading(ws, ws.blocks[2], label="Menina"), "title": "A menina varre"},
    ]
    _accept(client, source, {"project_id": source, "agent": "Claude (teste)", "blocks": docs})
    derived = _derive(client, source)
    for body in (
        {"role_key": "character:moca de rosa negra", "decision": "other_project", "source_entity_id": six.id, "name": "Seis",
         "appearances": [{"original_label": "Moça", "new_variant": {"name": "Moça de avental", "variant_spec": "Moça jovem, de avental."}},
                         {"original_label": "Menina", "new_variant": {"name": "Menina", "variant_spec": "Menina de uns 6 anos."}}]},
        {"role_key": "setting:sala da casa", "decision": "new", "new": {"name": "Cozinha", "identity_spec": "Cozinha simples."}},
        {"role_key": "prop:vassoura", "decision": "new", "new": {"name": "vassoura de palha", "identity_spec": "Vassoura de palha."}},
    ):  # fmt: skip
        assert client.post(f"/api/projects/{derived}/adaptation/roles", json=body).status_code == 200
    seis = next(e for e in library_view(db, store, derived).entities if e.name == "Seis")
    looks = {v.name: v.id for v in seis.variants}
    for name, decision in (("Moça de avental", "apoio"), ("Menina", "preparar")):
        out = client.post(f"/api/projects/{derived}/appearance-references",
                          json={"entity_id": seis.id, "variant_id": looks[name], "decision": decision})  # fmt: skip
        assert out.status_code == 200, out.text
    return derived, seis, looks, [b.id for b in get_workspace(db, store, derived).blocks[1:3]]


def _edit(client, entity_id, **patch):
    revision = client.get(f"/api/library/entities/{entity_id}").json()["revision"]
    out = client.patch(
        f"/api/library/entities/{entity_id}", json={"expected_revision": revision, "patch": patch}
    )
    assert out.status_code == 200, out.text
    return out.json()


def _zip(client, export_id):
    archive = zipfile.ZipFile(io.BytesIO(client.get(f"/api/flow-exports/{export_id}/package.zip").content))
    return json.loads(archive.read("manifesto.json")), archive.read("prompts.txt").decode("utf-8")


def test_idade_da_identidade_nao_contamina_a_aparencia(settings, db, store, piloto):  # noqa: F811
    """“Quem é” com “Mulher adulta” e a aparência “Menina”: o prompt de imagem não sai (contradição apontada para a
    Biblioteca), a cena mostra o bloqueio. Corrigida a ficha (idade na aparência principal), o prompt de imagem da
    Menina sai sem a idade adulta, o texto do vídeo da Moça segue a ficha nova (sem a aparência principal no Estilo),
    e os pacotes antigos — de vídeo e de imagens — ficam marcados como substituídos."""
    client = TestClient(create_app(settings), base_url=BASE)
    derived, seis, looks, ids = _setup(client, db, store, piloto)
    identity = seis.identity_spec
    # Estilo da ficha como aparência principal (corpo e roupa), como na Luna do ensaio.
    principal_style = "Estatura baixa, corpo bem redondo, vestido de chita amarelo."
    _edit(client, seis.id, identity_spec=identity + ADULT, style_spec=principal_style)
    menina = f"{seis.id}:{looks['Menina']}"

    item = next(i for i in asset_prompts(db, store, derived).items if i.key == menina)
    assert not item.ready and item.conflicts and "Mulher adulta" in item.conflicts[0]
    view = _walk(client, derived, ids)
    scenes = {s["block_id"]: s for s in view["scenes"]}
    images = next(s for s in scenes[ids[1]]["stages"] if s["key"] == "imagens")
    assert images["status"] == "bloqueado" and "Corrigir a ficha" in scenes[ids[1]]["blocker"], scenes[ids[1]]
    assert scenes[ids[0]]["production"] == "pacote_pronto"
    first_video = scenes[ids[0]]["package"]
    _, listing = _zip(client, first_video["export_id"])
    assert "Mulher adulta" in listing  # o pacote de antes da correção leva a ficha antiga
    # A aparência principal não vai no Estilo de quem está em outra aparência.
    assert principal_style not in listing
    first_images = view["image_packages"][0]
    assert [i["label"] for i in first_images["items"]] == ["Cenário: Cozinha"]

    # Correção da ficha: a idade sai de “Quem é” e fica na aparência principal (Estilo da ficha).
    _edit(
        client,
        seis.id,
        identity_spec=identity + " Voz feminina.",
        style_spec="Mulher adulta. " + principal_style,
    )
    item = next(i for i in asset_prompts(db, store, derived).items if i.key == menina)
    assert item.conflicts == [] and "Mulher adulta" not in item.text
    assert "Quem é (identidade, igual em todas as aparências)" in item.text
    assert "Idade, estatura, proporções do corpo e roupa: as da aparência “Menina”" in item.text
    assert "Apoio de identidade" in item.text

    view = _walk(client, derived, ids)
    scenes = {s["block_id"]: s for s in view["scenes"]}
    # Vídeo da Moça: prompt atualizado pela Esteira; Identidade segue a ficha nova; o pacote antigo fica substituído.
    package = scenes[ids[0]]["package"]
    assert package["code"] != first_video["code"]
    manifest, listing = _zip(client, package["export_id"])
    text = manifest["items"][0]["text"]
    assert "Mulher adulta" not in text and "Voz feminina." in text
    exports = client.get(f"/api/projects/{derived}/flow/exports").json()
    old = next(x for x in exports if x["code"] == first_video["code"])
    assert old["superseded_by_code"] == package["code"]
    # Imagens: o pacote novo leva a Menina e de novo a Cozinha (ainda não gerada); o antigo fica substituído.
    newest = view["image_packages"][0]
    labels = [i["label"] for i in newest["items"]]
    assert labels == ["Personagem: Seis — aparência “Menina”", "Cenário: Cozinha"], labels
    old_images = next(x for x in view["image_packages"] if x["code"] == first_images["code"])
    assert old_images["superseded_by_code"] == newest["code"]
    assert old_images["items"][0]["replaced_by"] == newest["code"]
    listed = client.get(f"/api/projects/{derived}/asset-exports").json()
    assert (
        next(x for x in listed if x["code"] == first_images["code"])["superseded_by_code"] == newest["code"]
    )


def test_rever_decisao_pela_esteira_mostra_cenas_e_desatualiza(settings, db, store, piloto):  # noqa: F811
    """A Esteira lista a decisão vigente de cada aparência (escolha, quem, cenas, o que muda). Trocar “preparar” por
    “apoio” desatualiza o item do pacote de imagens e o prompt da cena; a Esteira atualiza, aprova e exporta de novo;
    a decisão anterior fica no histórico."""
    client = TestClient(create_app(settings), base_url=BASE)
    derived, seis, looks, ids = _setup(client, db, store, piloto)
    view = _walk(client, derived, ids)
    decisions = {d["variant_name"]: d for d in view["appearance_decisions"]}
    assert set(decisions) == {"Moça de avental", "Menina"}
    menina = decisions["Menina"]
    position = view["scenes"][[s["block_id"] for s in view["scenes"]].index(ids[1])]["position"]
    assert menina["decision"] == "preparar" and menina["scenes"] == [position]
    assert [o["value"] for o in menina["options"]] == ["apoio", "remover", "preparar"]
    assert "espera" in menina["effects"]["preparar"] and "não espera" in menina["effects"]["apoio"]
    assert any("fica desatualizado" in line for line in menina["affected"]), menina["affected"]
    images = view["image_packages"][0]
    assert any(i["label"].endswith("“Menina”") for i in images["items"])  # a imagem certa foi pedida
    assert any(line.startswith(f"Pacote de imagens {images['code']}") for line in menina["affected"])
    moca = decisions["Moça de avental"]
    assert moca["decision"] == "apoio" and any("pacote" in line for line in moca["affected"])

    out = client.post(f"/api/projects/{derived}/appearance-references",
                      json={"entity_id": seis.id, "variant_id": looks["Menina"], "decision": "apoio",
                            "note": "Revisto: a imagem da adulta serve só como apoio."})  # fmt: skip
    assert out.status_code == 200, out.text
    view = client.get(f"/api/projects/{derived}/pipeline").json()
    menina = next(d for d in view["appearance_decisions"] if d["variant_name"] == "Menina")
    assert menina["decision"] == "apoio" and [h["decision"] for h in menina["history"]] == ["preparar"]
    item = next(i for i in view["image_packages"][0]["items"] if i["label"].endswith("“Menina”"))
    assert item["stale_reason"] and "mudou" in item["stale_reason"]
    scene = next(s for s in view["scenes"] if s["block_id"] == ids[1])
    assert scene["next"]["kind"] == "atualizar_prompt", scene

    view = _walk(client, derived, ids)
    scene = next(s for s in view["scenes"] if s["block_id"] == ids[1])
    assert scene["production"] == "pacote_pronto", scene["blocker"]  # a cena não espera mais a imagem certa
    manifest, _ = _zip(client, scene["package"]["export_id"])
    item = next(i for i in manifest["items"] if i["block_id"] == ids[1])
    decided = next(d for d in item["appearance_references"] if d["variant_name"] == "Menina")
    assert decided["decision"] == "apoio" and decided["note"].startswith("Revisto")


def test_prompt_de_video_nao_aprova_com_idade_contraditoria(db, store, piloto):  # noqa: F811
    """A Identidade do vídeo leva “Quem é” junto com a aparência da cena: se as duas declaram idades diferentes, o
    prompt não aprova e diz o que corrigir na ficha."""
    from alterlife.domain.library import EntityPatch, VariantPatch
    from alterlife.library.service import update_entity, update_variant
    from test_prompts import _criar

    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    update_entity(
        db, store, six.id, six.revision, EntityPatch(identity_spec=six.identity_spec + ADULT), "Coletex"
    )
    before = next(v for v in six.variants if v.name == "Antes da transformação")
    update_variant(
        db, store, before.id, before.revision, VariantPatch(variant_spec="Menina de uns 6 anos."), "Coletex"
    )
    prompt = _criar(db, store, piloto, 1)
    blocker = next(b for b in prompt.blockers if b.label.startswith("Idade de “6 verde”"))
    assert blocker.kind == "appearance" and "Mulher adulta" in blocker.message and not prompt.can_approve
