"""Montagem fina, Tarefa 5: conferir e gravar o ajuste pela API (Contratos 3–5; MF-P1, MF-P2 e MF-P4).

``POST …/edit/check`` confere sem gravar e devolve a impressão da proposta; ``POST …/edit`` grava ``set`` (com a
impressão, os riscos confirmados e a concorrência) ou ``restore`` (caminho próprio, sem vídeo, arquivo nem FFmpeg).
Clipes sintéticos (FFmpeg); nada gerado por modelo."""

from __future__ import annotations

import hashlib
import math
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clip_de, clipe, clipe_tom, importar, linha, nova_revisao, obra
from obra_autoral_apoio import cena

from alterlife.api.app import create_app

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def conferir(client, pid, bid, i=None, o=None, g=0.0, status=200) -> dict:
    body = {"gain_db": g}
    if i is not None:
        body["source_in_us"] = i
    if o is not None:
        body["source_out_us"] = o
    r = client.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit/check", json=body)
    assert r.status_code == status, r.text
    return r.json()


def gravar(client, pid, bid, check=None, *, i=None, o=None, g=0.0, ack=None, note=None, action="set",
           expected=None, base="atual", proposal="da_conferencia", status=200) -> dict:  # fmt: skip
    t = linha(client, pid)
    clip = clip_de(t, bid)
    vigente = clip["edits"][0]["id"] if clip["edits"] and clip["edits"][0]["superseded_at"] is None else None
    body = {"action": action, "gain_db": g, "expected_timeline_sha256": expected or t["timeline_sha256"],
            "base_edit_id": vigente if base == "atual" else base,
            "acknowledged_risks": [r["key"] for r in check["risks"]] if ack is None and check else (ack or [])}  # fmt: skip
    if i is not None:
        body["source_in_us"] = i
    if o is not None:
        body["source_out_us"] = o
    if note is not None:
        body["note"] = note
    if action == "set" and check is not None and proposal == "da_conferencia":
        body["expected_proposal_sha256"] = check["proposal_sha256"]
    elif isinstance(proposal, str) and len(proposal) == 64:
        body["expected_proposal_sha256"] = proposal
    r = client.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit", json=body)
    assert r.status_code == status, r.text
    return r.json()


def _uma(client, db, store, tmp_path, *, falas=(), segundos=6, path=None):
    e = obra(db, store, lambda e: [cena(e, "A", segundos, list(falas)), cena(e, "B", 4)])
    b = blocos(db, e.project_id)
    r = importar(
        client, e.project_id, b["c01"]["id"], path or clipe_tom(tmp_path, "a", 6.0, trechos=[(0.3, 5.0)])
    )
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 4.0, [(0.2, 1.0)]))
    return e.project_id, b["c01"]["id"], r


def _contagem(db) -> tuple[int, int]:
    with db.read() as conn:
        return (conn.execute("SELECT COUNT(*) FROM timeline_clip_edits").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM history").fetchone()[0])  # fmt: skip


# ---------------------------------------------------------------- conferência


def test_check_nao_grava_nada(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    antes, t = _contagem(db), linha(client, pid)
    c = conferir(client, pid, bid, 400_000, 4_700_000, 3.0)
    assert c["ok"] and len(c["proposal_sha256"]) == 64 and (c["in_frame"], c["out_frame"]) == (12, 141)
    assert c["montage_duration_us"] == 4_300_000 and c["planned_duration_us"] == 6 * S
    assert c["timeline_sha256"] == t["timeline_sha256"] and c["base_edit_id"] is None
    assert abs(c["peak_dbfs"] - (-20.0)) <= 0.5 and c["gain_max_by_peak_db"] == 12.0
    assert _contagem(db) == antes and linha(client, pid)["timeline_sha256"] == t["timeline_sha256"]


@pytest.mark.parametrize(("i", "o"), [(2 * S, 2 * S), (3 * S, 2 * S), (0, 7 * S), (-1, 3 * S), (0, 400_000)])
def test_intervalo_vazio_invertido_ou_fora_do_arquivo_e_recusado(client, db, store, tmp_path, i, o) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, i, o)
    assert not c["ok"] and "edit_invalid" in c["codes"] and c["proposal_sha256"] is None
    r = gravar(client, pid, bid, i=i, o=o, proposal="0" * 64, status=422)
    assert r["detail"]["code"] == "edit_invalid"


def test_imagem_ou_cena_sem_video_nao_tem_corte(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 4)])
    bid = blocos(db, e.project_id)["c01"]["id"]
    assert conferir(client, e.project_id, bid, 0, S, status=422)["detail"]["code"] == "edit_not_applicable"


def test_clipe_sem_audio_aceita_corte_e_recusa_ganho(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path, path=clipe(tmp_path, "mudo", 6.0, None))
    c = conferir(client, pid, bid, 0, 3 * S, 2.0)
    assert not c["ok"] and c["codes"] == ["gain_not_applicable"]
    c = conferir(client, pid, bid, 0, 3 * S)
    assert c["ok"]
    t = gravar(client, pid, bid, c, i=0, o=3 * S)
    assert clip_de(t, bid)["montage_duration_us"] == 3 * S


def test_ganho_acima_do_teto_pelo_pico_e_recusado_com_o_teto(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path, path=clipe_tom(tmp_path, "alto", 6.0, amplitude=0.5,
                                                                   trechos=[(0.3, 5.0)]))  # fmt: skip
    c = conferir(client, pid, bid, None, None, 0.0)
    teto = math.floor((-1.0 - c["peak_dbfs"]) / 0.5 + 1e-9) * 0.5
    assert abs(c["peak_dbfs"] - (-6.0)) <= 0.5 and c["gain_max_by_peak_db"] == teto and 4.0 <= teto <= 5.0
    acima = teto + 0.5
    c = conferir(client, pid, bid, None, None, acima)
    assert not c["ok"] and c["codes"] == ["gain_clips"]
    assert (
        f"{teto:+.1f} dB".replace(".", ",") in c["problems"][0]
        and "nem garante ausência de saturação" in c["problems"][0]
    )
    r = gravar(client, pid, bid, g=acima, proposal="0" * 64, status=422)
    assert r["detail"]["code"] == "gain_clips"
    c = conferir(client, pid, bid, None, None, teto)
    assert c["ok"]
    gravar(client, pid, bid, c, g=teto)


@pytest.fixture
def sem_pico(monkeypatch):
    """A medição do pico falha (o FFmpeg não conseguiu medir): o estúdio não sabe o nível."""
    from alterlife.timeline import edit_measure

    monkeypatch.setattr(edit_measure, "_peak", lambda *a, **k: None)


def test_ganho_positivo_sem_medicao_e_recusado(client, db, store, tmp_path, sem_pico) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, None, None, 3.0)
    assert c["peak_dbfs"] is None and c["codes"] == ["gain_unmeasured"]
    assert (
        gravar(client, pid, bid, g=3.0, proposal="0" * 64, status=422)["detail"]["code"] == "gain_unmeasured"
    )


def test_sem_medicao_aceita_0_db_e_atenuacao_sem_afirmar_nivel(client, db, store, tmp_path, sem_pico) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    for g in (0.0, -3.0):
        c = conferir(client, pid, bid, 0, 5 * S, g)
        assert c["ok"] and c["gain_max_by_peak_db"] is None and not c["source_above_ceiling"]
        assert any("nível não medido" in n.lower() for n in c["notices"])
    gravar(client, pid, bid, c, i=0, o=5 * S, g=-3.0, note="conferido")


def _acima(client, db, store, tmp_path):
    return _uma(client, db, store, tmp_path, path=clipe_tom(tmp_path, "saturado", 6.0, amplitude=0.98,
                                                           trechos=[(0.3, 5.0)]))  # fmt: skip


def test_fonte_acima_do_teto_aceita_corte_com_0_db_e_avisa(client, db, store, tmp_path) -> None:
    pid, bid, _ = _acima(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S)
    assert c["ok"] and c["source_above_ceiling"] and c["peak_dbfs"] > -1.0
    assert any("já passa do limite pelo pico medido" in n for n in c["notices"])
    gravar(client, pid, bid, c, i=0, o=5 * S)


def test_fonte_acima_do_teto_aceita_atenuacao_e_avisa(client, db, store, tmp_path) -> None:
    pid, bid, _ = _acima(client, db, store, tmp_path)
    c = conferir(client, pid, bid, None, None, -6.0)
    assert c["ok"] and c["source_above_ceiling"]
    t = gravar(client, pid, bid, c, g=-6.0)
    assert clip_de(t, bid)["gain_db"] == -6.0 and clip_de(t, bid)["gain_applied"]


def test_fonte_acima_do_teto_recusa_ganho_positivo(client, db, store, tmp_path) -> None:
    pid, bid, _ = _acima(client, db, store, tmp_path)
    c = conferir(client, pid, bid, None, None, 0.5)
    assert c["codes"] == ["gain_clips"] and c["gain_max_by_peak_db"] < 0


# ---------------------------------------------------------------- riscos


def _com_fala(client, db, store, tmp_path):
    return _uma(
        client, db, store, tmp_path, falas=[("Mãe, chegamos.", 0.5, 2.0), ("Vai dar certo.", 3.0, 4.9)]
    )


def test_fala_planejada_cortada_exige_confirmacao_exata_e_nota(client, db, store, tmp_path) -> None:
    pid, bid, _ = _com_fala(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 400_000, 4_700_000)
    keys = [r["key"] for r in c["risks"]]
    assert len([k for k in keys if k.startswith("fala:")]) == 1 and "4,90 s" in c["risks"][0]["message"]
    r = gravar(client, pid, bid, c, i=400_000, o=4_700_000, ack=[], status=422)
    assert r["detail"]["code"] == "risks_not_confirmed" and r["detail"]["risks"]
    r = gravar(client, pid, bid, c, i=400_000, o=4_700_000, status=422)  # confirmado, mas sem nota
    assert r["detail"]["code"] == "risks_not_confirmed"
    t = gravar(client, pid, bid, c, i=400_000, o=4_700_000, note="ouvi: a fala acaba em 4,6 s no clipe")
    edit = clip_de(t, bid)["edit"]
    assert edit["acknowledged_risks"] == sorted(keys) and "4,6 s" in edit["note"]


def test_som_medido_no_trecho_retirado_exige_confirmacao(client, db, store, tmp_path) -> None:
    path = clipe_tom(tmp_path, "pontas", 6.0, amplitude=0.3, trechos=[(0.3, 3.0), (5.3, 5.9)])
    pid, bid, _ = _uma(client, db, store, tmp_path, path=path)
    assert clip_de(linha(client, pid), bid)["sound_status"] == "som_ate"
    c = conferir(client, pid, bid, 0, 5 * S)
    assert "som:fim" in [r["key"] for r in c["risks"]]
    r = gravar(client, pid, bid, c, i=0, o=5 * S, ack=[], status=422)
    assert r["detail"]["code"] == "risks_not_confirmed"
    gravar(client, pid, bid, c, i=0, o=5 * S, note="o fim é ruído de cena, não fala")


def test_acao_e_reacao_sempre_avisadas_sem_bloquear(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 300_000, 5_000_000)
    assert c["ok"] and c["risks"] == [] and any("ações e reações" in n.lower() for n in c["notices"])
    gravar(client, pid, bid, c, i=300_000, o=5_000_000)


# ---------------------------------------------------------------- concorrência e insumos


def test_linha_do_tempo_velha_ou_base_diferente_e_recusada(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S)
    antes = _contagem(db)
    gravar(client, pid, bid, c, i=0, o=5 * S, expected="0" * 64, status=409)
    gravar(client, pid, bid, c, i=0, o=5 * S, base="nao-existe", status=409)
    assert _contagem(db) == antes


def test_arquivo_trocado_no_disco_recusa_o_ajuste(client, db, store, tmp_path) -> None:
    pid, bid, r = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S)
    with db.read() as conn:
        row = conn.execute(
            "SELECT relative_path, sha256 FROM generation_results WHERE id = ?", (r["id"],)
        ).fetchone()
    path = store.project_dir(pid) / row["relative_path"]
    original = path.read_bytes()
    path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
    out = gravar(client, pid, bid, c, i=0, o=5 * S, status=422)
    assert out["detail"]["code"] == "input_changed"
    with db.read() as conn:
        assert (
            conn.execute("SELECT sha256 FROM generation_results WHERE id = ?", (r["id"],)).fetchone()[0]
            == row[1]
        )
    assert conferir(client, pid, bid, 0, 5 * S, status=422)["detail"]["code"] == "input_changed"


def test_sem_corte_e_zero_db_equivale_ao_padrao(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    antes = linha(client, pid)
    r = gravar(client, pid, bid, status=422)  # nada vigente: não grava nada
    assert r["detail"]["code"] == "no_change"
    c = conferir(client, pid, bid, None, None, 3.0)
    gravar(client, pid, bid, c, g=3.0)
    t = gravar(client, pid, bid)  # sem corte e 0 dB = voltar ao padrão
    assert t["timeline_sha256"] == antes["timeline_sha256"]
    assert clip_de(t, bid)["edits"][0]["action"] == "restore"


def test_autoria_e_tipo_do_agente_gravados(settings, db, store, tmp_path) -> None:
    agente = TestClient(create_app(replace(settings, reviewer_name="Claude Code — agente (teste)",
                                           reviewer_kind="agent")), base_url=BASE)  # fmt: skip
    pid, bid, _ = _uma(agente, db, store, tmp_path)
    c = conferir(agente, pid, bid, 0, 5 * S)
    t = gravar(agente, pid, bid, c, i=0, o=5 * S)
    edit = clip_de(t, bid)["edit"]
    assert edit["actor"] == "Claude Code — agente (teste)" and edit["actor_kind"] == "agent"
    with db.read() as conn:
        h = conn.execute("SELECT actor FROM history WHERE event_kind = 'timeline_clip_edited'").fetchone()
    assert h[0] == "Claude Code — agente (teste)"


def test_projeto_com_video_recusa_ajuste(client, db, store, piloto) -> None:  # noqa: F811
    bid = linha(client, piloto)["clips"][0]["block_id"]
    assert conferir(client, piloto, bid, 0, S, status=422)["detail"]["code"] == "not_authored"


# ---------------------------------------------------------------- MF-P1: a confirmação vale para uma proposta só


def test_confirmacao_de_outra_proposta_e_recusada_mesmo_com_a_mesma_chave_de_fala(
    client, db, store, tmp_path
) -> None:
    pid, bid, _ = _com_fala(client, db, store, tmp_path)
    a = conferir(client, pid, bid, 400_000, 4_700_000)
    b = conferir(client, pid, bid, 400_000, 4_600_000)  # saída movida dentro da mesma fala
    assert [r["key"] for r in a["risks"]] == [r["key"] for r in b["risks"]]
    assert a["proposal_sha256"] != b["proposal_sha256"]
    antes = _contagem(db)
    r = gravar(
        client, pid, bid, a, i=400_000, o=4_600_000, note="ouvi", status=422
    )  # B com a confirmação de A
    assert (
        r["detail"]["code"] == "proposal_mismatch" and r["detail"]["proposal_sha256"] == b["proposal_sha256"]
    )
    assert _contagem(db) == antes


def test_proposta_conferida_antes_de_trocar_o_resultado_e_recusada(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S)
    importar(
        client, pid, bid, clipe_tom(tmp_path, "outro", 6.0, trechos=[(0.3, 5.0)], amplitude=0.2), quadro=False
    )
    r = gravar(client, pid, bid, c, i=0, o=5 * S, status=422)
    assert r["detail"]["code"] == "proposal_mismatch"


def test_proposta_conferida_antes_de_outro_ajuste_gravado_e_recusada(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    velha = conferir(client, pid, bid, 0, 5 * S)
    gravar(client, pid, bid, conferir(client, pid, bid, 0, 4 * S), i=0, o=4 * S, note="ouvi: o fim é ruído")
    r = gravar(client, pid, bid, velha, i=0, o=5 * S, status=422)  # base nova, impressão velha
    assert r["detail"]["code"] == "proposal_mismatch"


def test_controle_sem_mudancas_mantem_a_confirmacao_e_grava(client, db, store, tmp_path) -> None:
    pid, bid, _ = _com_fala(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 400_000, 4_700_000)
    assert conferir(client, pid, bid, 400_000, 4_700_000)["proposal_sha256"] == c["proposal_sha256"]
    t = gravar(client, pid, bid, c, i=400_000, o=4_700_000, note="ouvi")
    assert clip_de(t, bid)["edit"] is not None


# ---------------------------------------------------------------- MF-P2: restaurar por caminho próprio


def _com_ajuste(client, db, store, tmp_path):
    pid, bid, r = _uma(client, db, store, tmp_path)
    gravar(client, pid, bid, conferir(client, pid, bid, 0, 5 * S, -3.0), i=0, o=5 * S, g=-3.0)
    return pid, bid, r


def _restaurar(client, pid, bid, status=200, **extra):
    return gravar(client, pid, bid, action="restore", status=status, **extra)


def test_restaurar_ajuste_nao_aplicado_com_resultado_indisponivel(client, db, store, tmp_path) -> None:
    pid, bid, r = _com_ajuste(client, db, store, tmp_path)
    t = linha(client, pid)
    res = clip_de(t, bid)
    rejected = client.post(f"/api/flow-results/{r['id']}/decision",
                           json={"expected_revision": r["revision"], "decision": "rejected", "note": "teste",
                                 "replace": True})  # fmt: skip
    assert rejected.status_code == 200, rejected.text
    assert res["edit"] is not None and clip_de(linha(client, pid), bid)["status"] == "missing"
    t = _restaurar(client, pid, bid)
    assert clip_de(t, bid)["edits"][0]["action"] == "restore"


def test_restaurar_com_arquivo_ausente(client, db, store, tmp_path) -> None:
    pid, bid, r = _com_ajuste(client, db, store, tmp_path)
    with db.read() as conn:
        rel = conn.execute(
            "SELECT relative_path FROM generation_results WHERE id = ?", (r["id"],)
        ).fetchone()[0]
    (store.project_dir(pid) / rel).unlink()
    assert clip_de(linha(client, pid), bid)["status"] == "unusable"
    t = _restaurar(client, pid, bid)
    assert clip_de(t, bid)["edits"][0]["action"] == "restore"


def test_restaurar_sem_ffmpeg(client, db, store, tmp_path, monkeypatch) -> None:
    pid, bid, _ = _com_ajuste(client, db, store, tmp_path)
    import alterlife.jobs.process as process
    from alterlife.timeline import edit_measure, edit_service

    def proibido(*a, **k):
        raise AssertionError("restaurar não pode chamar processo externo")

    monkeypatch.setattr(edit_service, "find_ffmpeg", lambda settings: None)
    monkeypatch.setattr(edit_measure, "find_ffmpeg", lambda settings: None)
    monkeypatch.setattr(edit_measure, "run_process", proibido)
    monkeypatch.setattr(process, "run_process", proibido)
    t = _restaurar(client, pid, bid)
    assert clip_de(t, bid)["edits"][0]["action"] == "restore"


def test_restaurar_com_ajuste_base_antigo_e_recusado(client, db, store, tmp_path) -> None:
    pid, bid, _ = _com_ajuste(client, db, store, tmp_path)
    antes = _contagem(db)
    _restaurar(client, pid, bid, base=None, status=409)
    assert _contagem(db) == antes


def test_restaurar_sem_ajuste_vigente_e_no_change(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    assert _restaurar(client, pid, bid, status=422)["detail"]["code"] == "no_change"
    (tmp_path / "2").mkdir()
    pid, bid, _ = _com_ajuste(client, db, store, tmp_path / "2")
    _restaurar(client, pid, bid)
    assert _restaurar(client, pid, bid, status=422)["detail"]["code"] == "no_change"


def test_restaurar_cena_retirada_e_recusado(client, db, store, tmp_path) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 6), cena(e, "B", 4)])
    pid, bid = e.project_id, blocos(db, e.project_id)["c01"]["id"]
    importar(client, pid, bid, clipe_tom(tmp_path, "a", 6.0, trechos=[(0.3, 5.0)]))
    gravar(client, pid, bid, conferir(client, pid, bid, 0, 5 * S), i=0, o=5 * S)
    vigente = clip_de(linha(client, pid), bid)["edits"][0]["id"]
    nova_revisao(db, e, lambda s: [s[1]])
    t = linha(client, pid)
    r = client.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit",
                    json={"action": "restore", "expected_timeline_sha256": t["timeline_sha256"],
                          "base_edit_id": vigente})  # fmt: skip
    assert r.status_code == 422 and r.json()["detail"]["code"] == "block_removed"


def test_restaurar_nao_altera_resultado_aprovacao_arquivo_nem_decisoes(client, db, store, tmp_path) -> None:
    pid, bid, r = _com_ajuste(client, db, store, tmp_path)

    def estado():
        with db.read() as conn:
            res = tuple(conn.execute("SELECT * FROM generation_results WHERE id = ?", (r["id"],)).fetchone())
            dec = conn.execute("SELECT * FROM timeline_block_decisions").fetchall()
            rel = conn.execute(
                "SELECT relative_path FROM generation_results WHERE id = ?", (r["id"],)
            ).fetchone()[0]
        return (
            res,
            [tuple(d) for d in dec],
            hashlib.sha256((store.project_dir(pid) / rel).read_bytes()).hexdigest(),
        )

    antes = estado()
    _restaurar(client, pid, bid)
    assert estado() == antes


from test_prompts import piloto  # noqa: E402,F401 - fixture (piloto com vídeo)

