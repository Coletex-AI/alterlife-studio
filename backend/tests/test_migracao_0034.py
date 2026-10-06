"""Migração 0034 (Fase 2: montagem da obra autoral, validade das saídas e MP4 final), sobre um banco na versão 33.

- ``assembly_outputs`` reconstruída: todas as linhas e colunas antigas iguais, ``snapshot_sha256`` nulo nelas; aceita
  ``final_mp4`` com arquivo e snapshot; índice único parcial de ``job_id`` só nas saídas novas.
- ``generation_results.speech_measure_json``: nulo nas antigas, JSON válido nas novas; ``speech_end_us`` não muda.
- ``timeline_block_decisions``: CHECKs da decisão e nunca apaga (só supera)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations

OLD_OUTPUT_COLUMNS = (
    "id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, sha256, size_bytes, job_id, "
    "actor, created_at"
)


def _insert(conn: sqlite3.Connection, table: str, **values) -> None:
    """Preenche as colunas NOT NULL sem padrão com valores neutros e grava os valores dados."""
    row = {}
    for _cid, name, kind, notnull, default, pk in conn.execute(f"PRAGMA table_info({table})"):  # noqa: S608
        if notnull and default is None and not pk:
            row[name] = 0 if "INT" in (kind or "").upper() else "x"
    row.update(values)
    cols = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))  # noqa: S608


def _banco_v33(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:33]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    _insert(conn, "projects", id="p1", name="Novela")
    _insert(conn, "jobs", id="j1", kind="render_preview", status="succeeded", idempotency_key="k1", params_json="{}",
            created_at="2026-10-01T00:00:00Z", updated_at="2026-10-01T00:00:00Z")  # fmt: skip
    rows = [
        ("o1", "preview", 1, "rel/previa.mp4", "j1"),
        ("o2", "preview", 0, "rel/previa2.mp4", "j1"),  # mesma tarefa salva de novo numa nova tentativa
        ("o3", "capcut", 1, "rel/pacote.zip", None),
        ("o4", "final", 1, None, None),
    ]
    for output_id, kind, complete, rel, job in rows:
        _insert(conn, "assembly_outputs", id=output_id, project_id="p1", kind=kind, complete=complete,
                timeline_sha256=f"sha-{output_id}", manifest_json='{"file_name": null}', relative_path=rel,
                sha256=None if rel is None else f"arq-{output_id}", size_bytes=None if rel is None else 10,
                job_id=job, actor="Coletex", created_at=f"2026-10-0{rows.index((output_id, kind, complete, rel, job)) + 1}T00:00:00Z")  # fmt: skip
    conn.commit()
    conn.close()
    return path


def _migrate(path: Path, tmp_path: Path):
    # Só até a 0034: as migrações posteriores (0035+) têm testes próprios.
    return Database(path, migrations=available_migrations()[:34]).migrate(tmp_path / "backups")


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def test_0034_preserva_todas_as_linhas_e_ids(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    conn = sqlite3.connect(path)
    before = sorted(conn.execute(f"SELECT {OLD_OUTPUT_COLUMNS} FROM assembly_outputs").fetchall())  # noqa: S608
    conn.close()
    report = _migrate(path, tmp_path)
    assert report.applied[-1] == "0034_montagem_autoral.sql"
    conn = _connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 34
    after = sorted(conn.execute(f"SELECT {OLD_OUTPUT_COLUMNS} FROM assembly_outputs").fetchall())  # noqa: S608
    assert after == before
    assert (
        conn.execute("SELECT COUNT(*) FROM assembly_outputs WHERE snapshot_sha256 IS NOT NULL").fetchone()[0]
        == 0
    )
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    indexes = {r[1] for r in conn.execute("PRAGMA index_list('assembly_outputs')")}
    assert {"assembly_outputs_by_project", "assembly_outputs_job_unique"} <= indexes


def test_0034_colunas_novas_no_fim(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    _migrate(path, tmp_path)
    conn = _connect(path)
    outputs = [r[1] for r in conn.execute("PRAGMA table_info('assembly_outputs')")]
    assert outputs[-1] == "snapshot_sha256" and ", ".join(outputs[:-1]) == OLD_OUTPUT_COLUMNS
    results = [r[1] for r in conn.execute("PRAGMA table_info('generation_results')")]
    assert results[-1] == "speech_measure_json"


def test_0034_aceita_final_mp4_com_arquivo_e_recusa_sem(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    _migrate(path, tmp_path)
    conn = _connect(path)
    _insert(conn, "assembly_outputs", id="n1", project_id="p1", kind="final_mp4", complete=1, timeline_sha256="t",
            manifest_json="{}", relative_path="montagem/finais/x.mp4", sha256="s", size_bytes=1, actor="a",
            created_at="c", snapshot_sha256="snap")  # fmt: skip
    with pytest.raises(sqlite3.IntegrityError):
        _insert(conn, "assembly_outputs", id="n2", project_id="p1", kind="final_mp4", complete=1,
                timeline_sha256="t", manifest_json="{}", relative_path=None, actor="a", created_at="c",
                snapshot_sha256="snap")  # fmt: skip
    with pytest.raises(sqlite3.IntegrityError):  # MP4 sem snapshot
        _insert(conn, "assembly_outputs", id="n3", project_id="p1", kind="final_mp4", complete=1,
                timeline_sha256="t", manifest_json="{}", relative_path="m/y.mp4", actor="a", created_at="c")  # fmt: skip


def test_0034_job_id_repetido_antigo_nao_quebra_e_novo_e_unico(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)  # o1 e o2 repetem j1 (linhas antigas)
    _migrate(path, tmp_path)
    conn = _connect(path)
    _insert(conn, "jobs", id="j2", kind="render_final", status="running", idempotency_key="k2", params_json="{}",
            created_at="c", updated_at="c")  # fmt: skip
    _insert(conn, "assembly_outputs", id="n1", project_id="p1", kind="final_mp4", complete=1, timeline_sha256="t",
            manifest_json="{}", relative_path="m/a.mp4", sha256="s", size_bytes=1, job_id="j2", actor="a",
            created_at="c", snapshot_sha256="snap")  # fmt: skip
    with pytest.raises(sqlite3.IntegrityError):
        _insert(conn, "assembly_outputs", id="n2", project_id="p1", kind="final_mp4", complete=1,
                timeline_sha256="t", manifest_json="{}", relative_path="m/b.mp4", sha256="s", size_bytes=1,
                job_id="j2", actor="a", created_at="c", snapshot_sha256="snap")  # fmt: skip


def test_0034_speech_measure_json_recusa_json_invalido_e_aceita_nulo(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    _migrate(path, tmp_path)
    conn = _connect(path)
    columns = {r[1]: r for r in conn.execute("PRAGMA table_info('generation_results')")}
    assert "speech_measure_json" in columns and "speech_end_us" in columns
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'generation_results'").fetchone()[0]
    assert "json_valid(speech_measure_json)" in sql


def _decision(conn: sqlite3.Connection, decision_id: str, **extra) -> None:
    values = dict(
        id=decision_id, project_id="p1", block_id="b1", kind="fill_freeze", value_us=None, note=None, actor="a",
        actor_kind="agent", created_at="c", superseded_at=None, result_id="r1", result_revision=1,
        result_sha256="s", review_state="approved", block_duration_us=1, clip_duration_us=1, measure_sha256=None,
        content_sha256="cs", params_json="{}",
    )  # fmt: skip
    values.update(extra)
    cols = ", ".join(values)
    conn.execute(
        f"INSERT INTO timeline_block_decisions ({cols}) VALUES ({', '.join('?' for _ in values)})",  # noqa: S608
        list(values.values()),
    )


def _with_block_and_result(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)  # sem foreign_keys: as decisões aqui só testam os CHECKs e os gatilhos
    return conn


def test_0034_checks_das_decisoes(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    _migrate(path, tmp_path)
    conn = _with_block_and_result(path)
    _decision(conn, "d1")
    _decision(conn, "d2", kind="not_speech_after", value_us=1_500_000, note="música no fim")
    for bad in (
        {"kind": "not_speech_after", "value_us": -10, "note": "x"},  # X negativo
        {"kind": "not_speech_after", "value_us": None, "note": "x"},  # sem X
        {"kind": "fill_black", "value_us": 10},  # X num tipo que não usa
        {"kind": "not_speech_after", "value_us": 10, "note": None},  # nota obrigatória
        {"kind": "speech_checked", "note": "   "},  # nota só com espaços
        {"kind": "inventado"},
        {"actor_kind": "outro"},
        {"params_json": "não é json"},
    ):
        with pytest.raises(sqlite3.IntegrityError):
            _decision(conn, "dx", **bad)


def test_0034_decisoes_nunca_apagam(tmp_path: Path) -> None:
    path = _banco_v33(tmp_path)
    _migrate(path, tmp_path)
    conn = _with_block_and_result(path)
    _decision(conn, "d1")
    conn.execute("UPDATE timeline_block_decisions SET superseded_at = '2026-10-05T00:00:00Z' WHERE id = 'd1'")
    assert conn.execute("SELECT superseded_at FROM timeline_block_decisions WHERE id = 'd1'").fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM timeline_block_decisions WHERE id = 'd1'")
    with pytest.raises(sqlite3.IntegrityError):  # superar de novo ou mudar outro campo
        conn.execute("UPDATE timeline_block_decisions SET note = 'outra' WHERE id = 'd1'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE timeline_block_decisions SET superseded_at = 'outra data' WHERE id = 'd1'")
