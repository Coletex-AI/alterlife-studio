"""Retorno da geração externa (transferência manual): importar → recebido → verificação técnica → revisão audiovisual.

- o arquivo liga ao item/aparência ou bloco do pacote e à revisão (pelo prefixo ou escolhido à mão na importação);
- o RECIBO separa o que o pacote pediu do que foi informado sobre a execução real; desconhecido é aceito;
- o recibo em JSON é conferido (projeto, pacote, item, revisão, SHA-256) e nunca aprova;
- a verificação técnica compara com o que a tarefa pediu: orientação oposta bloqueia (com o motivo), o resto é ressalva;
- a revisão audiovisual registra nome e tipo do ator; critério não avaliado fica pendente; ressalva exige nota;
- imagem ligada a item desatualizado não aprova; cada tentativa fica guardada.

Arquivos sintéticos: validam a importação e os bloqueios, não a qualidade audiovisual.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import subprocess
from urllib.parse import quote

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.projects.service import get_workspace
from alterlife.review.sets import build_review_set
from midia_sintetica import FFMPEG, make_video, needs_ffmpeg
from quadro_aprovado import aprovar_quadro, aprovar_quadros_esperando
from test_biblioteca import png
from test_flow import cenario  # noqa: F401 - fixture (prompt aprovado no bloco 1)
from test_prompts import _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
ART = "Animação 3D cinematográfica de longa-metragem, texturas realistas, luz quente de manhã."
OCTET = "application/octet-stream"


def _agent(settings):
    agent = dataclasses.replace(settings, reviewer_name="Claude Code — agente (teste)", reviewer_kind="agent")
    return TestClient(create_app(agent), base_url=BASE)


def _send_video(client, project, data, name, **headers):
    return client.post(
        f"/api/projects/{project}/flow/results", content=data,
        headers={"content-type": OCTET, "x-nome-arquivo": quote(name), **headers},
    )  # fmt: skip


def _receipt_doc(project, package, item, revision, data, **receipt):
    return {
        "format": "alterlife.recibo-execucao/1", "project_id": project, "package": package, "item": item,
        "revision": revision, "file": {"name": "x", "sha256": hashlib.sha256(data).hexdigest()},
        "receipt": {"executor": "Antigravity (transferência manual)", **receipt},
    }  # fmt: skip


@needs_ffmpeg
def test_video_sem_prefixo_recibo_e_revisao_do_agente(cenario, settings, tmp_path):  # noqa: F811
    client, project, approved, _draft, _asset = cenario
    aprovar_quadro(client, project, approved.block_id)
    export = client.post(f"/api/projects/{project}/flow/exports", json={"model": "video-omni"}).json()
    item = export["items"][0]
    data = make_video(tmp_path / "saida.mp4", [("grade", 2.0)], audio=[(0.0, 1.0)]).read_bytes()

    # Sem o prefixo no nome: o item é escolhido na importação (ligação manual, registrada).
    out = _send_video(
        client,
        project,
        data,
        "saida-antigravity.mp4",
        **{"x-pacote-id": export["id"], "x-item": item["code"]},
    )
    assert out.status_code == 201, out.text
    result = out.json()["result"]
    received = result["stages"]["received"]
    assert (
        result["association"] == "chosen"
        and received["link"] == "manual"
        and "à mão" in received["link_label"]
    )
    # O pedido pelo pacote é só sugestão: nada vira uso confirmado sem recibo.
    assert (
        received["requested"]["model_suggestion"] == "Vídeo — Omni 1.1 Flash" and received["receipt"] is None
    )
    assert received["receipt_status"] == "nao_informado" and received["unknown"] == ["recibo não informado"]
    assert received["requested"]["revision"] == f"prompt revisão {approved.revision}"
    assert result["audio_default"] == "preserve"
    review = result["stages"]["review"]
    assert review["status"] == "pendente" and [c["status"] for c in review["criteria"]] == [
        "nao_avaliado"
    ] * len(review["criteria"])

    # Recibo pelo formulário: desconhecido aceito explicitamente; referência fora do pacote é recusada.
    url = f"/api/flow-results/{result['id']}/receipt"
    bad = client.put(url, json={"references": "informadas", "references_used": ["nao-esta-no-pacote.jpg"]})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unknown_reference"
    ok = client.put(url, json={"attempt": 2, "executor": "Antigravity", "audio_origin": "tts_externo",
                               "audio_treatment": "lip_sync"}).json()  # fmt: skip
    receipt = ok["stages"]["received"]["receipt"]
    assert (
        receipt["model"] is None and receipt["source"] == "formulario" and receipt["informed_kind"] == "human"
    )
    assert {"modelo", "workflow", "referências usadas"} <= set(ok["stages"]["received"]["unknown"])
    assert "origem do áudio" not in ok["stages"]["received"]["unknown"]

    # Recibo em JSON: conferido contra projeto, pacote, item, revisão e o arquivo; nunca aprova.
    post = lambda doc: client.post(f"/api/projects/{project}/receipts", content=json.dumps(doc))  # noqa: E731
    rev = {"prompt": approved.revision}
    assert (
        post(_receipt_doc(project, export["code"], item["code"], {"prompt": 99}, data)).json()["detail"][
            "code"
        ]
        == "receipt_revision"
    )
    assert (
        post(_receipt_doc(project, export["code"], item["code"], rev, b"outro")).json()["detail"]["code"]
        == "receipt_file"
    )
    assert (
        post(_receipt_doc("outro", export["code"], item["code"], rev, data)).json()["detail"]["code"]
        == "receipt_project"
    )
    deciding = {**_receipt_doc(project, export["code"], item["code"], rev, data), "approved": True}
    refused = post(deciding)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "receipt_cannot_decide"
    applied = post(
        _receipt_doc(project, export["code"], item["code"], rev, data, model="Omni (Flow)", audio={"x": 1})
    )
    assert applied.status_code == 422  # campo desconhecido no recibo
    applied = post(_receipt_doc(project, export["code"], item["code"], rev, data, model="Omni (Flow)",
                                audio_origin="modelo", audio_treatment="nativo"))  # fmt: skip
    assert applied.status_code == 200, applied.text
    view = next(
        r for r in client.get(f"/api/projects/{project}/flow/results").json() if r["id"] == result["id"]
    )
    assert view["status"] == "needs_review"  # o recibo não aprova
    assert view["stages"]["received"]["receipt"]["source"] == "json"

    # Revisão do agente: ressalva exige nota; critério não avaliado fica pendente; aprovação aparece como do agente.
    agent = _agent(settings)
    decision = f"/api/flow-results/{result['id']}/decision"
    no_note = agent.post(decision, json={"expected_revision": view["revision"], "decision": "approved",
                                         "criteria": {"acao": {"status": "ressalva"}}})  # fmt: skip
    assert no_note.status_code == 422
    partial = {"identidade": {"status": "ok"}, "acao": {"status": "ressalva", "note": "gesto curto"}}
    # Aprovar = revisão concluída: com critérios pendentes, não aprova (diz quais faltam).
    pending = agent.post(
        decision, json={"expected_revision": view["revision"], "decision": "approved", "criteria": partial}
    )
    assert pending.status_code == 422 and pending.json()["detail"]["code"] == "criteria_pending"
    assert "Continuidade com as cenas vizinhas" in pending.json()["detail"]["message"]
    # Uso provisório: exige nota; fica registrado como do agente e não como revisão concluída.
    no_note = agent.post(
        decision, json={"expected_revision": view["revision"], "decision": "provisional", "criteria": partial}
    )
    assert no_note.status_code == 422 and no_note.json()["detail"]["code"] == "note_required"
    done = agent.post(decision, json={"expected_revision": view["revision"], "decision": "provisional", "criteria": partial,
                                      "note": "Para montar a prévia enquanto a fala não é revisada."}).json()  # fmt: skip
    assert done["status"] == "approved" and done["decided_kind"] == "agent"  # entra na montagem
    review = done["stages"]["review"]
    assert review["status"] == "provisorio"
    assert review["status_label"].startswith(
        "uso provisório autorizado por Claude Code — agente (teste) (agente)"
    )
    assert "Continuidade com as cenas vizinhas" in review["pending"] and review["caveats"] == [
        "Ação e atuação da cena: gesto curto"
    ]
    history = client.get(f"/api/projects/{project}/history").json()
    assert (
        "por Claude Code — agente (teste) (agente)" in history[0]["summary"]
        and "critérios não avaliados" in history[0]["summary"]
    )


@needs_ffmpeg
def test_video_horizontal_num_projeto_vertical_nao_aprova(cenario, tmp_path):  # noqa: F811
    client, project, approved, _draft, _asset = cenario
    aprovar_quadro(client, project, approved.block_id)
    export = client.post(f"/api/projects/{project}/flow/exports", json={}).json()
    path = tmp_path / "deitado.mp4"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc=size=256x144:rate=30:duration=1", "-pix_fmt", "yuv420p", str(path)], check=True)  # fmt: skip
    out = _send_video(
        client, project, path.read_bytes(), f"{export['items'][0]['file_prefix']}_tentativa1.mp4"
    )
    result = out.json()["result"]
    technical = result["stages"]["technical"]
    assert technical["status"] == "bloqueada"
    assert any(
        b.startswith("Orientação: a tarefa pediu 9:16 (vertical); o arquivo é 256×144 (horizontal)")
        for b in technical["blocking"]
    )
    assert result["stages"]["received"]["name_attempt"] == 1
    refused = client.post(
        f"/api/flow-results/{result['id']}/decision", json={"expected_revision": 1, "decision": "approved"}
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "technical_block"
    assert "Orientação" in refused.json()["detail"]["message"]
    # Rejeitar continua possível (com o motivo).
    rejected = client.post(f"/api/flow-results/{result['id']}/decision",
                           json={"expected_revision": 1, "decision": "rejected", "note": "deitado"})  # fmt: skip
    assert rejected.status_code == 200 and rejected.json()["stages"]["review"]["status"] == "rejeitado"


def _image(client, project, name, size, color, **headers):
    return client.post(
        f"/api/projects/{project}/asset-results", content=png(*size, color),
        headers={"content-type": OCTET, "x-nome-arquivo": quote(name), **headers},
    )  # fmt: skip


def test_imagem_sem_prefixo_tentativas_recibo_bloqueios_e_revisao(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    six = _entidade(db, store, piloto, "6 verde")
    export = client.post(
        f"/api/projects/{piloto}/asset-exports", json={"art_direction": ART, "items": [{"entity_id": six.id}]}
    ).json()
    code = export["code"]

    assert (
        _image(client, piloto, "gerada.png", (72, 128), (10, 200, 10)).json()["detail"]["code"]
        == "missing_prefix"
    )
    first = _image(
        client, piloto, "gerada.png", (72, 128), (10, 200, 10), **{"x-pacote": code, "x-item": "R01"}
    ).json()
    assert first["link"] == "manual" and "Ligada à mão" in first["message"]
    second = _image(client, piloto, f"AL-{code}-R01_tentativa2.png", (72, 128), (200, 10, 10)).json()
    lying = _image(client, piloto, f"AL-{code}-R01_tentativa3.png", (128, 72), (10, 10, 200)).json()
    results = {r["id"]: r for r in client.get(f"/api/projects/{piloto}/asset-results").json()}
    assert {first["result_id"], second["result_id"], lying["result_id"]} <= set(
        results
    )  # nenhuma sobrescrita
    assert results[second["result_id"]]["attempt"] == 2 and results[first["result_id"]]["attempt"] is None
    tech = results[first["result_id"]]["stages"]["technical"]
    assert tech["status"] == "ok", tech  # 72×128 = 9:16 pedido no texto do pacote
    assert results[first["result_id"]]["stages"]["received"]["requested"]["aspect_ratio"] == "9:16"
    blocked = results[lying["result_id"]]["stages"]["technical"]
    assert blocked["status"] == "bloqueada" and "horizontal" in blocked["blocking"][0]

    # Imagem deitada: nem pela revisão, nem pela aprovação genérica.
    ref = results[lying["result_id"]]
    refused = client.post(
        f"/api/asset-results/{ref['id']}/review",
        json={"expected_revision": ref["reference_revision"], "decision": "approved"},
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "technical_block"
    generic = client.post("/api/approvals", json={"subject_type": "library_reference", "subject_id": ref["reference_id"],
                                                  "subject_revision": ref["reference_revision"], "decision": "approved"})  # fmt: skip
    assert generic.status_code == 422 and generic.json()["detail"]["code"] == "technical_block"

    # Recibo em JSON da imagem: revisão da ficha conferida.
    doc = _receipt_doc(piloto, code, "R01", {"entity": export["items"][0]["entity_revision"]}, png(72, 128, (200, 10, 10)),
                       model="Nano Banana 2", references="nenhuma")  # fmt: skip
    applied = client.post(f"/api/projects/{piloto}/receipts", content=json.dumps(doc))
    assert applied.status_code == 200 and applied.json()["result_id"] == second["result_id"], applied.text
    wrong = client.post(
        f"/api/projects/{piloto}/receipts", content=json.dumps({**doc, "revision": {"entity": 99}})
    )
    assert wrong.json()["detail"]["code"] == "receipt_revision"

    # Revisão do agente da primeira tentativa: aprovada como do agente, com critérios pendentes visíveis.
    agent = _agent(settings)
    done = agent.post(f"/api/asset-results/{first['result_id']}/review",
                      json={"expected_revision": results[first["result_id"]]["reference_revision"], "decision": "provisional",
                            "criteria": {"identidade": {"status": "ok"}}, "note": "Uso provisório no ensaio."}).json()  # fmt: skip
    review = done["stages"]["review"]
    assert (
        review["status"] == "provisorio"
        and review["kind"] == "agent"
        and "Enquadramento pedido" in review["pending"]
    )

    # A ficha muda: o item do pacote fica desatualizado e a segunda tentativa não aprova mais (motivo na mensagem e no
    # conjunto da Esteira).
    revision = client.get(f"/api/library/entities/{six.id}").json()["revision"]
    client.patch(
        f"/api/library/entities/{six.id}",
        json={
            "expected_revision": revision,
            "patch": {"identity_spec": six.identity_spec + " Olhos verdes."},
        },
    )
    stale = next(
        r
        for r in client.get(f"/api/projects/{piloto}/asset-results").json()
        if r["id"] == second["result_id"]
    )
    assert (
        stale["stages"]["technical"]["status"] == "bloqueada"
        and "mudou" in stale["stages"]["technical"]["blocking"][0]
    )
    refused = client.post(f"/api/asset-results/{second['result_id']}/review",
                          json={"expected_revision": stale["reference_revision"], "decision": "approved"})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "technical_block"
    block = next(b for b in get_workspace(db, store, piloto).blocks if b.position == 1)
    excluded = build_review_set(db, store, piloto, [block.id]).excluded
    assert any(e.label == "Imagem de 6 verde" and "mudou" in e.reason for e in excluded), excluded


def test_esteira_para_na_imagem_que_nao_aprova_e_segue_depois_de_rejeitada(settings, db, store, piloto):  # noqa: F811
    """Imagem principal importada deitada: não vira pergunta de uso nem vai ao conjunto; a cena para com o motivo até
    alguém rejeitar a tentativa (que fica no histórico)."""
    from test_adaptacao import _derived_scene_two, _scene, _until

    client = TestClient(create_app(settings), base_url=BASE)
    derived, dblock = _derived_scene_two(client, db, store, piloto, {
        "role_key": "character:moca de rosa negra", "decision": "new", "new": {"name": "Lichia", "identity_spec": "Lichia de casca rosada."},
        "appearances": [{"original_label": "Moça", "new_variant": {"name": "Moça de gala", "variant_spec": "Vestido de gala."}}],
    })  # fmt: skip
    _until(client, derived, dblock.id, "exportar_imagens")
    _until(client, derived, dblock.id, "atualizar_prompt")  # exporta o pacote de imagens e segue
    package = client.get(f"/api/projects/{derived}/pipeline").json()["image_packages"][0]
    prefix = next(i["file_prefix"] for i in package["items"] if i["label"] == "Personagem: Lichia")
    lying = _image(client, derived, f"{prefix}_tentativa1.png", (128, 72), (200, 30, 60)).json()
    scene = _scene(client, derived, dblock.id)
    images = next(s for s in scene["stages"] if s["key"] == "imagens")
    assert images["status"] == "bloqueado" and "rejeite esta tentativa" in scene["blocker"], scene["blocker"]
    assert not [c for c in scene["choices"] if c["kind"] == "referencia"]  # nada de pergunta de uso por ela
    attempt = next(
        r
        for r in client.get(f"/api/projects/{derived}/pipeline").json()["image_results"]
        if r["id"] == lying["result_id"]
    )
    rejected = client.post(f"/api/asset-results/{lying['result_id']}/review",
                           json={"expected_revision": attempt["reference_revision"], "decision": "rejected", "note": "deitada"})  # fmt: skip
    assert rejected.status_code == 200 and rejected.json()["stages"]["review"]["status"] == "rejeitado"
    images = next(s for s in _scene(client, derived, dblock.id)["stages"] if s["key"] == "imagens")
    assert images["status"] != "bloqueado", images


def _walk_with(client, project_id, block_ids, requirements, rounds=20):
    """A Esteira até não haver ação, exportando com as exigências da tarefa (como o lote da interface). Cena parada no
    quadro inicial: o quadro do pacote montado é aprovado (como a pessoa faria) e a esteira segue."""
    from test_esteira import _answers

    for _ in range(rounds):
        view = client.get(f"/api/projects/{project_id}/pipeline").json()
        scenes = [s for s in view["scenes"] if s["block_id"] in block_ids and s["next"]]
        if not scenes:
            if aprovar_quadros_esperando(client, project_id, view, block_ids):
                continue
            return view
        out = client.post(f"/api/projects/{project_id}/pipeline/run", json={
            "block_ids": [s["block_id"] for s in scenes], "expected": {s["block_id"]: s["next"]["kind"] for s in scenes},
            "choices": [c for s in scenes if s["next"]["needs_choice"] for c in _answers(s)], "trecho_ids": block_ids,
            "export_requirements": requirements,
        })  # fmt: skip
        assert out.status_code == 200 and all(st["ok"] for st in out.json()["steps"]), out.text
    raise AssertionError("a esteira não terminou")


@needs_ffmpeg
def test_exigencias_da_tarefa_e_validado_so_com_revisao_concluida(settings, db, store, piloto, tmp_path):  # noqa: F811
    """O lote da Esteira grava no pacote as exigências do arquivo: fora delas, o resultado é NÃO CONFORME (obrigatório),
    mesmo vertical e montável com faixas. Pacote sem exigência não ganha nenhuma. “Vídeo validado” só com a revisão
    audiovisual concluída; uso provisório aparece como provisório."""
    from test_esteira import _accept_reading

    client = TestClient(create_app(settings), base_url=BASE)
    agent = _agent(settings)
    block = get_workspace(db, store, piloto).blocks[1]
    _accept_reading(client, piloto, block, f"{block.title} (leitura)")
    view = _walk_with(client, piloto, [block.id], {"width": 144, "height": 256, "max_duration_s": 1.5})
    scene = next(s for s in view["scenes"] if s["block_id"] == block.id)
    package = scene["package"]
    manifest = client.get(f"/api/projects/{piloto}/flow/exports").json()[0]
    assert scene["production"] == "pacote_pronto"
    long = make_video(
        tmp_path / "longo.mp4", [("grade", 2.0)], audio=[(0.0, 1.0)]
    ).read_bytes()  # 144×256, 2 s
    out = _send_video(
        client, piloto, long, f"AL-{package['code']}-{package['item_code']}_tentativa1.mp4"
    ).json()["result"]
    assert out["stages"]["received"]["requested"]["requirements"] == {
        "width": 144,
        "height": 256,
        "max_duration_s": 1.5,
    }
    tech = out["stages"]["technical"]
    assert tech["status"] == "bloqueada", tech
    assert any(
        "a tarefa exige até 1,50 s; o clipe tem 2,00 s: não conforme" in b for b in tech["blocking"]
    ), tech["blocking"]
    assert any(c["label"] == "Resolução exigida" and c["status"] == "ok" for c in tech["checks"])
    refused = agent.post(f"/api/flow-results/{out['id']}/decision",
                         json={"expected_revision": 1, "decision": "provisional", "note": "tentar"})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "technical_block"
    assert manifest["items"][0]["code"] == package["item_code"]

    # Arquivo conforme (144×256, 1 s): uso provisório pelo agente → a Esteira NÃO diz “validado”.
    short = make_video(tmp_path / "curto.mp4", [("grade", 1.0)], audio=[(0.0, 0.5)]).read_bytes()
    ok = _send_video(
        client, piloto, short, f"AL-{package['code']}-{package['item_code']}_tentativa2.mp4"
    ).json()["result"]
    assert ok["stages"]["technical"]["status"] != "bloqueada", ok["stages"]["technical"]
    agent.post(f"/api/flow-results/{ok['id']}/decision",
               json={"expected_revision": 1, "decision": "provisional", "note": "Prévia antes da revisão."})  # fmt: skip
    scene = next(
        s
        for s in client.get(f"/api/projects/{piloto}/pipeline").json()["scenes"]
        if s["block_id"] == block.id
    )
    assert scene["production"] == "video_provisorio", scene["production"]
    production = next(st for st in scene["stages"] if st["key"] == "producao")
    assert production["summary"].startswith("Vídeo em uso provisório") and "agente" in production["summary"]

    # Revisão concluída (todos os critérios avaliados) → validado.
    current = next(
        r for r in client.get(f"/api/projects/{piloto}/flow/results").json() if r["id"] == ok["id"]
    )
    keys = [c["key"] for c in current["stages"]["review"]["criteria"]]
    done = agent.post(f"/api/flow-results/{ok['id']}/decision", json={
        "expected_revision": current["revision"], "decision": "approved",
        "criteria": {k: {"status": "ok"} for k in keys},
    })  # fmt: skip
    assert done.status_code == 200 and done.json()["stages"]["review"]["status"] == "aprovado", done.text
    scene = next(
        s
        for s in client.get(f"/api/projects/{piloto}/pipeline").json()["scenes"]
        if s["block_id"] == block.id
    )
    assert scene["production"] == "video_validado"

    # Pacote sem exigência (o primeiro da Esteira em outro bloco) não ganha nenhuma.
    plain = client.post(f"/api/projects/{piloto}/flow/exports", json={"block_ids": [block.id]}).json()
    again = _send_video(client, piloto, long, f"{plain['items'][0]['file_prefix']}_tentativa1.mp4").json()[
        "result"
    ]
    assert again["stages"]["received"]["requested"]["requirements"] is None
    assert not [
        c
        for c in again["stages"]["technical"]["checks"]
        if c["level"] == "obrigatoria" and c["status"] == "falhou"
    ]


def test_conjunto_com_imagem_gerada_comunica_uso_provisorio(settings, db, store, piloto):  # noqa: F811
    """Na revisão em conjunto, a imagem gerada (tentativa importada) aparece como “entra em uso provisório”; aprovar
    pede uma nota; a tentativa fica em uso provisório (não como revisão concluída), com quem decidiu."""
    client = TestClient(create_app(settings), base_url=BASE)
    agent = _agent(settings)
    six = _entidade(db, store, piloto, "6 verde")
    export = client.post(
        f"/api/projects/{piloto}/asset-exports", json={"art_direction": ART, "items": [{"entity_id": six.id}]}
    ).json()
    attempt = _image(
        client, piloto, f"AL-{export['code']}-R01_tentativa1.png", (72, 128), (10, 200, 10)
    ).json()
    block = next(b for b in get_workspace(db, store, piloto).blocks if b.position == 1)
    view = client.get(f"/api/projects/{piloto}/review-set", params={"blocks": block.id}).json()
    image = next(i for i in view["items"] if i["subject_id"] == attempt["reference_id"])
    assert image["provisional"] is True and view["needs_note"] is True
    body = {
        "block_ids": [block.id],
        "items": [{k: i[k] for k in ("subject_type", "subject_id", "revision")} for i in view["items"]],
    }
    refused = agent.post(f"/api/projects/{piloto}/review-set/approve", json=body)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "note_required"
    done = agent.post(
        f"/api/projects/{piloto}/review-set/approve",
        json={**body, "note": "Seguir a cena; revisar a imagem depois."},
    )
    assert done.status_code == 200 and "imagem(ns) em uso provisório" in done.json()["message"], done.text
    result = next(
        r
        for r in client.get(f"/api/projects/{piloto}/asset-results").json()
        if r["id"] == attempt["result_id"]
    )
    review = result["stages"]["review"]
    assert (
        review["status"] == "provisorio"
        and review["kind"] == "agent"
        and "Seguir a cena" in (review["note"] or "")
    )
