"""Pacote de IMAGENS DE REFERÊNCIA da Biblioteca: prompt de imagem pela ficha aprovada, dependências entre aparências,
imagens de apoio, pacote oficial e importação das imagens geradas (ligadas pelo prefixo AL-<código>-R<nn>).

Motivo (02/10/2026): as referências desenhadas em SVG saíram no vídeo real; o retrato do cartaz não mostrava a
variante esguia e o Caju perdeu a castanha e o bigode. As referências finais precisam ser geradas a partir das fichas.
"""

from __future__ import annotations

import io
import json
import zipfile
from urllib.parse import quote

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import attach_reference, record_library_decision, upload_reference_image
from test_biblioteca import png
from test_prompts import _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
ART = "Animação 3D cinematográfica de longa-metragem, texturas realistas, luz quente de manhã."


def _client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _items(client, project):
    return {i["label"]: i for i in client.get(f"/api/projects/{project}/asset-prompts").json()["items"]}


def _import(client, project, name, color, model=None):
    headers = {"content-type": "application/octet-stream", "x-nome-arquivo": quote(name)}
    if model:
        headers["x-modelo-geracao"] = quote(model)
    return client.post(f"/api/projects/{project}/asset-results", content=png(64, 96, color), headers=headers)


def _reference(client, project, reference_id):
    entities = client.get(f"/api/projects/{project}/library").json()["entities"]
    return next(r for e in entities for r in e["references"] if r["id"] == reference_id)


def _approve_reference(client, project, reference_id):
    ref = _reference(client, project, reference_id)
    answer = client.post(
        "/api/approvals",
        json={"subject_type": "library_reference", "subject_id": reference_id, "subject_revision": ref["revision"], "decision": "approved"},
    )  # fmt: skip
    assert answer.status_code in (200, 201), answer.text


def test_prompt_de_imagem_sai_da_ficha_com_corpo_inteiro_e_dependencia(settings, db, store, piloto):  # noqa: F811
    client = _client(settings)
    view = client.get(f"/api/projects/{piloto}/asset-prompts").json()
    items = {i["label"]: i for i in view["items"]}
    six = _entidade(db, store, piloto, "6 verde")
    main = items["Personagem: 6 verde"]
    assert main["ready"] is True and main["support"] == [] and main["generated_count"] == 0
    assert "Quem é (não pode mudar): " + six.identity_spec in main["text"]
    assert "corpo inteiro, da cabeça aos pés" in main["text"] and "Texto na imagem: nenhum" in main["text"]
    assert "Nada de desenho plano" in main["text"]  # direção de arte padrão
    # A outra aparência é só nomeada: a descrição dela (o que muda) não vai para a imagem da principal.
    assert "“Depois da transformação”) não entram nesta imagem" in main["text"]  # o piloto tem duas aparências
    assert six.variants[-1].variant_spec[:30] not in main["text"]
    # A aparência “Depois” só sai depois da imagem gerada e aprovada da aparência principal (mesmo rosto).
    later = items["Personagem: 6 verde — aparência “Depois da transformação”"]
    assert later["ready"] is False and "Gere, importe e aprove primeiro" in later["blockers"][0]
    assert six.style_spec[:30] not in later["text"]  # a descrição da principal não vai para a imagem da aparência
    prop = next(i for label, i in items.items() if label.startswith("Objeto:"))
    assert "em português, escrito exatamente assim" in prop["text"] and "da cabeça aos pés" not in prop["text"]
    blocked = client.post(
        f"/api/projects/{piloto}/asset-exports",
        json={"art_direction": ART, "items": [{"entity_id": six.id, "variant_id": later["variant_id"]}]},
    )
    assert blocked.status_code == 422 and blocked.json()["detail"]["code"] == "asset_item_blocked"


def test_pacote_importacao_e_aparencia_com_o_mesmo_rosto(settings, db, store, piloto):  # noqa: F811
    client = _client(settings)
    six = _entidade(db, store, piloto, "6 verde")
    created = client.post(
        f"/api/projects/{piloto}/asset-exports", json={"art_direction": ART, "items": [{"entity_id": six.id}]}
    )
    assert created.status_code == 201, created.text
    export = created.json()
    item = export["items"][0]
    assert item["file_prefix"] == f"AL-{export['code']}-R01" and export["art_direction"] == ART
    assert f"Direção de arte (igual em todas as imagens deste projeto): {ART}" in item["text"]
    package = client.get(f"/api/asset-exports/{export['id']}/package.zip")
    with zipfile.ZipFile(io.BytesIO(package.content)) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("manifesto.json"))
        text = archive.read(f"prompts/{item['file_prefix']}.txt").decode("utf-8")
    assert {"LEIA-ME.txt", "prompts.txt", "manifesto.json"} <= set(names)
    assert text == item["text"] + "\n"  # o texto do pacote é exatamente o da revisão da ficha
    assert manifest["items"][0]["entity_revision"] == six.revision and manifest["art_direction"] == ART
    # Sem prefixo ou de outro pacote: recusa explicada.
    assert _import(client, piloto, "foto.png", (1, 2, 3)).json()["detail"]["code"] == "missing_prefix"
    assert _import(client, piloto, "AL-ffffff-R01.png", (1, 2, 3)).json()["detail"]["code"] == "unknown_export"
    # Importar liga ao item, em rascunho, marcado como gerado; não aprova.
    imported = _import(client, piloto, f"{item['file_prefix']}_tentativa2.png", (90, 20, 60), "Nano Banana 2")
    assert imported.status_code == 200, imported.text
    result = imported.json()
    assert result["model"] == "Nano Banana 2"
    assert result["created"] is True and result["variant_id"] is None and "rascunho" in result["message"]
    ref = _reference(client, piloto, result["reference_id"])
    assert ref["review"]["state"] == "draft" and "tentativa 2" in ref["caption"]
    assert "modelo Nano Banana 2 (informado)" in ref["caption"]
    with db.read() as conn:  # a origem do asset guarda o modelo informado
        origin = json.loads(conn.execute("SELECT provenance_json FROM assets WHERE id = ?", (ref["asset"]["id"],)).fetchone()[0])
    assert origin["kind"] == "asset_generation" and origin["model"] == "Nano Banana 2" and origin["attempt"] == 2
    again = _import(client, piloto, f"{item['file_prefix']}_tentativa2.png", (90, 20, 60)).json()
    assert again["created"] is False and again["reference_id"] == result["reference_id"]
    later_label = "Personagem: 6 verde — aparência “Depois da transformação”"
    assert _items(client, piloto)[later_label]["ready"] is False  # ainda em rascunho
    _approve_reference(client, piloto, result["reference_id"])
    later = _items(client, piloto)[later_label]
    assert later["ready"] is True and later["support"][0]["reference_id"] == result["reference_id"]
    assert later["support"][0]["generated"] is True
    # Prompt de EDIÇÃO (02/10): começa pela mudança, separa Alterar × Preservar e não repete a ficha.
    text = later["text"]
    assert text.startswith("Edição de imagem — Personagem: 6 verde — aparência “Depois da transformação”.")
    assert "Edite a única imagem anexada (6 verde, aparência principal)" in text.splitlines()[1]
    assert "Preservar exatamente como na imagem anexada:" in text
    assert "• rosto, cabeça (forma e tamanho) e cor da pele;" in text  # genérico: nada específico de um personagem
    assert "• altura total e comprimento do tronco, dos braços e das pernas;" in text
    assert "• pose, enquadramento, escala, fundo, luz e acabamento." in text
    for gone in ("Direção de arte", "Quem é", "85%", "Evitar", "mesmas proporções", "Imagens anexadas (na ordem)"):
        assert gone not in text, gone
    assert _items(client, piloto)["Personagem: 6 verde"]["generated_count"] == 1
    second = client.post(
        f"/api/projects/{piloto}/asset-exports",
        json={"art_direction": ART, "items": [{"entity_id": six.id, "variant_id": later["variant_id"]}]},
    ).json()
    support = second["items"][0]["support"]
    assert support[0]["file"].startswith(f"apoio/AL-{second['code']}-R01/1-")
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/asset-exports/{second['id']}/package.zip").content)) as archive:
        assert support[0]["file"] in archive.namelist()
    # A imagem da aparência volta para a aparência certa.
    back = _import(client, piloto, f"AL-{second['code']}-R01_tentativa1.png", (10, 120, 40)).json()
    assert back["variant_id"] == later["variant_id"]
    _approve_reference(client, piloto, back["reference_id"])
    # Correção: refazer a aparência com a principal (rosto) + a versão anterior dela mesma (roupa e acabamento).
    redo = client.post(
        f"/api/projects/{piloto}/asset-exports",
        json={"art_direction": ART, "items": [{"entity_id": six.id, "variant_id": later["variant_id"],
              "support_reference_ids": [result["reference_id"], back["reference_id"]]}]},
    ).json()["items"][0]  # fmt: skip
    assert "Edite a imagem anexada 1 (6 verde, aparência principal)" in redo["text"]
    assert "Imagem anexada 2: Versão anterior desta imagem — 6 verde (Depois da transformação)" in redo["text"]
    assert redo["warnings"] == []


def test_cartaz_com_a_figura_retratada_e_aviso_de_imagem_provisoria(settings, db, store, piloto):  # noqa: F811
    client = _client(settings)
    six = _entidade(db, store, piloto, "6 verde")
    cartaz = next(e for e in client.get(f"/api/projects/{piloto}/library").json()["entities"] if e["kind"] == "prop")
    # A aparência principal não deve substituir a figura aprovada da variante no cartaz.
    portrait = png(8, 8, (5, 5, 5))
    asset = upload_reference_image(db, store, piloto, portrait, "figura-esguia.png").asset
    other_asset = upload_reference_image(db, store, piloto, png(8, 8, (200, 100, 20)), "principal.png").asset
    other = attach_reference(db, store, six.id, ReferenceAttach(asset_id=other_asset.id))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, other.id, other.revision, Decision.APPROVED, "Coletex"
    )
    variant = six.variants[-1]
    provisional = attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id, variant_id=variant.id))
    body = {"art_direction": ART, "items": [{"entity_id": cartaz["id"], "support_reference_ids": [provisional.id]}]}
    refused = client.post(f"/api/projects/{piloto}/asset-exports", json=body)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "support_not_approved"
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, provisional.id, provisional.revision, Decision.APPROVED, "Coletex"
    )
    export = client.post(f"/api/projects/{piloto}/asset-exports", json=body).json()
    item = export["items"][0]
    support = item["support"]
    assert [(s["reference_id"], s["variant_id"], s["sha256"]) for s in support] == [
        (provisional.id, variant.id, asset.sha256)
    ]
    package = client.get(f"/api/asset-exports/{export['id']}/package.zip")
    assert package.status_code == 200
    with zipfile.ZipFile(io.BytesIO(package.content)) as archive:
        assert archive.read(support[0]["file"]) == portrait
        assert [n for n in archive.namelist() if n.startswith("apoio/")] == [support[0]["file"]]
        manifest = json.loads(archive.read("manifesto.json"))
        assert manifest["items"][0]["support"][0]["reference_id"] == provisional.id
