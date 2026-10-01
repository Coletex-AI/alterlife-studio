-- AlterLife Studio — migração 0002 (etapa 2: biblioteca de personagens e prompts revisáveis).
-- O estúdio grava um backup do banco antes de aplicar (data/alterlife/backups/studio-v1-....sqlite3).
--
-- approvals e assets são reconstruídas só para ampliar os CHECK (o SQLite não altera CHECK no lugar):
-- todas as linhas são copiadas como estão, inclusive o seq das aprovações; índices e gatilhos de
-- imutabilidade são recriados. DROP TABLE não dispara gatilhos de DELETE, e nada referencia essas tabelas
-- por chave estrangeira antes da criação das tabelas novas, mais abaixo.

-- ---------------------------------------------------------------- aprovações: assuntos novos

CREATE TABLE approvals_v2 (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    project_id TEXT NOT NULL REFERENCES projects (id),
    subject_type TEXT NOT NULL
        CHECK (subject_type IN (
            'storyboard_block', 'transcript_segment', 'storyboard', 'transcript',
            'library_entity', 'library_variant', 'library_reference', 'prompt'
        )),
    subject_id TEXT NOT NULL,
    subject_revision INTEGER NOT NULL CHECK (subject_revision >= 1),
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected', 'revoked')),
    actor_kind TEXT NOT NULL CHECK (actor_kind = 'human'),
    actor_name TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);
INSERT INTO approvals_v2 (
    seq, id, project_id, subject_type, subject_id, subject_revision, decision, actor_kind, actor_name, note,
    created_at
)
SELECT seq, id, project_id, subject_type, subject_id, subject_revision, decision, actor_kind, actor_name, note,
       created_at
FROM approvals ORDER BY seq;
DROP TABLE approvals;
ALTER TABLE approvals_v2 RENAME TO approvals;
CREATE INDEX approvals_by_subject ON approvals (subject_type, subject_id, seq);
CREATE INDEX approvals_by_project ON approvals (project_id, seq);
CREATE TRIGGER approvals_immutable_update BEFORE UPDATE ON approvals
BEGIN
    SELECT RAISE (ABORT, 'aprovações são registros imutáveis');
END;
CREATE TRIGGER approvals_immutable_delete BEFORE DELETE ON approvals
BEGIN
    SELECT RAISE (ABORT, 'aprovações são registros imutáveis');
END;

-- ---------------------------------------------------------------- arquivos: imagens de referência

CREATE TABLE assets_v2 (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    import_id TEXT REFERENCES imports (id),
    -- observed_frame: frame do vídeo original (observação); reference_image: imagem carregada pelo
    -- usuário para a adaptação (biblioteca).
    kind TEXT NOT NULL CHECK (kind IN ('observed_frame', 'reference_image')),
    variant TEXT,
    storage TEXT NOT NULL CHECK (storage IN ('project', 'linked')),
    relative_path TEXT NOT NULL,
    sha256 TEXT,
    size_bytes INTEGER,
    source_media_id TEXT REFERENCES source_media (id),
    source_time_us INTEGER CHECK (source_time_us >= 0),
    width INTEGER,
    height INTEGER,
    mime_type TEXT NOT NULL,
    availability TEXT NOT NULL CHECK (availability IN ('available', 'missing')),
    provenance_json TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TEXT NOT NULL
);
INSERT INTO assets_v2 (
    id, project_id, import_id, kind, variant, storage, relative_path, sha256, size_bytes, source_media_id,
    source_time_us, width, height, mime_type, availability, provenance_json, revision, created_at
)
SELECT id, project_id, import_id, kind, variant, storage, relative_path, sha256, size_bytes, source_media_id,
       source_time_us, width, height, mime_type, availability, provenance_json, revision, created_at
FROM assets ORDER BY rowid;
DROP TABLE assets;
ALTER TABLE assets_v2 RENAME TO assets;
CREATE INDEX assets_by_project ON assets (project_id, kind, source_time_us);
CREATE INDEX assets_by_hash ON assets (project_id, kind, sha256);

-- ---------------------------------------------------------------- biblioteca

-- Personagens, cenários e objetos de um projeto. A identidade (o que não pode mudar) e o estilo (como deve
-- parecer na adaptação) são versionados: cada edição cria uma revisão com instantâneo completo.
CREATE TABLE library_entities (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    kind TEXT NOT NULL CHECK (kind IN ('character', 'setting', 'prop')),
    name TEXT NOT NULL CHECK (length (name) > 0),
    identity_spec TEXT NOT NULL,
    style_spec TEXT NOT NULL,
    notes TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('user', 'pilot_suggestion')),
    suggestion_key TEXT,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX library_entities_by_project ON library_entities (project_id, deleted, kind, name);

CREATE TABLE library_entity_revisions (
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (entity_id, revision)
);

-- Variantes do mesmo item (ex.: antes/depois da transformação, figurinos): o que muda em relação à identidade.
CREATE TABLE library_variants (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    name TEXT NOT NULL CHECK (length (name) > 0),
    variant_spec TEXT NOT NULL,
    notes TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('user', 'pilot_suggestion')),
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX library_variants_by_entity ON library_variants (entity_id, deleted);

CREATE TABLE library_variant_revisions (
    variant_id TEXT NOT NULL REFERENCES library_variants (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (variant_id, revision)
);

-- Imagens da adaptação ligadas a um item (e, opcionalmente, a uma variante). Trocar a imagem ou a legenda
-- cria nova revisão; remover é lógico (fica no histórico).
CREATE TABLE library_references (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    variant_id TEXT REFERENCES library_variants (id),
    asset_id TEXT NOT NULL REFERENCES assets (id),
    caption TEXT NOT NULL,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX library_references_by_entity ON library_references (entity_id, deleted);

CREATE TABLE library_reference_revisions (
    reference_id TEXT NOT NULL REFERENCES library_references (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (reference_id, revision)
);

-- Quem e o que aparece em cada bloco (camada da adaptação; não altera a revisão do bloco do storyboard).
CREATE TABLE block_library_links (
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    entity_id TEXT NOT NULL REFERENCES library_entities (id),
    variant_id TEXT REFERENCES library_variants (id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (block_id, entity_id)
);
CREATE INDEX block_links_by_entity ON block_library_links (entity_id);
CREATE INDEX block_links_by_project ON block_library_links (project_id);

-- ---------------------------------------------------------------- prompts

-- Um prompt por bloco. O conteúdo de cada revisão (campos, texto e as versões exatas de bloco, elenco e
-- referências usadas) fica em prompt_revisions, imutável.
CREATE TABLE prompts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX prompts_one_per_block ON prompts (block_id);
CREATE INDEX prompts_by_project ON prompts (project_id);

CREATE TABLE prompt_revisions (
    prompt_id TEXT NOT NULL REFERENCES prompts (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (prompt_id, revision)
);

-- Propostas de um agente, importadas de um arquivo. O arquivo recebido fica guardado como chegou (auditoria);
-- cada proposta só vira revisão do prompt quando o usuário aceita, e nunca aprova nada.
CREATE TABLE prompt_proposal_imports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    file_name TEXT,
    sha256 TEXT NOT NULL,
    agent TEXT,
    notes TEXT,
    content_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX proposal_imports_by_hash ON prompt_proposal_imports (project_id, sha256);

CREATE TABLE prompt_proposals (
    id TEXT PRIMARY KEY,
    import_id TEXT NOT NULL REFERENCES prompt_proposal_imports (id),
    project_id TEXT NOT NULL REFERENCES projects (id),
    prompt_id TEXT NOT NULL REFERENCES prompts (id),
    base_revision INTEGER NOT NULL CHECK (base_revision >= 1),
    fields_json TEXT NOT NULL,
    rationale TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'accepted', 'discarded')),
    resolved_revision INTEGER,
    resolved_fields_json TEXT,
    resolved_by TEXT,
    resolved_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX proposals_by_prompt ON prompt_proposals (prompt_id, status);
CREATE INDEX proposals_by_project ON prompt_proposals (project_id, status);

-- ---------------------------------------------------------------- imutabilidade

CREATE TRIGGER entity_revisions_immutable BEFORE UPDATE ON library_entity_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER variant_revisions_immutable BEFORE UPDATE ON library_variant_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER reference_revisions_immutable BEFORE UPDATE ON library_reference_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER prompt_revisions_immutable BEFORE UPDATE ON prompt_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER proposal_imports_immutable_update BEFORE UPDATE ON prompt_proposal_imports
BEGIN
    SELECT RAISE (ABORT, 'o arquivo de proposta recebido é imutável');
END;
CREATE TRIGGER proposal_imports_immutable_delete BEFORE DELETE ON prompt_proposal_imports
BEGIN
    SELECT RAISE (ABORT, 'o arquivo de proposta recebido é imutável');
END;
