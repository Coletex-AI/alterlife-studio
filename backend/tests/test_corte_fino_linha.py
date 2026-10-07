"""Montagem fina, Tarefa 4: linha do tempo autoral com corte e ganho (Contratos 1, 3, 4 e 7).

Os ajustes são gravados direto pela função de registro, com os insumos da própria linha do tempo (a escrita pela API,
com conferência e concorrência, é da Tarefa 5). Clipes sintéticos (FFmpeg); nada gerado por modelo."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.assembly import ClipEditProposal
from alterlife.projects.service import get_workspace
from alterlife.storage.database import utc_now
from alterlife.timeline import edits
from alterlife.timeline.authored import build_authored_timeline
from alterlife.timeline.edit_measure import measure_interval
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


def ajustar(db, store, project_id, block_id, *, i=None, o=None, g=0.0, restore=False, actor="Coletex") -> str:
    """Grava um ajuste com os insumos de agora (riscos confirmados com nota de teste, como pede a regra)."""
    ws = get_workspace(db, store, project_id)
    with db.transaction() as conn:
        states: dict = {}
        build_authored_timeline(conn, ws, store, states)
        st = states[block_id]
        cur = edits.current_row(edits.load_edits(conn, project_id).get(block_id, []))
        common = dict(conn=conn, project_id=project_id, block_id=block_id, actor=actor, actor_kind="human",
                      now=utc_now(), base_edit_id=cur["id"] if cur else None, measure=None)  # fmt: skip
        if restore:
            return edits.record_edit(**common, action="restore", norm=None, note=None, acknowledged=[], inputs=None,
                                     proposal=None)  # fmt: skip
        norm, problems = edits.normalize(
            ClipEditProposal(source_in_us=i, source_out_us=o, gain_db=g), st.clip_us, st.default_out_us
        )
        assert not problems, problems
        # Mede o trecho como o `set` mede (MF-I1: um ajuste sem medição não se aplica num clipe som_ate)
        path = (
            store.project_dir(project_id)
            / conn.execute(
                "SELECT relative_path FROM generation_results WHERE id = ?", (st.edit_inputs.result_id,)
            ).fetchone()[0]
        )
        measure = measure_interval(
            SimpleNamespace(ffmpeg_path=None), path, file_sha256=st.edit_inputs.result_sha256, in_us=norm.in_us(),
            out_us=norm.out_us(st.default_out_us), has_audio=st.has_audio,
            threshold_db=st.measure.threshold_db if st.measure is not None else None,
        )  # fmt: skip
        risks, _ = edits.edit_risks(
            norm, st.lines, default_out_us=st.default_out_us, sound_status=st.sound_status, measure=measure
        )
        common["measure"] = measure
        return edits.record_edit(
            **common, action="set", norm=norm, note="conferido no teste" if risks else None,
            acknowledged=[r.key for r in risks], inputs=st.edit_inputs, proposal="0" * 64,
        )  # fmt: skip


def _tres(client, db, store, tmp_path):
    e = obra(db, store, lambda e: [cena(e, "A", 4), cena(e, "B", 6), cena(e, "C", 4)])
    b = blocos(db, e.project_id)
    results = {}
    for key, seconds in (("c01", 4.0), ("c02", 6.0), ("c03", 4.0)):
        results[key] = importar(
            client, e.project_id, b[key]["id"], clipe(tmp_path, key, seconds, [(0.2, 1.0)])
        )
    return e, {k: v["id"] for k, v in b.items()}, results


def test_corte_0_4_a_4_7_num_clipe_de_6_s_monta_4_3_s_e_desloca_as_seguintes(
    client, db, store, tmp_path
) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    antes = linha(client, e.project_id)
    assert antes["duration_us"] == 14 * S
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    t = linha(client, e.project_id)
    c02, c03 = clip_de(t, b["c02"]), clip_de(t, b["c03"])
    assert (c02["source_in_us"], c02["source_out_us"]) == (400_000, 4_700_000)
    assert (c02["timeline_start_us"], c02["timeline_end_us"]) == (4 * S, 4 * S + 4_300_000)
    assert c02["fill_us"] == 0 and c02["trimmed_us"] == 6 * S - 4_700_000
    assert (c03["timeline_start_us"], c03["timeline_end_us"]) == (4 * S + 4_300_000, 12_300_000)
    assert t["duration_us"] == 12_300_000 and t["planned_duration_us"] == 14 * S
    assert "edited" in kinds(t, b["c02"]) and "trimmed" not in kinds(t, b["c02"])
    assert t["timeline_sha256"] != antes["timeline_sha256"]
    assert t["snapshots"]["adaptation"] != antes["snapshots"]["adaptation"]


def test_tres_duracoes_aparecem_por_cena(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    c02 = clip_de(linha(client, e.project_id), b["c02"])
    assert (c02["planned_duration_us"], c02["montage_duration_us"]) == (6 * S, 4_300_000)
    assert abs(c02["clip_duration_us"] - 6 * S) <= 50_000 and c02["planned_start_us"] == 4 * S
    c01 = clip_de(linha(client, e.project_id), b["c01"])
    assert c01["planned_duration_us"] == c01["montage_duration_us"] == 4 * S


def test_restaurar_o_padrao_volta_ao_hash_e_snapshot_de_antes(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    antes = linha(client, e.project_id)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000, g=6.0)
    ajustar(db, store, e.project_id, b["c02"], restore=True)
    depois = linha(client, e.project_id)
    assert depois["timeline_sha256"] == antes["timeline_sha256"]
    assert depois["snapshots"] == antes["snapshots"] and depois["duration_us"] == antes["duration_us"]
    c02 = clip_de(depois, b["c02"])
    assert c02["edit"] is None and [x["action"] for x in c02["edits"]] == ["restore", "set"]


def test_restaurar_depois_de_outra_mudanca_volta_ao_padrao_de_agora(client, db, store, tmp_path) -> None:
    e, b, results = _tres(client, db, store, tmp_path)
    antes = linha(client, e.project_id)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    r = results["c01"]  # outra fonte muda no meio: o resultado da c01 é decidido de novo
    again = client.post(f"/api/flow-results/{r['id']}/decision",
                        json={"expected_revision": r["revision"], "decision": "provisional", "note": "de novo",
                              "replace": True})  # fmt: skip
    assert again.status_code == 200, again.text
    ajustar(db, store, e.project_id, b["c02"], restore=True)
    depois = linha(client, e.project_id)
    assert depois["snapshots"] != antes["snapshots"] and depois["duration_us"] == antes["duration_us"]
    assert clip_de(depois, b["c02"])["edit"] is None


def _curta(client, db, store, tmp_path):
    e = obra(db, store, lambda e: [cena(e, "A", 4)])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "curto", 3.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, block, "fill_freeze")
    return e, block


def test_ajuste_so_de_ganho_mantem_preenchimento_e_decisoes(client, db, store, tmp_path) -> None:
    e, block = _curta(client, db, store, tmp_path)
    antes = clip_de(linha(client, e.project_id), block)
    ajustar(db, store, e.project_id, block, g=3.0)
    t = linha(client, e.project_id)
    c = clip_de(t, block)
    assert c["fill_mode"] == "freeze" and c["fill_us"] == antes["fill_us"] and c["decisions"][-1]["valid"]
    assert c["gain_db"] == 3.0 and c["gain_applied"] and c["edit"]["in_frame"] is None
    assert c["timeline_end_us"] == 4 * S and "filled" in kinds(t, block)


def test_corte_suspende_o_preenchimento_e_restaurar_o_devolve(client, db, store, tmp_path) -> None:
    e, block = _curta(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, block, i=0, o=2_500_000)
    t = linha(client, e.project_id)
    c = clip_de(t, block)
    assert c["fill_mode"] is None and c["fill_us"] == 0 and t["duration_us"] == 2_500_000
    d = c["decisions"][-1]
    assert not d["valid"] and "corte de montagem" in d["invalid_reason"]
    assert not {"short", "filled"} & kinds(t, block)
    ajustar(db, store, e.project_id, block, restore=True)
    c = clip_de(linha(client, e.project_id), block)
    assert c["fill_mode"] == "freeze" and c["decisions"][-1]["valid"]


def test_com_corte_nao_e_fala_e_preencher_nao_se_aplicam(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)])])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "longo", 4.0, [(0.2, 3.6)]))
    assert "speech_cut" in kinds(linha(client, e.project_id), block)
    ajustar(db, store, e.project_id, block, i=0, o=3_800_000)
    t = linha(client, e.project_id)
    assert "speech_cut" not in kinds(t, block) and "edited" in kinds(t, block)
    for kind, extra in (("not_speech_after", {"value_us": 3_700_000, "note": "música"}), ("fill_freeze", {})):
        r = decidir_bloco(client, e.project_id, block, kind, status=422, **extra)
        assert r["detail"]["code"] == "decision_not_applicable"


def test_conferido_a_fala_cabe_precisa_ser_renovado_a_cada_corte(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 4, [("Oi, mãe.", 0.5, 1.5)])])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "ruido", 4.0, "ruido"))
    ajustar(db, store, e.project_id, block, i=0, o=3_000_000)
    assert "speech_unmeasured" in kinds(linha(client, e.project_id), block)
    t = decidir_bloco(client, e.project_id, block, "speech_checked", note="ouvi: cabe")
    assert "speech_unmeasured" not in kinds(t, block)
    assert clip_de(t, block)["decisions"][-1]["inputs"]["cut_key"] == "0-90"
    ajustar(db, store, e.project_id, block, i=0, o=2_500_000)
    t = linha(client, e.project_id)
    d = clip_de(t, block)["decisions"][-1]
    assert not d["valid"] and "corte de montagem" in d["invalid_reason"]
    assert "speech_unmeasured" in kinds(t, block)
    ajustar(db, store, e.project_id, block, g=-3.0, i=0, o=2_500_000)  # só o ganho muda: não renova
    t = decidir_bloco(client, e.project_id, block, "speech_checked", note="ouvi de novo: cabe")
    ajustar(db, store, e.project_id, block, g=-6.0, i=0, o=2_500_000)
    assert clip_de(linha(client, e.project_id), block)["decisions"][-1]["valid"]


def test_trocar_resultado_nao_aplica_o_corte_antigo_e_avisa(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    importar(client, e.project_id, b["c02"], clipe(tmp_path, "c02b", 6.0, [(0.2, 1.0)]), quadro=False)
    t = linha(client, e.project_id)
    c02 = clip_de(t, b["c02"])
    assert (
        c02["edit"] is None
        and c02["source_in_us"] == 0
        and c02["timeline_end_us"] - c02["timeline_start_us"] == 6 * S
    )
    assert "era de outro vídeo" in c02["edits"][0]["not_applied_reason"]
    nota = next(i for i in t["issues"] if i["kind"] == "edit_not_applied")
    assert nota["severity"] == "info" and nota["block_id"] == b["c02"]


def test_aprovar_de_novo_o_mesmo_resultado_nao_reaplica(client, db, store, tmp_path) -> None:
    e, b, results = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    r = results["c02"]
    again = client.post(f"/api/flow-results/{r['id']}/decision",
                        json={"expected_revision": r["revision"], "decision": "provisional", "note": "de novo",
                              "replace": True})  # fmt: skip
    assert again.status_code == 200, again.text
    c02 = clip_de(linha(client, e.project_id), b["c02"])
    assert c02["edit"] is None and "decidido de novo" in c02["edits"][0]["not_applied_reason"]


def test_mudar_cena_ou_fala_no_roteiro_deixa_o_corte_nao_aplicado(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)

    def mudar(s):
        s[1]["what"] = "Outra ação na cena B."

    nova_revisao(db, e, mudar)
    c02 = clip_de(linha(client, e.project_id), b["c02"])
    # mudar o conteúdo deixa o vídeo desatualizado (e o conteúdo da impressão diferente): o corte não se aplica
    assert c02["edit"] is None and "desatualizado" in (c02["edits"][0]["not_applied_reason"] or "")


def test_reordenar_preserva_o_corte_e_recalcula_posicoes_e_emendas(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    nova_revisao(db, e, lambda s: [s[1], s[0], s[2]])  # B, A, C
    t = linha(client, e.project_id)
    c02, c01 = clip_de(t, b["c02"]), clip_de(t, b["c01"])
    assert c02["edit"] is not None and (c02["timeline_start_us"], c02["timeline_end_us"]) == (0, 4_300_000)
    assert c01["timeline_start_us"] == 4_300_000
    keys = {j["key"]: j["reason"] for j in t["new_junctions"]}
    assert keys.get("c02>c01") == "ordem"


def test_retirar_e_reinserir_a_cena_nao_traz_o_corte(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    guardada = {}

    def retirar(s):
        guardada["c02"] = s[1]
        return [s[0], s[2]]

    nova_revisao(db, e, retirar)
    # a chave retirada não volta: a mesma cena entra como cena nova (chave nova, bloco novo)
    nova_revisao(db, e, lambda s: [s[0], {**guardada["c02"], "key": None}, s[1]])
    novo = blocos(db, e.project_id)["c04"]["id"]
    assert novo != b["c02"]
    t = linha(client, e.project_id)
    c = clip_de(t, novo)
    assert c["edit"] is None and c["edits"] == []


def test_emenda_alterada_pelo_corte_entra_na_confirmacao_do_final(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    assert linha(client, e.project_id)["new_junctions"] == []
    ajustar(db, store, e.project_id, b["c02"], i=400_000, o=4_700_000)
    t = linha(client, e.project_id)
    assert {j["key"]: j["reason"] for j in t["new_junctions"]} == {"c01>c02": "corte", "c02>c03": "corte"}
    ajustar(db, store, e.project_id, b["c02"], i=0, o=4_700_000)  # só o fim muda
    t = linha(client, e.project_id)
    assert {j["key"] for j in t["new_junctions"]} == {"c02>c03"}
    r = client.post(f"/api/projects/{e.project_id}/assembly/final",
                    json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []})  # fmt: skip
    assert r.status_code == 422 and r.json()["detail"]["code"] in ("junctions_not_confirmed", "not_final")


def test_ganho_sem_efeito_com_audio_mudo(client, db, store, tmp_path) -> None:
    e, b, _ = _tres(client, db, store, tmp_path)
    ajustar(db, store, e.project_id, b["c02"], g=6.0)
    r = client.put(f"/api/projects/{e.project_id}/timeline/blocks/{b['c02']}/audio", json={"policy": "mute"})
    assert r.status_code == 200, r.text
    c02 = clip_de(r.json(), b["c02"])
    assert c02["edit"] is not None and c02["gain_db"] == 6.0 and not c02["gain_applied"]
    assert any("sem efeito" in i["message"] for i in r.json()["issues"] if i["block_id"] == b["c02"])


@pytest.mark.parametrize(
    "variante",
    ["entrada", "saida", "ganho", "aplicado", "riscos"],
)
def test_snapshot_muda_com_cada_campo_do_ajuste(client, db, store, tmp_path, variante) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 6, [("Mãe, chegamos.", 0.5, 5.5)])])
    block = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, block, clipe(tmp_path, "a", 6.0, [(0.2, 1.0)]))
    ajustar(db, store, e.project_id, block, i=0, o=6 * S, g=3.0)
    base = linha(client, e.project_id)
    if variante == "entrada":
        ajustar(db, store, e.project_id, block, i=33_333, o=6 * S, g=3.0)
    elif variante == "saida":
        ajustar(db, store, e.project_id, block, i=0, o=5_966_667, g=3.0)
    elif variante == "ganho":
        ajustar(db, store, e.project_id, block, i=0, o=6 * S, g=3.5)
    elif variante == "aplicado":
        client.put(f"/api/projects/{e.project_id}/timeline/blocks/{block}/audio", json={"policy": "mute"})
    else:  # riscos: a saída passa a cortar a fala planejada (confirmado), na mesma duração montada
        ajustar(db, store, e.project_id, block, i=0, o=6 * S, g=3.0)
        ajustar(db, store, e.project_id, block, i=33_333, o=5_400_000, g=3.0)
    depois = linha(client, e.project_id)
    assert depois["snapshots"]["adaptation"] != base["snapshots"]["adaptation"]
    assert depois["timeline_sha256"] != base["timeline_sha256"]


def test_projeto_com_video_nao_tem_ajuste_e_continua_igual(client, db, store, piloto) -> None:  # noqa: F811
    t = linha(client, piloto)
    assert t["origin_kind"] == "video"
    assert all(
        c["edit"] is None and c["edits"] == [] and c["planned_duration_us"] is None for c in t["clips"]
    )
    assert "planned_duration_us" in t and t["planned_duration_us"] is None


from test_prompts import piloto  # noqa: E402,F401 - fixture (piloto com vídeo)
