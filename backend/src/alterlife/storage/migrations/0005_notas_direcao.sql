-- AlterLife Studio — migração 0005 (etapa 4: notas de direção, por voz ou digitadas).
-- Não altera nenhuma tabela existente: só acrescenta. Datas em ISO 8601 UTC.
--
-- Uma nota de direção é uma instrução do usuário para o projeto (ou para um bloco). Por voz: a gravação curta
-- fica guardada, a transcrição local (TVideo) só preenche um rascunho editável e nunca executa nada. A nota só
-- vale como instrução depois que a pessoa confere o texto e confirma; mesmo confirmada, nada é gerado
-- automaticamente: ela fica disponível para leitura (na interface e pelo MCP).

CREATE TABLE direction_notes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    block_id TEXT REFERENCES storyboard_blocks (id),
    origin TEXT NOT NULL CHECK (origin IN ('voice', 'typed')),
    text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('draft', 'confirmed', 'discarded')),
    -- Só por voz: o áudio original, a tarefa de transcrição e o texto exatamente como a máquina o devolveu.
    audio_relative_path TEXT,
    audio_mime TEXT,
    audio_sha256 TEXT,
    audio_bytes INTEGER,
    job_id TEXT REFERENCES jobs (id),
    machine_text TEXT,
    transcription_json TEXT,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    confirmed_by TEXT,
    confirmed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (origin = 'typed' OR (audio_relative_path IS NOT NULL AND audio_sha256 IS NOT NULL)),
    CHECK (status <> 'confirmed' OR (confirmed_by IS NOT NULL AND length(trim(text)) > 0))
);
CREATE INDEX direction_notes_by_project ON direction_notes (project_id, status, created_at);

CREATE TABLE direction_note_revisions (
    note_id TEXT NOT NULL REFERENCES direction_notes (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (note_id, revision)
);

CREATE TRIGGER direction_note_revisions_immutable BEFORE UPDATE ON direction_note_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;

CREATE TRIGGER direction_note_revisions_no_delete BEFORE DELETE ON direction_note_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
