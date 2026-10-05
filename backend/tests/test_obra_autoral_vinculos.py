"""Ponto 4 do plano autoral (com o A1 do parecer 51f12ac): cenário, objetos e aparências ligados às cenas, aos
roteiros de produção e aos pacotes — cada caminho mantém a regra aprovada. Pacotes só simulados (nada vai ao Flow).

- Imagem e quadro A: seleção atual (essenciais, um de cada item, limite) com as versões gravadas.
- Elementos: quadro A obrigatório + só as imagens escolhidas para o vídeo; nada é anexado sozinho; excesso bloqueia
  sem reduzir a escolha; imagem escolhida indisponível bloqueia a cena.
- Frames: só os quadros inicial e final fixados."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityPatch, ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    detach_reference,
    record_library_decision,
    update_entity,
    upload_reference_image,
)
from obra_autoral_apoio import (
    aprovar_roteiros,
    blocos,
    cena,
    cenas_atuais,
    decidir,
    elenco,
    projeto_vazio,
    propor,
    roteiros,
)
from quadro_aprovado import aprovar_quadro
from test_biblioteca import png

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def obra(db, store, client):
    e = elenco(db, store, projeto_vazio(db))
    e.refs = {}
    cor = 10
    for key, variant in (("framboesa", "aluna"), ("melancia", None), ("ameixa", None), ("entrada", "manha"),
                         ("cozinha", None), ("caixa", None)):  # fmt: skip
        cor += 30
        asset = upload_reference_image(
            db, store, e.project_id, png(64, 64, (cor, 80, 120)), f"{key}.png", "Coletex"
        ).asset
        ref = attach_reference(db, store, e.ids[key], ReferenceAttach(
            asset_id=asset.id, variant_id=e.variants.get(variant) if variant else None, caption=key), "Coletex")  # fmt: skip
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
        )
        e.refs[key] = ref.id
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6), cena(e, "A mãe entrega a caixa", 4)])
    decidir(db, e.project_id)
    aprovar_roteiros(db, e.project_id)
    return e


def _ids(item, field="reference_versions") -> list[str]:
    return [r["reference_id"] for r in item[field]]


def _export(client, project_id, block_id, **body):
    return client.post(f"/api/projects/{project_id}/flow/exports", json={"block_ids": [block_id], **body})


def test_vinculos_e_texto_com_cenario_e_objetos(db, obra) -> None:
    c01 = roteiros(db, obra.project_id)["c01"]
    kinds = {c.entity_name: (c.entity_kind, c.variant_name) for c in c01.dependencies.cast}
    assert kinds == {
        "Framboesa": ("character", "moça, aluna"), "Dona Melancia": ("character", None),
        "Entrada da escola": ("setting", "manhã"), "Caixa de bolo": ("prop", None),
    }  # fmt: skip
    assert "Entrada da escola" in c01.fields.identity and "manhã" in c01.fields.identity


def test_pacote_de_imagem_leva_cenario_e_objeto_com_versoes(db, client, obra) -> None:
    block = blocos(db, obra.project_id)["c01"]["id"]
    r = _export(client, obra.project_id, block, media_kind="image")
    assert r.status_code == 201, r.text
    item = r.json()["items"][0]
    sent = _ids(item)
    for key in ("framboesa", "melancia", "entrada", "caixa"):
        assert obra.refs[key] in sent
    assert obra.refs["ameixa"] not in sent  # não está na cena
    assert all(ref["reference_revision"] >= 1 and ref["sha256"] for ref in item["reference_versions"])


def test_elementos_so_leva_o_quadro_a_e_o_escolhido(db, store, client, obra) -> None:
    block = blocos(db, obra.project_id)["c01"]["id"]
    aprovar_quadro(client, obra.project_id, block)
    r = _export(
        client, obra.project_id, block, media_kind="video", video_mode="Elementos", model="video-omni"
    )
    assert r.status_code == 201, r.text
    item = r.json()["items"][0]
    assert _ids(item) == [] and len(item["pinned_frames"]) == 1  # vinculados não vão sozinhos
    prompt = roteiros(db, obra.project_id)["c01"]
    chosen = [obra.refs["entrada"], obra.refs["caixa"]]
    r = client.put(f"/api/prompts/{prompt.id}/video-references",
                   json={"expected_revision": prompt.revision, "reference_ids": chosen})  # fmt: skip
    assert r.status_code == 200, r.text
    aprovar_roteiros(db, obra.project_id)
    r = _export(
        client, obra.project_id, block, media_kind="video", video_mode="Elementos", model="video-omni"
    )
    assert r.status_code == 201, r.text
    assert _ids(r.json()["items"][0]) == chosen  # na ordem escolhida
    # Escolha acima do confirmado do modelo (quadro + 4 > 4): bloqueia, sem reduzir a escolha.
    prompt = roteiros(db, obra.project_id)["c01"]
    big = [obra.refs[k] for k in ("framboesa", "melancia", "entrada", "caixa")]
    client.put(
        f"/api/prompts/{prompt.id}/video-references",
        json={"expected_revision": prompt.revision, "reference_ids": big},
    )
    aprovar_roteiros(db, obra.project_id)
    r = _export(
        client, obra.project_id, block, media_kind="video", video_mode="Elementos", model="video-omni"
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "reference_choice_required"
    assert roteiros(db, obra.project_id)["c01"].dependencies.video_reference_ids == big
    # Imagem escolhida que sai da Biblioteca: a cena sai do pacote com a pendência; nada é trocado.
    prompt = roteiros(db, obra.project_id)["c01"]
    client.put(f"/api/prompts/{prompt.id}/video-references",
               json={"expected_revision": prompt.revision, "reference_ids": chosen})  # fmt: skip
    aprovar_roteiros(db, obra.project_id)
    with db.read() as conn:
        rev = conn.execute(
            "SELECT revision FROM library_references WHERE id = ?", (obra.refs["caixa"],)
        ).fetchone()[0]
    detach_reference(db, obra.refs["caixa"], rev, "Coletex")
    r = _export(
        client, obra.project_id, block, media_kind="video", video_mode="Elementos", model="video-omni"
    )
    assert r.status_code == 422 and "desatualizada" in r.text  # a dependência mudou: a cena sai do pacote
    prompt = roteiros(db, obra.project_id)["c01"]
    cast = [{"entity_id": c.entity_id, "entity_revision": c.entity_revision, "variant_id": c.variant_id,
             "variant_revision": c.variant_revision} for c in prompt.dependencies.cast]  # fmt: skip
    r = client.post(f"/api/prompts/{prompt.id}/refresh", json={
        "expected_revision": prompt.revision, "expected_block_revision": blocos(db, obra.project_id)["c01"]["revision"],
        "entity_versions": cast, "mode": "keep_fields"})  # fmt: skip
    assert r.status_code == 200, r.text
    assert r.json()["video_reference_problems"]  # a escolha continua, com a pendência visível
    aprovar_roteiros(db, obra.project_id, ["c01"])
    r = _export(
        client, obra.project_id, block, media_kind="video", video_mode="Elementos", model="video-omni"
    )
    assert r.status_code == 422 and "revise a escolha" in r.text
    assert roteiros(db, obra.project_id)["c01"].dependencies.video_reference_ids == chosen  # nada trocado


def test_frames_so_leva_os_quadros_fixados(db, client, obra) -> None:
    block = blocos(db, obra.project_id)["c01"]["id"]
    aprovar_quadro(client, obra.project_id, block, "inicio")
    aprovar_quadro(client, obra.project_id, block, "fim", color=(90, 90, 200))
    r = _export(client, obra.project_id, block, media_kind="video", video_mode="Frames", model="video-omni")
    assert r.status_code == 201, r.text
    item = r.json()["items"][0]
    assert _ids(item) == [] and len(item["pinned_frames"]) == 2


def test_aparencia_do_cenario_trocada_so_na_c02(db, obra) -> None:
    antes = {k: p.revision for k, p in roteiros(db, obra.project_id).items()}
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["setting"] = {"entity_id": obra.ids["entrada"], "variant_id": obra.variants["tarde"]}
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    depois = roteiros(db, obra.project_id)
    assert depois["c01"].revision == antes["c01"] and depois["c02"].revision == antes["c02"] + 1
    assert "tarde" in depois["c02"].fields.identity


def test_mudanca_na_biblioteca_nao_rematerializa(db, store, obra) -> None:
    antes_b = blocos(db, obra.project_id)
    update_entity(db, store, obra.ids["entrada"], 1, EntityPatch(identity_spec="Fachada nova."), "Coletex")
    view = authored.script_view(db, obra.project_id)
    assert view.needs_review and any(c.ref_id == obra.ids["entrada"] for c in view.changes)
    for p in roteiros(db, obra.project_id).values():
        assert any(c.kind == "entity" and c.subject_id == obra.ids["entrada"] for c in p.changes)
    assert blocos(db, obra.project_id) == antes_b  # nada foi rematerializado
