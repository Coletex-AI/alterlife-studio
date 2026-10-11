"""Etapa zero: efeitos e checkpoint na mesma transação; nenhuma chamada ao Flow."""
from __future__ import annotations

import hashlib
from contextlib import contextmanager

from pydantic import Field, model_validator

from ..adaptation.copy import CopyRequest, copy_entity
from ..authored import script as authored
from ..domain.authored import AuthoredScriptPropose
from ..domain.errors import InvalidOperation, RevisionConflict
from ..domain.models import ProjectCreate
from ..domain.publicacao import DraftSave, PublicationDraft
from ..library.queries import load_library
from ..library.service import library_view
from ..projects.service import create_project, get_workspace
from ..publicacao.service import save_draft
from ..storage.database import Database, dumps
from . import episode_state


class NewEpisode(episode_state.Strict):
    series: str = Field(min_length=1, max_length=100)
    episode: int = Field(ge=1, le=9999)
    source_project_id: str = Field(min_length=1, max_length=80)
    script: AuthoredScriptPropose

    @model_validator(mode="after")
    def new_script(self):
        self.series = " ".join(self.series.split())
        if not self.series:
            raise ValueError("Escreva o nome da série.")
        if self.script.expected_revision != 0 or any(s.key or s.derived_from or any(line.key for line in s.lines) for s in self.script.scenes):
            raise ValueError("Para um episódio novo, use expected_revision 0 e cenas e falas com key null, sem derived_from.")
        return self


class _StepDatabase(Database):
    """Os serviços existentes participam da transação do passo, sem abrir outra conexão."""

    def __init__(self, db: Database, conn):
        super().__init__(db.path)
        self.conn = conn

    @contextmanager
    def read(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


def _digest(value) -> str:
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()


def _remap(value, entities, variants):
    if isinstance(value, list):
        return [_remap(item, entities, variants) for item in value]
    if not isinstance(value, dict):
        return value
    out = {}
    for key, item in value.items():
        mapping = entities if key in ("entity_id", "speaker_entity_id") else variants if key == "variant_id" else None
        if mapping is not None and item is not None:
            if item not in mapping:
                raise InvalidOperation("O roteiro cita um item que não está na Biblioteca do episódio anterior. Confira o arquivo e escolha o episódio anterior certo.")
            out[key] = mapping[item]
        else:
            out[key] = _remap(item, entities, variants)
    return out


def _verify_sources(conn, body):
    lib = load_library(conn, body.source_project_id)
    entity_ids, variant_ids = authored.cited_items(body.script.story, body.script.scenes)
    sources = authored.library_sources(lib, entity_ids, variant_ids)
    changes = authored.source_changes(body.script.sources_read, sources)
    if changes:
        raise InvalidOperation("A Biblioteca do episódio anterior mudou ou não foi lida. Confira as fontes no arquivo do roteiro antes de clicar em Preparar episódio. " + " ".join(c.message for c in changes[:6]))
    authored.validate_and_key(conn, body.source_project_id, body.script, [])


def prepare_episode(db, store, body: NewEpisode, actor: str, kind: str) -> dict:
    key = body.series.casefold()
    request_hash = _digest({**body.model_dump(mode="json"), "series": key})
    # A chave e o projeto são gravados juntos; BEGIN IMMEDIATE serializa pedidos concorrentes.
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT project_id FROM history WHERE event_kind = ? AND json_extract(details_json, '$.state.effects.preparation.series_key') = ? "
            "AND json_extract(details_json, '$.state.effects.preparation.episode') = ? ORDER BY id LIMIT 1",
            (episode_state.EVENT, key, body.episode),
        ).fetchone()
        if row:
            project_id = row[0]
            state = episode_state._load(conn, project_id)
            prep = state["effects"]["preparation"]
            if prep["request_hash"] != request_hash:
                raise RevisionConflict("Este episódio já começou com outro roteiro ou outro projeto anterior. Abra o projeto existente e revise na página Roteiro; não crie outro episódio com o mesmo número.", project_id=project_id)
        else:
            existing = next((r for r in conn.execute("SELECT project_id, series FROM publications WHERE episode = ?", (body.episode,))
                             if " ".join(r["series"].split()).casefold() == key), None)
            if existing:
                raise RevisionConflict("Este episódio já tem um projeto. Abra-o na Publicação para continuar.", project_id=existing[0])
            step_db = _StepDatabase(db, conn)
            get_workspace(step_db, store, body.source_project_id)
            _verify_sources(conn, body)
            sources = library_view(step_db, store, body.source_project_id).entities
            project_id = create_project(step_db, ProjectCreate(name=f"{body.series} — Ep. {body.episode}"), actor).id
            state = episode_state._load(conn, project_id)
            state["stage"] = "preparo"
            state["waiting"] = {"code": "preparo_incompleto", "message": "Preparo interrompido: clique em Novo episódio e envie o mesmo roteiro para continuar."}
            state["effects"]["preparation"] = {
                "series_key": key, "series": body.series, "episode": body.episode,
                "source_project_id": body.source_project_id, "request_hash": request_hash,
                "sources": {e.id: _digest(e.model_dump(mode="json")) for e in sources},
                "entities": {}, "variants": {}, "script_revision": None, "publication": False,
            }
            episode_state._save(conn, state, actor, "Novo episódio: projeto criado; preparo iniciado.")
    for source_id in state["effects"]["preparation"]["sources"]:
        with db.transaction() as conn:
            state = episode_state._load(conn, project_id)
            prep = state["effects"]["preparation"]
            if source_id in prep["entities"]:
                continue
            step_db = _StepDatabase(db, conn)
            source = next((e for e in library_view(step_db, store, body.source_project_id).entities if e.id == source_id), None)
            if source is None or _digest(source.model_dump(mode="json")) != prep["sources"][source_id]:
                raise RevisionConflict("A Biblioteca anterior mudou durante o preparo. Confira o episódio anterior antes de continuar.", project_id=project_id)
            result = copy_entity(step_db, store, project_id, CopyRequest(source_entity_id=source_id, inherit_approval=True), actor, kind)
            prep["entities"][source_id] = result.entity.id
            prep["variants"].update({v["source_id"]: v["copy_id"] for v in result.origin.variants})
            episode_state._save(conn, state, actor, f"Preparo: Biblioteca copiada — {source.name}.")
    with db.transaction() as conn:
        state = episode_state._load(conn, project_id)
        prep = state["effects"]["preparation"]
        if prep["script_revision"] is None:
            step_db = _StepDatabase(db, conn)
            data = _remap(body.script.model_dump(mode="json", exclude={"sources_read"}), prep["entities"], prep["variants"])
            # O serviço lê as cópias conferidas, registra suas decisões/revisões exatas e propõe pela API autoral existente.
            data["sources_read"] = [s.model_dump() for s in authored.script_view(step_db, project_id).current_sources]
            proposal = authored.propose_script(step_db, project_id, AuthoredScriptPropose.model_validate(data), actor, kind)
            prep["script_revision"] = proposal.current.revision
            episode_state._save(conn, state, actor, "Preparo: roteiro proposto, sem aprovação.")
    with db.transaction() as conn:
        state = episode_state._load(conn, project_id)
        prep = state["effects"]["preparation"]
        if not prep["publication"]:
            save_draft(_StepDatabase(db, conn), store, project_id, DraftSave(expected_revision=0, draft=PublicationDraft(
                series=body.series, episode=body.episode, tags=["#Dramatika", "#Novela", "#Historia", "#Serie", "#Episodio"],
            )), actor, kind)
            prep["publication"] = True
            state["completed"].append("preparo")
            state["stage"] = "roteiro"
            state["waiting"] = {"code": "roteiro_nao_aprovado", "message": "Aprovar roteiro: clique em Roteiro, leia a proposta e registre sua decisão. Nenhuma cena ou vídeo foi gerado."}
            episode_state._save(conn, state, actor, "Preparo concluído; parado em aprovar roteiro.")
    return {"project_id": project_id, "episode": episode_state.view(db, store, project_id), "script_revision": prep["script_revision"]}
