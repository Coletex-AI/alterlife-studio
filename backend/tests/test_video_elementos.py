"""Vídeo em Elementos: imagens do elenco escolhidas por cena; pacote com modo e quadros fixados; abertura aprovada;
limite decidido pelo usuário; fila com o modo do pacote. Extensão simulada; nada fala com o Flow."""

from __future__ import annotations

from alterlife.domain.library import EntityKind
from alterlife.domain.prompts import AppearanceSupport, CastVersion, PromptDependencies, ReferenceVersion
from alterlife.prompts.flow_refs import carry_selection, video_selection
from test_fila_cenas import _cena
from test_prompts import piloto  # noqa: F401 - fixture


def _ref_ids(prompt) -> list[str]:
    return [ref.reference_id for cast in prompt.dependencies.cast for ref in cast.references]


def _deps(**extra) -> PromptDependencies:
    own = ReferenceVersion(reference_id="ref-own", reference_revision=1, asset_id="a1", sha256="1" * 64,
                           scope="aparencia")  # fmt: skip
    principal = ReferenceVersion(reference_id="ref-principal", reference_revision=1, asset_id="a2", sha256="2" * 64,
                                 scope="principal")  # fmt: skip
    cast = [
        CastVersion(entity_id="e1", entity_revision=1, entity_kind=EntityKind.CHARACTER, entity_name="Alba",
                    variant_id="v1", variant_revision=1, variant_name="Bebê", references=[own]),
        CastVersion(entity_id="e2", entity_revision=1, entity_kind=EntityKind.CHARACTER, entity_name="Luna",
                    variant_id="v2", variant_revision=1, variant_name="Moça", references=[principal],
                    support=AppearanceSupport(decision="apoio", actor="Coletex", actor_kind="human", at="t")),
    ]  # fmt: skip
    base = {"block_id": "b", "block_revision": 1, "block_position": 1, "block_title": "Cena", "block_start_us": 0,
            "block_end_us": 1, "cast": cast}  # fmt: skip
    return PromptDependencies(**{**base, **extra})


def test_escolha_valida_mantem_exatamente_as_referencias():
    deps = _deps(video_reference_ids=["ref-principal", "ref-own"])
    pairs, problems = video_selection(deps)
    assert [r.reference_id for _, r in pairs] == ["ref-principal", "ref-own"] and problems == []


def test_imagem_que_perde_elegibilidade_vira_pendencia_e_nao_some():
    deps = _deps(video_reference_ids=["ref-own", "ref-principal"])
    luna = deps.cast[1].model_copy(
        update={"support": deps.cast[1].support.model_copy(update={"decision": "remover"})}
    )
    later = deps.model_copy(update={"cast": [deps.cast[0], luna]})
    pairs, problems = video_selection(later)
    assert [r.reference_id for _, r in pairs] == ["ref-own"]
    assert len(problems) == 1 and "Luna" in problems[0] and "retirada" in problems[0]
    assert later.video_reference_ids == ["ref-own", "ref-principal"]  # a escolha não foi alterada


def test_imagem_que_some_das_dependencias_fica_pendente_ao_atualizar():
    old = _deps(video_reference_ids=["ref-own", "ref-principal"])
    new = _deps().model_copy(update={"cast": [old.cast[0]]})  # Luna saiu do elenco na atualização
    carried = carry_selection(old, new)
    assert carried.video_reference_ids == ["ref-own", "ref-principal"]  # nada retirado em silêncio
    _, problems = video_selection(carried)
    assert len(problems) == 1 and "não está mais no elenco" in problems[0]


def test_escolha_das_imagens_do_video_e_revisao_nova_do_roteiro(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    assert prompt.dependencies.video_reference_ids is None and prompt.video_references == []
    ids = _ref_ids(prompt)[:1]
    assert ids, "a cena de teste tem ao menos uma imagem do elenco"
    out = client.put(f"/api/prompts/{prompt.id}/video-references",
                     json={"expected_revision": prompt.revision, "reference_ids": ids})  # fmt: skip
    assert out.status_code == 200, out.text
    view = out.json()
    assert view["revision"] == prompt.revision + 1 and view["review"]["state"] != "approved"  # aprove de novo
    assert [r["reference_id"] for r in view["video_references"]] == ids and view[
        "video_reference_problems"
    ] == []
    repeated = client.put(f"/api/prompts/{prompt.id}/video-references",
                          json={"expected_revision": view["revision"], "reference_ids": ids + ids})  # fmt: skip
    assert repeated.json()["detail"]["code"] == "video_reference_repeated"
    unknown = client.put(f"/api/prompts/{prompt.id}/video-references",
                         json={"expected_revision": view["revision"], "reference_ids": ["nao-existe"]})  # fmt: skip
    assert unknown.json()["detail"]["code"] == "video_reference_unknown"
    history = client.get(f"/api/projects/{piloto}/history").json()
    rows = history if isinstance(history, list) else history.get("items", [])
    assert any("imagens que vão no vídeo (Elementos)" in h["summary"] for h in rows)


def test_escolha_de_imagem_nao_utilizavel_e_recusada_no_endpoint(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.prompts import service

    client, _ext, prompt = _cena(settings, db, store, piloto)
    ref_id = _ref_ids(prompt)[0]
    real = service._snapshot

    def with_removed(rev_row):
        # A imagem passa a ser a principal de uma aparência com decisão “remover” (revisões são imutáveis no banco:
        # a leitura é que muda, como numa revisão nova do elenco).
        fields, text, deps = real(rev_row)
        cast = []
        for c in deps.cast:
            if any(r.reference_id == ref_id for r in c.references):
                refs = [r.model_copy(update={"scope": "principal"}) for r in c.references]
                support = AppearanceSupport(decision="remover", reference_ids=[ref_id], actor="Coletex",
                                            actor_kind="human", at="2026-10-04T10:00:00Z")  # fmt: skip
                c = c.model_copy(update={"references": refs, "support": support, "variant_id": c.variant_id or "v",
                                         "variant_name": c.variant_name or "Outra"})  # fmt: skip
            cast.append(c)
        return fields, text, deps.model_copy(update={"cast": cast})

    monkeypatch.setattr(service, "_snapshot", with_removed)
    out = client.put(f"/api/prompts/{prompt.id}/video-references",
                     json={"expected_revision": prompt.revision, "reference_ids": [ref_id]})  # fmt: skip
    detail = out.json()["detail"]
    assert (
        out.status_code == 422
        and detail["code"] == "video_reference_unusable"
        and "retirada" in detail["message"]
    )


# ------------------------------------------------------------------ Tarefa 4: pacote de vídeo


def _aprovar_quadro(client, ext, project, prompt, which="inicio", color=(200, 120, 120)):
    """Quadro da cena pela fila de imagem (grátis, simulada), aprovado para uso provisório."""
    from quadro_aprovado import identidade_ok
    from test_biblioteca import png
    from test_fila_cenas import IMAGE, _deliver, _export, _queue, _results, _send, _start

    frame = _export(client, project, media_kind="image", frame=which, block_ids=[prompt.block_id])
    run = _queue(client, ext, project, frame, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, IMAGE, 0)
    key = f"quadro-{which}-{color[0]}"
    _results(ext, task, key, task["text"])
    delivered = _deliver(client, ext, task, key, png(768, 1376, color))
    result = next(
        r
        for r in client.get(f"/api/projects/{project}/flow/results").json()
        if r["id"] == delivered["result_id"]
    )
    ok = client.post(f"/api/flow-results/{result['id']}/decision", json={
        "expected_revision": result["revision"], "decision": "provisional", "note": f"quadro {which} aprovado",
        "replace": True, "identity": identidade_ok(client, result["id"])})  # fmt: skip
    assert ok.status_code == 200, ok.text
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")
    return result


def _omni_com_limite(monkeypatch, n):
    """Força o confirmado do Omni (capability() lê _BY_KEY; video_model() lê CAPABILITIES): os dois são trocados."""
    from dataclasses import replace

    from alterlife.domain import flow_capabilities as caps

    patched = tuple(
        replace(c, confirmed_references=n) if c.key == "video-omni" else c for c in caps.CAPABILITIES
    )
    monkeypatch.setattr(caps, "CAPABILITIES", patched)
    monkeypatch.setattr(caps, "_BY_KEY", {c.key: c for c in patched})


def test_pacote_em_elementos_fixa_o_quadro_aprovado_e_traz_a_abertura(settings, db, store, piloto):  # noqa: F811
    from alterlife.production.flow import ELEMENTS_FROM_START
    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    early = client.post(f"/api/projects/{piloto}/flow/exports",
                        json={"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    assert (
        early.status_code == 422 and "Sem quadro inicial aprovado" in early.text
    )  # nenhum item: nada exportado
    frame = _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    assert video["video_mode"] == "Elementos" and video["video_mode_origin"] == "pacote"
    item = video["items"][0]
    assert [p["role"] for p in item["pinned_frames"]] == ["inicio"]
    pin = item["pinned_frames"][0]
    assert pin["result_id"] == frame["id"] and pin["sha256"] == frame["sha256"] and pin["attempt_id"]
    assert pin["review"] == "provisorio"
    title, _, rest = item["text"].partition("\n")
    assert title.startswith("Bloco 01") and rest.startswith(ELEMENTS_FROM_START)
    assert "Imagem de apoio de" not in item["text"]  # nenhuma imagem do elenco vai anexada
    assert item["reference_versions"] == []
    assert item["text_changes"][0].startswith("Abertura de Elementos")
    # D7: o texto aprovado tinha a declaração de apoio do 6 verde (imagem que não vai anexada): só ela sai, registrada;
    # todo o resto (identidade, aparência, ação, câmera, falas, duração) continua, na mesma ordem, depois da linha INPUTS
    # do Estúdio (F2-25: só o quadro inicial vai anexado).
    approved = prompt.text.split("\n")[1:]
    removed = [line for line in approved if line.startswith("Imagem de apoio de ")]
    assert removed and any("Retirada" in c and removed[0] in c for c in item["text_changes"])
    assert rest.split("\n")[1] == (
        "INPUTS (imagens anexadas, nesta ordem): Imagem 1: quadro inicial (cenário, enquadramento e posições)."
    )
    assert rest.split("\n")[2:] == [line for line in approved if line not in removed]


def test_d7_retira_so_a_declaracao_de_apoio_de_imagem_que_nao_vai():
    from alterlife.production.flow import ELEMENTS_FROM_START, elements_text
    from alterlife.prompts.flow_refs import support_lines

    deps = _deps(flow_reference_ids=["ref-own", "ref-principal"])
    line = support_lines(deps)[0]
    body = "Identidade:\n• Luna: lichia.\nAção: corre.\nFalas (pt-BR): Oi!"
    approved = f"Bloco 01 — Cena (0–1 s)\n{line}\n{body}"
    text, changes = elements_text(approved, deps, [])  # nenhuma imagem vai junto do quadro
    assert line not in text and text.endswith(body)
    assert text.split("\n")[1] == ELEMENTS_FROM_START and any("Retirada" in c for c in changes)
    pairs = [(deps.cast[1], deps.cast[1].references[0])]  # a principal de Luna vai: a declaração fica
    kept, kept_changes = elements_text(approved, deps, pairs)
    assert line in kept and kept.split("\n")[1] == ELEMENTS_FROM_START and kept.endswith(body)
    assert not any("Retirada" in c for c in kept_changes)


def test_aprovacao_posterior_nao_substitui_o_quadro_do_pacote(settings, db, store, piloto):  # noqa: F811
    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt, color=(200, 120, 120))
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    newer = _aprovar_quadro(client, ext, piloto, prompt, color=(90, 200, 90))  # outro quadro aprovado depois
    listed = {x["id"]: x for x in client.get(f"/api/projects/{piloto}/flow/exports").json()}
    item = listed[video["id"]]["items"][0]
    assert item["pinned_frames"][0]["sha256"] != newer["sha256"]  # o pacote guarda o que foi fixado
    assert "quadro inicial aprovado mudou" in item["stale_reason"]


def test_frames_fixa_inicio_e_fim_e_texto_sem_abertura(settings, db, store, piloto):  # noqa: F811
    from alterlife.production.flow import ELEMENTS_FROM_START
    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt, "inicio")
    refused = client.post(f"/api/projects/{piloto}/flow/exports", json={
        "media_kind": "video", "video_mode": "Frames", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    assert refused.status_code == 422 and "Sem quadro final aprovado" in refused.text
    _aprovar_quadro(client, ext, piloto, prompt, "fim", color=(120, 120, 200))
    video = _export(client, piloto, media_kind="video", video_mode="Frames", model="video-omni",
                    block_ids=[prompt.block_id])  # fmt: skip
    item = video["items"][0]
    assert video["video_mode"] == "Frames" and [p["role"] for p in item["pinned_frames"]] == ["inicio", "fim"]
    title, _, rest = prompt.text.partition("\n")
    assert ELEMENTS_FROM_START not in item["text"] and item["text"] == "\n".join([
        title,
        "INPUTS (imagens anexadas, nesta ordem): Imagem 1: quadro inicial aprovado (como a cena começa); Imagem 2: "
        "quadro final aprovado (como a cena termina).",
        rest,
    ])  # fmt: skip
    assert item["text_changes"] == [
        "Linha INPUTS escrita pelo Estúdio pela ordem real dos anexos deste pacote, logo depois da abertura."
    ]


def test_excesso_de_imagens_pede_escolha_e_nada_sai_sozinho(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.domain.models import Decision
    from alterlife.prompts.service import record_prompt_decision

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    ids = _ref_ids(prompt)[:1]
    view = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": prompt.revision, "reference_ids": ids}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    _omni_com_limite(monkeypatch, 1)  # quadro + 1 imagem = 2 > 1 confirmada
    out = client.post(f"/api/projects/{piloto}/flow/exports",
                      json={"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]})  # fmt: skip
    detail = out.json()["detail"]
    assert out.status_code == 422 and detail["code"] == "reference_choice_required"
    assert "Escolha quais conservar" in detail["message"] and "quadro inicial + 1" in detail["message"]
    assert "Omni" in detail["message"]  # o modelo efetivo do pacote


def test_escolha_pendente_deixa_a_cena_fora_do_pacote(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.prompts import service

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    real = service._snapshot

    def with_missing(rev_row):
        fields, text, deps = real(rev_row)
        return fields, text, deps.model_copy(update={"video_reference_ids": ["sumiu-1"]})

    monkeypatch.setattr(service, "_snapshot", with_missing)
    out = client.post(
        f"/api/projects/{piloto}/flow/exports", json={"media_kind": "video", "block_ids": [prompt.block_id]}
    )
    assert out.status_code == 422 and "revise a escolha na tela da cena" in out.text
    assert "não está mais no elenco" in out.text


# ------------------------------------------------------------------ Tarefa 5: fila com o modo e os quadros do pacote

VIDEO_E = {"mode": "Vídeo", "aspect": "9:16", "count": 1, "model": "Omni 1.1 Flash", "resolution": "720p",
           "duration_s": 4}  # fmt: skip


def _fila(client, project, export, expected):
    return client.post(f"/api/projects/{project}/fila-pacote", json={
        "export_id": export["id"], "item_codes": ["B01"], "source": "scene_video", "expected": expected})  # fmt: skip


def test_fila_usa_o_modo_e_o_quadro_do_pacote(settings, db, store, piloto):  # noqa: F811
    from test_fila_cenas import _export, _queue, _start

    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    wrong = _fila(client, piloto, video, {**VIDEO_E, "video_mode": "Frames"})
    assert wrong.status_code == 422 and wrong.json()["detail"]["code"] == "video_mode_mismatch"
    run = _queue(client, ext, piloto, video, "scene_video", {**VIDEO_E, "video_mode": "Elementos"}, 7)
    assert run["expected"]["video_mode"] == "Elementos"
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert [r["slot"] for r in task["references"]] == [None]  # Elementos: chip comum, sem espaço Início/Fim
    assert task["references"][0]["sha256"] == frame["sha256"]
    assert task["text"].split("\n")[1].startswith("A primeira imagem anexada é o QUADRO INICIAL APROVADO")


def test_sem_modo_na_fila_vale_o_do_pacote(settings, db, store, piloto):  # noqa: F811
    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    out = _fila(client, piloto, video, VIDEO_E)
    assert out.status_code == 201, out.text
    assert out.json()["expected"]["video_mode"] == "Elementos"


def test_pacote_anterior_sem_versoes_fixadas_nao_abre_fila(settings, db, store, piloto):  # noqa: F811
    import json

    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    with db.transaction() as conn:  # um pacote de antes de 04/10: sem modo e sem quadros fixados no manifesto
        row = conn.execute("SELECT manifest_json FROM flow_exports WHERE id = ?", (video["id"],)).fetchone()
        manifest = json.loads(row["manifest_json"])
        for item in manifest["items"]:
            item.pop("pinned_frames", None)
        conn.execute(
            "UPDATE flow_exports SET manifest_json = ?, video_mode = NULL, video_mode_origin = 'sem_registro' "
            "WHERE id = ?",
            (json.dumps(manifest), video["id"]),
        )
    unknown = _fila(client, piloto, video, VIDEO_E)
    assert unknown.status_code == 422 and unknown.json()["detail"]["code"] == "video_mode_unknown"
    out = _fila(client, piloto, video, {**VIDEO_E, "video_mode": "Frames"})
    assert out.status_code == 422 and "monte um pacote novo" in out.text and "sem versões fixadas" in out.text
    # O pacote continua consultável e baixável (D1): só a fila nova é recusada.
    assert client.get(f"/api/flow-exports/{video['id']}/package.zip").status_code == 200


def test_excesso_na_criacao_da_fila_pelo_modelo_escolhido(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.domain.models import Decision
    from alterlife.prompts.service import record_prompt_decision
    from test_fila_cenas import _export

    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    view = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": prompt.revision, "reference_ids": _ref_ids(prompt)[:1]}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    video = _export(
        client, piloto, media_kind="video", block_ids=[prompt.block_id]
    )  # sem modelo: não bloqueia aqui
    _omni_com_limite(monkeypatch, 1)
    out = _fila(client, piloto, video, VIDEO_E)
    detail = out.json()["detail"]
    assert (
        detail["code"] == "reference_choice_required"
        and "Omni 1.1 Flash (1 confirmadas)" in detail["message"]
    )
