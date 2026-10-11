"""Fronteiras da herança e retomada de uma Biblioteca parcialmente copiada."""
from __future__ import annotations

import pytest

from alterlife.adaptation.copy import CopyRequest, copy_entity
from alterlife.domain.library import EntityCreate
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.library.service import create_entity, library_view, record_library_decision
from alterlife.projects.service import create_project
from alterlife.routine import episode_state
from test_esteira_preparo import _prepare, episode_input  # noqa: F401 - fixture compartilhada


def test_no_image_or_renamed_item_never_inherits(episode_input, db, store):  # noqa: F811
    client, body = episode_input
    empty = create_entity(db, store, body['source_project_id'], EntityCreate(kind='prop', name='Sem imagem', identity_spec='Objeto descrito, sem imagem conferida.'), 'Coletex')
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, empty.id, empty.revision, Decision.APPROVED, 'Coletex')
    destination = create_project(db, ProjectCreate(name='Cópia renomeada')).id
    source = next(e for e in library_view(db, store, body['source_project_id']).entities if e.references)
    result = copy_entity(db, store, destination, CopyRequest(source_entity_id=source.id, name='Identidade alterada', inherit_approval=True), 'Ensaio', 'agent')
    assert result.entity.review.state.value == 'draft'
    assert all(item.review.state.value == 'draft' for item in [*result.entity.variants, *result.entity.references])
    out = _prepare(client, body)
    copy = next(e for e in library_view(db, store, out['project_id']).entities if e.name == 'Sem imagem')
    assert copy.review.state.value == 'draft'


def test_resume_preserves_first_committed_library_item(episode_input, db, monkeypatch):  # noqa: F811
    client, body = episode_input
    original = episode_state._save
    copied = 0
    def interrupt(conn, state, actor, summary):
        nonlocal copied
        result = original(conn, state, actor, summary)
        if summary.startswith('Preparo: Biblioteca'):
            copied += 1
            if copied == 2:
                raise RuntimeError('interrupção no segundo item')
        return result
    with monkeypatch.context() as patch:
        patch.setattr(episode_state, '_save', interrupt)
        with pytest.raises(RuntimeError, match='segundo item'):
            _prepare(client, body)
    with db.read() as conn:
        first = conn.execute('SELECT entity_id FROM library_entity_origins').fetchone()[0]
        assert conn.execute('SELECT COUNT(*) FROM library_entity_origins').fetchone()[0] == 1
    resumed = _prepare(client, body)
    with db.read() as conn:
        assert conn.execute('SELECT COUNT(*) FROM library_entity_origins').fetchone()[0] == 3
        assert conn.execute('SELECT project_id FROM library_entities WHERE id = ?', (first,)).fetchone()[0] == resumed['project_id']


def test_series_key_ignores_case_and_repeated_spaces(episode_input, db):  # noqa: F811
    client, body = episode_input
    body["series"] = "SÉRIE DE ENSAIO"
    first = _prepare(client, body)
    body["series"] = "  série   de ensaio  "
    repeated = _prepare(client, body)
    assert repeated["project_id"] == first["project_id"]
    assert repeated["episode"]["revision"] == first["episode"]["revision"]
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 2
