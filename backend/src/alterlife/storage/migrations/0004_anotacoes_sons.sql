-- AlterLife Studio — migração 0004 (etapa 3: anotações de sons, separadas das falas).
-- Não altera nenhuma tabela existente: só acrescenta. Tempos em microssegundos; datas em ISO 8601 UTC.
--
-- Uma anotação marca um som não verbal (riso, música, aplauso, ruído...) num intervalo do vídeo. Ela nunca vira
-- fala: não entra em transcript_segments e o SRT padrão não a inclui. Origem "human": marcada pela pessoa (já
-- conferida). Origem "analysis": sugerida pela análise, com o método e a incerteza; fica "suggested" até a pessoa
-- confirmar ou descartar. Descartar não apaga: a sugestão continua no histórico.

CREATE TABLE sound_annotations (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT NOT NULL REFERENCES source_media (id),
    start_us INTEGER NOT NULL CHECK (start_us >= 0),
    end_us INTEGER NOT NULL CHECK (end_us > start_us),
    kind TEXT NOT NULL CHECK (kind IN ('laugh', 'music', 'applause', 'noise', 'other', 'unknown')),
    note TEXT NOT NULL DEFAULT '',
    origin TEXT NOT NULL CHECK (origin IN ('human', 'analysis')),
    status TEXT NOT NULL CHECK (status IN ('suggested', 'confirmed', 'dismissed')),
    -- Só nas sugestões: de qual análise e de qual pista vieram, como foram achadas e o que não se sabe.
    analysis_run_id TEXT REFERENCES analysis_runs (id),
    suggestion_key TEXT,
    method TEXT,
    uncertainty TEXT,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (origin = 'human' OR (analysis_run_id IS NOT NULL AND method IS NOT NULL AND uncertainty IS NOT NULL)),
    CHECK (origin = 'analysis' OR status <> 'suggested'),
    UNIQUE (analysis_run_id, suggestion_key)
);
CREATE INDEX sound_annotations_by_project ON sound_annotations (project_id, deleted, start_us);

CREATE TABLE sound_annotation_revisions (
    annotation_id TEXT NOT NULL REFERENCES sound_annotations (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (annotation_id, revision)
);

CREATE TRIGGER sound_annotation_revisions_immutable BEFORE UPDATE ON sound_annotation_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
