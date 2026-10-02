-- AlterLife Studio — migração 0006 (etapa 5: Flow assistido — exportação de prompts aprovados e resultados).
-- Não altera nenhuma tabela existente: só acrescenta. Tempos em microssegundos; datas em ISO 8601 UTC.
--
-- O estúdio NÃO gera nada e não fala com o Flow: exporta um pacote (prompts aprovados + manifesto) para o
-- usuário gerar com a extensão dele e importa os arquivos que voltarem. Cada item do manifesto liga a
-- geração à revisão exata do prompt e às versões das referências usadas. Resultado rejeitado ou substituído
-- não some: fica na lista e no histórico.

CREATE TABLE flow_exports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    code TEXT NOT NULL UNIQUE,              -- 6 caracteres; vai no nome sugerido dos arquivos (AL-<code>-B03)
    media_kind TEXT NOT NULL CHECK (media_kind IN ('image', 'video')),
    manifest_json TEXT NOT NULL,
    package_relative_path TEXT NOT NULL,
    package_sha256 TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX flow_exports_by_project ON flow_exports (project_id, created_at);

CREATE TABLE flow_export_items (
    export_id TEXT NOT NULL REFERENCES flow_exports (id),
    item_code TEXT NOT NULL,                -- B03 (posição do bloco na exportação)
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    block_revision INTEGER NOT NULL,
    prompt_id TEXT NOT NULL REFERENCES prompts (id),
    prompt_revision INTEGER NOT NULL,
    planned_duration_us INTEGER NOT NULL,
    reference_versions_json TEXT NOT NULL,
    prompt_text_sha256 TEXT NOT NULL,
    PRIMARY KEY (export_id, item_code)
);

CREATE TABLE generation_results (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    media_kind TEXT NOT NULL CHECK (media_kind IN ('image', 'video')),
    relative_path TEXT NOT NULL,
    original_name TEXT,
    mime_type TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    duration_us INTEGER,
    width INTEGER,
    height INTEGER,
    has_audio INTEGER,
    -- Associação: pelo código no nome do arquivo (matched), escolhida pela pessoa (chosen) ou ainda sem item.
    export_id TEXT REFERENCES flow_exports (id),
    item_code TEXT,
    association TEXT NOT NULL CHECK (association IN ('matched', 'chosen', 'unassigned')),
    association_note TEXT,
    status TEXT NOT NULL CHECK (status IN ('needs_review', 'approved', 'rejected', 'superseded')),
    decided_by TEXT,
    decided_at TEXT,
    decision_note TEXT,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (project_id, sha256),
    CHECK ((association = 'unassigned') = (export_id IS NULL)),
    CHECK (status = 'needs_review' OR status = 'superseded' OR decided_by IS NOT NULL),
    CHECK (status <> 'approved' OR association <> 'unassigned'),
    FOREIGN KEY (export_id, item_code) REFERENCES flow_export_items (export_id, item_code)
);
CREATE INDEX generation_results_by_project ON generation_results (project_id, status, created_at);
