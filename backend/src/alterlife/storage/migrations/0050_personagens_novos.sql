-- Personagens novos (G01): candidatos do Colab e do Gemini esperando a pessoa. Agente envia; só a pessoa aprova ou
-- recusa. As imagens ficam em data_dir/candidatos/<id>/ até a aprovação, que as copia para a Biblioteca do projeto.
CREATE TABLE library_candidates (
    id TEXT PRIMARY KEY,
    external_id TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('colab', 'gemini')),
    kind TEXT NOT NULL CHECK (kind IN ('character', 'setting', 'prop')),
    style TEXT NOT NULL,
    name TEXT NOT NULL,
    identity_spec TEXT NOT NULL,
    style_spec TEXT NOT NULL,
    model TEXT NOT NULL,
    lora TEXT,
    seed INTEGER,
    prompt TEXT NOT NULL,
    license TEXT NOT NULL,
    reference_json TEXT NOT NULL,
    views_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    suggested_project_id TEXT,
    variation_of TEXT REFERENCES library_candidates(id),
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'variation', 'approved', 'rejected')),
    submitted_by TEXT NOT NULL,
    submitted_kind TEXT NOT NULL CHECK (submitted_kind IN ('agent', 'human')),
    created_at TEXT NOT NULL,
    decided_by TEXT,
    decided_at TEXT,
    decision_note TEXT,
    variation_request_id TEXT,
    project_id TEXT REFERENCES projects(id),
    entity_id TEXT REFERENCES library_entities(id),
    CHECK ((state = 'approved') = (entity_id IS NOT NULL))
);
CREATE UNIQUE INDEX library_candidates_content ON library_candidates (origin, external_id, content_sha256);
CREATE INDEX library_candidates_state ON library_candidates (state, created_at);
