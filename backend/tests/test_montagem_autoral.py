"""Fase 2, Tarefa 3: linha do tempo da obra autoral (Contratos 1 e 2; decisões presas aos insumos, MF4).

Clipes sintéticos (FFmpeg) importados pelo retorno externo e aprovados para uso provisório pelo revisor de teste.
Nada é gerado por modelo. Os projetos com vídeo não passam pelo ramo autoral."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import (
    S,
    blocos,
    clip_de,
    clipe,
    decidir_bloco,
    importar,
    kinds,
    linha,
    nova_revisao,
    obra,
)
from obra_autoral_apoio import cena

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _uma(db, store, segundos: float, falas=()):
    return obra(db, store, lambda e: [cena(e, "Framboesa esconde a mãe", segundos, list(falas))])


def test_duracao_e_a_soma_planejada_sem_video_original(client, db, store) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 6), cena(e, "B", 4)])
    t = linha(client, e.project_id)  # 200, não 422 (no_media)
    assert t["origin_kind"] == "autoral" and t["duration_us"] == 10 * S
    assert t["audio_source"]["kind"] == "generated" and "obra autoral" in t["audio_source"]["label"]
    assert t["script_revision"] == 1
    assert {i["kind"] for i in t["issues"]} == {"missing"} and not t["complete"]


def test_clipe_curto_sem_fala_pede_decisao_e_congelar_libera(client, db, store, tmp_path: Path) -> None:
    e = _uma(db, store, 4)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "curto", 3.0, [(0.2, 2.0)]))
    t = linha(client, e.project_id)
    short = next(i for i in t["issues"] if i["kind"] == "short")
    assert short["severity"] == "warning" and "Congelar o último quadro" in short["options"]
    assert "Deixar preto" in short["options"] and not t["complete"]
    t = decidir_bloco(client, e.project_id, block, "fill_freeze")
    assert "short" not in kinds(t, block) and "filled" in kinds(t, block)
    assert clip_de(t, block)["fill_mode"] == "freeze" and t["complete"]


def test_clipe_curto_com_fala_planejada_e_conflito_e_congelar_nao_se_aplica(
    client, db, store, tmp_path
) -> None:
    e = _uma(db, store, 4, [("Mãe, fica aqui fora.", 3.0, 3.8)])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "curto", 3.0, [(0.2, 2.8)]))
    t = linha(client, e.project_id)
    assert "speech_uncovered" in kinds(t, block)
    r = decidir_bloco(client, e.project_id, block, "fill_freeze", status=422)
    assert r["detail"]["code"] == "decision_not_applicable"


def test_clipe_longo_sem_som_no_fim_mostra_corte_informativo(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 3)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "longo", 4.0, [(0.2, 2.0)]))
    t = linha(client, e.project_id)
    trimmed = next(i for i in t["issues"] if i["kind"] == "trimmed")
    assert trimmed["severity"] == "info" and "sem som medido nesse trecho" in trimmed["message"]
    assert "speech_cut" not in kinds(t, block) and t["complete"]


def test_clipe_longo_com_som_alem_do_fim_e_speech_cut_e_declaracao_libera_com_nota(
    client, db, store, tmp_path
) -> None:
    e = _uma(db, store, 3, [("Oi.", 0.5, 1.5)])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "longo", 4.0, [(0.2, 3.6)]))
    t = linha(client, e.project_id)
    cut = next(i for i in t["issues"] if i["kind"] == "speech_cut")
    assert "medido por energia; não reconhece fala" in cut["message"]
    assert (
        decidir_bloco(client, e.project_id, block, "not_speech_after", value_us=2_500_000, status=422)[
            "detail"
        ]["code"]
        == "decision_invalid"
    )  # sem nota
    t = decidir_bloco(
        client, e.project_id, block, "not_speech_after", value_us=3_500_000, note="música de fundo"
    )
    assert "speech_cut" in kinds(t, block)  # X depois do fim da cena: não libera
    t = decidir_bloco(
        client, e.project_id, block, "not_speech_after", value_us=2_500_000, note="música de fundo"
    )
    assert "speech_cut" not in kinds(t, block) and "sound_declared" in kinds(t, block)


def test_sem_trilha_e_trilha_muda_com_fala_planejada_sao_no_audio(client, db, store, tmp_path) -> None:
    e = obra(
        db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 3, [("Tchau.", 0.5, 1.5)])]
    )
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "sem", 3.0, None))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "mudo", 3.0, []))
    t = linha(client, e.project_id)
    assert "no_audio" in kinds(t, b["c01"]["id"]) and "no_audio" in kinds(t, b["c02"]["id"])
    assert clip_de(t, b["c01"]["id"])["sound_status"] == "sem_trilha"
    assert clip_de(t, b["c02"]["id"])["sound_status"] == "muda"


def test_continua_ou_nao_medido_com_fala_planejada_pede_conferencia(client, db, store, tmp_path) -> None:
    e = obra(
        db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 3, [("Tchau.", 0.5, 1.5)])]
    )
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "ruido", 3.0, "ruido"))
    r2 = importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "tom", 3.0, [(0.2, 2.0)]))
    with db.transaction() as conn:  # c02 como resultado anterior à medição do som
        conn.execute("UPDATE generation_results SET speech_measure_json = NULL WHERE id = ?", (r2["id"],))
    t = linha(client, e.project_id)
    c1 = next(i for i in t["issues"] if i["kind"] == "speech_unmeasured" and i["block_id"] == b["c01"]["id"])
    c2 = next(i for i in t["issues"] if i["kind"] == "speech_unmeasured" and i["block_id"] == b["c02"]["id"])
    assert "som contínuo" in c1["message"] and any("não é fala" in o for o in c1["options"])
    assert "resultado anterior" in c2["message"] and "Medir o áudio de novo" in c2["options"]
    t = decidir_bloco(client, e.project_id, b["c01"]["id"], "speech_checked", note="ouvi: a fala cabe")
    assert "speech_unmeasured" not in kinds(t, b["c01"]["id"])


def test_reordenar_depois_de_aprovar_cria_emenda_nova_e_antes_nao(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 3), cena(e, "B", 3), cena(e, "C", 3)])
    b = blocos(db, e.project_id)
    for key in ("c01", "c02", "c03"):
        importar(client, e.project_id, b[key]["id"], clipe(tmp_path, key, 3.0, [(0.2, 2.0)]))
    assert linha(client, e.project_id)["new_junctions"] == []
    nova_revisao(db, e, lambda s: [s[0], s[2], s[1]])  # A, C, B
    t = linha(client, e.project_id)
    assert sorted(j["key"] for j in t["new_junctions"]) == ["c01>c03", "c03>c02"]
    assert "new_junction" in kinds(t) and all(
        i["severity"] == "info" for i in t["issues"] if i["kind"] == "new_junction"
    )


def test_reordenar_antes_de_aprovar_nao_cria_emenda(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 3), cena(e, "B", 3)])
    nova_revisao(db, e, lambda s: [s[1], s[0]])
    from obra_autoral_apoio import aprovar_roteiros

    aprovar_roteiros(db, e.project_id)
    b = blocos(db, e.project_id)
    for key in ("c01", "c02"):
        importar(client, e.project_id, b[key]["id"], clipe(tmp_path, key, 3.0, [(0.2, 2.0)]))
    assert linha(client, e.project_id)["new_junctions"] == []


def test_generated_recusado_na_obra_autoral(client, db, store) -> None:
    e = _uma(db, store, 3)
    block = blocos(db, e.project_id)["c01"]["id"]
    r = client.put(
        f"/api/projects/{e.project_id}/timeline/blocks/{block}/audio", json={"policy": "generated"}
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "policy_not_available"


def test_decisao_com_linha_do_tempo_velha_e_recusada(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 4)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "curto", 3.0, [(0.2, 2.0)]))
    r = decidir_bloco(client, e.project_id, block, "fill_freeze", expected="0" * 64, status=409)
    assert "mudou" in r["detail"]["message"]


def test_decisao_nova_supera_a_anterior_e_o_historico_fica(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 4)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "curto", 3.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, block, "fill_freeze")
    t = decidir_bloco(client, e.project_id, block, "fill_black")
    decisions = clip_de(t, block)["decisions"]
    assert [d["kind"] for d in decisions] == ["fill_freeze", "fill_black"]
    assert (
        not decisions[0]["valid"] and "superada" in decisions[0]["invalid_reason"] and decisions[1]["valid"]
    )
    assert clip_de(t, block)["fill_mode"] == "black"


# ---------------------------------------------------------------- MF4: validade presa aos insumos


def _com_congelar(client, db, store, tmp_path):
    e = obra(db, store, lambda e: [cena(e, "A", 3), cena(e, "B", 4)])
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    r = importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    return e, b, r


def _decisao(client, e, block_id) -> dict:
    return clip_de(linha(client, e.project_id), block_id)["decisions"][-1]


def test_decisao_perde_validade_ao_trocar_o_resultado(client, db, store, tmp_path) -> None:
    e, b, _ = _com_congelar(client, db, store, tmp_path)
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b2", 3.2, [(0.2, 2.0)]), quadro=False)
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "o clipe aprovado mudou" in d["invalid_reason"]
    assert "short" in kinds(linha(client, e.project_id), b["c02"]["id"])  # o aviso volta; nada reaplicado


def test_decisao_perde_validade_ao_revisar_ou_aprovar_de_novo_o_mesmo_id(client, db, store, tmp_path) -> None:
    e, b, r = _com_congelar(client, db, store, tmp_path)
    again = client.post(f"/api/flow-results/{r['id']}/decision",
                        json={"expected_revision": r["revision"], "decision": "provisional", "note": "de novo",
                              "replace": True})  # fmt: skip
    assert again.status_code == 200, again.text
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "revisado ou decidido de novo" in d["invalid_reason"]


def test_decisao_perde_validade_se_o_arquivo_muda(client, db, store, tmp_path) -> None:
    e, b, r = _com_congelar(client, db, store, tmp_path)
    with db.transaction() as conn:  # registro do arquivo substituído (simulado)
        conn.execute("UPDATE generation_results SET sha256 = ? WHERE id = ?", ("f" * 64, r["id"]))
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "o arquivo do clipe mudou" in d["invalid_reason"]


def test_decisao_perde_validade_ao_mudar_a_duracao_do_bloco(client, db, store, tmp_path) -> None:
    e, b, _ = _com_congelar(client, db, store, tmp_path)

    def mudar(s):
        s[1]["planned_duration_us"] = 5 * S

    nova_revisao(db, e, mudar)
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "a duração da cena mudou" in d["invalid_reason"]


def test_decisao_perde_validade_ao_mudar_a_medicao(client, db, store, tmp_path) -> None:
    e, b, r = _com_congelar(client, db, store, tmp_path)
    with db.transaction() as conn:  # “Medir o áudio de novo” com outro resultado (simulado)
        conn.execute(
            "UPDATE generation_results SET speech_measure_json = ? WHERE id = ?",
            ('{"version": 1, "status": "continuo", "end_us": null, "floor_db": -100.0}', r["id"]),
        )
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "a medição do som mudou" in d["invalid_reason"]


def test_decisao_perde_validade_ao_mudar_a_cena_ou_uma_fala_no_roteiro(client, db, store, tmp_path) -> None:
    e, b, _ = _com_congelar(client, db, store, tmp_path)

    def mudar(s):
        s[1]["what"] = "A mãe entrega a caixa e vai embora."

    nova_revisao(db, e, mudar)
    d = _decisao(client, e, b["c02"]["id"])
    assert not d["valid"] and "a cena ou uma fala mudou" in d["invalid_reason"]


def test_retimed_puro_preserva_as_decisoes_locais(client, db, store, tmp_path) -> None:
    e, b, _ = _com_congelar(client, db, store, tmp_path)

    def mudar(s):
        s[0]["planned_duration_us"] = 4 * S  # c01 cresce; c02 só muda de posição

    nova_revisao(db, e, mudar)
    t = linha(client, e.project_id)
    c02 = clip_de(t, b["c02"]["id"])
    assert c02["timeline_start_us"] == 4 * S
    assert c02["decisions"][-1]["valid"] and c02["fill_mode"] == "freeze"


def test_limites_de_x_na_escrita(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 3, [("Oi.", 0.5, 1.5)])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "longo", 4.0, [(0.2, 3.6)]))
    bad = decidir_bloco(client, e.project_id, block, "not_speech_after", value_us=-1, note="x", status=422)
    assert bad["detail"]["code"] == "decision_invalid"
    over = decidir_bloco(
        client, e.project_id, block, "not_speech_after", value_us=9 * S, note="x", status=422
    )
    assert over["detail"]["code"] == "decision_invalid"
    t = decidir_bloco(client, e.project_id, block, "not_speech_after", value_us=2_503_456, note="música")
    assert clip_de(t, block)["decisions"][-1]["value_us"] == 2_500_000  # passo de 10 ms


def test_nao_e_fala_com_trilha_muda_nao_se_aplica(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 3)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "mudo", 3.0, []))
    r = decidir_bloco(client, e.project_id, block, "not_speech_after", value_us=S, note="x", status=422)
    assert r["detail"]["code"] == "decision_not_applicable"


def test_decisao_incompativel_e_recusada(client, db, store, tmp_path) -> None:
    e = _uma(db, store, 3)
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "certo", 3.0, [(0.2, 2.0)]))
    r = decidir_bloco(client, e.project_id, block, "fill_black", status=422)  # o clipe cobre a cena
    assert r["detail"]["code"] == "decision_not_applicable"


def test_leitura_confere_os_limites_tambem(client, db, store, tmp_path) -> None:
    e, b, _ = _com_congelar(client, db, store, tmp_path)
    with db.transaction() as conn:  # linha fora das regras gravada por SQL (dado corrompido simulado)
        row = conn.execute(
            "SELECT * FROM timeline_block_decisions WHERE block_id = ? AND superseded_at IS NULL",
            (b["c02"]["id"],),
        ).fetchone()
        conn.execute(
            "INSERT INTO timeline_block_decisions (id, project_id, block_id, kind, value_us, note, actor, actor_kind, "
            "created_at, result_id, result_revision, result_sha256, review_state, block_duration_us, clip_duration_us, "
            "measure_sha256, content_sha256, params_json) VALUES ('corrompida', ?, ?, 'not_speech_after', ?, 'x', 'a', "
            "'agent', 'z', ?, ?, ?, ?, ?, ?, ?, ?, '{}')",
            (row["project_id"], row["block_id"], 99 * S, row["result_id"], row["result_revision"], row["result_sha256"],
             row["review_state"], row["block_duration_us"], row["clip_duration_us"], row["measure_sha256"],
             row["content_sha256"]),
        )  # fmt: skip
    d = next(
        x
        for x in clip_de(linha(client, e.project_id), b["c02"]["id"])["decisions"]
        if x["id"] == "corrompida"
    )
    assert not d["valid"] and "fora das regras" in d["invalid_reason"]


def test_projeto_com_video_nao_passa_pelo_ramo_autoral(client, db, store, piloto, monkeypatch) -> None:  # noqa: F811
    import alterlife.timeline.authored as authored_module

    monkeypatch.setattr(
        authored_module, "build_authored_timeline", lambda *a, **k: pytest.fail("ramo autoral")
    )
    t = linha(client, piloto)
    assert t["origin_kind"] == "video" and t["new_junctions"] == []
    assert all(c["sound_status"] is None and c["decisions"] == [] for c in t["clips"])


from test_prompts import piloto  # noqa: E402,F401 - fixture (piloto com vídeo)
