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

-- ---------------------------------------------------------------- análise (camadas revisáveis, com proveniência)

-- Uma execução da análise sobre a mídia original de um projeto. "initial": o projeto era novo e recebeu os
-- blocos, falas e frames como rascunho. "proposal": o projeto já tinha conteúdo; nada dele mudou, a análise fica
-- só para comparar (e adotar frames, se a pessoa quiser).
CREATE TABLE analysis_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    job_id TEXT REFERENCES jobs (id),
    source_media_id TEXT NOT NULL REFERENCES source_media (id),
    mode TEXT NOT NULL CHECK (mode IN ('initial', 'proposal')),
    params_json TEXT NOT NULL,
    media_json TEXT NOT NULL,
    speech_json TEXT NOT NULL,
    audio_json TEXT NOT NULL,
    visual_json TEXT NOT NULL,
    blocks_json TEXT NOT NULL,
    limitations_json TEXT NOT NULL,
    comparison_json TEXT,
    timings_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX analysis_runs_by_project ON analysis_runs (project_id, created_at);

-- Falas devolvidas pela transcrição desta análise (com palavras e medidas da ferramenta, quando houver).
CREATE TABLE analysis_segments (
    run_id TEXT NOT NULL REFERENCES analysis_runs (id),
    position INTEGER NOT NULL,
    start_us INTEGER NOT NULL CHECK (start_us >= 0),
    end_us INTEGER NOT NULL CHECK (end_us > start_us),
    text TEXT NOT NULL,
    words_json TEXT,
    quality_json TEXT NOT NULL,
    segment_id TEXT REFERENCES transcript_segments (id),
    PRIMARY KEY (run_id, position)
);

-- Frames candidatos (observações do vídeo, não imagens-âncora), com motivos, medidas e grupo de parecidos.
CREATE TABLE analysis_frames (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES analysis_runs (id),
    time_us INTEGER NOT NULL CHECK (time_us >= 0),
    reasons_json TEXT NOT NULL,
    measures_json TEXT NOT NULL,
    group_index INTEGER NOT NULL,
    block_position INTEGER,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    asset_id TEXT REFERENCES assets (id)
);
CREATE INDEX analysis_frames_by_run ON analysis_frames (run_id, time_us);

-- Limites sugeridos entre blocos, com método e evidências.
CREATE TABLE analysis_boundaries (
    run_id TEXT NOT NULL REFERENCES analysis_runs (id),
    position INTEGER NOT NULL,
    time_us INTEGER NOT NULL CHECK (time_us > 0),
    method TEXT NOT NULL,
    crosses_speech INTEGER NOT NULL CHECK (crosses_speech IN (0, 1)),
    evidence_json TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);

-- Pontos que merecem atenção, com a razão e o intervalo.
CREATE TABLE analysis_points (
    run_id TEXT NOT NULL REFERENCES analysis_runs (id),
    position INTEGER NOT NULL,
    kind TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('attention', 'info')),
    start_us INTEGER NOT NULL CHECK (start_us >= 0),
    end_us INTEGER NOT NULL CHECK (end_us >= start_us),
    message TEXT NOT NULL,
    details_json TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);
