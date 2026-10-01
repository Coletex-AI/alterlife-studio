-- AlterLife Studio — migração 0001 (etapa 1: revisar o piloto).
-- Tempos em microssegundos (INTEGER). Datas em ISO 8601 UTC.
-- Aprovações e revisões são registros imutáveis (gatilhos abaixo).

CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    language TEXT NOT NULL,
    aspect_ratio TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    storyboard_revision INTEGER NOT NULL DEFAULT 0 CHECK (storyboard_revision >= 0),
    transcript_revision INTEGER NOT NULL DEFAULT 0 CHECK (transcript_revision >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE imports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    package_kind TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    package_root TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('copy', 'link')),
    source_url TEXT,
    method TEXT,
    flags_json TEXT NOT NULL,
    notes_json TEXT NOT NULL,
    files_json TEXT NOT NULL,
    diagnostics_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX imports_by_fingerprint ON imports (fingerprint);
CREATE INDEX imports_by_project ON imports (project_id);

CREATE TABLE source_media (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    import_id TEXT REFERENCES imports (id),
    role TEXT NOT NULL CHECK (role IN ('original', 'compat_copy')),
    derived_from_id TEXT REFERENCES source_media (id),
    source_url TEXT,
    storage TEXT NOT NULL CHECK (storage IN ('project', 'linked')),
    relative_path TEXT NOT NULL,
    sha256 TEXT,
    declared_sha256 TEXT,
    size_bytes INTEGER,
    duration_us INTEGER NOT NULL CHECK (duration_us > 0),
    measured_duration_us INTEGER,
    width INTEGER,
    height INTEGER,
    fps TEXT,
    container TEXT,
    mime_type TEXT NOT NULL,
    video_codec TEXT,
    audio_codec TEXT,
    codecs TEXT,
    availability TEXT NOT NULL CHECK (availability IN ('available', 'missing')),
    provenance_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX source_media_by_project ON source_media (project_id);

CREATE TABLE assets (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    import_id TEXT REFERENCES imports (id),
    kind TEXT NOT NULL CHECK (kind IN ('observed_frame')),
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
CREATE INDEX assets_by_project ON assets (project_id, kind, source_time_us);

CREATE TABLE transcript_segments (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT NOT NULL REFERENCES source_media (id),
    source_index INTEGER,
    start_us INTEGER NOT NULL CHECK (start_us >= 0),
    end_us INTEGER NOT NULL CHECK (end_us > start_us),
    text TEXT NOT NULL,
    speaker_label TEXT,
    source_method TEXT NOT NULL,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX segments_by_project ON transcript_segments (project_id, deleted, start_us);

CREATE TABLE transcript_segment_revisions (
    segment_id TEXT NOT NULL REFERENCES transcript_segments (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (segment_id, revision)
);

CREATE TABLE storyboard_blocks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects (id),
    source_media_id TEXT NOT NULL REFERENCES source_media (id),
    original_label TEXT,
    title TEXT NOT NULL,
    source_start_us INTEGER NOT NULL CHECK (source_start_us >= 0),
    source_end_us INTEGER NOT NULL CHECK (source_end_us > source_start_us),
    observed_visual TEXT NOT NULL,
    narrative_inference TEXT NOT NULL,
    uncertainty_notes TEXT NOT NULL,
    boundary_kind TEXT NOT NULL
        CHECK (boundary_kind IN ('approximate_editorial_group', 'human_adjusted')),
    frame_asset_ids_json TEXT NOT NULL,
    base_state TEXT NOT NULL CHECK (base_state IN ('needs_review', 'draft')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX blocks_by_project ON storyboard_blocks (project_id, deleted, source_start_us);

CREATE TABLE storyboard_block_revisions (
    block_id TEXT NOT NULL REFERENCES storyboard_blocks (id),
    revision INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    changed_fields_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (block_id, revision)
);

CREATE TABLE approvals (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    project_id TEXT NOT NULL REFERENCES projects (id),
    subject_type TEXT NOT NULL
        CHECK (subject_type IN ('storyboard_block', 'transcript_segment', 'storyboard', 'transcript')),
    subject_id TEXT NOT NULL,
    subject_revision INTEGER NOT NULL CHECK (subject_revision >= 1),
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected', 'revoked')),
    actor_kind TEXT NOT NULL CHECK (actor_kind = 'human'),
    actor_name TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX approvals_by_subject ON approvals (subject_type, subject_id, seq);
CREATE INDEX approvals_by_project ON approvals (project_id, seq);

CREATE TABLE history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL REFERENCES projects (id),
    event_kind TEXT NOT NULL,
    subject_type TEXT,
    subject_id TEXT,
    subject_revision INTEGER,
    summary TEXT NOT NULL,
    details_json TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX history_by_project ON history (project_id, id);

CREATE TRIGGER approvals_immutable_update BEFORE UPDATE ON approvals
BEGIN
    SELECT RAISE (ABORT, 'aprovações são registros imutáveis');
END;
CREATE TRIGGER approvals_immutable_delete BEFORE DELETE ON approvals
BEGIN
    SELECT RAISE (ABORT, 'aprovações são registros imutáveis');
END;
CREATE TRIGGER block_revisions_immutable BEFORE UPDATE ON storyboard_block_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER segment_revisions_immutable BEFORE UPDATE ON transcript_segment_revisions
BEGIN
    SELECT RAISE (ABORT, 'revisões são registros imutáveis');
END;
CREATE TRIGGER history_immutable BEFORE UPDATE ON history
BEGIN
    SELECT RAISE (ABORT, 'histórico é imutável');
END;
