-- AlterLife Studio — migração 0015 (da leitura narrativa aceita para rascunhos na Biblioteca).
-- Só acrescenta tabelas. Cada aplicação guarda a prévia usada, as escolhas, quem decidiu (usuário ou agente) e de
-- qual proposta de leitura veio cada cena. O mapa “nome na leitura → item da Biblioteca” (e “rótulo de aparência →
-- variante”) faz a repetição reaproveitar o mesmo item em vez de duplicar. Nada é apagado.

CREATE TABLE narrative_library_applications (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    reading_version TEXT NOT NULL,
    choices_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL
);
CREATE INDEX narrative_library_applications_by_project ON narrative_library_applications (project_id, created_at);

CREATE TABLE narrative_library_map (
    project_id TEXT NOT NULL REFERENCES projects (id),
    item_key TEXT NOT NULL,                 -- tipo:nome normalizado, como na leitura
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    sources_json TEXT NOT NULL,             -- bloco → proposta de leitura usada na última aplicação
    application_id TEXT NOT NULL REFERENCES narrative_library_applications (id),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (project_id, item_key)
);

CREATE TABLE narrative_variant_map (
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    label_key TEXT NOT NULL,                -- rótulo de aparência normalizado
    variant_id TEXT NOT NULL REFERENCES library_variants (id),
    application_id TEXT NOT NULL REFERENCES narrative_library_applications (id),
    PRIMARY KEY (entity_id, label_key)
);
