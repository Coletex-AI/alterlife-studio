-- Ficha dramática do personagem (04/10/2026, D2 aprovada por Coletex). Plano: docs/planejamento/
-- plano-ficha-dramatica-2026-10-04.md. Registro próprio AO LADO do item da Biblioteca: não altera identidade,
-- aparências, imagens, roteiros nem aprovações. Revisões com autoria, decisão e as versões exatas das fontes
-- (identidade, aparências, roteiros das cenas, papel da adaptação, sinopse aprovada); se alguma mudar, a ficha é
-- sinalizada para revisão (calculado na leitura) e não pode ser aprovada como está.
CREATE TABLE character_profiles (
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    project_id TEXT NOT NULL REFERENCES projects (id),
    fields_json TEXT NOT NULL,          -- {"role", "wants", "fear_secret", "contradiction", "voice", "relationships", "visual_note"}
    field_sources_json TEXT NOT NULL,   -- [{"field", "positions": [2, 3], "note"}]: de onde vem cada campo
    sources_json TEXT NOT NULL,         -- [{"kind", "ref_id", "revision", "label", "position"}]: versões exatas das fontes
    author TEXT NOT NULL,
    author_kind TEXT NOT NULL CHECK (author_kind IN ('human', 'agent')),
    note TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'rejected')),
    decided_by TEXT,
    decided_kind TEXT CHECK (decided_kind IN ('human', 'agent')),
    decided_at TEXT,
    decision_note TEXT,
    PRIMARY KEY (entity_id, revision)
);
CREATE INDEX character_profiles_by_project ON character_profiles (project_id);
