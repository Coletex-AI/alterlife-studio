-- F2-31: fichas de publicação por projeto e leituras manuais, sem envio ao TikTok.
-- Tabelas novas; nenhuma linha das versões anteriores é alterada.
CREATE TABLE publications (
    project_id TEXT PRIMARY KEY REFERENCES projects (id),
    series TEXT NOT NULL CHECK (length(trim(series)) > 0),
    episode INTEGER NOT NULL CHECK (episode >= 1),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    draft_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('rascunho', 'pronto_para_postar', 'postado')),
    file_json TEXT,
    import_key TEXT UNIQUE,
    import_json TEXT,
    ready_by TEXT,
    ready_at TEXT,
    posted_url TEXT,
    posted_at TEXT,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (status = 'rascunho' OR (ready_by IS NOT NULL AND ready_at IS NOT NULL)),
    CHECK (status <> 'pronto_para_postar' OR file_json IS NOT NULL),
    CHECK (status <> 'postado' OR posted_at IS NOT NULL)
);
CREATE INDEX publications_queue ON publications (series, episode);
CREATE TABLE publication_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL REFERENCES publications (project_id),
    reading_date TEXT NOT NULL,
    views INTEGER NOT NULL CHECK (views >= 0),
    likes INTEGER CHECK (likes >= 0),
    comments INTEGER CHECK (comments >= 0),
    shares INTEGER CHECK (shares >= 0),
    completion_pct REAL CHECK (completion_pct BETWEEN 0 AND 100),
    average_seconds REAL CHECK (average_seconds >= 0),
    exit_2s_pct REAL CHECK (exit_2s_pct BETWEEN 0 AND 100),
    followers INTEGER CHECK (followers >= 0),
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX publication_readings_history ON publication_readings (project_id, reading_date, id);
