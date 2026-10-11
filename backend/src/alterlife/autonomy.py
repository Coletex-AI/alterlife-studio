"""P36/P45: autorizações fechadas e decisões atômicas pelos serviços existentes.

A conexão emprestada mantém validação, decisão e auditoria no mesmo BEGIN IMMEDIATE.
Revogar compete pelo mesmo lock: depois de retornar, nenhuma decisão nova usa a autorização.
Desfazer compara o estado pós-decisão; nunca sobrescreve trabalho posterior.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .config import Settings
from .domain.assembly import BlockDecisionIn, ClipEditIn, TimelineView
from .domain.dramatic_profile import ProfileDecision
from .domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict
from .domain.models import Decision
from .domain.publicacao import DraftSave
from .library import dramatic_profiles
from .prompts import service as prompts
from .publicacao import service as publication
from .request_agent import clean_agent
from .storage.database import Database, dumps, utc_now
from .storage.history import record_history
from .storage.media import MediaStore
from .storyboard.queries import project_row
from .timeline import edit_service
from .timeline import service as timeline

DecisionType = Literal['ficha_textual', 'prompt_cena', 'montagem', 'publicacao_preenchimento']
TYPES = {
    'ficha_textual': 'Ficha dramática textual da Biblioteca',
    'prompt_cena': 'Prompt de cena',
    'montagem': 'Decisão de montagem por bloco',
    'publicacao_preenchimento': 'Preenchimento da publicação em rascunho',
}
NEVER = ['creditos', 'teto', 'flow_envio', 'tiktok_publicar', 'mp4_final', 'identidade_personagem', 'arquivamento', 'exclusao']
# Corte/volume por cena: autorizado pela delegação 'montagem'; auditado à parte porque se desfaz na Montagem.
CLIP_EDIT = 'montagem_corte'
LABELS = {**TYPES, CLIP_EDIT: 'Corte e volume por cena (montagem)'}


class DelegationDenied(DomainError):
    code = 'delegation_denied'
    http_status = 403


class Grant(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project_id: str = Field(min_length=1)
    scope_kind: Literal['project', 'episode']
    agent: str = Field(min_length=1, max_length=60)
    decision_types: list[DecisionType] = Field(min_length=1, max_length=4)
    expires_at: datetime

    @field_validator('agent')
    @classmethod
    def agent_name(cls, value: str) -> str:
        name = clean_agent(value)
        if not name:
            raise ValueError('Identifique o agente.')
        return name

    @field_validator('decision_types')
    @classmethod
    def unique_types(cls, value: list[DecisionType]) -> list[DecisionType]:
        if len(value) != len(set(value)):
            raise ValueError('Tipo repetido.')
        return value


class RevisionPayload(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_revision: int = Field(ge=1)


class AgentDecision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project_id: str = Field(min_length=1)
    delegation_id: str = Field(min_length=1)
    decision_type: str = Field(min_length=1, max_length=80)
    subject_id: str = Field(min_length=1)
    action: Literal['approved', 'rejected', 'left_for_human'] = 'approved'
    payload: dict[str, Any] = Field(default_factory=dict)
    note: str = Field(min_length=1, max_length=1000)


class _TransactionDatabase(Database):
    """Só dentro de uma transação da autonomia; serviços mantêm suas próprias regras."""
    def __init__(self, source: Database, conn: sqlite3.Connection):
        self.path = source.path
        self._migrations = source._migrations
        self.conn = conn

    @contextmanager
    def read(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def _episode(conn, project_id: str) -> str | None:
    row = conn.execute('SELECT series, episode FROM publications WHERE project_id = ?', (project_id,)).fetchone()
    return dumps(dict(row)) if row else None


def _grant_view(row, now: str) -> dict:
    result = dict(row)
    result['decision_types'] = json.loads(result.pop('decision_types_json'))
    result['active'] = not row['revoked_at'] and row['expires_at'] > now
    return result


def grant(db: Database, body: Grant, actor: str) -> dict:
    moment = datetime.now(UTC)
    if body.expires_at.tzinfo is None or body.expires_at <= moment:
        raise InvalidOperation('Escolha uma validade futura com fuso horário.', code='delegation_expiry')
    key, now = str(uuid4()), _iso(moment)
    with db.transaction() as conn:
        project_row(conn, body.project_id)
        episode = _episode(conn, body.project_id) if body.scope_kind == 'episode' else None
        if body.scope_kind == 'episode' and not episode:
            raise InvalidOperation('Este projeto ainda não identifica uma série e episódio.')
        conn.execute('INSERT INTO agent_delegations (id, project_id, scope_kind, episode_json, agent, decision_types_json, delegated_by, delegated_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                     (key, body.project_id, body.scope_kind, episode, body.agent, dumps(body.decision_types), actor, now, _iso(body.expires_at)))
        record_history(conn, body.project_id, 'agent_delegation_granted', f'Autonomia para {body.agent}: {", ".join(body.decision_types)} até {_iso(body.expires_at)}.', actor, details={'delegation_id': key}, now=now)
        return _grant_view(conn.execute('SELECT * FROM agent_delegations WHERE id = ?', (key,)).fetchone(), now)


def revoke(db: Database, key: str, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute('SELECT * FROM agent_delegations WHERE id = ?', (key,)).fetchone()
        if not row:
            raise NotFound('Delegação não encontrada.')
        now = utc_now()
        if not row['revoked_at']:
            conn.execute('UPDATE agent_delegations SET revoked_at = ?, revoked_by = ? WHERE id = ?', (now, actor, key))
            record_history(conn, row['project_id'], 'agent_delegation_revoked', f'Autonomia de {row["agent"]} revogada.', actor, details={'delegation_id': key}, now=now)
        return _grant_view(conn.execute('SELECT * FROM agent_delegations WHERE id = ?', (key,)).fetchone(), now)


def delegations(db: Database, agent: str | None = None) -> list[dict]:
    with db.read() as conn:
        rows = conn.execute('SELECT d.*, p.name AS project_name FROM agent_delegations d JOIN projects p ON p.id = d.project_id ORDER BY delegated_at DESC').fetchall()
        return [_grant_view(row, utc_now()) for row in rows if agent is None or row['agent'].casefold() == agent.casefold()]


def _authorize(conn, body: AgentDecision, agent: str) -> None:
    if body.decision_type not in TYPES:
        raise DelegationDenied('Este tipo nunca é delegável. A decisão fica com Coletex.')
    row = conn.execute('SELECT * FROM agent_delegations WHERE id = ?', (body.delegation_id,)).fetchone()
    if not row or not agent or row['agent'].casefold() != agent.casefold() or row['project_id'] != body.project_id:
        raise DelegationDenied('Delegação não corresponde ao agente e projeto identificados.')
    if row['revoked_at'] or row['expires_at'] <= utc_now():
        raise DelegationDenied('Delegação revogada ou expirada.')
    if body.decision_type not in json.loads(row['decision_types_json']):
        raise DelegationDenied('Tipo não autorizado nesta delegação.')
    if row['scope_kind'] == 'episode' and row['episode_json'] != _episode(conn, body.project_id):
        raise DelegationDenied('O episódio mudou desde a delegação.')


# Snapshots limitados ao alvo. Lista fechada de SQL/colunas; nenhum identificador vem do agente.
def _target(conn, body: AgentDecision) -> tuple[str, str, tuple]:
    if body.decision_type == 'ficha_textual':
        row = conn.execute('SELECT project_id FROM library_entities WHERE id = ? AND deleted = 0', (body.subject_id,)).fetchone()
        table, where, args = 'character_profiles', 'entity_id = ?', (body.subject_id,)
    elif body.decision_type == 'prompt_cena':
        row = conn.execute('SELECT project_id, revision FROM prompts WHERE id = ?', (body.subject_id,)).fetchone()
        table, where, args = 'approvals', "subject_type = 'prompt' AND subject_id = ?", (body.subject_id,)
    elif body.decision_type == 'montagem':
        row = conn.execute('SELECT project_id FROM storyboard_blocks WHERE id = ? AND deleted = 0', (body.subject_id,)).fetchone()
        table, where, args = 'timeline_block_decisions', 'block_id = ?', (body.subject_id,)
    else:
        row = conn.execute('SELECT id AS project_id FROM projects WHERE id = ?', (body.subject_id,)).fetchone()
        table, where, args = 'publications', 'project_id = ?', (body.subject_id,)
    if not row or row['project_id'] != body.project_id:
        raise DelegationDenied('O alvo não pertence ao escopo delegado.')
    return table, where, args


def _snapshot(conn, target) -> list[dict]:
    table, where, args = target
    order = 'seq' if table == 'approvals' else 'rowid'
    if table == 'approvals':
        table = 'active_approvals'
    if table == 'timeline_block_decisions':
        from .timeline.decisions import load_decisions
        project = conn.execute('SELECT project_id FROM storyboard_blocks WHERE id = ?', args).fetchone()[0]
        return load_decisions(conn, project).get(args[0], [])
    return [dict(r) for r in conn.execute(f'SELECT * FROM {table} WHERE {where} ORDER BY {order}', args)]  # noqa: S608 - identificadores fechados acima


def _audit(conn, body, agent, outcome, summary, before=None, after=None) -> dict:
    key, now = str(uuid4()), utc_now()
    delegation = conn.execute('SELECT id FROM agent_delegations WHERE id = ?', (body.delegation_id,)).fetchone()
    conn.execute('INSERT INTO agent_decisions (id, project_id, delegation_id, decision_type, subject_id, agent, outcome, approved_by_kind, summary, created_at, before_json, after_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                 (key, body.project_id, body.delegation_id if delegation else None, body.decision_type, body.subject_id, agent or 'não identificado', outcome, 'agent' if outcome == 'approved' else None, summary, now, dumps(before) if before is not None else None, dumps(after) if after is not None else None))
    record_history(conn, body.project_id, 'agent_autonomy_decided', summary, agent or 'agente não identificado', subject_type=body.decision_type, subject_id=body.subject_id, details={'agent_decision_id': key, 'delegation_id': body.delegation_id, 'outcome': outcome}, now=now)
    return dict(conn.execute('SELECT * FROM agent_decisions WHERE id = ?', (key,)).fetchone())


def decide(db: Database, store: MediaStore, body: AgentDecision, agent: str) -> dict:
    agent = clean_agent(agent) or ''
    failure = None
    savepoint = False
    with db.transaction() as conn:
        project_row(conn, body.project_id)
        if body.action == 'left_for_human':
            if not agent:
                raise DelegationDenied('Identifique o agente.')
            return _audit(conn, body, agent, body.action, body.note)
        try:
            _authorize(conn, body, agent)
            target = _target(conn, body)
            before = _snapshot(conn, target)
            conn.execute('SAVEPOINT autonomous_decision')
            savepoint = True
            pinned = _TransactionDatabase(db, conn)
            if body.decision_type == 'ficha_textual':
                data = ProfileDecision.model_validate({**body.payload, 'decision': body.action, 'note': body.note})
                dramatic_profiles.decide_profile(pinned, body.subject_id, data, agent, 'agent')
            elif body.decision_type == 'prompt_cena':
                data = RevisionPayload.model_validate(body.payload)
                result = prompts.record_prompt_decision(pinned, body.subject_id, data.expected_revision, Decision(body.action), agent, body.note, delegation_id=body.delegation_id)
                if not result.recorded:
                    raise InvalidOperation('Esta decisão já estava gravada.', code='already_decided')
            elif body.decision_type == 'montagem':
                if body.action != 'approved':
                    raise InvalidOperation('Montagem só aceita decisão aplicada ou deixar para Coletex.')
                data = BlockDecisionIn.model_validate({**body.payload, 'note': body.note})
                timeline.decide_block(pinned, store, body.project_id, body.subject_id, data, agent, 'agent')
            else:
                if body.action != 'approved':
                    raise InvalidOperation('Preenchimento só aceita gravar rascunho ou deixar para Coletex.')
                data = DraftSave.model_validate(body.payload)
                delegated = conn.execute('SELECT scope_kind, episode_json FROM agent_delegations WHERE id = ?', (body.delegation_id,)).fetchone()
                if delegated['scope_kind'] == 'episode' and delegated['episode_json'] != dumps({'series': data.draft.series, 'episode': data.draft.episode}):
                    raise DelegationDenied('Preenchimento não pode trocar o episódio delegado.')
                publication.save_draft(pinned, store, body.project_id, data, agent, 'agent')
            after = _snapshot(conn, target)
            conn.execute('RELEASE autonomous_decision')
            savepoint = False
            return _audit(conn, body, agent, body.action, body.note, before, after)
        except (DomainError, ValidationError) as exc:
            if savepoint:
                conn.execute('ROLLBACK TO autonomous_decision')
                conn.execute('RELEASE autonomous_decision')
            failure = exc if isinstance(exc, DomainError) else InvalidOperation(str(exc), code='delegation_payload')
            _audit(conn, body, agent, 'refused', failure.message)
    raise failure


def decide_clip_edit(db: Database, store: MediaStore, settings: Settings, project_id: str, delegation_id: str,
                     block_id: str, data: ClipEditIn, agent: str) -> TimelineView:
    """Corte/volume do agente: mesma delegação de montagem, conferida na transação que grava o ajuste."""
    agent = clean_agent(agent) or ''
    body = AgentDecision(project_id=project_id, delegation_id=delegation_id, decision_type='montagem',
                         subject_id=block_id, note=data.note or 'Corte e volume por cena.')
    audited = body.model_copy(update={'decision_type': CLIP_EDIT})

    def inside(conn) -> None:
        _authorize(conn, body, agent)
        _target(conn, body)
        _audit(conn, audited, agent, 'approved', body.note)

    try:
        if not agent:
            raise DelegationDenied('Identifique o agente.')
        with db.read() as conn:  # recusa cedo, sem medir; a conferência que vale é a de inside()
            project_row(conn, project_id)
            _authorize(conn, body, agent)
        return edit_service.edit_clip(db, store, settings, project_id, block_id, data, agent, 'agent', inside=inside)
    except DomainError as exc:
        with db.transaction() as conn:
            if conn.execute('SELECT 1 FROM projects WHERE id = ?', (project_id,)).fetchone():
                _audit(conn, audited, agent, 'refused', exc.message)
        raise


def undo(db: Database, key: str, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute('SELECT * FROM agent_decisions WHERE id = ?', (key,)).fetchone()
        if not row:
            raise NotFound('Decisão do agente não encontrada.')
        if row['undone_at']:
            return dict(row)
        if row['outcome'] not in ('approved', 'rejected'):
            raise InvalidOperation('Este registro não alterou o estado.')
        if row['decision_type'] == CLIP_EDIT:
            raise InvalidOperation('Corte e volume do agente se desfazem na Montagem (voltar ao padrão).', code='undo_in_assembly')
        body = AgentDecision(project_id=row['project_id'], delegation_id=row['delegation_id'], decision_type=row['decision_type'], subject_id=row['subject_id'], note='Desfazer')
        target = _target(conn, body)
        current = _snapshot(conn, target)
        if current != json.loads(row['after_json']):
            raise RevisionConflict('O alvo mudou depois da decisão. Nada foi sobrescrito; reveja na tela do item.')
        # Prompt também precisa permanecer na revisão aprovada.
        if body.decision_type == 'prompt_cena' and current:
            revision = conn.execute('SELECT revision FROM prompts WHERE id = ?', (body.subject_id,)).fetchone()[0]
            if revision != current[-1]['subject_revision']:
                raise RevisionConflict('O prompt mudou depois da decisão; nada foi sobrescrito.')
        table, where, args = target
        before = json.loads(row['before_json'])
        now = utc_now()
        if table in ('approvals', 'timeline_block_decisions'):
            previous_ids = {r['id'] for r in before}
            undo_table = 'agent_approval_undos' if table == 'approvals' else 'agent_timeline_undos'
            for entry in current:
                if entry['id'] not in previous_ids:
                    conn.execute(f'INSERT INTO {undo_table} (decision_id, agent_decision_id, actor, created_at) VALUES (?, ?, ?, ?)', (entry['id'], key, actor, now))  # noqa: S608 - duas tabelas fixas
        elif before:
            keys = ('project_id',) if table == 'publications' else ('entity_id', 'revision')
            for previous in before:
                fields = [field for field in previous if field not in keys]
                conn.execute(
                    f'UPDATE {table} SET {", ".join(f"{field} = ?" for field in fields)} WHERE {" AND ".join(f"{field} = ?" for field in keys)}',  # noqa: S608 - tabela e colunas do snapshot fechado
                    tuple(previous[field] for field in fields) + tuple(previous[field] for field in keys),
                )  # noqa: S608 - tabelas/colunas do snapshot fechado
        else:
            if conn.execute('SELECT 1 FROM publication_slots WHERE project_id = ?', args).fetchone():
                raise RevisionConflict('Uma vaga foi criada depois do preenchimento; nada foi apagado.')
            conn.execute(f'DELETE FROM {table} WHERE {where}', args)  # noqa: S608
        conn.execute('UPDATE agent_decisions SET undone_at = ?, undone_by = ? WHERE id = ?', (now, actor, key))
        record_history(conn, row['project_id'], 'agent_decision_undone', f'Decisão do agente desfeita: {row["summary"]}', actor, details={'agent_decision_id': key}, now=now)
        return dict(conn.execute('SELECT * FROM agent_decisions WHERE id = ?', (key,)).fetchone())


def daily(db: Database, day: str | None = None) -> dict:
    local = datetime.now(publication.BRASILIA)
    date = datetime.fromisoformat(day).date() if day else local.date()
    start = datetime.combine(date, time(), publication.BRASILIA)
    with db.read() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT a.*, p.name AS project_name, COALESCE(e.name, b.title, p.name) AS subject_label "
            "FROM agent_decisions a JOIN projects p ON p.id = a.project_id "
            "LEFT JOIN library_entities e ON a.decision_type = 'ficha_textual' AND e.id = a.subject_id "
            "LEFT JOIN prompts q ON a.decision_type = 'prompt_cena' AND q.id = a.subject_id "
            "LEFT JOIN storyboard_blocks b ON b.id = CASE WHEN a.decision_type IN ('montagem', 'montagem_corte') THEN a.subject_id ELSE q.block_id END "
            "WHERE a.created_at >= ? AND a.created_at < ? ORDER BY a.created_at DESC, a.rowid DESC",
            (_iso(start), _iso(start + timedelta(days=1))),
        )]
    for row in rows:
        row.pop('before_json')
        row.pop('after_json')
        row['decision_label'] = LABELS.get(row['decision_type'], row['decision_type'])
    return {'day': date.isoformat(), 'timezone': 'America/Sao_Paulo', 'items': rows,
            'counts': {kind: sum(r['outcome'] == kind for r in rows) for kind in ('approved', 'rejected', 'refused', 'left_for_human')}}
