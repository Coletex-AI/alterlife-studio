"""Migração 0033 (obra autoral, fase 1) sobre um banco na versão 32 com cenas, falas e as 8 tabelas que as referenciam:
todas as linhas e colunas antigas ficam iguais, as colunas novas ficam NULL, as chaves estrangeiras continuam
íntegras, os índices voltam e a regra de origem única recusa linha sem origem ou com as duas."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations

OLD_BLOCK_COLUMNS = (
    "id, project_id, source_media_id, original_label, title, source_start_us, source_end_us, observed_visual, "
    "narrative_inference, uncertainty_notes, boundary_kind, frame_asset_ids_json, base_state, revision, deleted, "
    "created_at, updated_at"
)
OLD_SEGMENT_COLUMNS = (
    "id, project_id, source_media_id, source_index, start_us, end_us, text, speaker_label, source_method, base_state, "
    "revision, deleted, created_at, updated_at"
)
REFERENCING = (
    "storyboard_block_revisions",
    "block_library_links",
    "prompts",
    "direction_notes",
    "flow_export_items",
    "timeline_audio_choices",
    "transcript_segment_revisions",
    "analysis_segments",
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


def _references(conn: sqlite3.Connection) -> dict[str, tuple[str, str]]:
    """Tabela → (coluna, tabela referenciada) para quem aponta para cenas ou falas."""
    out = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        for fk in conn.execute(f"PRAGMA foreign_key_list('{name}')"):
            if fk[2] in ("storyboard_blocks", "transcript_segments"):
                out[name] = (fk[3], fk[2])
    return out


def _banco_v32(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:32]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    _insert(conn, "projects", id="p1", name="Novela", storyboard_revision=3, transcript_revision=2)
    _insert(conn, "source_media", id="m1", project_id="p1", role="original", storage="project",
            relative_path="source/video.mp4", mime_type="video/mp4", availability="available", duration_us=10_000_000)  # fmt: skip
    for i, (start, end, deleted) in enumerate(
        ((0, 4_000_000, 0), (4_000_000, 10_000_000, 0), (4_000_000, 6_000_000, 1))
    ):
        _insert(conn, "storyboard_blocks", id=f"b{i}", project_id="p1", source_media_id="m1", original_label=f"C{i}",
                title=f"Cena {i}", source_start_us=start, source_end_us=end, observed_visual="visto",
                narrative_inference="lido", uncertainty_notes="", boundary_kind="human_adjusted",
                frame_asset_ids_json="[]", base_state="draft", revision=i + 2, deleted=deleted,
                created_at="2026-10-01T00:00:00Z", updated_at=f"2026-10-0{i + 2}T00:00:00Z")  # fmt: skip
    for i in range(3):
        _insert(conn, "transcript_segments", id=f"s{i}", project_id="p1", source_media_id="m1", source_index=i + 1,
                start_us=i * 3_000_000, end_us=i * 3_000_000 + 2_000_000, text=f"Fala {i}", speaker_label=None,
                source_method="whisper", base_state="needs_review", revision=1 + i, deleted=0,
                created_at="2026-10-01T00:00:00Z", updated_at="2026-10-01T00:00:00Z")  # fmt: skip
    _insert(conn, "library_entities", id="e1", project_id="p1", kind="character", name="Lichia", identity_spec="",
            style_spec="", notes="", origin="user", base_state="draft", created_at="x", updated_at="x")  # fmt: skip
    _insert(conn, "storyboard_block_revisions", block_id="b0", revision=1, change_kind="imported")
    _insert(conn, "block_library_links", project_id="p1", block_id="b0", entity_id="e1")
    _insert(conn, "prompts", id="pr1", project_id="p1", block_id="b1", base_state="draft")
    _insert(conn, "direction_notes", project_id="p1", block_id="b1", origin="typed", status="draft")
    _insert(conn, "flow_exports", id="fx", project_id="p1", code="fx", media_kind="image", manifest_json="{}",
            package_relative_path="x.zip", package_sha256="0", actor="t", created_at="x")  # fmt: skip
    _insert(conn, "flow_export_items", export_id="fx", item_code="B01", block_id="b0", prompt_id="pr1")
    _insert(conn, "timeline_audio_choices", project_id="p1", block_id="b1", policy="mute")
    _insert(conn, "transcript_segment_revisions", segment_id="s1", revision=1, change_kind="imported")
    _insert(conn, "analysis_runs", id="ar1", project_id="p1", source_media_id="m1", mode="initial")
    _insert(conn, "analysis_segments", run_id="ar1", position=1, segment_id="s2", start_us=0, end_us=1)
    conn.commit()
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    conn.close()
    return path


def _snapshot(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    out = {
        "storyboard_blocks": conn.execute(
            f"SELECT {OLD_BLOCK_COLUMNS} FROM storyboard_blocks ORDER BY id"
        ).fetchall(),  # noqa: S608
        "transcript_segments": conn.execute(
            f"SELECT {OLD_SEGMENT_COLUMNS} FROM transcript_segments ORDER BY id"
        ).fetchall(),  # noqa: S608
    }
    for table in REFERENCING:
        out[table] = conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()  # noqa: S608
    return out


def test_migracao_0033_preserva_linhas_colunas_e_chaves(tmp_path: Path) -> None:
    path = _banco_v32(tmp_path)
    conn = sqlite3.connect(path)
    assert set(_references(conn)) == set(REFERENCING)  # as 8 tabelas que referenciam cenas e falas
    before = _snapshot(conn)
    conn.close()

    # Até a 0033, que é o que este teste confere (a 0034 tem teste próprio em test_migracao_0034.py).
    report = Database(path, migrations=available_migrations()[:33]).migrate(tmp_path / "backups")
    assert report.applied[-1] == "0033_obra_autoral.sql"
    assert report.backup_path is not None and report.backup_path.is_file()

    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 33
    assert _snapshot(conn) == before
    # As colunas antigas continuam na mesma ordem; as novas vêm no fim (contrato dos testes de migração).
    for table, old_columns, new_columns in (
        ("storyboard_blocks", OLD_BLOCK_COLUMNS, ["planned_source_id", "scene_key"]),
        ("transcript_segments", OLD_SEGMENT_COLUMNS, ["planned_source_id", "line_key"]),
    ):
        columns = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]  # noqa: S608
        assert columns == [c.strip() for c in old_columns.split(",")] + new_columns
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM storyboard_blocks WHERE planned_source_id IS NOT NULL OR scene_key IS NOT NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM transcript_segments WHERE planned_source_id IS NOT NULL OR line_key IS NOT NULL"
        ).fetchone()[0]
        == 0
    )
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    assert set(_references(conn)) == set(REFERENCING)
    indexes = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL")
    }
    assert {"blocks_by_project", "segments_by_project"} <= indexes
    triggers = conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('trigger', 'view') AND tbl_name IN "
        "('storyboard_blocks', 'transcript_segments')"
    ).fetchall()
    assert triggers == []
    conn.close()


@pytest.mark.parametrize("table", ["storyboard_blocks", "transcript_segments"])
def test_migracao_0033_exige_exatamente_uma_origem(tmp_path: Path, table: str) -> None:
    path = _banco_v32(tmp_path)
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    _insert(conn, "planned_sources", id="ps1", project_id="p1", script_revision=1, duration_us=1_000_000,
            created_at="x", updated_at="x")  # fmt: skip
    base = (
        {"title": "t", "source_start_us": 0, "source_end_us": 1, "observed_visual": "", "narrative_inference": "",
         "uncertainty_notes": "", "boundary_kind": "planned", "frame_asset_ids_json": "[]", "base_state": "draft"}
        if table == "storyboard_blocks"
        else {"start_us": 0, "end_us": 1, "text": "f", "source_method": "roteiro", "base_state": "draft"}
    )  # fmt: skip
    _insert(
        conn, table, id="ok", project_id="p1", planned_source_id="ps1", created_at="x", updated_at="x", **base
    )
    with pytest.raises(sqlite3.IntegrityError):  # nenhuma origem
        _insert(
            conn,
            table,
            id="nenhuma",
            project_id="p1",
            source_media_id=None,
            created_at="x",
            updated_at="x",
            **base,
        )
    with pytest.raises(sqlite3.IntegrityError):  # as duas
        _insert(conn, table, id="duas", project_id="p1", source_media_id="m1", planned_source_id="ps1",
                created_at="x", updated_at="x", **base)  # fmt: skip
    conn.close()
