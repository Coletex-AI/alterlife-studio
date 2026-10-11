-- P36/P45: autorização humana limitada; auditoria permanece após revogação/desfazer.
CREATE TABLE agent_delegations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    scope_kind TEXT NOT NULL CHECK(scope_kind IN ('project', 'episode')),
    episode_json TEXT,
    agent TEXT NOT NULL,
    decision_types_json TEXT NOT NULL,
    delegated_by TEXT NOT NULL,
    delegated_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_by TEXT,
    revoked_at TEXT
);
CREATE INDEX agent_delegations_scope ON agent_delegations(project_id, agent);
CREATE TABLE agent_decisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    delegation_id TEXT REFERENCES agent_delegations(id),
    decision_type TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    agent TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('approved', 'rejected', 'refused', 'left_for_human')),
    approved_by_kind TEXT CHECK(approved_by_kind = 'agent'),
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT,
    undone_by TEXT,
    undone_at TEXT
);
CREATE INDEX agent_decisions_day ON agent_decisions(created_at, project_id);
ALTER TABLE approvals ADD COLUMN approved_by_kind TEXT CHECK(approved_by_kind IN ('human', 'agent'));
ALTER TABLE approvals ADD COLUMN delegation_id TEXT REFERENCES agent_delegations(id);
CREATE TABLE agent_approval_undos (
    decision_id TEXT PRIMARY KEY REFERENCES approvals(id),
    agent_decision_id TEXT NOT NULL REFERENCES agent_decisions(id),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE VIEW active_approvals AS
    SELECT a.* FROM approvals a
    WHERE NOT EXISTS (SELECT 1 FROM agent_approval_undos u WHERE u.decision_id = a.id);
CREATE TABLE agent_timeline_undos (
    decision_id TEXT PRIMARY KEY REFERENCES timeline_block_decisions(id),
    agent_decision_id TEXT NOT NULL REFERENCES agent_decisions(id),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
