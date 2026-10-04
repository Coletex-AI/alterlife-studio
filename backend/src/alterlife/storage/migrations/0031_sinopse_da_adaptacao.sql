-- Sinopse da história que está sendo produzida (04/10/2026). Proposta: docs/planejamento/
-- proposta-abertura-e-leitura-do-roteiro-2026-10-04.md (rev. 2, aprovada por Coletex). Texto novo, com autoria,
-- revisões, decisão e as versões exatas dos roteiros de produção em que se baseou; se algum deles mudar depois, a
-- sinopse é sinalizada para revisão (calculado na leitura, nada é alterado sozinho). Nada existente muda.
CREATE TABLE story_synopses (
    project_id TEXT NOT NULL REFERENCES projects (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    logline TEXT NOT NULL,             -- “em uma frase”
    synopsis TEXT NOT NULL,
    source_map_json TEXT NOT NULL,     -- [{"excerpt": "...", "positions": [1, 2]}]: de onde vem cada trecho
    sources_json TEXT NOT NULL,        -- [{"block_id", "position", "prompt_id", "prompt_revision", "review_state", "text_sha256"}]
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK (author_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'rejected')),
    decided_by TEXT,
    decided_kind TEXT CHECK (decided_kind IN ('human', 'agent')),
    decided_at TEXT,
    decision_note TEXT,
    PRIMARY KEY (project_id, revision)
);
