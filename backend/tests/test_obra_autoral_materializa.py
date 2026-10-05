"""Tarefa 3 do plano autoral: aprovar materializa cenas, falas, vínculos e roteiros de produção na mesma transação
(D-P2: a aprovação do roteiro decide as cenas e falas; D-P2b: texto de geração sem número nem tempo absoluto)."""

from __future__ import annotations

import pytest

from alterlife.authored import materialize as materializer
from alterlife.authored import script as authored
from alterlife.domain.models import ReviewState
from alterlife.imports.pilot import import_pilot
from alterlife.projects.service import get_workspace
from alterlife.storyboard.queries import build_state, project_row
from obra_autoral_apoio import (
    S,
    aprovar_roteiros,
    blocos,
    cena,
    cenas_atuais,
    decidir,
    elenco,
    falas,
    projeto_vazio,
    propor,
    roteiros,
)


@pytest.fixture
def base(db, store):
    return elenco(db, store, projeto_vazio(db))


def _tres(e):
    return [
        cena(
            e,
            "Framboesa esconde a mãe",
            6,
            [("Mãe, fica aqui fora.", 0.3, 1.8), ("Ninguém pode saber.", 2.0, 4.8)],
        ),
        cena(e, "A mãe entrega a caixa", 4, [("Toma, filha.", 0.5, 1.5)]),
        cena(e, "Framboesa entra sozinha", 5),
    ]


def _fingerprint(db, project_id: str) -> dict:
    """Impressão de tudo o que é do projeto (para provar que um projeto com vídeo fica idêntico)."""
    tables = (
        "storyboard_blocks",
        "transcript_segments",
        "block_library_links",
        "prompts",
        "approvals",
        "history",
    )
    with db.read() as conn:
        return {t: conn.execute(f"SELECT * FROM {t} WHERE project_id = ? ORDER BY rowid", (project_id,)).fetchall()  # noqa: S608
                for t in tables}  # fmt: skip


def test_aprovar_cria_cenas_falas_vinculos_e_roteiros_em_rascunho(db, base) -> None:
    propor(db, base, _tres(base))
    view = decidir(db, base.project_id)
    assert view.origin_kind == "autoral"
    b = blocos(db, base.project_id)
    assert [(k, r["source_start_us"], r["source_end_us"]) for k, r in sorted(b.items())] == [
        ("c01", 0, 6 * S), ("c02", 6 * S, 10 * S), ("c03", 10 * S, 15 * S),
    ]  # fmt: skip
    assert all(
        r["planned_source_id"] and r["source_media_id"] is None and r["boundary_kind"] == "planned"
        for r in b.values()
    )
    f = falas(db, base.project_id)
    assert [(k, r["start_us"], r["end_us"], r["source_method"]) for k, r in sorted(f.items())] == [
        ("f01", int(0.3 * S), int(1.8 * S), "roteiro"), ("f02", 2 * S, int(4.8 * S), "roteiro"),
        ("f03", int(6.5 * S), int(7.5 * S), "roteiro"),
    ]  # fmt: skip
    assert f["f01"]["speaker_label"] == "Framboesa"
    with db.read() as conn:
        links = conn.execute("SELECT entity_id, variant_id FROM block_library_links WHERE block_id = ?",
                             (b["c01"]["id"],)).fetchall()  # fmt: skip
        state = build_state(conn, project_row(conn, base.project_id))
        duration = conn.execute(
            "SELECT duration_us FROM planned_sources WHERE project_id = ?", (base.project_id,)
        ).fetchone()[0]
    assert duration == 15 * S
    assert {(r[0], r[1]) for r in links} == {
        (base.ids["framboesa"], base.variants["aluna"]), (base.ids["melancia"], None),
        (base.ids["entrada"], base.variants["manha"]), (base.ids["caixa"], None),
    }  # fmt: skip
    # D-P2: cenas, falas e os conjuntos aprovados pela decisão do roteiro, com a nota e o tipo do decisor.
    assert all(x.review.state == ReviewState.APPROVED for x in state.blocks + state.segments)
    assert state.blocks[0].review.last_decision.note == "pela aprovação do roteiro autoral rev. 1"
    assert state.blocks[0].review.last_decision.actor_kind == "human"
    assert state.storyboard_review.state == ReviewState.APPROVED
    assert state.transcript_review.state == ReviewState.APPROVED
    # Roteiros de produção em rascunho, nada aprovado por conta própria.
    prompts = roteiros(db, base.project_id)
    assert set(prompts) == {"c01", "c02", "c03"}
    assert all(p.review.state == ReviewState.NEEDS_REVIEW for p in prompts.values())
    c01 = prompts["c01"]
    assert "Onde: Entrada da escola de confeitaria, manhã." in c01.fields.action
    assert (
        "• Framboesa [moça, aluna]: o que se vê: olha para os lados · emoção a transmitir"
        in c01.fields.action
    )
    assert c01.fields.dialogue.splitlines()[0] == "Framboesa: “Mãe, fica aqui fora.” (0,30–1,80 s nesta cena)"
    assert c01.fields.planned_duration_us == 6 * S and c01.fields.camera.startswith("Plano médio")
    assert "Entrada da escola" in c01.fields.identity and "Caixa de bolo" in c01.fields.identity
    # D-P2b: texto sem número nem tempo absoluto; a duração e os tempos relativos ficam.
    assert c01.text.splitlines()[0] == "Cena “Framboesa esconde a mãe” (6,00 s)"
    assert c01.image_text.splitlines()[0] == "Cena “Framboesa esconde a mãe” (6,00 s)"
    assert "bloco" not in c01.fields.continuity.casefold()
    assert c01.dependencies.origin_kind == "autoral" and c01.dependencies.block_content_revision == 1
    assert aprovar_roteiros(db, base.project_id)  # os roteiros podem ser aprovados (sem bloqueio estrutural)


def test_revisao_que_muda_uma_cena_so_revisa_aquela(db, base) -> None:
    propor(db, base, _tres(base))
    decidir(db, base.project_id)
    aprovados = aprovar_roteiros(db, base.project_id)
    antes = blocos(db, base.project_id)
    scenes = cenas_atuais(authored.script_view(db, base.project_id))
    scenes[1]["what"] = "A mãe entrega a caixa e sorri."
    propor(db, base, scenes)
    decidir(db, base.project_id)
    depois = blocos(db, base.project_id)
    assert depois["c02"]["revision"] == antes["c02"]["revision"] + 1
    assert (
        depois["c01"]["revision"] == antes["c01"]["revision"]
        and depois["c03"]["revision"] == antes["c03"]["revision"]
    )
    prompts = roteiros(db, base.project_id)
    assert prompts["c02"].revision == aprovados["c02"][1] + 1
    assert (
        prompts["c02"].review.state == ReviewState.STALE
    )  # a aprovação da revisão anterior ficou desatualizada
    assert "sorri" in prompts["c02"].fields.action
    for key in ("c01", "c03"):
        assert (
            prompts[key].revision == aprovados[key][1] and prompts[key].review.state == ReviewState.APPROVED
        )


def test_cena_removida_fica_no_historico(db, base) -> None:
    propor(db, base, _tres(base))
    decidir(db, base.project_id)
    scenes = cenas_atuais(authored.script_view(db, base.project_id))
    propor(db, base, [scenes[0], scenes[2]])
    decidir(db, base.project_id)
    b = blocos(db, base.project_id)
    assert b["c02"]["deleted"] == 1
    assert falas(db, base.project_id)["f03"]["deleted"] == 1
    with db.read() as conn:
        kinds = [r[0] for r in conn.execute(
            "SELECT change_kind FROM storyboard_block_revisions WHERE block_id = ? ORDER BY revision", (b["c02"]["id"],))]  # fmt: skip
        history = [
            r[0] for r in conn.execute("SELECT summary FROM history WHERE project_id = ?", (base.project_id,))
        ]
    assert kinds[-1] == "authored_removed"
    assert any("1 retirada(s)" in h for h in history)


def test_falha_no_meio_desfaz_tudo(db, base, monkeypatch) -> None:
    propor(db, base, _tres(base))

    def quebra(*_args, **_kwargs):
        raise RuntimeError("falha simulada ao criar o roteiro de produção")

    monkeypatch.setattr(materializer.prompts, "create_prompt_in", quebra)
    with pytest.raises(RuntimeError):
        decidir(db, base.project_id)
    view = authored.script_view(db, base.project_id)
    assert view.current.status == "proposed" and view.current.materialized_at is None
    assert view.origin_kind == "vazio"
    assert blocos(db, base.project_id) == {} and falas(db, base.project_id) == {}


def test_projetos_com_video_ficam_identicos(db, store, mini_package, base) -> None:
    pilot = import_pilot(db, store, mini_package.root, mode="link").project_id
    antes = _fingerprint(db, pilot)
    workspace = get_workspace(db, store, pilot).model_dump()
    propor(db, base, _tres(base))
    decidir(db, base.project_id)
    assert _fingerprint(db, pilot) == antes
    depois = get_workspace(db, store, pilot).model_dump()
    assert depois == workspace and depois["project"]["origin_kind"] == "video"
