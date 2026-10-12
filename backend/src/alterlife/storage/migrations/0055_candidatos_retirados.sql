-- U06: retirada motivada pelo remetente, distinta de recusa. Não remove linhas ou imagens.
-- X01 também usa 0055 no ramo dela: a integração renumera a segunda migração.
CREATE TABLE library_candidates_u06 (
    id TEXT PRIMARY KEY,
    external_id TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('colab', 'gemini', 'fenaky')),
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
    variation_of TEXT REFERENCES library_candidates_u06(id),
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'variation', 'approved', 'rejected', 'withdrawn')),
    submitted_by TEXT NOT NULL,
    submitted_kind TEXT NOT NULL CHECK (submitted_kind IN ('agent', 'human')),
    created_at TEXT NOT NULL,
    decided_by TEXT,
    decided_at TEXT,
    decision_note TEXT,
    variation_request_id TEXT,
    project_id TEXT REFERENCES projects(id),
    entity_id TEXT REFERENCES library_entities(id),
    CHECK ((state = 'approved') = (entity_id IS NOT NULL)),
    CHECK (state != 'withdrawn' OR (decided_by IS NOT NULL AND decided_by = submitted_by AND decided_at IS NOT NULL AND decision_note IS NOT NULL AND length(trim(decision_note)) > 0))
);
CREATE TEMP TABLE candidate_variations_u06 AS SELECT id, variation_of FROM library_candidates;
INSERT INTO library_candidates_u06
SELECT id, external_id, content_sha256, origin, kind, style, name, identity_spec, style_spec,
       model, lora, seed, prompt, license, reference_json, views_json, provenance_json,
       suggested_project_id, NULL, state, submitted_by, submitted_kind, created_at,
       decided_by, decided_at, decision_note, variation_request_id, project_id, entity_id
FROM library_candidates;
UPDATE library_candidates SET variation_of = NULL;
DROP TABLE library_candidates;
ALTER TABLE library_candidates_u06 RENAME TO library_candidates;
UPDATE library_candidates SET variation_of = (
    SELECT variation_of FROM candidate_variations_u06 WHERE candidate_variations_u06.id = library_candidates.id
);
DROP TABLE candidate_variations_u06;
CREATE UNIQUE INDEX library_candidates_content ON library_candidates (origin, external_id, content_sha256);
CREATE INDEX library_candidates_state ON library_candidates (state, created_at);
