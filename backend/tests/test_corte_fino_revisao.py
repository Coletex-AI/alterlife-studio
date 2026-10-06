"""Montagem fina — regressões da revisão do Codex sobre ``1d6a68b`` (MF-I1, MF-I3, MF-I4; MF-I2 é do frontend).

- MF-I1: falha da extração do envelope não pode virar “sem som retirado”. Num clipe ``som_ate``, um corte que retira
  algo depende do envelope: com a medição falha, a conferência e a gravação são recusadas (``measure_failed``) e um
  ajuste gravado com medição falha não se aplica na leitura. Ganho sem corte e clipe sem ``som_ate`` não dependem dele.
- MF-I3: o pacote CapCut só inclui o arquivo se os bytes lidos tiverem o hash do resultado aprovado.
- MF-I4: ganho enorme ou não finito é recusado como inválido (422), nunca erro 500.
Reproduções do Codex: ``entrega-claude/revisao-montagem-fina-2026-10-06/`` (preservadas como recebidas)."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import ToolFailed
from alterlife.storage.database import utc_now
from alterlife.timeline import edits
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import S, clip_de, clipe, linha
from test_corte_fino_api import _contagem, _uma, conferir, gravar

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg
FALHA = ToolFailed("falha sintética de extração", code="ffmpeg_failed")


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def cru(settings):
    return TestClient(create_app(settings), base_url=BASE, raise_server_exceptions=False)


# ---------------------------------------------------------------- MF-I1


def test_controle_medicao_saudavel_exige_confirmar_som_retirado(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)  # tom 0,3–5,0 s num clipe de 6 s (som_ate)
    c = conferir(client, pid, bid, 0, 3 * S)
    assert c["ok"] and [r["key"] for r in c["risks"]] == ["som:fim"] and c["measure"]["reason"] is None


def test_extracao_falha_no_check_bloqueia_corte_que_retira_som(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    with patch("alterlife.timeline.edit_measure.extract_wav", side_effect=FALHA):
        c = conferir(client, pid, bid, 0, 3 * S)
    assert not c["ok"] and "measure_failed" in c["codes"] and c["proposal_sha256"] is None
    assert c["measure"]["reason"] == "extracao_falhou"
    assert any("não dá para saber" in p for p in c["problems"])


def test_extracao_falha_no_set_nao_grava(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    saudavel = conferir(client, pid, bid, 0, 3 * S)
    antes = _contagem(db)
    with patch("alterlife.timeline.edit_measure.extract_wav", side_effect=FALHA):
        r = gravar(client, pid, bid, saudavel, i=0, o=3 * S, note="ouvi", status=422)
        r2 = gravar(client, pid, bid, saudavel, i=0, o=3 * S, ack=[], note=None, status=422)
    assert r["detail"]["code"] == r2["detail"]["code"] == "measure_failed"
    assert _contagem(db) == antes
    t = linha(client, pid)
    assert clip_de(t, bid)["edit"] is None


def test_medicao_falha_persistida_nao_libera_a_montagem(client, db, store, tmp_path) -> None:
    """Defesa na leitura: uma linha gravada com a medição falha (não deveria existir) não se aplica."""
    from alterlife.domain.assembly import ClipEditProposal, IntervalMeasure
    from alterlife.projects.service import get_workspace
    from alterlife.timeline.authored import build_authored_timeline

    pid, bid, _ = _uma(client, db, store, tmp_path)
    ws = get_workspace(db, store, pid)
    with db.transaction() as conn:
        states: dict = {}
        build_authored_timeline(conn, ws, store, states)
        st = states[bid]
        norm, _ = edits.normalize(
            ClipEditProposal(source_in_us=0, source_out_us=3 * S), st.clip_us, st.default_out_us
        )
        falha = IntervalMeasure(file_sha256=st.edit_inputs.result_sha256, in_us=0, out_us=3 * S, peak_dbfs=-20.0,
                                reason="extracao_falhou")  # fmt: skip
        edits.record_edit(conn, project_id=pid, block_id=bid, action="set", norm=norm, note=None, acknowledged=[],
                          measure=falha, actor="teste", actor_kind="human", now=utc_now(), base_edit_id=None,
                          inputs=st.edit_inputs, proposal="0" * 64)  # fmt: skip
    t = linha(client, pid)
    c = clip_de(t, bid)
    assert c["edit"] is None and "medição do som" in (c["edits"][0]["not_applied_reason"] or "")
    assert c["montage_duration_us"] == 6 * S
    assert any(i["kind"] == "edit_not_applied" for i in t["issues"] if i["block_id"] == bid)


def test_extracao_falha_nao_bloqueia_o_que_nao_depende_do_envelope(client, db, store, tmp_path) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    with patch("alterlife.timeline.edit_measure.extract_wav", side_effect=FALHA):
        so_ganho = conferir(client, pid, bid, None, None, -3.0)
        sem_retirar = conferir(client, pid, bid, 0, 6 * S)
    assert so_ganho["ok"] and sem_retirar["ok"]
    pid2, bid2, _ = _uma(client, db, store, tmp_path, path=clipe(tmp_path, "continuo", 6.0, "ruido"))
    with patch("alterlife.timeline.edit_measure.extract_wav", side_effect=FALHA):
        continuo = conferir(client, pid2, bid2, 0, 3 * S)
    assert continuo["ok"], continuo  # contínuo: o risco de energia não se aplica (vale a conferência da fala)


# ---------------------------------------------------------------- MF-I3


def _pacote(client, pid):
    return client.post(f"/api/projects/{pid}/assembly/capcut")


def _trocar_um_byte(db, store, pid, bid, client) -> None:
    rid = clip_de(linha(client, pid), bid)["result_id"]
    with db.read() as conn:
        rel = conn.execute("SELECT relative_path FROM generation_results WHERE id = ?", (rid,)).fetchone()[0]
    path = store.project_dir(pid) / rel
    data = path.read_bytes()
    path.write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))


@pytest.mark.parametrize("com_ajuste", [True, False], ids=["com-ajuste", "sem-ajuste"])
def test_capcut_recusa_clipe_alterado_no_disco(client, db, store, tmp_path, com_ajuste) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    if com_ajuste:
        gravar(client, pid, bid, conferir(client, pid, bid, None, None, -3.0), g=-3.0)
    _trocar_um_byte(db, store, pid, bid, client)
    with db.read() as conn:
        antes = conn.execute("SELECT COUNT(*) FROM assembly_outputs WHERE kind = 'capcut'").fetchone()[0]
    r = _pacote(client, pid)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "input_changed", r.text
    with db.read() as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM assembly_outputs WHERE kind = 'capcut'").fetchone()[0] == antes
        )
    folder = store.project_dir(pid) / "montagem" / "capcut"
    assert not folder.is_dir() or not list(folder.glob("*.zip"))


def test_capcut_controle_intacto_inclui_os_bytes_aprovados(client, db, store, tmp_path) -> None:
    import io
    import json
    import zipfile

    pid, bid, _ = _uma(client, db, store, tmp_path)
    gravar(client, pid, bid, conferir(client, pid, bid, None, None, -3.0), g=-3.0)
    r = _pacote(client, pid)
    assert r.status_code == 201, r.text
    data = client.get(f"/api/assembly-outputs/{r.json()['id']}/file").content
    entry = json.loads(zipfile.ZipFile(io.BytesIO(data)).read("manifesto.json"))["clips"][0]
    assert entry["file_sha256"] == entry["result_sha256"] == clip_de(linha(client, pid), bid)["result_sha256"]


# ---------------------------------------------------------------- MF-I4


@pytest.mark.parametrize("valor", ["1e308", "-1e308", "1e400", "-1e400", "NaN", "Infinity", "12.5", "-24.5"])
def test_ganho_enorme_ou_nao_finito_e_recusado_como_invalido(cru, client, db, store, tmp_path, valor) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    t = linha(client, pid)
    check = cru.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit/check", content='{"gain_db":' + valor + "}",
                     headers={"content-type": "application/json"})  # fmt: skip
    assert check.status_code == 422, (valor, check.status_code, check.text)
    body = ('{"action":"set","gain_db":' + valor + ',"expected_timeline_sha256":"' + t["timeline_sha256"]
            + '","base_edit_id":null,"expected_proposal_sha256":"' + "0" * 64 + '"}')  # fmt: skip
    saved = cru.post(f"/api/projects/{pid}/timeline/blocks/{bid}/edit", content=body,
                     headers={"content-type": "application/json"})  # fmt: skip
    assert saved.status_code == 422, (valor, saved.status_code, saved.text)


@pytest.mark.parametrize("valor", [12.0, -24.0, 0.5, 0.0])
def test_ganho_permitido_continua_aceito(client, db, store, tmp_path, valor) -> None:
    pid, bid, _ = _uma(client, db, store, tmp_path)
    c = conferir(client, pid, bid, None, None, valor)
    assert "edit_invalid" not in c["codes"], c


def test_ganho_nao_finito_recusado_no_dominio_sem_excecao() -> None:
    assert edits.gain_tenths(float("inf")) is None and edits.gain_tenths(float("nan")) is None
    assert edits.gain_tenths(1e308) is None and edits.gain_tenths(-1e308) is None
    assert edits.gain_tenths(12.0) == 120 and edits.gain_tenths(-24.0) == -240
