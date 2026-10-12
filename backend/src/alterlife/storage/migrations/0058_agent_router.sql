-- R01: apenas seleção e auditoria, nenhuma permissão de produto ou credencial.
CREATE TABLE agent_routes (
    task TEXT PRIMARY KEY,
    chain_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE agent_attempts (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    task TEXT NOT NULL,
    request_id TEXT,
    actor TEXT NOT NULL,
    model TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('started', 'success', 'quota', 'error')),
    next_model TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX agent_attempts_recent ON agent_attempts(id DESC);
