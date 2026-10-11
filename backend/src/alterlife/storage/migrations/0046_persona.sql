-- Pacote portátil: uma importação por conteúdo e projeto; voz anexada não é nota de direção.
CREATE TABLE persona_imports (
    project_id TEXT NOT NULL REFERENCES projects(id),
    package_sha256 TEXT NOT NULL,
    entity_id TEXT NOT NULL REFERENCES library_entities(id),
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (project_id, package_sha256)
);
CREATE TABLE persona_audio (
    entity_id TEXT PRIMARY KEY REFERENCES library_entities(id),
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    origin TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('draft', 'approved'))
);
