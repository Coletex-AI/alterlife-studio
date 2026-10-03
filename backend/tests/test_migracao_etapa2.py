"""Migração 0002 (etapa 2) sobre um banco da etapa 1 com dados do piloto real: nada se perde.

O banco de partida é criado só com a migração 0001 e preenchido pelos serviços da etapa 1, como o do
usuário: piloto importado, os 12 blocos e as 31 falas aprovados, storyboard e transcrição aprovados e, depois,
uma edição que deixa aprovações desatualizadas.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.domain.models import BlockPatch, Decision, SubjectType
from alterlife.imports.pilot import import_pilot
from alterlife.projects.service import get_workspace
from alterlife.storage.database import Database, available_migrations
from alterlife.storyboard.service import record_decision, update_block
from conftest import PILOT


def _tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    return [row[0] for row in rows]


def _dump(path: Path) -> dict[str, tuple[list[str], list[tuple]]]:
    """Colunas e linhas (ordenadas) de cada tabela, para comparação exata."""
    conn = sqlite3.connect(path)
    try:
        result = {}
        for table in _tables(conn):
            cursor = conn.execute(f"SELECT * FROM {table}")  # noqa: S608 (nome vindo do próprio esquema)
            columns = [column[0] for column in cursor.description]
            result[table] = (columns, sorted(cursor.fetchall(), key=repr))
        return result
    finally:
        conn.close()


@pytest.fixture
def banco_da_etapa_1(settings, store):
    """Banco na versão 1 (só a migração 0001), com o piloto revisado como o usuário fez."""
    v1 = Database(settings.db_path, migrations=available_migrations()[:1])
    v1.migrate(settings.backups_dir)
    result = import_pilot(v1, store, PILOT, mode="link", max_file_bytes=200 * 1024 * 1024, actor="Coletex")
    workspace = get_workspace(v1, store, result.project_id)
    for block in workspace.blocks:
        record_decision(
            v1, SubjectType.STORYBOARD_BLOCK, block.id, block.revision, Decision.APPROVED, "Coletex"
        )
    for segment in workspace.segments:
        record_decision(
            v1, SubjectType.TRANSCRIPT_SEGMENT, segment.id, segment.revision, Decision.APPROVED, "Coletex"
        )
    workspace = get_workspace(v1, store, result.project_id)
    for subject, review in (
        (SubjectType.STORYBOARD, workspace.storyboard_review),
        (SubjectType.TRANSCRIPT, workspace.transcript_review),
    ):
        record_decision(v1, subject, result.project_id, review.revision, Decision.APPROVED, "Coletex")
    # Depois de tudo aprovado, uma edição: o bloco 03 e o storyboard ficam com aprovação desatualizada.
    terceiro = get_workspace(v1, store, result.project_id).blocks[2]
    update_block(
        v1, terceiro.id, terceiro.revision, BlockPatch(title="Frascos na loja (revisado)"), "Coletex"
    )
    assert v1.schema_version() == 1
    return v1, result.project_id


def test_migracao_0002_preserva_projetos_aprovacoes_e_historico(settings, store, banco_da_etapa_1):
    v1, project_id = banco_da_etapa_1
    antes = _dump(settings.db_path)
    workspace_antes = get_workspace(v1, store, project_id)
    estados = {b.review.state for b in workspace_antes.blocks}
    assert "approved" in estados and "stale" in estados  # o cenário cobre aprovado e desatualizado

    atual = Database(settings.db_path)
    report = atual.migrate(settings.backups_dir)

    assert report.from_version == 1 and report.to_version == atual.latest_version >= 2
    assert report.applied[0] == "0002_biblioteca_prompts.sql"
    # Backup feito antes, com o banco ainda na versão 1 e as mesmas aprovações.
    assert report.backup_path is not None and report.backup_path.is_file()
    backup = sqlite3.connect(report.backup_path)
    try:
        assert backup.execute("PRAGMA user_version").fetchone()[0] == 1
        assert backup.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == len(antes["approvals"][1])
    finally:
        backup.close()

    depois = _dump(settings.db_path)
    for table, (columns, rows) in antes.items():
        # Migrações posteriores podem acrescentar colunas no fim (ex.: 0022 em projects): as antigas ficam iguais,
        # na mesma ordem, com os mesmos valores, e as acrescentadas nascem vazias nas linhas que já existiam.
        after_columns, after_rows = depois[table]
        assert after_columns[: len(columns)] == columns, f"colunas de {table} mudaram"
        assert sorted((r[: len(columns)] for r in after_rows), key=repr) == rows, f"linhas de {table} mudaram"
        assert all(v is None for r in after_rows for v in r[len(columns) :]), (
            f"colunas novas de {table} não vazias"
        )
    novas = set(depois) - set(antes)
    assert novas, "a migração deveria criar as tabelas da etapa 2"
    assert all(not depois[table][1] for table in novas), "tabelas novas nascem vazias"
    # Estados derivados (aprovado, desatualizado) idênticos depois da migração.
    assert get_workspace(atual, store, project_id).model_dump() == workspace_antes.model_dump()


def test_migracao_0002_mantem_aprovacoes_imutaveis_e_aceita_os_assuntos_novos(settings, banco_da_etapa_1):
    _, project_id = banco_da_etapa_1
    atual = Database(settings.db_path)
    atual.migrate(settings.backups_dir)
    with atual.read() as conn:
        maior = conn.execute("SELECT MAX(seq) FROM approvals").fetchone()[0]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    for statement in ("UPDATE approvals SET decision = 'rejected'", "DELETE FROM approvals"):
        with pytest.raises(sqlite3.IntegrityError), atual.transaction() as conn:
            conn.execute(statement)
    with atual.transaction() as conn:
        for subject in ("library_entity", "library_variant", "library_reference", "prompt"):
            conn.execute(
                "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
                "actor_kind, actor_name, created_at) VALUES (?, ?, ?, 'x', 1, 'approved', 'human', 'eu', 't')",
                (f"nova-{subject}", project_id, subject),
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
                "actor_kind, actor_name, created_at) VALUES ('x', ?, 'qualquer', 'x', 1, 'approved', 'human', 'eu', 't')",
                (project_id,),
            )
        # A numeração das decisões continua depois das antigas (nenhuma é reaproveitada).
        novas = [
            row[0] for row in conn.execute("SELECT seq FROM approvals WHERE id LIKE 'nova-%' ORDER BY seq")
        ]
        assert novas[0] == maior + 1
        # Frames observados continuam; o tipo novo de arquivo (imagem de referência) é aceito.
        conn.execute(
            "INSERT INTO assets (id, project_id, kind, storage, relative_path, mime_type, availability, "
            "provenance_json, created_at) VALUES ('img', ?, 'reference_image', 'project', 'library/x.png', "
            "'image/png', 'available', '{}', 't')",
            (project_id,),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO assets (id, project_id, kind, storage, relative_path, mime_type, availability, "
                "provenance_json, created_at) VALUES ('y', ?, 'video_gerado', 'project', 'x', 'video/mp4', "
                "'available', '{}', 't')",
                (project_id,),
            )
