"""M1 (F2-07/F2-08): ao aprovar o roteiro autoral renovado, a versão de uma ficha ou aparência só passa às dependências
do roteiro de produção quando o texto que deriva dela acompanha.

- Identidade e Estilo que só o modelo escreveu seguem a ficha nova (a mesma regra do refresh ``keep_fields``), numa
  revisão nova em revisão (nunca aprovada sozinha).
- Campo editado pela direção fica como está; se a mudança da ficha mexe no texto que o modelo daria para esse campo, a
  versão anterior continua nas dependências: a mudança segue visível e bloqueando até o refresh consciente.
- Mudança que não mexe no texto de nenhum campo editado (ex.: só as notas da ficha) não bloqueia.
- Pacote antigo fica desatualizado e não é reescrito."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import script as authored
from alterlife.domain.library import EntityPatch, VariantPatch
from alterlife.domain.models import Decision, ReviewState, SubjectType
from alterlife.domain.prompts import CastVersionRef, PromptFieldsPatch, PromptRefresh
from alterlife.library.service import record_library_decision, update_entity, update_variant
from alterlife.prompts import service as prompts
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

DIRECAO_ID = "Identidade escrita pela direção."
DIRECAO_ESTILO = "Estilo escrito pela direção."
NOVA_ID = "Moça framboesa DESENHADA, rosto na casca, sem pele humana."
NOVO_ESTILO = "Render de massinha, luz de estúdio."


@pytest.fixture
def obra(db, store):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "Framboesa esconde a mãe", 6, falas=(("Mãe, vai embora.", 1, 3),)),
                   cena(e, "A mãe entrega a caixa", 4)])  # fmt: skip
    decidir(db, e.project_id)
    return e


def _rev(db, table: str, item_id: str) -> int:
    with db.read() as conn:
        return conn.execute(f"SELECT revision FROM {table} WHERE id = ?", (item_id,)).fetchone()[0]  # noqa: S608


def corrigir(db, store, e, key="framboesa", **patch) -> None:
    item = e.ids[key]
    view = update_entity(db, store, item, _rev(db, "library_entities", item), EntityPatch(**patch), "Coletex")
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, item, view.revision, Decision.APPROVED, "Coletex"
    )


def corrigir_aparencia(db, store, e, key="aluna", **patch) -> None:
    item = e.variants[key]
    view = update_variant(
        db, store, item, _rev(db, "library_variants", item), VariantPatch(**patch), "Coletex"
    )
    record_library_decision(
        db, store, SubjectType.LIBRARY_VARIANT, item, view.revision, Decision.APPROVED, "Coletex"
    )


def renovar(db, e) -> None:
    """O passo exigido depois de uma ficha corrigida: o mesmo roteiro, com as fontes atuais, aprovado de novo."""
    propor(db, e, cenas_atuais(authored.script_view(db, e.project_id)))
    decidir(db, e.project_id)


def editar(db, e, chave="c01", **campos):
    p = roteiros(db, e.project_id)[chave]
    return prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(**campos), "Coletex")


def refresh(db, e, chave="c01"):
    p = roteiros(db, e.project_id)[chave]
    with db.read() as conn:
        cast = [CastVersionRef(entity_id=c.entity_id, variant_id=c.variant_id, entity_revision=conn.execute(
                    "SELECT revision FROM library_entities WHERE id = ?", (c.entity_id,)).fetchone()[0],
                    variant_revision=conn.execute("SELECT revision FROM library_variants WHERE id = ?",
                                                  (c.variant_id,)).fetchone()[0] if c.variant_id else None)
                for c in p.dependencies.cast]  # fmt: skip
    data = PromptRefresh(expected_revision=p.revision, expected_block_revision=blocos(db, e.project_id)[chave]["revision"],
                         entity_versions=cast, mode="keep_fields")  # fmt: skip
    return prompts.refresh_prompt(db, p.id, data, "Coletex")


def dep(p, entity_id: str):
    return next(c for c in p.dependencies.cast if c.entity_id == entity_id)


def mudou(p, entity_id: str) -> bool:
    return any(c.subject_id == entity_id for c in p.changes)


def test_a_rascunho_renovado_leva_a_ficha_nova(db, store, obra) -> None:
    corrigir(db, store, obra, identity_spec=NOVA_ID)
    antes = roteiros(db, obra.project_id)["c01"]
    assert mudou(antes, obra.ids["framboesa"]) and not antes.can_approve  # a conferência de fontes já valia
    renovar(db, obra)
    for chave in ("c01", "c02"):  # a c02 não teve conteúdo novo: o caso do piloto
        p = roteiros(db, obra.project_id)[chave]
        assert NOVA_ID in p.fields.identity
        assert dep(p, obra.ids["framboesa"]).entity_revision == 2 and not p.changes
        assert p.review.state == ReviewState.NEEDS_REVIEW  # nunca aprovado sozinho
        assert "identity" in p.provenance.get("from_fichas", [])


def test_b_aprovado_antes_nao_reaprova_texto_antigo(db, store, obra) -> None:
    aprovar_roteiros(db, obra.project_id)
    corrigir(db, store, obra, identity_spec=NOVA_ID)
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c02"]
    assert p.review.state != ReviewState.APPROVED and NOVA_ID in p.fields.identity
    prompts.record_prompt_decision(db, p.id, p.revision, Decision.APPROVED, "Coletex")
    assert NOVA_ID in roteiros(db, obra.project_id)["c02"].fields.identity  # o que se aprova é o texto novo


def test_c_identidade_editada_fica_e_o_aviso_continua_ate_o_refresh(db, store, obra) -> None:
    editar(db, obra, identity=DIRECAO_ID)
    corrigir(db, store, obra, identity_spec=NOVA_ID)
    antes = roteiros(db, obra.project_id)["c01"]
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert p.fields.identity == DIRECAO_ID and p.revision == antes.revision  # nada absorvido em silêncio
    assert dep(p, obra.ids["framboesa"]).entity_revision == 1 and mudou(p, obra.ids["framboesa"])
    assert not p.can_approve
    depois = refresh(db, obra)  # decisão consciente: mantém a direção e passa às versões atuais
    assert depois.fields.identity == DIRECAO_ID and not depois.changes and depois.can_approve


def test_identidade_editada_e_mudanca_so_no_estilo(db, store, obra) -> None:
    editar(db, obra, identity=DIRECAO_ID)
    corrigir(db, store, obra, style_spec=NOVO_ESTILO)
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert p.fields.identity == DIRECAO_ID and NOVO_ESTILO in p.fields.style  # o estilo do modelo acompanha
    assert (
        dep(p, obra.ids["framboesa"]).entity_revision == 2 and not p.changes
    )  # a identidade não dependia disso


def test_identidade_editada_e_mudanca_nas_duas_nao_absorve(db, store, obra) -> None:
    editar(db, obra, identity=DIRECAO_ID)
    corrigir(db, store, obra, identity_spec=NOVA_ID, style_spec=NOVO_ESTILO)
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert p.fields.identity == DIRECAO_ID and NOVO_ESTILO in p.fields.style
    # o Estilo acompanhou, mas a Identidade (mesma ficha) continua pendente: a ficha não vira "em dia"
    assert dep(p, obra.ids["framboesa"]).entity_revision == 1 and mudou(p, obra.ids["framboesa"])
    assert not p.can_approve and p.review.state == ReviewState.NEEDS_REVIEW


def test_estilo_editado_e_identidade_do_modelo(db, store, obra) -> None:
    editar(db, obra, style=DIRECAO_ESTILO)
    corrigir(db, store, obra, identity_spec=NOVA_ID)
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert NOVA_ID in p.fields.identity and p.fields.style == DIRECAO_ESTILO and not p.changes
    corrigir(db, store, obra, style_spec=NOVO_ESTILO)
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert p.fields.style == DIRECAO_ESTILO and dep(p, obra.ids["framboesa"]).entity_revision == 2
    assert mudou(p, obra.ids["framboesa"]) and not p.can_approve


def test_so_as_notas_da_ficha_nao_bloqueiam_campo_editado(db, store, obra) -> None:
    editar(db, obra, identity=DIRECAO_ID)
    corrigir(db, store, obra, notes="Anotação que não vai para o texto.")
    renovar(db, obra)
    p = roteiros(db, obra.project_id)["c01"]
    assert p.fields.identity == DIRECAO_ID and not p.changes


def test_aparencia_revisada_segue_ou_fica_pendente(db, store, obra) -> None:
    editar(db, obra, "c02", identity=DIRECAO_ID)
    corrigir_aparencia(db, store, obra, variant_spec="Uniforme azul de aluna.")
    renovar(db, obra)
    c01, c02 = roteiros(db, obra.project_id)["c01"], roteiros(db, obra.project_id)["c02"]
    assert "Uniforme azul de aluna." in c01.fields.identity and not c01.changes
    assert dep(c01, obra.ids["framboesa"]).variant_revision == 2
    assert c02.fields.identity == DIRECAO_ID and dep(c02, obra.ids["framboesa"]).variant_revision == 1
    assert any(c.kind == "variant" for c in c02.changes) and not c02.can_approve


def test_controle_renovar_sem_mudanca_nao_cria_revisao(db, store, obra) -> None:
    aprovado = aprovar_roteiros(db, obra.project_id)
    renovar(db, obra)
    for chave, (_, revisao) in aprovado.items():
        p = roteiros(db, obra.project_id)[chave]
        assert p.revision == revisao and p.review.state == ReviewState.APPROVED


def test_pacote_antigo_fica_desatualizado_e_nao_e_reescrito(settings, db, store, obra) -> None:
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8742")
    aprovar_roteiros(db, obra.project_id)
    block = blocos(db, obra.project_id)["c02"]["id"]
    export = client.post(f"/api/projects/{obra.project_id}/flow/exports",
                         json={"media_kind": "image", "block_ids": [block]})  # fmt: skip
    assert export.status_code == 201, export.text
    antes = export.json()["items"][0]
    corrigir(db, store, obra, identity_spec=NOVA_ID)
    renovar(db, obra)
    listed = next(x for x in client.get(f"/api/projects/{obra.project_id}/flow/exports").json()
                  if x["id"] == export.json()["id"])["items"][0]  # fmt: skip
    assert listed["stale_reason"] and listed["text"] == antes["text"] and NOVA_ID not in listed["text"]
