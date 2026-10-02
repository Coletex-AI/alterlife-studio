-- AlterLife Studio — migração 0007 (etapa 5, correções da revisão no Windows de 3caf25b).
-- Só a tabela generation_results muda; os dados são copiados como estão.
--
-- 1. O mesmo arquivo (mesmo SHA-256) pode valer para itens/pacotes diferentes: a unicidade passa a ser por
--    (projeto, hash, exportação, item). O arquivo continua guardado uma vez só (as linhas dividem o caminho).
-- 2. media_check separa vídeo conferido (ok), arquivo comprovadamente inválido (invalid) e vídeo que não pôde ser
--    conferido porque a ferramenta faltou (unchecked). Só "ok" pode ser aprovado.

CREATE TABLE generation_results_v2 (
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
    media_check TEXT NOT NULL DEFAULT 'ok' CHECK (media_check IN ('ok', 'invalid', 'unchecked')),
    media_problem TEXT,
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
    UNIQUE (project_id, sha256, export_id, item_code),
    CHECK ((association = 'unassigned') = (export_id IS NULL)),
    CHECK (status = 'needs_review' OR status = 'superseded' OR decided_by IS NOT NULL),
    CHECK (status <> 'approved' OR association <> 'unassigned'),
    FOREIGN KEY (export_id, item_code) REFERENCES flow_export_items (export_id, item_code)
);

-- Vídeo sem duração medida na versão anterior: não se sabe se a ferramenta faltou ou se o arquivo era inválido;
-- fica "unchecked" e é conferido de novo antes de qualquer aprovação.
INSERT INTO generation_results_v2 (
    id, project_id, media_kind, relative_path, original_name, mime_type, sha256, size_bytes, duration_us, width,
    height, has_audio, media_check, media_problem, export_id, item_code, association, association_note, status,
    decided_by, decided_at, decision_note, revision, created_at, updated_at
)
SELECT
    id, project_id, media_kind, relative_path, original_name, mime_type, sha256, size_bytes, duration_us, width,
    height, has_audio,
    CASE WHEN media_kind = 'video' AND duration_us IS NULL THEN 'unchecked' ELSE 'ok' END,
    NULL, export_id, item_code, association, association_note, status, decided_by, decided_at, decision_note,
    revision, created_at, updated_at
FROM generation_results;

DROP TABLE generation_results;
ALTER TABLE generation_results_v2 RENAME TO generation_results;
CREATE INDEX generation_results_by_project ON generation_results (project_id, status, created_at);
CREATE INDEX generation_results_by_hash ON generation_results (project_id, sha256);
