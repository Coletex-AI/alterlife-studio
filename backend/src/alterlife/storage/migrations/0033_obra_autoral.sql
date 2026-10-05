-- AlterLife Studio — migração 0033 (obra autoral, fase 1). Plano: docs/planejamento/plano-autoral-nativo-2026-10-05.md.
-- Origem planejada distinta da mídia física: cenas e falas apontam para exatamente uma das duas. O roteiro autoral tem
-- revisões com autoria, decisão e fontes (padrão da sinopse e da ficha). As duas tabelas reconstruídas (para tornar
-- source_media_id opcional e acrescentar a regra de origem única, a chave estável da cena e a da fala) recebem todas as
-- linhas como estão: ids, revisões e datas; as colunas novas ficam NULL nos projetos existentes. Mesmo padrão da 0029
-- (defer_foreign_keys + tabela _copia); os dois índices são recriados. Nada mais muda.

CREATE TABLE planned_sources (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL UNIQUE REFERENCES projects (id),
    script_revision INTEGER NOT NULL CHECK (script_revision >= 1),
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE authored_scripts (
    project_id TEXT NOT NULL REFERENCES projects (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    story_json TEXT NOT NULL,
    scenes_json TEXT NOT NULL,
    sources_json TEXT NOT NULL,
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK (author_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'rejected')),
    decided_by TEXT,
    decided_kind TEXT CHECK (decided_kind IN ('human', 'agent')),
    decided_at TEXT,
    decision_note TEXT,
    materialized_at TEXT,
    PRIMARY KEY (project_id, revision)
);

PRAGMA defer_foreign_keys = ON;

CREATE TABLE storyboard_blocks_copia AS SELECT * FROM storyboard_blocks;
DROP TABLE storyboard_blocks;
CREATE TABLE storyboard_blocks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT REFERENCES source_media (id),
    original_label TEXT,
    title TEXT NOT NULL,
    source_start_us INTEGER NOT NULL CHECK (source_start_us >= 0),   -- na obra autoral: tempo da obra
    source_end_us INTEGER NOT NULL CHECK (source_end_us > source_start_us),
    observed_visual TEXT NOT NULL,
    narrative_inference TEXT NOT NULL,
    uncertainty_notes TEXT NOT NULL,
    boundary_kind TEXT NOT NULL
        CHECK (boundary_kind IN ('approximate_editorial_group', 'human_adjusted', 'planned')),
    frame_asset_ids_json TEXT NOT NULL,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    -- colunas novas no fim (as antigas ficam na mesma ordem, como pedem os testes de migração)
    planned_source_id TEXT REFERENCES planned_sources (id),
    scene_key TEXT,                           -- chave estável da cena no roteiro autoral (NULL nos projetos com vídeo)
    CHECK ((source_media_id IS NULL) != (planned_source_id IS NULL))
);
INSERT INTO storyboard_blocks (id, project_id, source_media_id, original_label, title, source_start_us, source_end_us,
    observed_visual, narrative_inference, uncertainty_notes, boundary_kind, frame_asset_ids_json, base_state,
    revision, deleted, created_at, updated_at, planned_source_id, scene_key)
SELECT id, project_id, source_media_id, original_label, title, source_start_us, source_end_us, observed_visual,
    narrative_inference, uncertainty_notes, boundary_kind, frame_asset_ids_json, base_state, revision, deleted,
    created_at, updated_at, NULL, NULL
FROM storyboard_blocks_copia;
DROP TABLE storyboard_blocks_copia;
CREATE INDEX blocks_by_project ON storyboard_blocks (project_id, deleted, source_start_us);

CREATE TABLE transcript_segments_copia AS SELECT * FROM transcript_segments;
DROP TABLE transcript_segments;
CREATE TABLE transcript_segments (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT REFERENCES source_media (id),
    source_index INTEGER,
    start_us INTEGER NOT NULL CHECK (start_us >= 0),          -- na obra autoral: tempo da obra
    end_us INTEGER NOT NULL CHECK (end_us > start_us),
    text TEXT NOT NULL,
    speaker_label TEXT,
    source_method TEXT NOT NULL,                              -- 'roteiro' nas falas planejadas
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    -- colunas novas no fim (as antigas ficam na mesma ordem)
    planned_source_id TEXT REFERENCES planned_sources (id),
    line_key TEXT,                            -- chave estável da fala no roteiro autoral (NULL nos projetos com vídeo)
    CHECK ((source_media_id IS NULL) != (planned_source_id IS NULL))
);
INSERT INTO transcript_segments (id, project_id, source_media_id, source_index, start_us, end_us, text, speaker_label,
    source_method, base_state, revision, deleted, created_at, updated_at, planned_source_id, line_key)
SELECT id, project_id, source_media_id, source_index, start_us, end_us, text, speaker_label, source_method,
    base_state, revision, deleted, created_at, updated_at, NULL, NULL
FROM transcript_segments_copia;
DROP TABLE transcript_segments_copia;
CREATE INDEX segments_by_project ON transcript_segments (project_id, deleted, start_us);
