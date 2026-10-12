-- T67: arquivar pela tela (Coletex, 12/10: "não tem nenhuma opção de remover nada"). Arquivar só esconde das listas;
-- nada é apagado e "Restaurar" devolve. Um registro por arquivamento; restaurar fecha o registro (histórico fica).
CREATE TABLE archived_items (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    project_id TEXT,
    label TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('archived', 'restored')),
    archived_by TEXT NOT NULL,
    archived_at TEXT NOT NULL,
    restored_by TEXT,
    restored_at TEXT
);
CREATE UNIQUE INDEX archived_items_active ON archived_items (kind, item_id) WHERE state = 'archived';
