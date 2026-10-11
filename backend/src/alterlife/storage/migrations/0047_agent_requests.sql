-- Pedidos só coordenam propostas; não guardam nem concedem aprovação.
CREATE TABLE agent_requests (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    instruction TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'aberto' CHECK (state IN ('aberto', 'em_andamento', 'respondido', 'cancelado')),
    requested_by TEXT NOT NULL,
    claimed_by TEXT,
    created_at TEXT NOT NULL,
    claimed_at TEXT,
    finished_at TEXT,
    result_ref TEXT,
    baseline_revision INTEGER NOT NULL DEFAULT 0,
    reference_id TEXT,
    CHECK ((state = 'respondido') = (result_ref IS NOT NULL)),
    CHECK (state NOT IN ('em_andamento', 'respondido') OR claimed_by IS NOT NULL)
);
CREATE INDEX agent_requests_queue ON agent_requests (state, created_at);
CREATE UNIQUE INDEX agent_requests_active ON agent_requests (type, target_id)
    WHERE state IN ('aberto', 'em_andamento');
CREATE UNIQUE INDEX agent_requests_image ON agent_requests (type, target_id, reference_id)
    WHERE reference_id IS NOT NULL;
