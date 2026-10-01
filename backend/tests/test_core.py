"""Núcleo: conversão de tempo, regras de revisão, migrações e caminhos seguros."""

from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from alterlife.domain.errors import InvalidOperation, RevisionConflict
from alterlife.domain.models import BlockPatch, Decision, DecisionInfo, ReviewState, SegmentPatch, SubjectType
from alterlife.domain.partition import coverage_problems
from alterlife.domain.revisions import (
    check_aggregate_decision,
    check_item_decision,
    check_revision,
    derive_aggregate_review,
    derive_item_review,
    is_repeated_decision,
)
from alterlife.domain.timecode import format_seconds, format_srt_timestamp, seconds_to_us
from alterlife.storage.database import Database, SchemaTooNew, available_migrations
from alterlife.storage.media import UnsafePath, normalize_relative_path, safe_join

# ------------------------------------------------------------- tempo


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("5.76"), 5_760_000),
        (Decimal("69.4"), 69_400_000),
        (Decimal("0.0"), 0),
        (2, 2_000_000),
        ("1.5", 1_500_000),
    ],
)
def test_segundos_para_microssegundos_exatos(value, expected):
    assert seconds_to_us(value) == (expected, True)


def test_float_binario_e_recusado():
    with pytest.raises(TypeError):
        seconds_to_us(5.76)


def test_precisao_abaixo_de_microssegundo_e_sinalizada():
    us, exact = seconds_to_us(Decimal("0.30000000000000004"))
    assert us == 300_000 and exact is False


def test_formatos_de_saida():
    assert format_seconds(5_760_000) == "5.76"
    assert format_seconds(69_400_000) == "69.4"
    assert format_seconds(0) == "0"
    assert format_srt_timestamp(2_320_000) == "00:00:02,320"
    assert format_srt_timestamp(3_723_456_789) == "01:02:03,457"


# ------------------------------------------------------------- revisão


def _decision(rev: int, decision: Decision, n: int = 0) -> DecisionInfo:
    return DecisionInfo(
        id=f"d{n}", decision=decision, subject_revision=rev, actor_name="eu", created_at=f"t{n}"
    )


def test_estado_base_sem_decisao():
    assert derive_item_review(1, ReviewState.NEEDS_REVIEW, []).state == ReviewState.NEEDS_REVIEW


def test_aprovacao_vale_so_para_a_revisao_exata():
    decisions = [_decision(1, Decision.APPROVED)]
    assert derive_item_review(1, ReviewState.NEEDS_REVIEW, decisions).state == ReviewState.APPROVED
    stale = derive_item_review(2, ReviewState.DRAFT, decisions)
    assert stale.state == ReviewState.STALE and stale.approved_revision == 1


def test_rejeicao_antiga_volta_para_rascunho_apos_edicao():
    decisions = [_decision(1, Decision.REJECTED)]
    assert derive_item_review(1, ReviewState.NEEDS_REVIEW, decisions).state == ReviewState.REJECTED
    assert derive_item_review(2, ReviewState.DRAFT, decisions).state == ReviewState.DRAFT


def test_retirar_aprovacao_volta_ao_estado_base():
    decisions = [_decision(1, Decision.APPROVED, 1), _decision(1, Decision.REVOKED, 2)]
    review = derive_item_review(1, ReviewState.NEEDS_REVIEW, decisions)
    assert review.state == ReviewState.NEEDS_REVIEW and review.approved_revision is None


def test_regras_de_decisao():
    with pytest.raises(RevisionConflict):
        check_revision(1, 2, "O bloco")
    with pytest.raises(InvalidOperation):
        check_item_decision(Decision.REVOKED, ReviewState.STALE)
    check_item_decision(Decision.APPROVED, ReviewState.NEEDS_REVIEW)
    latest = _decision(3, Decision.APPROVED)
    assert is_repeated_decision(Decision.APPROVED, 3, latest)
    assert not is_repeated_decision(Decision.APPROVED, 4, latest)


def test_conjunto_exige_todos_os_itens_aprovados():
    states = [ReviewState.APPROVED, ReviewState.NEEDS_REVIEW]
    review = derive_aggregate_review(SubjectType.STORYBOARD, "p", 5, states, [])
    assert not review.can_approve and review.counts[ReviewState.APPROVED] == 1
    with pytest.raises(InvalidOperation) as info:
        check_aggregate_decision(Decision.APPROVED, review, "blocos")
    assert "faltam 1 de 2" in info.value.message


def test_conjunto_aprovado_fica_desatualizado_se_um_item_mudar():
    decisions = [_decision(5, Decision.APPROVED)]
    ok = derive_aggregate_review(SubjectType.TRANSCRIPT, "p", 5, [ReviewState.APPROVED] * 3, decisions)
    assert ok.state == ReviewState.APPROVED
    changed_revision = derive_aggregate_review(
        SubjectType.TRANSCRIPT, "p", 6, [ReviewState.APPROVED] * 3, decisions
    )
    assert changed_revision.state == ReviewState.STALE
    item_revoked = derive_aggregate_review(
        SubjectType.TRANSCRIPT,
        "p",
        5,
        [ReviewState.APPROVED, ReviewState.NEEDS_REVIEW, ReviewState.APPROVED],
        decisions,
    )
    assert item_revoked.state == ReviewState.STALE


def test_conjunto_sem_cobertura_nao_pode_ser_aprovado_nem_continua_aprovado():
    problems = ["O trecho 0,00–1,00 s, no início do vídeo, não está em nenhum bloco."]
    review = derive_aggregate_review(
        SubjectType.STORYBOARD, "p", 5, [ReviewState.APPROVED] * 3, [], problems=problems
    )
    assert not review.can_approve and review.problems == problems
    with pytest.raises(InvalidOperation) as info:
        check_aggregate_decision(Decision.APPROVED, review, "blocos")
    assert info.value.code == "storyboard_coverage"
    assert info.value.details["problems"] == problems
    approved_before = derive_aggregate_review(
        SubjectType.STORYBOARD,
        "p",
        5,
        [ReviewState.APPROVED] * 3,
        [_decision(5, Decision.APPROVED)],
        problems=problems,
    )
    assert approved_before.state == ReviewState.STALE


# ------------------------------------------------------------- partição do vídeo


def test_particao_completa_nao_tem_problemas():
    assert coverage_problems([(0, 5_500_000), (5_500_000, 69_400_000)], 69_400_000) == []
    assert coverage_problems([], 69_400_000) == []


def test_particao_aponta_cada_trecho_fora_dos_blocos():
    blocks = [(1_000_000, 4_000_000), (4_500_000, 7_000_000), (6_500_000, 9_000_000)]
    assert coverage_problems(blocks, 10_000_000) == [
        "O trecho 0,00–1,00 s, no início do vídeo, não está em nenhum bloco.",
        "O trecho 4,00–4,50 s, entre os blocos 01 e 02, não está em nenhum bloco.",
        "Os blocos 02 e 03 se sobrepõem em 6,50–7,00 s.",
        "O trecho 9,00–10,00 s, no fim do vídeo, não está em nenhum bloco.",
    ]
    assert coverage_problems([(0, 11_000_000)], 10_000_000) == ["O bloco 01 passa do fim do vídeo (10,00 s)."]


# ------------------------------------------------------------- patches


@pytest.mark.parametrize(
    "field",
    [
        "title",
        "source_start_us",
        "source_end_us",
        "observed_visual",
        "narrative_inference",
        "uncertainty_notes",
        "frame_asset_ids",
    ],
)
def test_patch_de_bloco_recusa_null_em_campo_obrigatorio(field):
    with pytest.raises(ValidationError) as info:
        BlockPatch.model_validate({field: None})
    error = info.value.errors()[0]
    assert error["loc"] == (field,) and "null" in error["msg"]


@pytest.mark.parametrize("field", ["start_us", "end_us", "text"])
def test_patch_de_fala_recusa_null_em_campo_obrigatorio(field):
    with pytest.raises(ValidationError) as info:
        SegmentPatch.model_validate({field: None})
    assert info.value.errors()[0]["loc"] == (field,)


def test_patch_omitido_nao_muda_e_quem_fala_pode_ser_limpo():
    assert BlockPatch.model_validate({}).changed_fields() == {}
    assert BlockPatch.model_validate({"title": " Novo "}).changed_fields() == {"title": "Novo"}
    assert BlockPatch.model_validate({"observed_visual": ""}).changed_fields() == {"observed_visual": ""}
    assert BlockPatch.model_validate({"frame_asset_ids": []}).changed_fields() == {"frame_asset_ids": []}
    assert SegmentPatch.model_validate({"speaker_label": None}).changed_fields() == {"speaker_label": None}
    assert SegmentPatch.model_validate({"speaker_label": ""}).changed_fields() == {"speaker_label": None}
    assert SegmentPatch.model_validate({"text": "Oi"}).changed_fields() == {"text": "Oi"}


# ------------------------------------------------------------- banco


def test_migracao_inicial_cria_esquema(db):
    assert db.schema_version() == db.latest_version == len(available_migrations())
    with db.read() as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"projects", "storyboard_blocks", "transcript_segments", "approvals", "history"} <= tables
    assert {
        "library_entities",
        "library_variants",
        "library_references",
        "prompts",
        "prompt_proposals",
    } <= tables


def test_aprovacoes_sao_imutaveis(db):
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, language, aspect_ratio, created_at, updated_at) "
            "VALUES ('p', 'P', 'en', '9:16', 't', 't')"
        )
        conn.execute(
            "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
            "actor_kind, actor_name, created_at) VALUES ('a', 'p', 'storyboard', 'p', 1, 'approved', 'human', 'eu', 't')"
        )
    for statement in ("UPDATE approvals SET decision = 'rejected'", "DELETE FROM approvals"):
        with pytest.raises(sqlite3.IntegrityError), db.transaction() as conn:
            conn.execute(statement)


def test_backup_antes_de_migrar_banco_existente(tmp_path: Path, settings):
    first = Database(settings.db_path, migrations=available_migrations())
    first.migrate(settings.backups_dir)
    with first.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, language, aspect_ratio, created_at, updated_at) "
            "VALUES ('p', 'Antes', 'en', '9:16', 't', 't')"
        )
    extra = tmp_path / "migracoes"
    extra.mkdir()
    for _version, path in available_migrations():
        (extra / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    atual = first.latest_version
    proxima = f"{atual + 1:04d}_teste.sql"
    (extra / proxima).write_text("ALTER TABLE projects ADD COLUMN nota TEXT;", encoding="utf-8")
    second = Database(settings.db_path, migrations=available_migrations(extra))
    report = second.migrate(settings.backups_dir)
    assert report.applied == [proxima] and report.to_version == atual + 1
    assert report.backup_path is not None and report.backup_path.is_file()
    backup = sqlite3.connect(report.backup_path)
    assert backup.execute("PRAGMA user_version").fetchone()[0] == atual
    assert backup.execute("SELECT name FROM projects").fetchone()[0] == "Antes"
    backup.close()
    # Instalação antiga não abre banco mais novo.
    with pytest.raises(SchemaTooNew):
        first.migrate(settings.backups_dir)


def test_migracao_com_erro_nao_deixa_meio_aplicada(tmp_path: Path, settings):
    extra = tmp_path / "migracoes"
    extra.mkdir()
    for _, path in available_migrations():
        (extra / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    atual = len(available_migrations())
    (extra / f"{atual + 1:04d}_quebrada.sql").write_text(
        "ALTER TABLE projects ADD COLUMN nota TEXT;\nTHIS IS NOT SQL;", encoding="utf-8"
    )
    database = Database(settings.db_path, migrations=available_migrations(extra))
    with pytest.raises(sqlite3.Error):
        database.migrate(settings.backups_dir)
    assert database.schema_version() == atual
    with database.read() as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(projects)")}
    assert "nota" not in columns


# ------------------------------------------------------------- caminhos


@pytest.mark.parametrize("ok", ["frames/a.jpg", "frames\\a.jpg", "./frames/a.jpg", "referencia.mp4"])
def test_caminhos_relativos_validos(ok):
    assert normalize_relative_path(ok).parts[-1] in {"a.jpg", "referencia.mp4"}


@pytest.mark.parametrize(
    "bad",
    ["", "../a", "a/../../b", "/abs", "C:\\x", "c:x", "\\\\srv\\x", "a/b:c", "aux.jpg", "nome.", "x\x00y"],
)
def test_caminhos_inseguros(bad):
    with pytest.raises(UnsafePath):
        normalize_relative_path(bad)


def test_safe_join_mantem_dentro_da_raiz(tmp_path: Path):
    assert safe_join(tmp_path, "a/b.txt") == (tmp_path / "a" / "b.txt").resolve()
    with pytest.raises(UnsafePath):
        safe_join(tmp_path, "../b.txt")
