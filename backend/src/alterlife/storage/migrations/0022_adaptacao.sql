-- AlterLife Studio — migração 0022 (rodada 3: adaptação com elenco próprio ou reutilizado).
-- 1. Projeto derivado: a adaptação vive num projeto próprio, que registra de qual projeto veio e em quais versões. A
--    mídia e os frames do projeto de origem são reaproveitados por vínculo (sem cópia de arquivo); cenas, falas, cortes
--    e leituras aceitas são copiados. O projeto de origem não muda.
-- 2. Papéis da adaptação: para cada personagem, cenário ou objeto da leitura, uma decisão (manter, usar item deste
--    projeto, trazer de outro projeto, criar novo, tirar da cena), o mapeamento das aparências e os traços essenciais do
--    original com o equivalente na adaptação. Quem decidiu (usuário ou agente) fica registrado.
-- 3. Glossário da adaptação: termos do original e o equivalente, aplicados ao texto que vem da leitura (ação, objetos,
--    falas); o que sobrar do original vira dúvida no prompt.
-- 4. Origem das cópias: item trazido de outro projeto guarda o projeto, o item e as revisões de origem. A cópia é
--    independente: mudar aqui não muda o original.
-- 5. Pacote substituído: quando um pacote mais novo cobre todos os itens atuais de um antigo, o antigo fica marcado.

ALTER TABLE projects ADD COLUMN derived_from_project_id TEXT REFERENCES projects (id);
ALTER TABLE projects ADD COLUMN derived_json TEXT;           -- versões da origem no momento da derivação

CREATE TABLE adaptation_roles (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    role_key TEXT NOT NULL,                  -- tipo:nome normalizado, como na leitura (ex.: character:luna rosa negra)
    kind TEXT NOT NULL CHECK (kind IN ('character', 'setting', 'prop')),
    original_name TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('keep', 'project', 'other_project', 'new', 'omit')),
    entity_id TEXT REFERENCES library_entities (id),
    traits_json TEXT NOT NULL DEFAULT '[]',  -- [{original, equivalent}]: o que sustenta a história e o equivalente
    rationale TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (project_id, role_key)
);

CREATE TABLE adaptation_appearances (
    role_id TEXT NOT NULL REFERENCES adaptation_roles (id),
    original_label TEXT NOT NULL,            -- rótulo da aparência na leitura ('' = sem rótulo)
    variant_id TEXT REFERENCES library_variants (id),   -- NULL = aparência principal do item
    PRIMARY KEY (role_id, original_label)
);

CREATE TABLE adaptation_glossary (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    original TEXT NOT NULL,
    replacement TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    created_at TEXT NOT NULL,
    UNIQUE (project_id, original)
);

CREATE TABLE library_entity_origins (
    entity_id TEXT PRIMARY KEY REFERENCES library_entities (id),
    source_project_id TEXT NOT NULL REFERENCES projects (id),
    source_entity_id TEXT NOT NULL REFERENCES library_entities (id),
    source_entity_revision INTEGER NOT NULL,
    source_json TEXT NOT NULL,               -- aparências e imagens copiadas, com as revisões de origem
    actor TEXT NOT NULL,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN ('human', 'agent')),
    copied_at TEXT NOT NULL
);

ALTER TABLE flow_exports ADD COLUMN superseded_by TEXT REFERENCES flow_exports (id);
ALTER TABLE flow_exports ADD COLUMN superseded_at TEXT;
