-- X01: imagens pelo Gemini web (gemini.google.com) com a extensão, uma por vez. O resultado entra em Personagens
-- novos com a origem própria 'gemini-web'. Reconstrução de library_candidates só para ampliar o CHECK de origem
-- (mesmo padrão da 0054: copia, guarda os elos de variação e restaura); nenhuma linha muda.
CREATE TABLE library_candidates_x01 (
    id TEXT PRIMARY KEY,
    external_id TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('colab', 'gemini', 'fenaky', 'gemini-web')),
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
    variation_of TEXT REFERENCES library_candidates_x01(id),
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
CREATE TEMP TABLE candidate_variations_x01 AS SELECT id, variation_of FROM library_candidates;
INSERT INTO library_candidates_x01
SELECT id, external_id, content_sha256, origin, kind, style, name, identity_spec, style_spec,
       model, lora, seed, prompt, license, reference_json, views_json, provenance_json,
       suggested_project_id, NULL, state, submitted_by, submitted_kind, created_at,
       decided_by, decided_at, decision_note, variation_request_id, project_id, entity_id
FROM library_candidates;
UPDATE library_candidates SET variation_of = NULL;
DROP TABLE library_candidates;
ALTER TABLE library_candidates_x01 RENAME TO library_candidates;
UPDATE library_candidates SET variation_of = (
    SELECT variation_of FROM candidate_variations_x01 WHERE candidate_variations_x01.id = library_candidates.id
);
DROP TABLE candidate_variations_x01;
CREATE UNIQUE INDEX library_candidates_content ON library_candidates (origin, external_id, content_sha256);
CREATE INDEX library_candidates_state ON library_candidates (state, created_at);

-- Papel de cada vínculo (Edge e Chrome ao mesmo tempo): só recebe trabalho da fila do seu papel. Os vínculos que
-- já existem continuam recebendo das duas ('both'), como antes.
ALTER TABLE bridge_links ADD COLUMN role TEXT NOT NULL DEFAULT 'both' CHECK (role IN ('flow', 'gemini', 'both'));

-- Ficha pedida na tela: descrição + referência viram uma vista por pedido. A frente vai primeiro; as outras usam a
-- imagem da frente como referência. Quando todas chegam, o lote vira um candidato (candidate_id).
CREATE TABLE gemini_web_sheets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    kind TEXT NOT NULL CHECK (kind IN ('character', 'setting', 'prop')),
    style TEXT NOT NULL,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    reference_file TEXT NOT NULL,
    reference_sha256 TEXT NOT NULL,
    reference_note TEXT,
    variation_of TEXT REFERENCES library_candidates(id),
    suggested_project_id TEXT,
    state TEXT NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'done', 'failed', 'cancelled')),
    candidate_id TEXT REFERENCES library_candidates(id),
    requested_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    message TEXT
);

-- Um pedido = uma imagem. Só um em 'sending' por vez (índice parcial). uses_front: a referência é a frente do lote.
-- model/level/aspect: o que o pedido escolhe no Gemini (seletor de modelo, nível Mín./Médio/Máx., botão Proporção);
-- mode_label/level_seen/aspect_seen: o que a extensão leu na tela ao enviar.
CREATE TABLE gemini_web_requests (
    id TEXT PRIMARY KEY,
    sheet_id TEXT NOT NULL REFERENCES gemini_web_sheets(id),
    position INTEGER NOT NULL CHECK (position >= 0),
    view TEXT NOT NULL,
    prompt TEXT NOT NULL,
    uses_front INTEGER NOT NULL CHECK (uses_front IN (0, 1)),
    model TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('min', 'medio', 'max')),
    aspect TEXT NOT NULL CHECK (aspect IN ('1:1', '9:16', '3:4', '4:3', '16:9')),
    state TEXT NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'sending', 'done', 'failed', 'cancelled')),
    attempts INTEGER NOT NULL DEFAULT 0,
    link_id TEXT,
    account INTEGER,
    started_at TEXT,
    finished_at TEXT,
    duration_ms INTEGER,
    result_file TEXT,
    result_sha256 TEXT,
    width INTEGER,
    height INTEGER,
    how TEXT,
    mode_label TEXT,
    level_seen TEXT,
    aspect_seen TEXT,
    last_error TEXT,
    UNIQUE (sheet_id, position),
    UNIQUE (sheet_id, view)
);
CREATE UNIQUE INDEX gemini_web_one_sending ON gemini_web_requests (state) WHERE state = 'sending';
CREATE INDEX gemini_web_requests_queue ON gemini_web_requests (state, sheet_id, position);
