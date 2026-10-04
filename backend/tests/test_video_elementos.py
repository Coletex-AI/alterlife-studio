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
