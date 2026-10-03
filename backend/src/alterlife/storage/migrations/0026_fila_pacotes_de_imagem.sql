-- Fila de imagens no Flow a partir dos PACOTES DE IMAGENS da Biblioteca (tela de conversa do Flow, agente).
-- Separada da fila de cenas (flow_runs): itens R<nn> de um asset_export; cada tentativa é um envio; cada opção que o
-- agente devolve na bolha de resposta vira um arquivo AL-<código>-R<nn>_tentativa<k> importado como tentativa do item.

CREATE TABLE asset_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    export_id TEXT NOT NULL REFERENCES asset_exports (id),
    status TEXT NOT NULL CHECK (status IN ('ready', 'running', 'paused', 'stopped', 'done')),
    pause_reason TEXT,
    max_attempts INTEGER NOT NULL,
    -- Configurações do agente esperadas (só conferidas, nunca alteradas): {"aspect": "9:16", "count": 2, "model": …}
    expected_settings_json TEXT NOT NULL,
    flow_project TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX asset_runs_by_project ON asset_runs (project_id, created_at);

CREATE TABLE asset_run_items (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES asset_runs (id),
    item_code TEXT NOT NULL,
    position INTEGER NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('waiting', 'retry', 'skipped', 'blocked', 'finished')),
    blocked_reason TEXT,
    UNIQUE (run_id, item_code)
);

CREATE TABLE asset_attempts (
    id TEXT PRIMARY KEY,
    run_item_id TEXT NOT NULL REFERENCES asset_run_items (id),
    number INTEGER NOT NULL,
    state TEXT NOT NULL,
    link_id TEXT,
    may_have_spent INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    stage TEXT,
    text_sha256 TEXT NOT NULL,
    references_json TEXT NOT NULL,
    settings_seen_json TEXT,
    attached_json TEXT,
    flow_project TEXT,
    -- Quantas mensagens da pessoa a conversa tinha antes do envio: a nossa é a seguinte, e as opções da bolha de
    -- resposta logo depois dela são deste envio.
    user_messages_before INTEGER,
    submitted_at TEXT,
    confirmed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (run_item_id, number)
);

CREATE TABLE asset_attempt_options (
    attempt_id TEXT NOT NULL REFERENCES asset_attempts (id),
    option_key TEXT NOT NULL,       -- identificador estável da opção (caminho da prévia, sem query)
    ordinal INTEGER NOT NULL,
    result_id TEXT REFERENCES asset_results (id),
    file_name TEXT,
    sha256 TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (attempt_id, option_key)
);
