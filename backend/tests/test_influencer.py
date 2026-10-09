"""Módulo Influencer, MVP1 (F2-26): ficha ligada a um personagem da Biblioteca (rascunho → aprovada, com revisões
e histórico), rascunho de post e invalidação quando a identidade muda. Ver tests/influencer_apoio.py."""

from __future__ import annotations

import sqlite3

import pytest

from alterlife.domain.errors import InvalidOperation, RevisionConflict
from alterlife.domain.influencer import PostWrite
from alterlife.domain.library import EntityCreate, EntityKind, EntityPatch, VariantCreate
from alterlife.domain.models import Decision, SubjectType
from alterlife.influencer import posts, profiles
from alterlife.library.service import (
    add_entity_variant,
    create_entity,
    record_library_decision,
    update_entity,
)
from alterlife.storage.database import Database, available_migrations
from influencer_apoio import (
    ACTOR,
    FIELDS,
    approve_entity,
    approved_influencer,
    character,
    decide,
    reference,
    save,
)
from test_migracao_0035 import _insert


def _post(db, store, project_id, entity_id, profile_revision=1, post_id=None, **over):  # noqa: ANN001
    data = {"entity_id": entity_id, "profile_revision": profile_revision, "route": "image_to_video",
            "hook": "Ele levanta a geladeira como halter.", "caption": "Treino de hoje."}  # fmt: skip
    data.update(over)
    return posts.save_post(db, store, project_id, post_id, PostWrite.model_validate(data), ACTOR)


def test_ficha_so_aprova_com_biblioteca_aprovada_e_campos_essenciais(db, store):
    project_id, entity_id = character(db, store)
    master = reference(db, store, project_id, entity_id, "frente", (200, 40, 40), approve=False)
    view = save(
        db, store, entity_id, {"master_reference_id": master}, fields={**FIELDS, "catchphrases": ["Só um"]}
    )
    current = view.current
    assert current.revision == 1 and current.status == "draft" and view.approved is None
    # A aparência não é copiada: a revisão guarda a revisão/estado das fontes da Biblioteca que aponta.
    assert {(s.kind, s.ref_id) for s in current.sources} == {("identidade", entity_id), ("imagem", master)}
    blockers = " ".join(view.approval_blockers)
    assert "3 bordões" in blockers and "Cadastro" in blockers and "sem aprovação na Biblioteca" in blockers
    with pytest.raises(InvalidOperation) as caught:
        decide(db, store, entity_id, 1)
    assert caught.value.code == "profile_not_ready"

    approve_entity(db, store, entity_id)
    with db.read() as conn:
        rev = conn.execute("SELECT revision FROM library_references WHERE id = ?", (master,)).fetchone()[0]
    record_library_decision(db, store, SubjectType.LIBRARY_REFERENCE, master, rev, Decision.APPROVED, ACTOR)
    # A revisão 1 gravou os estados antigos: não aprova; grava-se uma nova, completa, e essa aprova.
    stale = profiles.profile_view(db, store, entity_id)
    assert stale.needs_review and any(c.kind == "estado" for c in stale.changes)
    save(db, store, entity_id, {"master_reference_id": master})
    approved = decide(db, store, entity_id, 2)
    assert (
        approved.shown.revision == 2
        and approved.shown.status == "approved"
        and not approved.shown_needs_review
    )
    assert [r.status for r in approved.revisions] == ["approved", "draft"]
    with db.read() as conn:
        kinds = [
            r[0] for r in conn.execute("SELECT event_kind FROM history WHERE event_kind LIKE 'influencer%'")
        ]
    assert kinds == ["influencer_profile_saved", "influencer_profile_saved", "influencer_profile_decided"]


def test_leitura_antiga_da_biblioteca_nao_grava(db, store):
    project_id, entity_id = character(db, store)
    master = reference(db, store, project_id, entity_id, "frente", (200, 40, 40))
    read = profiles.profile_view(db, store, entity_id).options  # o que a tela leu
    approve_entity(db, store, entity_id)  # muda o estado do cadastro depois da leitura
    with pytest.raises(InvalidOperation) as caught:
        save(db, store, entity_id, {"master_reference_id": master}, read=read)
    assert caught.value.code == "profile_sources_changed"
    assert profiles.profile_view(db, store, entity_id).current is None


def test_mestra_e_vistas_sao_da_aparencia_escolhida(db, store):
    project_id, entity_id = character(db, store)
    variant = add_entity_variant(db, store, entity_id, VariantCreate(name="Regata de treino"), ACTOR)
    principal = reference(db, store, project_id, entity_id, "frente", (200, 40, 40))
    of_variant = reference(db, store, project_id, entity_id, "regata", (40, 40, 200), variant_id=variant.id)
    with pytest.raises(InvalidOperation) as caught:
        save(db, store, entity_id, {"variant_id": variant.id, "master_reference_id": principal})
    assert caught.value.code == "look_invalid"
    other_project, other = character(db, store, "Outro")
    foreign = reference(db, store, other_project, other, "x", (1, 2, 3))
    with pytest.raises(InvalidOperation):
        save(db, store, entity_id, {"master_reference_id": foreign})
    view = save(db, store, entity_id, {"variant_id": variant.id, "master_reference_id": of_variant})
    assert ("aparencia", variant.id) in {(s.kind, s.ref_id) for s in view.current.sources}


def test_cenario_nao_vira_influencer(db, store):
    project_id, _ = character(db, store)
    setting = create_entity(
        db, store, project_id, EntityCreate(kind=EntityKind.SETTING, name="Academia"), ACTOR
    )
    with pytest.raises(InvalidOperation) as caught:
        profiles.profile_view(db, store, setting.id)
    assert caught.value.code == "not_a_character"


def test_post_exige_ficha_aprovada_e_rota_coerente(db, store):
    project_id, entity_id = character(db, store)
    master = reference(db, store, project_id, entity_id, "frente", (200, 40, 40))
    save(db, store, entity_id, {"master_reference_id": master})
    with pytest.raises(InvalidOperation) as caught:
        _post(db, store, project_id, entity_id)
    assert caught.value.code == "post_profile_not_approved"

    project_id, entity_id, _ = approved_influencer(db, store)
    with pytest.raises(InvalidOperation) as caught:
        _post(db, store, project_id, entity_id, route="guided_motion")
    assert caught.value.code == "post_route_motion"
    with pytest.raises(InvalidOperation) as caught:
        _post(db, store, project_id, entity_id, motion_id="x", motion_revision=1)
    assert caught.value.code == "post_route_motion"

    post = _post(db, store, project_id, entity_id, caption="")
    assert post.ready and post.blockers == [] and post.status == "draft"
    assert post.full_caption == post.ai_label and post.ai_label  # rótulo de IA presente mesmo sem legenda
    with pytest.raises(RevisionConflict):
        _post(db, store, project_id, entity_id, post_id=post.id, expected_revision=0, hook="Outro gancho")
    second = _post(
        db, store, project_id, entity_id, post_id=post.id, expected_revision=1, hook="Outro gancho"
    )
    assert second.revision == 2 and [r.revision for r in posts.post_revisions(db, post.id)] == [2, 1]


def test_identidade_mudou_post_perde_pronto_sem_trocar_o_rosto(db, store):
    """Aceite 3 do MVP1: mudar a identidade deixa a ficha a revisar e o post perde “pronto”; a ficha nova aprovada
    não troca o rosto do post sozinha — só quando alguém escolhe a revisão nova."""
    project_id, entity_id, refs = approved_influencer(db, store)
    post = _post(db, store, project_id, entity_id)
    assert post.ready

    entity = profiles.profile_view(db, store, entity_id).options
    update_entity(
        db, store, entity_id, entity.entity_revision, EntityPatch(identity_spec="Bigode ainda maior."), ACTOR
    )
    after = posts.get_post(db, store, post.id)
    assert not after.ready and after.profile_revision == 1
    assert any("precisa de revisão" in b and "Cadastro" in b for b in after.blockers)

    approve_entity(db, store, entity_id)
    look = profiles.profile_view(db, store, entity_id).shown.look.model_dump()
    save(db, store, entity_id, look)
    decide(db, store, entity_id, 2)
    still = posts.get_post(db, store, post.id)
    assert still.profile_revision == 1 and not still.ready
    assert any("em vigor é a revisão 2" in b for b in still.blockers)
    # A revisão 1 continua no histórico da ficha, com as fontes que usou.
    old = next(r for r in profiles.profile_view(db, store, entity_id).revisions if r.revision == 1)
    assert old.status == "approved" and old.look.master_reference_id == refs["mestra"]

    moved = _post(db, store, project_id, entity_id, profile_revision=2, post_id=post.id, expected_revision=1)
    assert moved.ready and moved.profile_revision == 2


def test_lista_mostra_influencers_e_candidatos(db, store):
    project_id, entity_id, refs = approved_influencer(db, store)
    create_entity(db, store, project_id, EntityCreate(kind=EntityKind.CHARACTER, name="Sem ficha"), ACTOR)
    _post(db, store, project_id, entity_id)
    listing = posts.list_influencers(db, store, project_id)
    assert listing.project_name == "Influencer — teste"
    [summary] = listing.influencers
    assert (
        summary.entity_id == entity_id and summary.status == "approved" and summary.handle == FIELDS["handle"]
    )
    assert summary.master is not None and summary.posts == 1 and summary.ready_posts == 1
    assert [c.name for c in listing.candidates] == ["Sem ficha"]


def test_migracao_0037_preserva_dados_e_tranca_so_pesquisa(tmp_path):
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:36]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    _insert(conn, "projects", id="p1", name="Antes")
    conn.commit()
    before = conn.execute("SELECT * FROM projects").fetchall()
    conn.close()
    report = Database(path, migrations=available_migrations()[:37]).migrate(tmp_path / "backups")
    assert report.applied == ["0037_influencer.sql"] and report.backup_path is not None
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT * FROM projects").fetchall() == before
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"influencer_profiles", "influencer_motions", "influencer_posts", "influencer_post_revisions",
            "influencer_motion_revisions"} <= tables  # fmt: skip
    conn.execute("PRAGMA foreign_keys = OFF")
    motion = (
        "INSERT INTO influencer_motions (id, project_id, title, kind, original_relative_path, original_sha256, "
        "original_bytes, duration_us, has_audio, origin, performer, rights, rights_note, keep_audio, trim_start_us, "
        "trim_end_us, notes, created_at, updated_at) VALUES (?, 'p1', 'Dança', 'danca', 'x', 'h', 1, 5000000, 0, "
        "'', '', ?, '', 0, 0, 5000000, '', 't', 't')"
    )
    conn.execute(motion, ("m-pesquisa", "research_only"))
    conn.execute(motion, ("m-nosso", "own"))
    post = (
        "INSERT INTO influencer_posts (id, project_id, entity_id, profile_revision, title, route, motion_id, "
        "motion_revision, hook, caption, ai_label, created_at, updated_at) "
        "VALUES (?, 'p1', 'e', 1, 't', 'guided_motion', ?, 1, 'g', '', 'IA', 't', 't')"
    )
    with pytest.raises(sqlite3.IntegrityError, match="só de pesquisa"):
        conn.execute(post, ("post-1", "m-pesquisa"))
    conn.execute(post, ("post-2", "m-nosso"))
    with pytest.raises(sqlite3.IntegrityError, match="só de pesquisa"):
        conn.execute("UPDATE influencer_posts SET motion_id = 'm-pesquisa' WHERE id = 'post-2'")
    with pytest.raises(sqlite3.IntegrityError):  # rota guiada sem movimento
        conn.execute(post.replace("?, 1, 'g'", "?, NULL, 'g'"), ("post-3", None))
    with pytest.raises(sqlite3.IntegrityError):  # rótulo de IA vazio
        conn.execute(post.replace("'IA'", "'  '"), ("post-4", "m-nosso"))
    conn.close()
