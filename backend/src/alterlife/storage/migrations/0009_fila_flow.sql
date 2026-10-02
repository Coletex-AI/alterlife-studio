-- AlterLife Studio — migração 0009 (complemento da etapa 5: fila de imagens no Flow pela extensão adaptada).
-- Não altera nenhuma tabela existente: só acrescenta. Datas em ISO 8601 UTC.
--
-- A extensão roda no navegador do usuário, na sessão do Flow que ele já abriu; o estúdio não guarda cookie nem
-- senha do Google. O vínculo é explícito: um código curto mostrado no estúdio é digitado na extensão, que recebe um
-- token (aqui só o hash) válido apenas para as rotas /api/ponte/ e só a partir da origem dela.
--
-- A fila é sequencial e só anda depois de a pessoa mandar iniciar. Cada envio ao Flow é uma tentativa com estado
-- persistido: o que ainda não foi enviado é separado do que foi (ou pode ter sido) enviado, para nunca reenviar
-- sozinho e gastar crédito de novo. Os arquivos recuperados entram pelos resultados da etapa 5 ("a revisar").

CREATE TABLE bridge_pairings (
    code_sha256 TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT
);

CREATE TABLE bridge_links (
    id TEXT PRIMARY KEY,
    origin TEXT NOT NULL,                   -- chrome-extension://<id> que fez o vínculo
    token_sha256 TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_seen_at TEXT,
    status_json TEXT NOT NULL DEFAULT '{}', -- último batimento: Flow aberto, versão da extensão
    revoked_at TEXT
);

CREATE TABLE flow_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    export_id TEXT NOT NULL REFERENCES flow_exports (id),
    status TEXT NOT NULL CHECK (status IN ('ready', 'running', 'paused', 'stopped', 'done')),
    pause_reason TEXT,
    max_attempts INTEGER NOT NULL CHECK (max_attempts BETWEEN 1 AND 5),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX flow_runs_by_project ON flow_runs (project_id, created_at);

CREATE TABLE flow_run_items (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES flow_runs (id),
    export_id TEXT NOT NULL REFERENCES flow_exports (id),
    item_code TEXT NOT NULL,
    position INTEGER NOT NULL,
    -- waiting: na fila; retry: a pessoa pediu outra tentativa; skipped: a pessoa pulou; blocked: não dá para enviar
    -- (desatualizado, referência faltando); finished: a última tentativa terminou (ver o estado dela).
    state TEXT NOT NULL CHECK (state IN ('waiting', 'retry', 'skipped', 'blocked', 'finished')),
    blocked_reason TEXT,
    references_json TEXT NOT NULL DEFAULT '[]', -- o que a conferência mostrou ao criar a fila
    UNIQUE (run_id, item_code),
    FOREIGN KEY (export_id, item_code) REFERENCES flow_export_items (export_id, item_code)
);

CREATE TABLE flow_attempts (
    id TEXT PRIMARY KEY,
    run_item_id TEXT NOT NULL REFERENCES flow_run_items (id),
    number INTEGER NOT NULL CHECK (number >= 1),
    -- Antes do envio (nada gasto): claimed, attaching, ready_to_send. Ponto sem volta: sending (a extensão avisou
    -- que vai clicar). Depois: sent, generating, retrieving, importing, done; failed (o Flow recusou), uncertain
    -- (pode ter gerado; ninguém confirmou), needs_choice (veio resultado, mas a associação não foi comprovada).
    -- error: falha local (com stage); abandoned: descartada antes de enviar (nada gasto).
    state TEXT NOT NULL CHECK (state IN (
        'claimed', 'attaching', 'ready_to_send', 'sending', 'sent', 'generating', 'retrieving', 'importing',
        'done', 'failed', 'uncertain', 'needs_choice', 'error', 'abandoned'
    )),
    may_have_spent INTEGER NOT NULL DEFAULT 0 CHECK (may_have_spent IN (0, 1)),
    prompt_text_sha256 TEXT NOT NULL,
    prompt_key TEXT NOT NULL,               -- hash do texto normalizado (espaços), para comparar com o do Flow
    references_json TEXT NOT NULL,          -- o que foi entregue à extensão (identidade, variante, função, hash)
    attached_json TEXT,                     -- o que a extensão confirmou ter anexado
    flow_project TEXT,
    baseline_json TEXT,                     -- mídias que já existiam no projeto do Flow antes do envio
    submitted_at TEXT,
    message TEXT,
    stage TEXT,
    link_id TEXT REFERENCES bridge_links (id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (run_item_id, number)
);

-- Mídias do Flow ligadas a uma tentativa. Uma mídia do Flow (UUID) só pode pertencer a uma tentativa.
CREATE TABLE flow_attempt_media (
    attempt_id TEXT NOT NULL REFERENCES flow_attempts (id),
    flow_media_name TEXT NOT NULL UNIQUE,
    ordinal INTEGER NOT NULL,
    proven INTEGER NOT NULL CHECK (proven IN (0, 1)),
    result_id TEXT REFERENCES generation_results (id),
    sha256 TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (attempt_id, flow_media_name)
);
