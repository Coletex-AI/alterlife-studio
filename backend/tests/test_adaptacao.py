"""Rodada 3 — adaptação: projeto derivado (mídia reaproveitada, leitura copiada, origem intacta), cópia de item de
outro projeto com origem e versão, decisões por papel, propagação para elenco, ações, locutores e objetos, detector
de traços do original, etapa de imagens na esteira, pacote único do trecho e pacote substituído marcado."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.projects.service import get_workspace
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

BASE = "http://127.0.0.1:8742"
OCTET = {"content-type": "application/octet-stream"}


def _claim(text, frames=(), segments=(), basis="observado"):
    return {
        "text": text,
        "basis": basis,
        "evidence": {"frame_ids": list(frames), "segment_ids": list(segments)},
    }


def _accept(client, project_id, doc):
    created = client.post(
        f"/api/projects/{project_id}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    )
    assert created.status_code == 201, created.text
    assert (
        client.post(
            f"/api/narrative-proposals/{created.json()['proposal']['id']}/accept", json={}
        ).status_code
        == 200
    )


def _reading(ws, block, name="moça de rosa negra", label="Moça"):
    frame = next(f for f in ws.frames if block.source_start_us <= f.time_us < block.source_end_us)
    seg = next(s for s in ws.segments if block.id in s.block_ids and s.start_us >= block.source_start_us)
    return {
        "block_id": block.id,
        "title": "A rosa negra varre",
        "setting_name": "Sala da casa",
        "setting": _claim("Sala com papel de parede de rosas.", [frame.id]),
        "action": _claim("A moça negra varre enquanto a branca toma chá.", [frame.id]),
        "characters": [
            {"name": name, "appearance_label": label, "appearance": _claim("Moça de rosa negra.", [frame.id]),
             "behavior": [_claim("Varre de cabeça baixa.", [frame.id])], "emotion": _claim("Resignação.", basis="inferido")},
        ],
        "objects": [{"name": "vassoura", "text": "Vassoura nas mãos da moça negra.", "basis": "observado",
                     "evidence": {"frame_ids": [frame.id]}}],
        "dialogue": [{"segment_id": seg.id, "speaker": name, "basis": "inferido", "confidence": "media"}],
    }  # fmt: skip


def test_projeto_derivado_reaproveita_midia_copia_leitura_e_preserva_origem(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[1]
    _accept(
        client, piloto, {"project_id": piloto, "agent": "Claude (teste)", "blocks": [_reading(ws, block)]}
    )
    before = client.get(f"/api/projects/{piloto}/narrative").json()
    before_ws = client.get(f"/api/projects/{piloto}").json()

    out = client.post(f"/api/projects/{piloto}/derive", json={"name": "Piloto — adaptação"})
    assert out.status_code == 201, out.text
    derived = out.json()["project_id"]
    assert derived != piloto

    # Origem intacta.
    assert client.get(f"/api/projects/{piloto}/narrative").json() == before
    assert client.get(f"/api/projects/{piloto}").json()["blocks"] == before_ws["blocks"]

    dws = get_workspace(db, store, derived)
    assert dws.project.name == "Piloto — adaptação" and dws.project.derived_from_project_id == piloto
    assert [(b.title, b.source_start_us, b.source_end_us) for b in dws.blocks] == [
        (b.title, b.source_start_us, b.source_end_us) for b in ws.blocks
    ]
    assert [s.text for s in dws.segments] == [s.text for s in ws.segments]
    # Decisões da origem não são herdadas: as cenas do derivado começam sem aprovação.
    assert all(b.review.state.value != "approved" for b in dws.blocks)
    # Mídia e frames reaproveitados por vínculo: disponíveis, mesmos arquivos, nada copiado para o projeto novo.
    assert all(m.availability == "available" for m in dws.media) and dws.media[0].sha256 == ws.media[0].sha256
    assert len(dws.frames) == len(ws.frames) and all(f.availability == "available" for f in dws.frames)
    assert (
        not any(p.is_file() for p in store.project_dir(derived).rglob("*"))
        if store.project_dir(derived).exists()
        else True
    )

    # Leitura copiada com os ids do projeto novo (frames e falas equivalentes).
    reading = next(
        b for b in client.get(f"/api/projects/{derived}/narrative").json()["blocks"] if b["position"] == 2
    )["reading"]
    src = next(b for b in before["blocks"] if b["position"] == 2)["reading"]
    frame_id = reading["setting"]["evidence"]["frame_ids"][0]
    assert frame_id != src["setting"]["evidence"]["frame_ids"][0]
    assert (
        next(f for f in dws.frames if f.id == frame_id).sha256
        == next(f for f in ws.frames if f.id == src["setting"]["evidence"]["frame_ids"][0]).sha256
    )
    seg = next(s for s in dws.segments if s.id == reading["dialogue"][0]["segment_id"])
    assert seg.text == next(s for s in ws.segments if s.id == src["dialogue"][0]["segment_id"]).text
    assert {
        k: v
        for k, v in reading.items()
        if k not in ("block_id", "setting", "action", "characters", "objects", "dialogue")
    } == {
        k: v
        for k, v in src.items()
        if k not in ("block_id", "setting", "action", "characters", "objects", "dialogue")
    }
    assert reading["characters"][0]["name"] == src["characters"][0]["name"]


def _derive(client, project_id, name="Adaptação"):
    out = client.post(f"/api/projects/{project_id}/derive", json={"name": name})
    assert out.status_code == 201, out.text
    return out.json()["project_id"]


def test_copia_de_item_de_outro_projeto_com_origem_e_versao(settings, db, store, piloto):  # noqa: F811
    from alterlife.domain.library import EntityPatch, ReferenceAttach
    from alterlife.library.service import (
        attach_reference,
        get_entity,
        library_view,
        update_entity,
        upload_reference_image,
    )
    from test_biblioteca import png

    client = TestClient(create_app(settings), base_url=BASE)
    derived = _derive(client, piloto)
    source = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    # O item de origem com uma imagem na pasta do projeto de origem (o caso real: a cópia precisa enxergar o arquivo).
    upload = upload_reference_image(db, store, piloto, png(), "6 verde.png")
    attach_reference(db, store, source.id, ReferenceAttach(asset_id=upload.asset.id, caption="retrato"), "t")
    source = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    assert source.references
    catalog = client.get(f"/api/library/catalog?exclude={derived}").json()
    assert any(i["entity_id"] == source.id and i["project_name"] for i in catalog)

    out = client.post(
        f"/api/projects/{derived}/library/copy", json={"source_entity_id": source.id, "name": "Seis (cópia)"}
    )
    assert out.status_code == 201, out.text
    copy = out.json()
    assert (
        copy["entity"]["name"] == "Seis (cópia)" and copy["entity"]["identity_spec"] == source.identity_spec
    )
    assert copy["entity"]["review"]["state"] != "approved"  # a aprovação é de cada projeto
    assert sorted(v["name"] for v in copy["entity"]["variants"]) == sorted(v.name for v in source.variants)
    assert len(copy["entity"]["references"]) == len(source.references)
    assert copy["entity"]["references"] and all(
        r["asset"]["availability"] == "available" for r in copy["entity"]["references"]
    )
    for ref in copy["entity"]["references"]:  # o arquivo está na pasta do projeto novo (link físico ou cópia)
        assert (
            (store.project_dir(derived) / ref["asset"]["relative_path"]).is_file()
            if "relative_path" in ref["asset"]
            else True
        )
    origin = copy["origin"]
    assert origin["source_project_id"] == piloto and origin["source_entity_id"] == source.id
    assert origin["source_entity_revision"] == source.revision and origin["source_project_name"]

    # Repetir não duplica; editar a cópia não muda o original.
    again = client.post(f"/api/projects/{derived}/library/copy", json={"source_entity_id": source.id}).json()
    assert again["entity"]["id"] == copy["entity"]["id"] and again["created"] is False
    update_entity(
        db,
        store,
        copy["entity"]["id"],
        copy["entity"]["revision"],
        EntityPatch(identity_spec="Outra identidade."),
        "t",
    )
    assert get_entity(db, store, source.id).identity_spec == source.identity_spec
    assert get_entity(db, store, source.id).revision == source.revision


def test_papeis_aparencias_glossario_propagacao_e_detector(settings, db, store, piloto):  # noqa: F811
    from alterlife.library.service import library_view

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[1]
    _accept(
        client, piloto, {"project_id": piloto, "agent": "Claude (teste)", "blocks": [_reading(ws, block)]}
    )
    source_reading = client.get(f"/api/projects/{piloto}/narrative").json()
    derived = _derive(client, piloto)
    dblock = get_workspace(db, store, derived).blocks[1]
    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")

    view = client.get(f"/api/projects/{derived}/adaptation/roles").json()
    roles = {r["role_key"]: r for r in view["roles"]}
    assert set(roles) == {"character:moca de rosa negra", "setting:sala da casa", "prop:vassoura"}
    person = roles["character:moca de rosa negra"]
    assert person["scenes"] == [2] and [a["original_label"] for a in person["appearances"]] == ["Moça"]
    assert person["decision"] is None and view["derived_from"]["project_id"] == piloto

    def decide(body):
        out = client.post(f"/api/projects/{derived}/adaptation/roles", json=body)
        assert out.status_code == 200, out.text
        return out.json()

    decided = decide({
        "role_key": "character:moca de rosa negra", "decision": "other_project", "source_entity_id": six.id, "name": "Seis",
        "appearances": [{"original_label": "Moça", "new_variant": {"name": "Moça de avental", "variant_spec": "Avental."}}],
        "traits": [{"original": "rosa negra, desprezada pela família", "equivalent": "seis comum, desprezada"}],
        "rationale": "Mesma função: a irmã posta para servir.",
    })  # fmt: skip
    assert decided["entity_name"] == "Seis" and decided["origin"]["source_entity_id"] == six.id
    assert (
        decided["appearances"][0]["variant_name"] == "Moça de avental"
        and decided["actor_kind"] == settings.reviewer_kind
    )
    first = decide(
        {
            "role_key": "setting:sala da casa",
            "decision": "new",
            "new": {"name": "Cozinha", "identity_spec": "Cozinha simples."},
        }
    )
    again = decide(
        {
            "role_key": "setting:sala da casa",
            "decision": "new",
            "new": {"name": "Cozinha", "identity_spec": "Cozinha de azulejos."},
        }
    )
    assert again["entity_id"] == first["entity_id"] and again["revision"] == 2  # rever não duplica a ficha
    assert [e.name for e in library_view(db, store, derived).entities].count("Cozinha") == 1
    decide(
        {
            "role_key": "prop:vassoura",
            "decision": "new",
            "new": {"name": "vassoura de palha", "identity_spec": "Vassoura."},
        }
    )
    glossary = client.put(f"/api/projects/{derived}/adaptation/glossary", json={"entries": [
        {"original": "moça negra", "replacement": "moça seis"}, {"original": "a branca", "replacement": "a sete"},
        {"original": "papel de parede de rosas", "replacement": "azulejos"}, {"original": "rosa negra", "replacement": ""},
    ]})  # fmt: skip
    assert glossary.status_code == 200, glossary.text

    applied = client.post(f"/api/projects/{derived}/adaptation/apply", json={"block_ids": [dblock.id]})
    assert applied.status_code == 200, applied.text
    cast = {e.name: next(b.variant_id for b in e.blocks if b.block_id == dblock.id)
            for e in library_view(db, store, derived).entities if any(b.block_id == dblock.id for b in e.blocks)}  # fmt: skip
    seis = next(e for e in library_view(db, store, derived).entities if e.name == "Seis")
    assert set(cast) == {"Seis", "Cozinha", "vassoura de palha"}
    assert cast["Seis"] == next(v.id for v in seis.variants if v.name == "Moça de avental")

    made = client.post(
        f"/api/projects/{derived}/narrative/prompt-proposals", json={"block_ids": [dblock.id]}
    ).json()
    item = next(i for i in made["items"] if i["block_id"] == dblock.id)
    proposal = next(
        p
        for p in client.get(f"/api/projects/{derived}/prompt-proposals").json()
        if p["id"] == item["proposal_id"]
    )
    action, dialogue = proposal["fields"]["action"], proposal["fields"]["dialogue"]
    assert "Seis [Moça de avental]" in action and "moça seis" in action.lower() and "a sete" in action
    assert (
        "moça negra" not in action.lower()
        and "papel de parede de rosas" not in action
        and "azulejos" in action
    )
    assert any(line.startswith("Seis:") for line in dialogue.splitlines()), dialogue

    # Detector: um traço do original que sobra no texto vira dúvida do prompt (bloqueia aprovar e exportar).
    board = client.get(f"/api/projects/{derived}/prompts").json()
    prompt = next(e["prompt"] for e in board["entries"] if e["block_id"] == dblock.id)
    # Na adaptação o frame do original não vai no pacote: o texto não manda usar “imagem de enquadramento anexada”.
    assert "enquadramento" not in prompt["fields"]["composition"]
    edited = client.patch(f"/api/prompts/{prompt['id']}", json={"expected_revision": prompt["revision"],
                                                                 "patch": {"still": "Moça de rosa negra varrendo."}})  # fmt: skip
    assert edited.status_code == 200, edited.text
    doubts = [d for d in edited.json()["reading_doubts"] if d["kind"] == "original"]
    assert [d["key"] for d in doubts] == ["original:moca de rosa negra"] and doubts[0]["decision"] is None
    assert any(b["kind"] == "doubt" for b in edited.json()["blockers"])

    # A leitura de origem continua igual.
    assert client.get(f"/api/projects/{piloto}/narrative").json() == source_reading


def test_percurso_da_adaptacao_pela_esteira_com_imagens_e_pacote_unico(settings, db, store, piloto):  # noqa: F811
    from alterlife.library.service import library_view
    from test_esteira import _walk

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[1]
    _accept(
        client, piloto, {"project_id": piloto, "agent": "Claude (teste)", "blocks": [_reading(ws, block)]}
    )
    derived = _derive(client, piloto)
    dblock = get_workspace(db, store, derived).blocks[1]
    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")

    scene = next(
        s
        for s in client.get(f"/api/projects/{derived}/pipeline").json()["scenes"]
        if s["block_id"] == dblock.id
    )
    elenco = next(st for st in scene["stages"] if st["key"] == "elenco")
    assert elenco["status"] == "escolha" and "sem decisão" in elenco["summary"]

    for body in (
        {"role_key": "character:moca de rosa negra", "decision": "other_project", "source_entity_id": six.id, "name": "Seis",
         "appearances": [{"original_label": "Moça", "variant_id": None}]},
        {"role_key": "setting:sala da casa", "decision": "new", "new": {"name": "Cozinha", "identity_spec": "Cozinha simples de azulejos."}},
        {"role_key": "prop:vassoura", "decision": "new", "new": {"name": "vassoura de palha", "identity_spec": "Vassoura de palha."}},
    ):  # fmt: skip
        assert client.post(f"/api/projects/{derived}/adaptation/roles", json=body).status_code == 200
    client.put(
        f"/api/projects/{derived}/adaptation/glossary",
        json={"entries": [{"original": "moça negra", "replacement": "moça seis"}]},
    )

    view = _walk(client, derived, [dblock.id])
    scene = next(s for s in view["scenes"] if s["block_id"] == dblock.id)
    stages = {st["key"]: st for st in scene["stages"]}
    assert stages["elenco"]["status"] == "ok" and scene["production"] == "pacote_pronto"
    assert view["export_defaults"]["mode"] == "adaptation" and scene["package"]["mode"] == "adaptation"
    # A cozinha nova não tem imagem: o prompt de imagem saiu num pacote; esperar a geração não travou o vídeo.
    assert stages["imagens"]["status"] == "externo" and stages["imagens"]["blocking"] is False
    assert view["image_packages"] and any("Cozinha" in i["label"] for i in view["image_packages"][0]["items"])
    first_package = scene["package"]["code"]

    # Imagem gerada importada pelo prefixo do pacote → aprovada no conjunto → prompt atualizado → pacote novo.
    item = next(i for i in view["image_packages"][0]["items"] if "Cozinha" in i["label"])
    frame = next(f for f in get_workspace(db, store, derived).frames)
    from alterlife.projects.service import resolve_file

    with db.read() as conn:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (frame.id,)).fetchone()
        roots = {r["id"]: r["package_root"] for r in conn.execute("SELECT id, package_root FROM imports")}
    content = resolve_file(store, row, roots).read_bytes()
    for each in view["image_packages"][0]["items"]:  # uma imagem por item do pacote (aqui, um frame qualquer)
        imported = client.post(
            f"/api/projects/{derived}/asset-results", content=content,
            headers={"content-type": "application/octet-stream", "X-Nome-Arquivo": f"{each['file_prefix']}_tentativa1.jpg"},
        )  # fmt: skip
        assert imported.status_code in (200, 201), imported.text
    assert item["label"]
    view = _walk(client, derived, [dblock.id])
    scene = next(s for s in view["scenes"] if s["block_id"] == dblock.id)
    stages = {st["key"]: st for st in scene["stages"]}
    assert stages["imagens"]["status"] == "ok" and scene["production"] == "pacote_pronto", (
        stages["imagens"]["details"],
        stages["imagens"]["summary"],
    )
    assert scene["package"]["code"] != first_package
    # Aprovadas no conjunto, as imagens geradas ficaram em uso provisório (a revisão audiovisual não foi feita).
    with db.read() as conn:
        modes = {
            json.loads(r["review_json"])["mode"]
            for r in conn.execute("SELECT review_json FROM asset_results")
        }
    assert modes == {"provisorio"}
    exports = {e["code"]: e for e in client.get(f"/api/projects/{derived}/flow/exports").json()}
    assert exports[first_package]["superseded_by_code"] == scene["package"]["code"]


def test_copia_que_falha_nao_deixa_ficha_pela_metade(settings, db, store, piloto, monkeypatch):  # noqa: F811
    """Se algo falha no meio da cópia (ex.: a imagem), nada fica criado: repetir depois não encontra restos."""
    from alterlife.adaptation import copy as copying
    from alterlife.domain.errors import InvalidOperation
    from alterlife.domain.library import ReferenceAttach
    from alterlife.library.service import attach_reference, library_view, upload_reference_image
    from test_biblioteca import png

    client = TestClient(create_app(settings), base_url=BASE)
    derived = _derive(client, piloto)
    source = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    upload = upload_reference_image(db, store, piloto, png(), "6 verde.png")
    attach_reference(db, store, source.id, ReferenceAttach(asset_id=upload.asset.id), "t")

    def boom(*args, **kwargs):
        raise InvalidOperation("falha simulada na imagem", code="file_missing")

    monkeypatch.setattr(copying, "attach_reference", boom)
    out = client.post(f"/api/projects/{derived}/library/copy", json={"source_entity_id": source.id})
    assert out.status_code == 422
    assert [e.name for e in library_view(db, store, derived).entities] == []


def test_titulo_da_cena_passa_pelo_glossario_no_texto_e_no_pacote(settings, db, store, piloto):  # noqa: F811
    """O título da cena vem da leitura do original: no texto de geração (cabeçalho, continuidade) e no prompts.txt do
    pacote ele sai pelo glossário. Mudar o glossário depois marca o prompt como desatualizado e atualizar troca os
    títulos que o modelo escreveu, sem mexer no resto do texto."""
    import io
    import zipfile

    from alterlife.library.service import library_view
    from test_esteira import _walk

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    first, second = ws.blocks[1], ws.blocks[2]
    docs = [_reading(ws, first), {**_reading(ws, second), "title": "A branca pede chá"}]
    _accept(client, piloto, {"project_id": piloto, "agent": "Claude (teste)", "blocks": docs})
    derived = _derive(client, piloto)
    dws = get_workspace(db, store, derived)
    ids = [dws.blocks[1].id, dws.blocks[2].id]
    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    for body in (
        {"role_key": "character:moca de rosa negra", "decision": "other_project", "source_entity_id": six.id, "name": "Seis",
         "appearances": [{"original_label": "Moça", "variant_id": None}]},
        {"role_key": "setting:sala da casa", "decision": "new", "new": {"name": "Cozinha", "identity_spec": "Cozinha simples de azulejos."}},
        {"role_key": "prop:vassoura", "decision": "new", "new": {"name": "vassoura de palha", "identity_spec": "Vassoura de palha."}},
    ):  # fmt: skip
        assert client.post(f"/api/projects/{derived}/adaptation/roles", json=body).status_code == 200

    def glossary(*pairs):
        out = client.put(f"/api/projects/{derived}/adaptation/glossary",
                         json={"entries": [{"original": o, "replacement": r} for o, r in pairs]})  # fmt: skip
        assert out.status_code == 200, out.text

    def texts(package=True):
        board = client.get(f"/api/projects/{derived}/prompts").json()
        prompts = {e["block_id"]: e["prompt"] for e in board["entries"] if e["block_id"] in ids}
        if not package:
            return prompts, None
        scene = next(
            s
            for s in client.get(f"/api/projects/{derived}/pipeline").json()["scenes"]
            if s["block_id"] == ids[0]
        )
        raw = client.get(f"/api/flow-exports/{scene['package']['export_id']}/package.zip").content
        listing = zipfile.ZipFile(io.BytesIO(raw)).read("prompts.txt").decode("utf-8")
        return prompts, listing

    glossary(("rosa negra", "jabuticaba"), ("a branca", "a lichia"), ("moça negra", "moça seis"))
    _walk(client, derived, ids)
    prompts, listing = texts()
    one, two = prompts[ids[0]], prompts[ids[1]]
    # Na esteira, a cena mostra o título de produção (o do pacote) e guarda o original como referência.
    scene = _scene(client, derived, ids[0])
    assert scene["production_title"] == "A jabuticaba varre" and scene["title"] == "A rosa negra varre"
    approved = [d for r in client.get(f"/api/projects/{derived}/pipeline/runs").json() for s in r["steps"]
                if s["kind"] == "aprovar_conjunto" for d in s["details"]]  # fmt: skip
    assert any(
        d.startswith("Cena 02 — A jabuticaba varre") and "A rosa negra varre" in d for d in approved
    ), approved
    assert one["text"].startswith("Bloco 02 — A jabuticaba varre (") and two["text"].startswith(
        "Bloco 03 — A lichia pede chá ("
    )
    assert "• Segue para o bloco 03 “A lichia pede chá”." in one["fields"]["continuity"]
    assert "• Vem depois do bloco 02 “A jabuticaba varre”." in two["fields"]["continuity"]
    assert "Bloco 02 — A jabuticaba varre" in listing and "Bloco 03 — A lichia pede chá" in listing
    for text in (one["text"], two["text"], one["image_text"], listing):
        assert "rosa negra" not in text.lower() and "a branca" not in text.lower(), text
    assert not [d for p in prompts.values() for d in p["reading_doubts"] if d["kind"] == "original"]
    # A leitura (e o título da cena) continua a do original.
    assert get_workspace(db, store, derived).blocks[1].title == "A rosa negra varre"

    # Termo novo no glossário: o prompt aprovado fica desatualizado (título e continuidade), atualizar troca só os títulos.
    action_before = two["fields"]["action"]
    glossary(
        ("rosa negra", "jabuticaba"), ("a branca", "a lichia"), ("moça negra", "moça seis"), ("chá", "suco")
    )
    prompts, _ = texts(package=False)
    assert prompts[ids[0]]["review"]["state"] == "stale" and prompts[ids[1]]["review"]["state"] == "stale"
    assert any("A lichia pede suco" in c["message"] for c in prompts[ids[0]]["changes"]), prompts[ids[0]][
        "changes"
    ]
    _walk(client, derived, ids)
    prompts, listing = texts()
    assert prompts[ids[1]]["text"].startswith("Bloco 03 — A lichia pede suco (")
    assert "• Segue para o bloco 03 “A lichia pede suco”." in prompts[ids[0]]["fields"]["continuity"]
    assert prompts[ids[1]]["fields"]["action"] == action_before
    assert "Bloco 03 — A lichia pede suco" in listing and "pede chá" not in listing


def test_nenhuma_rota_repetida(settings):
    """Duas rotas com o mesmo método e caminho: só a primeira responde (GET …/adaptation já sombreou o resumo)."""
    from collections import Counter

    routes = Counter(
        (method, route.path)
        for route in create_app(settings).routes
        for method in getattr(route, "methods", None) or ()
    )
    assert [r for r, n in routes.items() if n > 1] == []


# ------------------------------------------------------------------ rodada 3.1: referências, dependências e títulos


def _scene(client, project_id, block_id):
    scenes = client.get(f"/api/projects/{project_id}/pipeline").json()["scenes"]
    return next(s for s in scenes if s["block_id"] == block_id)


def _until(client, project_id, block_id, kind, rounds=12):
    """Executa a esteira numa cena até a próxima ação ser `kind` (escolhas respondidas como na esteira)."""
    from test_esteira import _answers

    for _ in range(rounds):
        scene = _scene(client, project_id, block_id)
        if scene["next"] is None or scene["next"]["kind"] == kind:
            return scene
        out = client.post(
            f"/api/projects/{project_id}/pipeline/run",
            json={"block_ids": [block_id], "expected": {block_id: scene["next"]["kind"]},
                  "choices": _answers(scene) if scene["next"]["needs_choice"] else []},
        )  # fmt: skip
        assert out.status_code == 200 and all(s["ok"] for s in out.json()["steps"]), out.text
    raise AssertionError(f"a esteira não chegou a {kind}")


def _package(client, scene):
    import io
    import zipfile

    raw = client.get(f"/api/flow-exports/{scene['package']['export_id']}/package.zip").content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    manifest = json.loads(archive.read("manifesto.json"))
    item = next(i for i in manifest["items"] if i["block_id"] == scene["block_id"])
    return item, archive.read("prompts.txt").decode("utf-8")


def _frame_package(client, project_id, block_id):
    """O pacote do QUADRO INICIAL da cena (imagem): é nele que as imagens escolhidas do elenco vão como apoio desde
    04/10/2026 — o vídeo em Elementos parte do quadro aprovado."""
    import io
    import zipfile

    packs = [
        x for x in client.get(f"/api/projects/{project_id}/flow/exports").json() if x["frame"] == "inicio"
    ]
    pack = next(x for x in packs if any(i["block_id"] == block_id for i in x["items"]))
    raw = client.get(f"/api/flow-exports/{pack['id']}/package.zip").content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    manifest = json.loads(archive.read("manifesto.json"))
    item = next(i for i in manifest["items"] if i["block_id"] == block_id)
    return item, archive.read("prompts.txt").decode("utf-8")


def _import_images(client, db, store, project_id, package):
    """Uma imagem “gerada” por item do pacote de imagens (aqui, um frame qualquer), importada pelo prefixo."""
    from alterlife.projects.service import resolve_file

    frame = next(f for f in get_workspace(db, store, project_id).frames)
    with db.read() as conn:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (frame.id,)).fetchone()
        roots = {r["id"]: r["package_root"] for r in conn.execute("SELECT id, package_root FROM imports")}
    content = resolve_file(store, row, roots).read_bytes()
    for each in package["items"]:
        out = client.post(
            f"/api/projects/{project_id}/asset-results", content=content,
            headers={"content-type": "application/octet-stream", "X-Nome-Arquivo": f"{each['file_prefix']}_tentativa1.jpg"},
        )  # fmt: skip
        assert out.status_code in (200, 201), out.text


def _derived_scene_two(client, db, store, source, person):
    ws = get_workspace(db, store, source)
    _accept(
        client,
        source,
        {"project_id": source, "agent": "Claude (teste)", "blocks": [_reading(ws, ws.blocks[1])]},
    )
    derived = _derive(client, source)
    for body in (
        person,
        {"role_key": "setting:sala da casa", "decision": "new", "new": {"name": "Cozinha", "identity_spec": "Cozinha simples de azulejos."}},
        {"role_key": "prop:vassoura", "decision": "new", "new": {"name": "vassoura de palha", "identity_spec": "Vassoura de palha."}},
    ):  # fmt: skip
        out = client.post(f"/api/projects/{derived}/adaptation/roles", json=body)
        assert out.status_code == 200, out.text
    return derived, get_workspace(db, store, derived).blocks[1]


def test_imagem_principal_nao_vale_como_imagem_da_aparencia(settings, db, store, piloto):  # noqa: F811
    """A imagem principal (ex.: a adulta) não vai como imagem exata de outra aparência (ex.: menina): a esteira mostra a
    diferença e pede uma decisão por aparência — usar como apoio de identidade, retirar ou preparar a imagem certa —,
    e o pacote registra a decisão, sem declarar consistência visual."""
    from alterlife.domain.models import Decision, SubjectType
    from alterlife.library.asset_prompts import asset_prompts
    from alterlife.library.service import library_view, record_library_decision
    from test_biblioteca import png
    from test_esteira import _walk

    client = TestClient(create_app(settings), base_url=BASE)
    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    # A imagem principal do 6 verde é gerada pelo pacote de imagens (como a da jabuticaba) e aprovada na origem.
    export = client.post(f"/api/projects/{piloto}/asset-exports",
                         json={"art_direction": "Animação 3D cinematográfica, luz suave.", "items": [{"entity_id": six.id}]})  # fmt: skip
    assert export.status_code == 201, export.text
    imported = client.post(
        f"/api/projects/{piloto}/asset-results", content=png(64, 96, (20, 160, 40)),
        headers={"content-type": "application/octet-stream", "x-nome-arquivo": f"{export.json()['items'][0]['file_prefix']}_tentativa1.png"},
    )  # fmt: skip
    assert imported.status_code in (200, 201), imported.text
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, imported.json()["reference_id"], 1,
                            Decision.APPROVED, "Coletex")  # fmt: skip
    derived, dblock = _derived_scene_two(client, db, store, piloto, {
        "role_key": "character:moca de rosa negra", "decision": "other_project", "source_entity_id": six.id, "name": "Seis",
        "appearances": [{"original_label": "Moça", "new_variant": {"name": "Moça de avental", "variant_spec": "Moça jovem, de avental."}}],
    })  # fmt: skip
    seis = next(e for e in library_view(db, store, derived).entities if e.name == "Seis")
    variant = next(v for v in seis.variants if v.name == "Moça de avental")
    key = f"{seis.id}:{variant.id}"

    scene = _until(client, derived, dblock.id, "decidir_referencias")
    assert scene["next"] and scene["next"]["kind"] == "decidir_referencias", scene["next"]
    choice = next(c for c in scene["choices"] if c["kind"] == "referencia")
    assert choice["key"] == key and [o["value"] for o in choice["options"]] == [
        "apoio",
        "remover",
        "preparar",
    ]
    assert "aparência principal" in choice["question"] and "Moça de avental" in choice["question"]
    images = next(s for s in scene["stages"] if s["key"] == "imagens")
    assert images["status"] == "escolha" and images["blocking"] is True
    assert choice["suggestion"] == "preparar"  # a imagem da aparência já pode ser preparada

    # “Usar como apoio” (escolhido na esteira): vai com a função certa, o texto avisa o modelo e o pacote registra.
    out = client.post(f"/api/projects/{derived}/pipeline/run", json={
        "block_ids": [dblock.id], "expected": {dblock.id: "decidir_referencias"},
        "choices": [{"block_id": dblock.id, "kind": "referencia", "key": key, "value": "apoio", "note": "Rosto e cores servem."}],
    })  # fmt: skip
    assert out.status_code == 200 and out.json()["steps"][0]["ok"], out.text
    view = _walk(client, derived, [dblock.id])
    scene = next(s for s in view["scenes"] if s["block_id"] == dblock.id)
    assert scene["production"] == "pacote_pronto", scene["blocker"]
    item, listing = _frame_package(client, derived, dblock.id)  # a imagem de apoio vai no quadro inicial
    sent = [r for r in item["reference_versions"] if r["entity_name"] == "Seis"]
    assert len(sent) == 1 and sent[0]["use"] == "apoio_identidade" and sent[0]["appearance_of"] == "principal"
    assert sent[0]["role_label"].startswith("Apoio de identidade: Seis")
    decided = next(d for d in item["appearance_references"] if d["entity_name"] == "Seis")
    assert decided["variant_name"] == "Moça de avental" and decided["decision"] == "apoio"
    assert decided["actor"] == settings.reviewer_name and decided["actor_kind"] == settings.reviewer_kind
    assert item["reference_mode"] == "parcial"
    assert any(g.startswith("Seis") and "apoio de identidade" in g for g in item["identity_gaps"])
    assert "não da aparência “Moça de avental”" in item["text"]
    assert "Consistência visual NÃO validada" in listing and "Apoio de identidade: Seis" in listing
    # No vídeo (Elementos) a imagem de Seis não vai anexada: a declaração “a imagem anexada…” sai do texto (D7),
    # registrada; a decisão sobre a aparência continua no pacote.
    video_item, _ = _package(client, scene)
    assert "não da aparência “Moça de avental”" not in video_item["text"]
    assert any(c.startswith("Retirada") and "Seis" in c for c in video_item["text_changes"])
    assert any(
        d["entity_name"] == "Seis" and d["decision"] == "apoio" for d in video_item["appearance_references"]
    )
    first = scene["package"]["code"]

    # Mudar a decisão desatualiza o prompt; a esteira atualiza, aprova e o pacote novo vai sem a imagem.
    out = client.post(f"/api/projects/{derived}/appearance-references",
                      json={"entity_id": seis.id, "variant_id": variant.id, "decision": "remover"})  # fmt: skip
    assert out.status_code == 200, out.text
    assert _scene(client, derived, dblock.id)["next"]["kind"] == "atualizar_prompt"
    view = _walk(client, derived, [dblock.id])
    scene = next(s for s in view["scenes"] if s["block_id"] == dblock.id)
    item, _ = _package(client, scene)
    assert scene["package"]["code"] != first
    assert not [r for r in item["reference_versions"] if r["entity_name"] == "Seis"]
    assert any(g.startswith("Seis") and "retirada" in g for g in item["identity_gaps"])
    assert "não da aparência" not in item["text"]

    # “Preparar a imagem certa”: o prompt de imagem da aparência não é mais edição da principal (que manteria altura e
    # proporções) e o vídeo da cena espera a imagem aprovada.
    out = client.post(f"/api/projects/{derived}/appearance-references",
                      json={"entity_id": seis.id, "variant_id": variant.id, "decision": "preparar"})  # fmt: skip
    assert out.status_code == 200, out.text
    view = _walk(client, derived, [dblock.id])
    scene = next(s for s in view["scenes"] if s["block_id"] == dblock.id)
    production = next(s for s in scene["stages"] if s["key"] == "producao")
    assert scene["production"] != "pacote_pronto" and production["status"] == "externo"
    assert "Moça de avental" in production["summary"], production
    assert scene["next"] is None and "Aguarda a imagem certa" in scene["blocker"]
    asset = next(i for i in asset_prompts(db, store, derived).items if i.key == key)
    assert "Edição de imagem" not in asset.text and "Apoio de identidade" in asset.text
    assert any("Moça de avental" in i["label"] for i in view["image_packages"][0]["items"])


def test_imagem_principal_de_que_a_aparencia_depende_entra_na_esteira(settings, db, store, piloto):  # noqa: F811
    """A aparência depende da imagem principal: a esteira põe a principal no pacote de imagens (pode gerar agora), mostra
    a aparência aguardando a referência aprovada e, quando ela chega, oferece a aparência no pacote seguinte."""
    from test_esteira import _walk

    client = TestClient(create_app(settings), base_url=BASE)
    derived, dblock = _derived_scene_two(client, db, store, piloto, {
        "role_key": "character:moca de rosa negra", "decision": "new", "new": {"name": "Lichia", "identity_spec": "Lichia de casca rosada."},
        "appearances": [{"original_label": "Moça", "new_variant": {"name": "Moça de gala", "variant_spec": "Vestido de gala."}}],
    })  # fmt: skip

    scene = _until(client, derived, dblock.id, "exportar_imagens")
    images = next(s for s in scene["stages"] if s["key"] == "imagens")
    assert images["status"] == "pronto", images
    assert any(d.startswith("Pode gerar agora: Personagem: Lichia —") for d in images["details"]), images[
        "details"
    ]
    assert any(d.startswith("Aguarda referência aprovada: Lichia [Moça de gala]") for d in images["details"])
    assert "Prompt de imagem: Personagem: Lichia" in scene["next"]["summary"]

    view = _walk(client, derived, [dblock.id])
    first = view["image_packages"][0]
    labels = [i["label"] for i in first["items"]]
    assert "Personagem: Lichia" in labels and not any("Moça de gala" in label for label in labels)
    images = next(s for s in _scene(client, derived, dblock.id)["stages"] if s["key"] == "imagens")
    assert any(d.startswith("Gerar fora e importar: Lichia [principal]") for d in images["details"]), images

    # A principal volta gerada e é aprovada no conjunto: a aparência fica pronta e vai no pacote seguinte.
    # Com a principal chegando, a aparência fica só com a imagem principal: a esteira pergunta o uso e sugere preparar a
    # imagem certa (o prompt de imagem da aparência fica pronto quando a principal for aprovada).
    _import_images(client, db, store, derived, first)
    choice = next(c for c in _scene(client, derived, dblock.id)["choices"] if c["kind"] == "referencia")
    assert choice["suggestion"] == "preparar" and "Moça de gala" in choice["label"]
    view = _walk(client, derived, [dblock.id])
    assert view["image_packages"][0]["code"] != first["code"]
    assert any("Moça de gala" in i["label"] for i in view["image_packages"][0]["items"])


def test_cena_que_espera_a_imagem_certa_fica_registrada_no_pacote_do_trecho(settings, db, store, piloto):  # noqa: F811
    """Trecho com duas aparências sem imagem própria: uma vai com a principal como apoio, a outra espera a imagem certa.
    O pacote único do trecho leva a primeira e registra a segunda como fora do pacote, com o motivo e a decisão."""
    import io
    import zipfile

    from alterlife.domain.models import Decision, SubjectType
    from alterlife.library.service import library_view, record_library_decision
    from test_biblioteca import png
    from test_esteira import _walk

    client = TestClient(create_app(settings), base_url=BASE)
    six = next(e for e in library_view(db, store, piloto).entities if e.name == "6 verde")
    export = client.post(f"/api/projects/{piloto}/asset-exports",
                         json={"art_direction": "Animação 3D cinematográfica, luz suave.", "items": [{"entity_id": six.id}]})  # fmt: skip
    imported = client.post(
        f"/api/projects/{piloto}/asset-results", content=png(64, 96, (20, 160, 40)),
        headers={"content-type": "application/octet-stream", "x-nome-arquivo": f"{export.json()['items'][0]['file_prefix']}_tentativa1.png"},
    )  # fmt: skip
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, imported.json()["reference_id"], 1,
                            Decision.APPROVED, "Coletex")  # fmt: skip
    ws = get_workspace(db, store, piloto)
    docs = [
        _reading(ws, ws.blocks[1], label="Moça"),
        {**_reading(ws, ws.blocks[2], label="Menina"), "title": "A menina varre"},
    ]
    _accept(client, piloto, {"project_id": piloto, "agent": "Claude (teste)", "blocks": docs})
    derived = _derive(client, piloto)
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
    ids = [b.id for b in get_workspace(db, store, derived).blocks[1:3]]

    view = _walk(client, derived, ids)
    scenes = {s["block_id"]: s for s in view["scenes"]}
    assert scenes[ids[0]]["production"] == "pacote_pronto" and scenes[ids[1]]["production"] != "pacote_pronto"
    raw = client.get(f"/api/flow-exports/{scenes[ids[0]]['package']['export_id']}/package.zip").content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    manifest = json.loads(archive.read("manifesto.json"))
    assert [i["block_id"] for i in manifest["items"]] == [ids[0]]
    waiting = next(s for s in manifest["skipped"] if s["block_id"] == ids[1])
    assert "aguardando a imagem certa" in waiting["reason"] and "“Menina”" in waiting["reason"]
    listing = archive.read("prompts.txt").decode("utf-8")
    assert "Fora deste pacote:" in listing and "Bloco 03" in listing and "preparar a imagem certa" in listing
