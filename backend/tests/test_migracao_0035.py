"""Migração 0035 (montagem fina autoral: corte de entrada/saída e ganho por cena), sobre um banco na versão 34.

- ``timeline_clip_edits`` é nova: CHECKs do ajuste, só cresce e só supera, uma vez;
- ``timeline_block_decisions`` ganha ``cut_key`` (nulo nas linhas antigas = sem corte); o gatilho de “só superar” é
  recriado e protege também a coluna nova;
- nenhuma linha antiga muda."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations

H = "a" * 64


def _insert(conn: sqlite3.Connection, table: str, **values) -> None:
    row = {}
    for _cid, name, kind, notnull, default, pk in conn.execute(f"PRAGMA table_info({table})"):  # noqa: S608
        if notnull and default is None and not pk:
            row[name] = 0 if "INT" in (kind or "").upper() else "x"
    row.update(values)
    cols = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))  # noqa: S608


def _decisao(conn: sqlite3.Connection, decision_id: str, **extra) -> None:
    values = dict(
        id=decision_id, project_id="p1", block_id="b1", kind="fill_freeze", value_us=None, note=None,
        actor="Coletex", actor_kind="human", created_at="2026-10-05T00:00:00Z", superseded_at=None,
        result_id="r1", result_revision=1, result_sha256=H, review_state="provisorio", block_duration_us=4_000_000,
        clip_duration_us=3_000_000, measure_sha256=None, content_sha256=H, params_json="{}",
    )  # fmt: skip
    values.update(extra)
    _insert(conn, "timeline_block_decisions", **values)


def _banco_v34(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:34]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    # Só para semear linhas mínimas de referência (bloco e resultado com campos neutros); depois tudo volta a valer.
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA ignore_check_constraints = ON")
    _insert(conn, "projects", id="p1", name="Obra")
    _insert(conn, "storyboard_blocks", id="b1", project_id="p1", source_start_us=0, source_end_us=4_000_000)
    _insert(conn, "generation_results", id="r1", project_id="p1")
    _decisao(conn, "d1")
    _decisao(
        conn, "d2", kind="speech_checked", note="conferido ouvindo", superseded_at="2026-10-05T01:00:00Z"
    )
    conn.commit()
    conn.close()
    return path


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _todas(conn: sqlite3.Connection) -> dict[str, list]:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    out = {}
    for table in tables:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info('{table}')")]
        out[table] = (cols, sorted(map(tuple, conn.execute(f"SELECT * FROM '{table}'"))))  # noqa: S608
    return out


def _ajuste(**extra) -> dict:
    values = dict(
        id="e1", project_id="p1", block_id="b1", action="set", in_frame=12, out_frame=141, gain_tenths_db=0,
        note=None, acknowledged_risks_json="[]", measure_json=None, actor="Coletex", actor_kind="human",
        created_at="2026-10-06T00:00:00Z", superseded_at=None, base_edit_id=None, result_id="r1", result_revision=1,
        result_sha256=H, clip_duration_us=6_000_000, block_duration_us=6_000_000, content_sha256=H,
        proposal_sha256=H,
    )  # fmt: skip
    values.update(extra)
    return values


def _gravar(conn: sqlite3.Connection, **values) -> None:
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    conn.execute(f"INSERT INTO timeline_clip_edits ({cols}) VALUES ({marks})", list(values.values()))  # noqa: S608


def test_0035_preserva_todas_as_linhas_e_ids(tmp_path: Path) -> None:
    path = _banco_v34(tmp_path)
    conn = sqlite3.connect(path)
    before = _todas(conn)
    conn.close()
    report = Database(path, migrations=available_migrations()[:35]).migrate(tmp_path / "backups")
    assert report.applied[-1] == "0035_montagem_fina.sql"
    conn = _connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 35
    after = _todas(conn)
    assert set(after) == set(before) | {"timeline_clip_edits"}
    for table, (cols, rows) in before.items():
        if table == "timeline_block_decisions":
            new_cols, new_rows = after[table]
            assert new_cols == [*cols, "cut_key"]
            assert sorted(r[:-1] for r in new_rows) == rows and all(r[-1] is None for r in new_rows)
        else:
            assert after[table] == (cols, rows), table
    assert after["timeline_clip_edits"][1] == []
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.fixture
def migrado(tmp_path: Path) -> sqlite3.Connection:
    path = _banco_v34(tmp_path)
    Database(path, migrations=available_migrations()[:35]).migrate(tmp_path / "backups")
    return _connect(path)


def test_0035_ajustes_nunca_apagam_e_so_superam_uma_vez(migrado: sqlite3.Connection) -> None:
    _gravar(migrado, **_ajuste())
    with pytest.raises(sqlite3.IntegrityError, match="nunca são apagados"):
        migrado.execute("DELETE FROM timeline_clip_edits WHERE id = 'e1'")
    with pytest.raises(sqlite3.IntegrityError, match="só é possível marcar como superado"):
        migrado.execute("UPDATE timeline_clip_edits SET gain_tenths_db = 10 WHERE id = 'e1'")
    migrado.execute("UPDATE timeline_clip_edits SET superseded_at = '2026-10-06T01:00:00Z' WHERE id = 'e1'")
    with pytest.raises(sqlite3.IntegrityError, match="só é possível marcar como superado"):
        migrado.execute(
            "UPDATE timeline_clip_edits SET superseded_at = '2026-10-06T02:00:00Z' WHERE id = 'e1'"
        )


RECUSADOS = {
    "14_quadros": dict(in_frame=0, out_frame=14),
    "in_negativo": dict(in_frame=-1, out_frame=30),
    "so_um_quadro": dict(in_frame=None, out_frame=30),
    "ganho_7": dict(gain_tenths_db=7),
    "ganho_menos_245": dict(gain_tenths_db=-245),
    "ganho_125": dict(gain_tenths_db=125),
    "risco_sem_nota": dict(acknowledged_risks_json='["fala:l1"]', note=None),
    "nota_longa": dict(note="x" * 501),
    "restore_com_quadros": dict(action="restore", gain_tenths_db=None, proposal_sha256=None),
    "restore_com_proposta": dict(action="restore", in_frame=None, out_frame=None, gain_tenths_db=None),
    "set_sem_impressao": dict(result_sha256=None),
    "set_sem_proposta": dict(proposal_sha256=None),
    "set_sem_ganho": dict(gain_tenths_db=None),
    "acao_desconhecida": dict(action="apagar"),
    "tipo_de_autor": dict(actor_kind="robo"),
    "quadros_a_24": dict(frame_rate=24),
}


@pytest.mark.parametrize("caso", sorted(RECUSADOS))
def test_0035_checks_do_ajuste_recusam(migrado: sqlite3.Connection, caso: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _gravar(migrado, **_ajuste(**RECUSADOS[caso]))


ACEITOS = {
    "corte_e_ganho": {},
    "so_ganho": dict(in_frame=None, out_frame=None, gain_tenths_db=60),
    "minimo_15": dict(in_frame=0, out_frame=15),
    "limites_de_ganho": dict(gain_tenths_db=-240),
    "risco_com_nota": dict(acknowledged_risks_json='["fala:l1"]', note="ouvi: a fala termina antes"),
    "restore": dict(
        action="restore",
        in_frame=None,
        out_frame=None,
        gain_tenths_db=None,
        proposal_sha256=None,
        result_id=None,
        result_revision=None,
        result_sha256=None,
        clip_duration_us=None,
        block_duration_us=None,
        content_sha256=None,
    ),  # fmt: skip
}


@pytest.mark.parametrize("caso", sorted(ACEITOS))
def test_0035_checks_do_ajuste_aceitam(migrado: sqlite3.Connection, caso: str) -> None:
    _gravar(migrado, **_ajuste(**ACEITOS[caso]))


def test_0035_gatilho_das_decisoes_protege_cut_key(migrado: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="só é possível marcar como superada"):
        migrado.execute("UPDATE timeline_block_decisions SET cut_key = '12-141' WHERE id = 'd1'")
    with pytest.raises(sqlite3.IntegrityError, match="só é possível marcar como superada"):
        migrado.execute("UPDATE timeline_block_decisions SET note = 'outra' WHERE id = 'd1'")
    migrado.execute(
        "UPDATE timeline_block_decisions SET superseded_at = '2026-10-06T00:00:00Z' WHERE id = 'd1'"
    )
    _decisao(migrado, "d3", cut_key="12-141")
    assert (
        migrado.execute("SELECT cut_key FROM timeline_block_decisions WHERE id = 'd3'").fetchone()[0]
        == "12-141"
    )
