-- Arquivamento de ensaios: propostas humanas, sem apagar itens, imagens ou revisões.
-- deleted é a visibilidade lógica já respeitada por todos os consumidores da Biblioteca.
CREATE TABLE library_test_archives (
    id TEXT PRIMARY KEY,
    entity_id TEXT NOT NULL REFERENCES library_entities(id),
    expected_revision INTEGER NOT NULL,
    reason TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('pending', 'archived', 'rejected', 'restored')),
    requested_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    decided_by TEXT,
    decided_at TEXT
);
CREATE UNIQUE INDEX library_test_archives_active ON library_test_archives(entity_id)
    WHERE state IN ('pending', 'archived');
