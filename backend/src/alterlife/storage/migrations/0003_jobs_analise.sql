-- AlterLife Studio — migração 0003 (etapa 3: jobs duráveis, importação e análise com ferramentas locais).
-- Não altera nenhuma tabela existente: só acrescenta. Tempos em microssegundos; datas em ISO 8601 UTC.

-- ---------------------------------------------------------------- jobs

-- Um job por (tipo, chave de idempotência): repetir a mesma chave devolve o resultado pronto ou retoma o mesmo
-- job (nova tentativa), reaproveitando os passos já concluídos com a mesma entrada.
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    project_id TEXT REFERENCES projects (id),
    idempotency_key TEXT NOT NULL,
    input_revision INTEGER,
    params_json TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled', 'interrupted')),
    attempt INTEGER NOT NULL DEFAULT 1 CHECK (attempt >= 1),
    progress REAL NOT NULL DEFAULT 0 CHECK (progress >= 0 AND progress <= 1),
    step TEXT,
    step_label TEXT,
    message TEXT,
    lease_until TEXT,
    heartbeat_at TEXT,
    cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK (cancel_requested IN (0, 1)),
    -- Interrompido num passo de rede: só volta à fila quando o usuário pede.
    needs_confirmation INTEGER NOT NULL DEFAULT 0 CHECK (needs_confirmation IN (0, 1)),
    outputs_json TEXT NOT NULL DEFAULT '{}',
    error_code TEXT,
    error_detail TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (kind, idempotency_key)
);
CREATE INDEX jobs_by_status ON jobs (status, created_at);
CREATE INDEX jobs_by_project ON jobs (project_id, created_at);

-- Passos de um job. Um passo concluído guarda o hash da entrada e a saída: numa nova tentativa, com a mesma
-- entrada, ele não roda de novo.
CREATE TABLE job_steps (
    job_id TEXT NOT NULL REFERENCES jobs (id),
    step TEXT NOT NULL,
    position INTEGER NOT NULL,
    label TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('running', 'done', 'failed', 'unavailable', 'interrupted', 'cancelled')),
    input_hash TEXT NOT NULL,
    output_json TEXT NOT NULL DEFAULT '{}',
    message TEXT,
    attempt INTEGER NOT NULL,
    network INTEGER NOT NULL DEFAULT 0 CHECK (network IN (0, 1)),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_ms INTEGER,
    PRIMARY KEY (job_id, step)
);
