"""Ponto 2 do plano autoral e aceites 13–18 do A2: duração e ordem sem perder o que não mudou.

Cena que só muda de posição recebe ``retimed`` (mesmo delta, mesma duração); o roteiro de produção grava e compara a
revisão de CONTEÚDO do bloco, então continua na mesma revisão, aprovado, com o mesmo texto enviado (sem número nem
tempo absoluto), e o item do pacote e a fila não ficam desatualizados. Mudança de conteúdo continua invalidando."""

from __future__ import annotations

import hashlib

import pytest

from alterlife.authored import materialize as materializer
from alterlife.authored import script as authored
from alterlife.domain.dramatic_profile import ProfileFields, ProfilePropose
from alterlife.domain.errors import InvalidOperation, RevisionConflict
from alterlife.domain.models import Decision, ReviewState
from alterlife.domain.prompts import (
    CastVersionRef,
    PromptCreate,
    PromptDependencies,
    PromptFieldsPatch,
    PromptRefresh,
)
from alterlife.imports.pilot import import_pilot
from alterlife.library import dramatic_profiles
from alterlife.production import flow
from alterlife.prompts import service as prompts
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


def _dez(e):
    return [cena(e, f"Cena {i}", 5, [(f"Fala da cena {i}.", 1, 3)]) for i in range(1, 11)]


@pytest.fixture
def obra(db, store):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, _dez(e))
    decidir(db, e.project_id)
    aprovar_roteiros(db, e.project_id)
    return e


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _textos(db, project_id) -> dict[str, tuple[int, str, str, str]]:
    """Chave → (revisão do roteiro, estado, hash do texto de vídeo, hash do texto de imagem)."""
    return {
        k: (p.revision, p.review.state, _sha(p.text), _sha(p.image_text))
        for k, p in roteiros(db, project_id).items()
    }


def _pacote_em_dia(db, project_id, key, prompt_id, revision) -> str | None:
    """O mesmo julgamento do pacote exportado e da fila (``flow._stale``) para um item da cena."""
    with db.read() as conn:
        block_id = blocos(db, project_id)[key]["id"]
        item = {"block_id": block_id, "prompt_id": prompt_id, "prompt_revision": revision}
        return flow._stale(conn, item, flow._positions(conn, project_id))


def _revisoes(db, block_id) -> list[str]:
    with db.read() as conn:
        return [r[0] for r in conn.execute(
            "SELECT change_kind FROM storyboard_block_revisions WHERE block_id = ? ORDER BY revision", (block_id,))]  # fmt: skip


def _rever(db, e, mudar):
    scenes = cenas_atuais(authored.script_view(db, e.project_id))
    scenes = mudar(scenes) or scenes
    propor(db, e, scenes)
    return decidir(db, e.project_id)


def test_trocar_c02_e_c03_so_desloca(db, obra) -> None:
    antes_b, antes_f, antes_t = (
        blocos(db, obra.project_id),
        falas(db, obra.project_id),
        _textos(db, obra.project_id),
    )
    _rever(db, obra, lambda s: [s[0], s[2], s[1], *s[3:]])
    b, f, t = blocos(db, obra.project_id), falas(db, obra.project_id), _textos(db, obra.project_id)
    assert _revisoes(db, b["c02"]["id"])[-1] == "retimed" and _revisoes(db, b["c03"]["id"])[-1] == "retimed"
    for key in [f"c{i:02d}" for i in (1, *range(4, 11))]:
        assert b[key]["revision"] == antes_b[key]["revision"]  # nada escrito
    assert {k: r["id"] for k, r in b.items()} == {k: r["id"] for k, r in antes_b.items()}
    assert (b["c02"]["source_start_us"], b["c03"]["source_start_us"]) == (10 * S, 5 * S)
    assert f["f02"]["start_us"] - antes_f["f02"]["start_us"] == 5 * S  # fala desloca com a cena
    assert f["f03"]["start_us"] - antes_f["f03"]["start_us"] == -5 * S
    assert t == antes_t  # mesmas revisões, aprovados, mesmos textos enviados (D-P2b)
    with db.read() as conn:
        from alterlife.storyboard.queries import build_state, project_row

        state = build_state(conn, project_row(conn, obra.project_id))
    assert all(x.review.state == ReviewState.APPROVED for x in state.blocks + state.segments)
    for key, p in roteiros(db, obra.project_id).items():
        assert _pacote_em_dia(db, obra.project_id, key, p.id, p.revision) is None


def test_alongar_c03_revisa_so_c03_e_desloca_as_seguintes(db, obra) -> None:
    antes_b, antes_t = blocos(db, obra.project_id), _textos(db, obra.project_id)
    old = roteiros(db, obra.project_id)["c03"]

    def mudar(s):
        s[2]["planned_duration_us"] = 7 * S

    _rever(db, obra, mudar)
    b, t = blocos(db, obra.project_id), _textos(db, obra.project_id)
    assert _revisoes(db, b["c03"]["id"])[-1] == "authored"
    assert t["c03"][0] == antes_t["c03"][0] + 1 and t["c03"][1] == ReviewState.STALE
    assert roteiros(db, obra.project_id)["c03"].fields.planned_duration_us == 7 * S
    assert (
        _pacote_em_dia(db, obra.project_id, "c03", old.id, old.revision) is not None
    )  # item e resultado de c03
    for i in range(4, 11):
        key = f"c{i:02d}"
        assert _revisoes(db, b[key]["id"])[-1] == "retimed"
        assert b[key]["source_start_us"] == antes_b[key]["source_start_us"] + 2 * S
        assert t[key] == antes_t[key]
    with db.read() as conn:
        assert conn.execute("SELECT duration_us FROM planned_sources WHERE project_id = ?",
                            (obra.project_id,)).fetchone()[0] == 52 * S  # fmt: skip


def test_encurtar_com_fala_depois_do_fim_e_recusado(db, obra) -> None:
    def curta(s):
        s[2]["planned_duration_us"] = 2 * S  # a fala vai até 3 s

    with pytest.raises(InvalidOperation) as exc:
        _rever(db, obra, curta)
    assert exc.value.code == "line_outside_scene"

    def curta_com_fala(s):
        s[2]["planned_duration_us"] = 2 * S
        s[2]["lines"][0]["end_us"] = int(1.8 * S)

    _rever(db, obra, curta_com_fala)
    assert blocos(db, obra.project_id)["c03"]["source_end_us"] == 12 * S


def test_mover_c10_para_o_inicio_so_desloca(db, obra) -> None:
    antes_t = _textos(db, obra.project_id)
    _rever(db, obra, lambda s: [s[9], *s[:9]])
    b = blocos(db, obra.project_id)
    assert all(_revisoes(db, r["id"])[-1] == "retimed" for r in b.values())
    assert _textos(db, obra.project_id) == antes_t


def test_escritor_de_retimed_recusa_o_que_nao_e_so_posicao(db, obra) -> None:
    row_id = blocos(db, obra.project_id)["c02"]["id"]
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM storyboard_blocks WHERE id = ?", (row_id,)).fetchone()
        with pytest.raises(AssertionError):
            materializer._write_retimed_block(
                conn, row, 0, 3 * S, note="x", actor="t", now="x"
            )  # outra duração


def test_texto_do_projeto_com_video_nao_muda(db, store, mini_package) -> None:
    pilot = import_pilot(db, store, mini_package.root, mode="link").project_id
    board = prompts.prompts_board(db, pilot)
    entry = board.entries[0]
    p = prompts.create_prompt(db, entry.block_id, PromptCreate(expected_block_revision=entry.revision))
    assert p.text.splitlines()[0].startswith("Bloco 01 — ")
    assert p.dependencies.origin_kind is None and p.dependencies.block_content_revision == entry.revision


def test_ficha_nao_precisa_de_revisao_so_porque_a_ordem_mudou(db, obra) -> None:
    entity = obra.ids["framboesa"]
    view = dramatic_profiles.profile_view(db, entity)
    data = ProfilePropose(expected_revision=0, fields=ProfileFields(role="Protagonista."),
                          sources_read=[s.model_dump() for s in view.current_sources])  # fmt: skip
    dramatic_profiles.propose_profile(db, entity, data, "Claude", "agent")
    assert not dramatic_profiles.profile_view(db, entity).needs_review
    _rever(db, obra, lambda s: [s[1], s[0], *s[2:]])
    assert not dramatic_profiles.profile_view(db, entity).needs_review


def test_mudar_so_o_texto_de_c05(db, obra) -> None:
    antes_b, antes_f = blocos(db, obra.project_id), falas(db, obra.project_id)

    def mudar(s):
        s[4]["what"] = "Outra ação."

    _rever(db, obra, mudar)
    b, f = blocos(db, obra.project_id), falas(db, obra.project_id)
    assert [k for k in b if b[k]["revision"] != antes_b[k]["revision"]] == ["c05"]
    assert [k for k in f if f[k]["revision"] != antes_f[k]["revision"]] == []


def test_inserir_e_remover_cenas(db, obra) -> None:
    _rever(db, obra, lambda s: [*s[:4], cena(obra, "Nova", 3), *s[4:]])
    b = blocos(db, obra.project_id)
    assert b["c11"]["source_start_us"] == 20 * S and _revisoes(db, b["c11"]["id"]) == ["authored"]
    assert all(_revisoes(db, b[f"c{i:02d}"]["id"])[-1] == "retimed" for i in range(5, 11))
    assert "c11" in roteiros(db, obra.project_id)
    _rever(db, obra, lambda s: [x for x in s if x["key"] != "c07"])
    b = blocos(db, obra.project_id)
    assert b["c07"]["deleted"] == 1
    assert _revisoes(db, b["c08"]["id"])[-1] == "retimed"


def test_aprovar_revisao_sem_mudanca_nao_escreve_nada(db, obra) -> None:
    antes = (blocos(db, obra.project_id), falas(db, obra.project_id), _textos(db, obra.project_id))
    _rever(db, obra, lambda s: None)
    assert (blocos(db, obra.project_id), falas(db, obra.project_id), _textos(db, obra.project_id)) == antes


def test_falas_por_chave(db, obra) -> None:
    antes = falas(db, obra.project_id)

    def mudar(s):
        s[2]["lines"][0]["text"] = "Fala nova da cena 3."
        s[3]["lines"] = []
        s[4]["lines"].append({"key": None, "speaker_entity_id": obra.ids["melancia"], "speaker_label": None,
                              "text": "Resposta.", "start_us": int(3.5 * S), "end_us": int(4.5 * S)})  # fmt: skip

    _rever(db, obra, mudar)
    f = falas(db, obra.project_id)
    assert f["f03"]["revision"] == antes["f03"]["revision"] + 1 and f["f03"]["text"] == "Fala nova da cena 3."
    assert f["f04"]["deleted"] == 1
    assert f["f11"]["speaker_label"] == "Dona Melancia" and f["f11"]["start_us"] == int(23.5 * S)
    assert all(f[k]["revision"] == antes[k]["revision"] for k in antes if k not in ("f03", "f04"))

    def chave_ruim(s):
        s[0]["lines"][0]["key"] = "f04"  # fala retirada

    with pytest.raises(InvalidOperation) as exc:
        _rever(db, obra, chave_ruim)
    assert exc.value.code == "line_key_invalid"


# ------------------------------------------------------------------ aceites 13–18 (A2)


def test_13_roteiro_criado_depois_do_deslocamento_nasce_em_dia(db, store, monkeypatch) -> None:
    e = elenco(db, store, projeto_vazio(db))
    original = materializer.prompts.create_prompt_in

    def sem_c05(conn, ctx, block, *args, **kwargs):  # deixa a c05 sem roteiro na primeira materialização
        if block.title == "Cena 5":
            return None
        return original(conn, ctx, block, *args, **kwargs)

    monkeypatch.setattr(materializer.prompts, "create_prompt_in", sem_c05)
    propor(db, e, _dez(e))
    decidir(db, e.project_id)
    # A próxima revisão desloca a c05; o materializador continua sem criar o roteiro dela.
    monkeypatch.setattr(materializer.prompts, "create_prompt_in", lambda *a, **k: None)

    def alongar(s):
        s[1]["planned_duration_us"] = 6 * S

    _rever(db, e, alongar)
    monkeypatch.setattr(materializer.prompts, "create_prompt_in", original)
    row = blocos(db, e.project_id)["c05"]
    assert row["revision"] == 2 and _revisoes(db, row["id"]) == ["authored", "retimed"]
    board = {x.block_id: x for x in prompts.prompts_board(db, e.project_id).entries}
    entry = board[row["id"]]
    created = prompts.create_prompt(db, row["id"], PromptCreate(
        expected_block_revision=row["revision"],
        entity_versions=[CastVersionRef(entity_id=c.entity_id, entity_revision=c.entity_revision,
                                        variant_id=c.variant_id, variant_revision=c.variant_revision) for c in entry.cast],
        fields=PromptFieldsPatch(action="O que acontece: a mãe espera.", camera="Plano médio."),
    ))  # fmt: skip
    assert created.dependencies.block_revision == 2 and created.dependencies.block_content_revision == 1
    assert created.changes == []
    prompts.record_prompt_decision(db, created.id, created.revision, Decision.APPROVED, "Coletex")
    assert _pacote_em_dia(db, e.project_id, "c05", created.id, created.revision) is None


def test_14_atualizar_depois_do_deslocamento(db, obra) -> None:
    antigo = blocos(db, obra.project_id)["c05"]["revision"]
    _rever(db, obra, lambda s: [*s[:2], s[3], s[2], *s[4:]])  # troca c03/c04 (a c05 não se mexe)

    def alongar(s):
        s[0]["planned_duration_us"] = 6 * S  # agora a c05 desloca

    _rever(db, obra, alongar)
    p = roteiros(db, obra.project_id)["c05"]
    atual = blocos(db, obra.project_id)["c05"]["revision"]
    assert atual == antigo + 1
    with pytest.raises(RevisionConflict):  # concorrência continua pela revisão real
        prompts.refresh_prompt(db, p.id, PromptRefresh(expected_revision=p.revision, expected_block_revision=antigo,
                                                       entity_versions=[], mode="keep_fields"))  # fmt: skip
    cast = [CastVersionRef(entity_id=c.entity_id, entity_revision=c.entity_revision, variant_id=c.variant_id,
                           variant_revision=c.variant_revision) for c in p.dependencies.cast]  # fmt: skip
    same = prompts.refresh_prompt(db, p.id, PromptRefresh(expected_revision=p.revision, expected_block_revision=atual,
                                                          entity_versions=cast, mode="keep_fields"))  # fmt: skip
    assert (
        same.revision == p.revision and same.review.state == ReviewState.APPROVED
    )  # nada a gravar: só posição
    edited = prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(camera="Close no rosto."))
    assert edited.revision == p.revision + 1 and edited.changes == []
    assert edited.dependencies.block_content_revision == p.dependencies.block_content_revision


def test_15_dois_deslocamentos_seguidos(db, obra) -> None:
    p = roteiros(db, obra.project_id)["c05"]

    def c02(s):
        s[1]["planned_duration_us"] = 6 * S

    def c03(s):
        s[2]["planned_duration_us"] = 6 * S

    for passo in (c02, c03):
        _rever(db, obra, passo)
        now = roteiros(db, obra.project_id)["c05"]
        assert (now.revision, now.review.state, now.image_text) == (
            p.revision,
            ReviewState.APPROVED,
            p.image_text,
        )
        assert _pacote_em_dia(db, obra.project_id, "c05", p.id, p.revision) is None
    assert _revisoes(db, blocos(db, obra.project_id)["c05"]["id"])[-2:] == ["retimed", "retimed"]


def test_16_conteudo_depois_do_deslocamento_invalida(db, obra) -> None:
    p = roteiros(db, obra.project_id)["c05"]

    def c02(s):
        s[1]["planned_duration_us"] = 6 * S

    def c05(s):
        s[4]["what"] = "A mãe chora."

    _rever(db, obra, c02)
    _rever(db, obra, c05)
    now = roteiros(db, obra.project_id)["c05"]
    assert now.revision == p.revision + 1 and now.review.state == ReviewState.STALE
    assert "A mãe chora" in now.fields.action
    assert "mudou" in _pacote_em_dia(db, obra.project_id, "c05", p.id, p.revision)


def test_17_decisoes_na_mesma_revisao(db, obra) -> None:
    p5, p6 = roteiros(db, obra.project_id)["c05"], roteiros(db, obra.project_id)["c06"]
    prompts.record_prompt_decision(db, p6.id, p6.revision, Decision.REJECTED, "Coletex")

    def c02(s):
        s[1]["planned_duration_us"] = 6 * S

    _rever(db, obra, c02)
    assert (
        roteiros(db, obra.project_id)["c06"].review.state == ReviewState.REJECTED
    )  # recusa anterior continua
    prompts.record_prompt_decision(db, p5.id, p5.revision, Decision.REVOKED, "Coletex")
    assert roteiros(db, obra.project_id)["c05"].review.state != ReviewState.APPROVED
    assert _pacote_em_dia(db, obra.project_id, "c05", p5.id, p5.revision) is not None  # pacote/fila bloqueiam
    prompts.record_prompt_decision(db, p5.id, p5.revision, Decision.APPROVED, "Coletex")
    assert _pacote_em_dia(db, obra.project_id, "c05", p5.id, p5.revision) is None


def test_18_revisoes_antigas_sem_revisao_de_conteudo(db, store, mini_package) -> None:
    pilot = import_pilot(db, store, mini_package.root, mode="link").project_id
    entry = prompts.prompts_board(db, pilot).entries[0]
    p = prompts.create_prompt(db, entry.block_id, PromptCreate(expected_block_revision=entry.revision))
    old = PromptDependencies(**p.dependencies.model_dump(exclude={"block_content_revision", "origin_kind"}))
    assert old.block_content_revision is None
    with db.read() as conn:
        ctx = prompts._context(conn, pilot)
        assert prompts._changes(ctx, old, p.fields) == []
